# espacenet-dl (patdl)

Download patent **original documents** as a single PDF — including publications where
Espacenet shows only a page-image viewer with **no download button** (recent CN docs etc.).

Given a publication number (`CN120638382A`) or a full Espacenet URL, the tool walks a
source ladder and stops at the first success:

1. **Google Patents** — mirrored full PDF, one request, keyless. Often missing for fresh CN docs.
2. **EPO OPS** (primary) — the official API behind Espacenet's image viewer. Fetches the
   document page-by-page (`?Range=N`) and merges into one PDF. Needs a free key from
   [developers.epo.org](https://developers.epo.org) → `.env` (`OPS_KEY` / `OPS_SECRET`).
3. **Espacenet scrape** (last resort) — Chrome-impersonated HTTP against Espacenet's internal
   image API; optionally reuses a `cf_clearance` cookie from your browser
   (`ESPACENET_CF_CLEARANCE` in `.env`) when Cloudflare challenges.

A document is only written if **every** page downloaded and the merged page count matches
what the source promised — no silent partial PDFs.

## CLI

```bash
./scripts/restore.sh                      # one-time: venv + deps (+ .env scaffold)
.venv/bin/python -m patdl.cli CN120638382A
.venv/bin/python -m patdl.cli "https://worldwide.espacenet.com/patent/.../publication/CN120638382A?q=..."
.venv/bin/python -m patdl.cli -f numbers.txt --out out/   # batch, polite delays, summary table
```

## Web UI

```bash
./scripts/serve.sh        # from the host: builds + runs container `espacenet-dl` on :8100
```

Then open <http://localhost:8100/> — paste numbers/URLs, get per-document PDF links and an
honest per-source attempt log.

## Tests

```bash
.venv/bin/python -m pytest -q
```
