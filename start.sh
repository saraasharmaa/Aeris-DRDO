#!/usr/bin/env bash
# One-command startup: ./start.sh   (serves API + built UI on http://127.0.0.1:8000)
set -euo pipefail
cd "$(dirname "$0")"
[ -d .venv ] || { echo "Creating virtualenv and installing Python deps..."; python3 -m venv .venv; .venv/bin/pip install -q -r requirements.txt; }
if [ ! -d frontend/dist ]; then
  echo "Building frontend..."; (cd frontend && npm install --silent && npm run build)
fi
export PYTHONPATH="$PWD/backend"
exec .venv/bin/python -m uvicorn aeris.api.main:app --host 127.0.0.1 --port "${AERIS_PORT:-8000}"
