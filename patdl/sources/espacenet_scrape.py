"""Source 3 (last resort) — scrape Espacenet's own internal image API.

Espacenet sits behind a Cloudflare managed challenge. The ladder here:
  rung 4: curl_cffi with Chrome TLS impersonation (sometimes passes on residential IPs)
  rung 5: reuse a cf_clearance cookie harvested from the user's real browser
          (ESPACENET_CF_CLEARANCE env / .env entry).
If both fail we report honestly — no partial output.
"""

from __future__ import annotations

import os
import shutil
import tempfile
import time
from pathlib import Path

from curl_cffi import requests as cffi_requests

from ..merge import merge_pages
from ..resolve import PubRef
from . import FetchResult, SourceError

BASE = "https://worldwide.espacenet.com"
PAGE_DELAY_S = 0.5


def _as_list(node) -> list:
    if node is None:
        return []
    return node if isinstance(node, list) else [node]


def _is_cf_challenge(r) -> bool:
    return r.status_code == 403 or (
        "text/html" in r.headers.get("content-type", "") and "Just a moment" in r.text[:2000]
    )


def _session() -> cffi_requests.Session:
    s = cffi_requests.Session(impersonate="chrome")
    cf = os.environ.get("ESPACENET_CF_CLEARANCE", "").strip()
    if cf:
        s.cookies.set("cf_clearance", cf, domain=".espacenet.com")
        # cf_clearance is bound to the User-Agent that solved the challenge.
        # If the user harvested it from their browser, replay that exact UA or
        # Cloudflare rejects the cookie on a UA mismatch (the "holy trinity":
        # IP + UA + TLS). IP must also match — works only if this process shares
        # the harvesting browser's egress IP (same WSL host) and the impersonated
        # TLS matches that Chrome.
        ua = os.environ.get("ESPACENET_UA", "").strip()
        if ua:
            s.headers["User-Agent"] = ua
    return s


def fetch(ref: PubRef, out_dir: Path) -> FetchResult:
    s = _session()
    tried = ["curl_cffi impersonate=chrome"]
    if os.environ.get("ESPACENET_CF_CLEARANCE"):
        tried.append("cf_clearance cookie from env")

    # warm-up: hit the SPA page once so Cloudflare sees a page load first
    try:
        s.get(f"{BASE}/patent/search?q=pn%3D{ref.pn}", timeout=30)
    except Exception:
        pass  # warm-up failure is not decisive

    info_url = f"{BASE}/3.2/rest-services/published-data/publication/{ref.ref_type}/{ref.ops_ref}/images"
    r = s.get(info_url, headers={"Accept": "application/json",
                                 "Referer": f"{BASE}/patent/"}, timeout=30)
    if _is_cf_challenge(r):
        hint = ("set ESPACENET_CF_CLEARANCE (+ ESPACENET_UA = the same browser's User-Agent) "
                "from your browser (DevTools > Application > Cookies > cf_clearance on "
                "worldwide.espacenet.com); the cookie is bound to that browser's UA/IP/TLS"
                if not os.environ.get("ESPACENET_CF_CLEARANCE")
                else "cf_clearance rejected/expired — harvest a fresh one and set ESPACENET_UA "
                     "to the SAME browser's User-Agent (cookie is bound to UA+IP+TLS)")
        raise SourceError(f"Espacenet Cloudflare challenge not passed (tried: {', '.join(tried)}); {hint}")
    if r.status_code == 404:
        raise SourceError(f"Espacenet has no images for {ref.pn}")
    if r.status_code != 200:
        raise SourceError(f"Espacenet images query failed: HTTP {r.status_code}")

    try:
        inquiry = (r.json().get("ops:world-patent-data", {})
                           .get("ops:document-inquiry", {})
                           .get("ops:inquiry-result", {}))
        instances = _as_list(inquiry.get("ops:document-instance"))
    except Exception as e:
        raise SourceError(f"Espacenet images response unparseable: {e}") from e
    if not instances:
        raise SourceError(f"Espacenet images response for {ref.pn} has no document instances")

    by_desc = {i.get("@desc"): i for i in instances}
    instance = by_desc.get("FullDocument") or by_desc.get("Drawing") or instances[0]
    link = instance.get("@link", "")
    n_pages = int(instance.get("@number-of-pages", 0))
    if not link or n_pages < 1:
        raise SourceError(f"Espacenet instance lacks link/page count: {instance}")

    tmp = Path(tempfile.mkdtemp(prefix=f"patdl-esp-{ref.pn}-"))
    try:
        page_files: list[Path] = []
        for page in range(1, n_pages + 1):
            pr = s.get(f"{BASE}/3.2/rest-services/{link}?Range={page}",
                       headers={"Accept": "application/pdf",
                                "Referer": f"{BASE}/patent/"}, timeout=60)
            if _is_cf_challenge(pr) or pr.status_code != 200:
                raise SourceError(f"Espacenet page {page}/{n_pages} fetch failed: HTTP {pr.status_code}")
            if pr.content[:4] != b"%PDF":
                raise SourceError(f"Espacenet page {page}: expected PDF, got "
                                  f"{pr.headers.get('content-type', '?')}")
            pf = tmp / f"page-{page:04d}.pdf"
            pf.write_bytes(pr.content)
            page_files.append(pf)
            time.sleep(PAGE_DELAY_S)

        out_path = out_dir / f"{ref.pn}.pdf"
        merged = merge_pages(page_files, out_path)
        if merged != n_pages:
            out_path.unlink(missing_ok=True)
            raise SourceError(f"merged PDF has {merged} pages, Espacenet promised {n_pages} — discarded")
        return FetchResult(path=out_path, source="espacenet", pages=merged,
                           notes=[f"Espacenet instance={instance.get('@desc')} pages={n_pages}"])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
