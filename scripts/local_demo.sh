#!/usr/bin/env bash
set -euo pipefail
mkdir -p .local/proof
for version in v1 v2 v1 v2; do
  MODEL_VERSION="$version" .venv/bin/python -m uvicorn app.main:create_app --factory --no-access-log --port 8000 > ".local/proof/api-$version.log" 2>&1 &

  pid=$!
  trap 'kill "$pid" 2>/dev/null || true' EXIT
  .venv/bin/python scripts/smoke.py "$version"
  kill "$pid"
  wait "$pid" || true
  trap - EXIT
done
