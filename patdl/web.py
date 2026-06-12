"""Web UI: paste numbers/URLs -> per-document PDF download links + attempt log."""

from __future__ import annotations

import os
import re
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel

from .ladder import download
from .resolve import parse_many

load_dotenv()

DATA_DIR = Path(os.environ.get("PATDL_DATA", "out")).resolve()
DATA_DIR.mkdir(parents=True, exist_ok=True)
STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
_SAFE_NAME = re.compile(r"^[A-Z]{2}\d{4,12}[A-Z]?\d?\.pdf$")

app = FastAPI(title="patdl — Espacenet document downloader")


class DownloadRequest(BaseModel):
    ids: str


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return (STATIC_DIR / "index.html").read_text()


@app.post("/api/download")
def api_download(req: DownloadRequest) -> dict:
    try:
        refs = parse_many(req.ids)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    if not refs:
        raise HTTPException(status_code=400, detail="no publication numbers given")
    if len(refs) > 20:
        raise HTTPException(status_code=400, detail="max 20 documents per request")

    docs = []
    for ref in refs:
        rep = download(ref, DATA_DIR)
        docs.append({
            "pn": ref.pn,
            "ok": rep.ok,
            "pages": rep.result.pages if rep.ok else None,
            "source": rep.result.source if rep.ok else None,
            "file": f"/api/file/{rep.result.path.name}" if rep.ok else None,
            "attempts": rep.attempts,
        })
    return {"docs": docs}


@app.get("/api/file/{name}")
def api_file(name: str) -> FileResponse:
    if not _SAFE_NAME.match(name):
        raise HTTPException(status_code=400, detail="bad file name")
    path = DATA_DIR / name
    if not path.is_file():
        raise HTTPException(status_code=404, detail="not found")
    return FileResponse(path, media_type="application/pdf", filename=name)
