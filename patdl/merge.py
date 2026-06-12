"""Assemble per-page files (PDF and/or TIFF/PNG/JPEG images) into one PDF."""

from __future__ import annotations

import io
from pathlib import Path

import img2pdf
from pypdf import PdfReader, PdfWriter

PDF_MAGIC = b"%PDF"
IMAGE_SUFFIXES = {".tif", ".tiff", ".png", ".jpg", ".jpeg"}


def _is_pdf(path: Path) -> bool:
    with path.open("rb") as fh:
        return fh.read(4) == PDF_MAGIC


def merge_pages(page_files: list[Path], out_path: Path) -> int:
    """Merge ordered page files into a single PDF. Returns the page count.

    Raises ValueError on an empty list or an unrecognized page file.
    """
    if not page_files:
        raise ValueError("no pages to merge")

    writer = PdfWriter()
    for page in page_files:
        page = Path(page)
        if _is_pdf(page):
            writer.append(PdfReader(str(page)))
        elif page.suffix.lower() in IMAGE_SUFFIXES:
            pdf_bytes = img2pdf.convert(str(page))
            writer.append(PdfReader(io.BytesIO(pdf_bytes)))
        else:
            raise ValueError(f"unrecognized page file (not PDF, not image): {page}")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("wb") as fh:
        writer.write(fh)
    return len(PdfReader(str(out_path)).pages)
