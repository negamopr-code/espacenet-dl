#!/usr/bin/env bash
# Idempotent bootstrap after a container rebuild: venv + deps.
set -euo pipefail
cd "$(dirname "$0")/.."

[ -d .venv ] || python3 -m venv .venv
.venv/bin/pip install -q -r requirements.txt

if [ ! -f .env ]; then
  cp .env.example .env
  echo "NOTE: created .env from .env.example — fill in OPS_KEY/OPS_SECRET" >&2
fi

.venv/bin/python -m pytest -q
echo "restore OK. CLI: .venv/bin/python -m patdl.cli CN120638382A"
