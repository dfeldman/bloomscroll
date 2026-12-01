#!/usr/bin/env bash
# Run backend (Flask :8000) and frontend (Vite :5173) together for development.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT/backend"
[ -d .venv ] || { uv venv --python 3.13 .venv && uv pip install --python .venv/bin/python -r requirements.txt -r requirements-dev.txt; }
.venv/bin/python run.py &
BACK=$!
trap 'kill $BACK 2>/dev/null' EXIT
cd "$ROOT/frontend"
[ -d node_modules ] || npm install
npm run dev
