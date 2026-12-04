#!/usr/bin/env bash
# One command, clean start: ./run.sh   (extra args go to main.py, e.g. ./run.sh --no-ui)
set -euo pipefail
cd "$(dirname "$0")"
PY=$(command -v python3 || command -v python)
exec "$PY" main.py "$@"
