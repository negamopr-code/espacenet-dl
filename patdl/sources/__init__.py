from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


class SourceError(Exception):
    """A source could not deliver the document; message says why."""


@dataclass
class FetchResult:
    path: Path          # the merged single PDF
    source: str         # "google-patents" | "ops" | "espacenet"
    pages: int
    notes: list[str] = field(default_factory=list)
