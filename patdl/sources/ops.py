"""Source 2 (primary) — official EPO OPS API: per-page images of the original document.

Auth: OAuth2 client-credentials with the consumer key/secret of a (free) app
registered at developers.epo.org. Set OPS_KEY / OPS_SECRET in the environment
or /workspace/.env.
"""

from __future__ import annotations

import base64
import os
import re
import shutil
import tempfile
import time
from pathlib import Path

import httpx

from ..merge import merge_pages
from ..resolve import PubRef
from . import FetchResult, SourceError

OPS_BASE = "https://ops.epo.org/3.2"
PAGE_DELAY_S = 0.3          # politeness between page requests
RETRY_AFTER_THROTTLE_S = 60  # one patient retry when OPS says we're over quota


def _as_list(node) -> list:
    if node is None:
        return []
    return node if isinstance(node, list) else [node]


class OpsClient:
    def __init__(self, key: str | None = None, secret: str | None = None):
        self.key = key or os.environ.get("OPS_KEY", "")
        self.secret = secret or os.environ.get("OPS_SECRET", "")
        self._token: str | None = None
        self._token_expiry = 0.0
        self._http = httpx.Client(timeout=60, follow_redirects=True)

    @property
    def configured(self) -> bool:
        return bool(self.key and self.secret)

    def _get_token(self) -> str:
        if self._token and time.time() < self._token_expiry - 30:
            return self._token
        basic = base64.b64encode(f"{self.key}:{self.secret}".encode()).decode()
        r = self._http.post(
            f"{OPS_BASE}/auth/accesstoken",
            headers={"Authorization": f"Basic {basic}",
                     "Content-Type": "application/x-www-form-urlencoded"},
            content="grant_type=client_credentials",
        )
        if r.status_code != 200:
            raise SourceError(f"OPS auth failed (HTTP {r.status_code}): check OPS_KEY/OPS_SECRET")
        data = r.json()
        self._token = data["access_token"]
        self._token_expiry = time.time() + int(data.get("expires_in", 1200))
        return self._token

    def _get(self, url: str, accept: str) -> httpx.Response:
        """GET with bearer token; one patient retry on quota rejection."""
        for attempt in (1, 2):
            r = self._http.get(url, headers={"Authorization": f"Bearer {self._get_token()}",
                                             "Accept": accept})
            if r.status_code == 403 and attempt == 1 and (
                "rejected" in r.text.lower() or "quota" in r.text.lower()
                or "anonymous" in r.text.lower()
            ):
                time.sleep(RETRY_AFTER_THROTTLE_S)
                continue
            return r
        return r

    # -- discovery ---------------------------------------------------------

    def images_info(self, ref: PubRef) -> list[dict]:
        """Return the document-instance dicts OPS knows for this publication."""
        url = f"{OPS_BASE}/rest-services/published-data/publication/{ref.ref_type}/{ref.ops_ref}/images"
        r = self._get(url, accept="application/json")
        if r.status_code == 404:
            raise SourceError(f"OPS has no images for {ref.pn}")
        if r.status_code != 200:
            raise SourceError(f"OPS images query failed for {ref.pn}: HTTP {r.status_code} {r.text[:200]}")
        data = r.json()
        inquiry = (data.get("ops:world-patent-data", {})
                       .get("ops:document-inquiry", {})
                       .get("ops:inquiry-result", {}))
        instances = _as_list(inquiry.get("ops:document-instance"))
        if not instances:
            raise SourceError(f"OPS images response for {ref.pn} contains no document instances")
        return instances

    @staticmethod
    def pick_instance(instances: list[dict]) -> dict:
        """Prefer the FullDocument instance; fall back to Drawing."""
        by_desc = {i.get("@desc"): i for i in instances}
        for desc in ("FullDocument", "Drawing", "FirstPageClipping"):
            if desc in by_desc:
                return by_desc[desc]
        return instances[0]

    @staticmethod
    def instance_formats(instance: dict) -> list[str]:
        fmts = (instance.get("ops:document-format-options", {})
                        .get("ops:document-format"))
        return [f.get("$", "") for f in _as_list(fmts)]

    # -- page fetch --------------------------------------------------------

    def fetch_page(self, link: str, page: int, accept: str) -> bytes:
        """Fetch one page. OPS serves one page per request via ?Range=N."""
        url = f"{OPS_BASE}/rest-services/{link}?Range={page}"
        r = self._get(url, accept=accept)
        if r.status_code != 200:
            raise SourceError(f"OPS page {page} fetch failed: HTTP {r.status_code} {r.text[:200]}")
        body = r.content
        ctype = r.headers.get("content-type", "")
        if accept == "application/pdf" and body[:4] != b"%PDF":
            raise SourceError(f"OPS page {page}: expected PDF, got {ctype}")
        return body

    def fetch(self, ref: PubRef, out_dir: Path) -> FetchResult:
        if not self.configured:
            raise SourceError("OPS credentials not configured (OPS_KEY/OPS_SECRET)")

        instances = self.images_info(ref)
        instance = self.pick_instance(instances)
        link = instance.get("@link", "")
        n_pages = int(instance.get("@number-of-pages", 0))
        if not link or n_pages < 1:
            raise SourceError(f"OPS instance for {ref.pn} lacks link/page count: {instance}")

        formats = self.instance_formats(instance)
        if any("pdf" in f for f in formats):
            accept, suffix = "application/pdf", ".pdf"
        elif any("tiff" in f for f in formats):
            accept, suffix = "image/tiff", ".tif"
        else:
            raise SourceError(f"OPS offers no PDF/TIFF for {ref.pn}, formats={formats}")

        notes = [f"OPS instance={instance.get('@desc')} pages={n_pages} format={accept}"]
        tmp = Path(tempfile.mkdtemp(prefix=f"patdl-{ref.pn}-"))
        try:
            page_files: list[Path] = []
            for page in range(1, n_pages + 1):
                body = self.fetch_page(link, page, accept)
                pf = tmp / f"page-{page:04d}{suffix}"
                pf.write_bytes(body)
                page_files.append(pf)
                time.sleep(PAGE_DELAY_S)

            out_path = out_dir / f"{ref.pn}.pdf"
            merged = merge_pages(page_files, out_path)
            if merged != n_pages:
                out_path.unlink(missing_ok=True)
                raise SourceError(f"merged PDF has {merged} pages, OPS promised {n_pages} — discarded")
            return FetchResult(path=out_path, source="ops", pages=merged, notes=notes)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


def fetch(ref: PubRef, out_dir: Path) -> FetchResult:
    return OpsClient().fetch(ref, out_dir)
