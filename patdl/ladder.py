"""Source ladder: Google Patents PDF -> EPO OPS -> Espacenet scrape. Stop at first success."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from .resolve import PubRef
from .sources import FetchResult, SourceError
from .sources import espacenet_scrape, google_patents, ops


@dataclass
class DocReport:
    ref: PubRef
    result: FetchResult | None = None
    attempts: list[str] = field(default_factory=list)  # "source: outcome" lines

    @property
    def ok(self) -> bool:
        return self.result is not None


def download(ref: PubRef, out_dir: Path) -> DocReport:
    report = DocReport(ref=ref)
    out_dir = Path(out_dir)

    sources = [("google-patents", google_patents.fetch)]
    if os.environ.get("OPS_KEY") and os.environ.get("OPS_SECRET"):
        sources.append(("ops", ops.fetch))
    else:
        report.attempts.append("ops: skipped (OPS_KEY/OPS_SECRET not set)")
    sources.append(("espacenet", espacenet_scrape.fetch))

    for name, fetch in sources:
        try:
            report.result = fetch(ref, out_dir)
            report.attempts.append(f"{name}: OK ({report.result.pages} pages)")
            return report
        except SourceError as e:
            report.attempts.append(f"{name}: {e}")
        except Exception as e:  # network blips etc. — record and move down the ladder
            report.attempts.append(f"{name}: unexpected error: {type(e).__name__}: {e}")
    return report
