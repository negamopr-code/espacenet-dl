"""CLI: patdl <PN|URL>... [-f file] [--out DIR]"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from dotenv import load_dotenv

from .ladder import download
from .resolve import parse_many

BATCH_DELAY_S = 2.5


def main(argv: list[str] | None = None) -> int:
    load_dotenv()
    ap = argparse.ArgumentParser(
        prog="patdl",
        description="Download patent original documents (Espacenet page images) as a single PDF.",
    )
    ap.add_argument("ids", nargs="*", help="publication numbers (CN120638382A) or Espacenet URLs")
    ap.add_argument("-f", "--file", help="text file with one number/URL per line")
    ap.add_argument("--out", default="out", help="output directory (default: ./out)")
    args = ap.parse_args(argv)

    blob = " ".join(args.ids)
    if args.file:
        blob += "\n" + Path(args.file).read_text()
    try:
        refs = parse_many(blob)
    except ValueError as e:
        ap.error(str(e))
    if not refs:
        ap.error("no publication numbers given")

    out_dir = Path(args.out)
    reports = []
    for i, ref in enumerate(refs):
        if i:
            time.sleep(BATCH_DELAY_S)
        print(f"[{i + 1}/{len(refs)}] {ref.pn} ...", flush=True)
        rep = download(ref, out_dir)
        for line in rep.attempts:
            print(f"    {line}")
        reports.append(rep)

    print("\n=== summary ===")
    failed = 0
    for rep in reports:
        if rep.ok:
            r = rep.result
            print(f"  OK   {rep.ref.pn}  {r.pages} pages  via {r.source}  -> {r.path}")
        else:
            failed += 1
            print(f"  FAIL {rep.ref.pn}  ({rep.attempts[-1] if rep.attempts else 'no attempts'})")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
