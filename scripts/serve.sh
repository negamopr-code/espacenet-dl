#!/usr/bin/env bash
# Build + (re)create the always-on espacenet-dl web container on host port 8100.
# Run FROM THE HOST (or via docker.sock from inside the claude container).
set -euo pipefail

HOST_DIR="${HOST_DIR:-/root/claude-sandbox/workspaces/espacenet document download}"
PORT=8100
NAME=espacenet-dl

cd "$(dirname "$0")/.."

# generic port probe: any response (even 404) means the port is taken by someone else
if ! docker ps --format '{{.Names}} {{.Ports}}' | grep -q "$NAME"; then
  if curl -s -o /dev/null --max-time 2 "http://127.0.0.1:$PORT/"; then
    echo "ERROR: port $PORT answers but container '$NAME' is not running — port taken by another service. Abort." >&2
    exit 1
  fi
fi

docker build -t espacenet-dl:latest .
docker rm -f "$NAME" 2>/dev/null || true
docker run -d --name "$NAME" \
  --restart unless-stopped \
  -p "$PORT:$PORT" \
  -v "$HOST_DIR:/app" \
  --env-file "$HOST_DIR/.env" \
  espacenet-dl:latest

echo "espacenet-dl up at http://localhost:$PORT/"
