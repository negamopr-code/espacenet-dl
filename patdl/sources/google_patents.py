"""Source 1 — Google Patents mirrored PDF (cheap, keyless, often absent for fresh CN docs)."""

from __future__ import annotations

import re
from pathlib import Path

import httpx
from pypdf import PdfReader

from ..resolve import PubRef
from . import FetchResult, SourceError

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")
_PDF_RE = re.compile(r"https://patentimages\.storage\.googleapis\.com/[^\"']+\.pdf")


def fetch(ref: PubRef, out_dir: Path) -> FetchResult:
    url = f"https://patents.google.com/patent/{ref.pn}/en"
    with httpx.Client(headers={"User-Agent": UA}, follow_redirects=True, timeout=30) as client:
        r = client.get(url)
        if r.status_code == 404:
            raise SourceError(f"Google Patents has no page for {ref.pn}")
        r.raise_for_status()
        m = _PDF_RE.search(r.text)
        if not m:
            raise SourceError(f"Google Patents has no PDF for {ref.pn} (page exists, PDF not mirrored)")
        pdf = client.get(m.group(0))
        pdf.raise_for_status()
        if pdf.content[:4] != b"%PDF":
            raise SourceError("Google Patents PDF link returned non-PDF content")

    out_path = out_dir / f"{ref.pn}.pdf"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(pdf.content)
    pages = len(PdfReader(str(out_path)).pages)
    return FetchResult(path=out_path, source="google-patents", pages=pages)
