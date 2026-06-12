import io

import img2pdf
import pytest
from pypdf import PdfReader, PdfWriter

from patdl.merge import merge_pages


def _one_page_pdf(path):
    w = PdfWriter()
    w.add_blank_page(width=595, height=842)
    with open(path, "wb") as fh:
        w.write(fh)


def _one_png(path):
    # build a valid 1x1 white RGB PNG from scratch
    import struct
    import zlib

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data)))

    size = 10
    ihdr = struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0)
    row = b"\x00" + b"\xff" * (size * 3)
    idat = zlib.compress(row * size)
    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
           + chunk(b"IDAT", idat) + chunk(b"IEND", b""))
    path.write_bytes(png)


def test_merge_pdf_pages(tmp_path):
    pages = []
    for i in range(3):
        p = tmp_path / f"p{i}.pdf"
        _one_page_pdf(p)
        pages.append(p)
    out = tmp_path / "merged.pdf"
    assert merge_pages(pages, out) == 3
    assert len(PdfReader(str(out)).pages) == 3


def test_merge_mixed_pdf_and_image(tmp_path):
    pdf = tmp_path / "p1.pdf"
    _one_page_pdf(pdf)
    png = tmp_path / "p2.png"
    _one_png(png)
    out = tmp_path / "merged.pdf"
    assert merge_pages([pdf, png], out) == 2


def test_merge_empty_raises(tmp_path):
    with pytest.raises(ValueError):
        merge_pages([], tmp_path / "x.pdf")


def test_merge_garbage_file_raises(tmp_path):
    bad = tmp_path / "p1.bin"
    bad.write_bytes(b"not a pdf at all")
    with pytest.raises(ValueError):
        merge_pages([bad], tmp_path / "x.pdf")
