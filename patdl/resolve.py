"""Parse user input (publication number, docdb ref, or Espacenet URL) into a PubRef."""

from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import unquote


@dataclass(frozen=True)
class PubRef:
    cc: str               # country code, e.g. "CN"
    nr: str               # publication number, e.g. "120638382"
    kc: str | None = None  # kind code, e.g. "A" or "B1" (may be unknown)

    @property
    def pn(self) -> str:
        """Compact publication number, e.g. CN120638382A."""
        return f"{self.cc}{self.nr}{self.kc or ''}"

    @property
    def ref_type(self) -> str:
        """OPS reference type: docdb needs a kind code, epodoc does not."""
        return "docdb" if self.kc else "epodoc"

    @property
    def ops_ref(self) -> str:
        """Reference string for OPS published-data URLs."""
        if self.kc:
            return f"{self.cc}.{self.nr}.{self.kc}"
        return f"{self.cc}{self.nr}"

    def __str__(self) -> str:
        return self.pn


_PN_RE = re.compile(r"^([A-Z]{2})\.?\s*(\d{4,12})\.?\s*([A-Z]\d?)?$", re.IGNORECASE)
# publication segment inside an Espacenet URL, e.g. .../publication/CN120638382A?...
_URL_PUB_RE = re.compile(r"/publication/([A-Z]{2}\d{4,12}[A-Z]\d?)", re.IGNORECASE)
# pn=CN120638382A inside the q= query parameter
_URL_PN_RE = re.compile(r"pn\s*(?:=|%3D)\s*([A-Z]{2}\d{4,12}[A-Z]\d?)", re.IGNORECASE)


def parse(text: str) -> PubRef:
    """Parse one publication identifier. Raises ValueError on garbage."""
    text = text.strip()
    if not text:
        raise ValueError("empty input")

    if text.lower().startswith(("http://", "https://")) or "espacenet.com" in text.lower():
        decoded = unquote(text)
        m = _URL_PUB_RE.search(decoded) or _URL_PN_RE.search(decoded)
        if not m:
            raise ValueError(f"no publication number found in URL: {text}")
        text = m.group(1)

    # docdb dotted form CN.120638382.A or plain CN120638382A / CN120638382
    m = _PN_RE.match(text.replace(" ", ""))
    if not m:
        raise ValueError(f"cannot parse publication number: {text!r}")
    cc, nr, kc = m.groups()
    return PubRef(cc=cc.upper(), nr=nr, kc=kc.upper() if kc else None)


def parse_many(blob: str) -> list[PubRef]:
    """Parse a blob of whitespace/comma/newline separated identifiers.

    URLs contain no whitespace, so splitting on whitespace+commas is safe.
    """
    refs: list[PubRef] = []
    for token in re.split(r"[,\s]+", blob.strip()):
        if token:
            refs.append(parse(token))
    return refs
