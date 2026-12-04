#!/usr/bin/env bash
# One command, clean start: ./run.sh   (extra args go to main.py, e.g. ./run.sh --no-ui)
# Override the interpreter with: PYTHON=/path/to/python3.12 ./run.sh
set -euo pipefail
cd "$(dirname "$0")"

# Prefer an explicit PYTHON, then the existing venv (it is already set up),
# then the system interpreter.
if [ -n "${PYTHON:-}" ]; then
  PY="$PYTHON"
elif [ -x ".venv/bin/python" ] && .venv/bin/python -c \
    'import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)' 2>/dev/null; then
  PY=".venv/bin/python"
else
  PY="$(command -v python3 || command -v python || true)"
fi

if [ -z "$PY" ]; then
  echo "Python 3 was not found." >&2
  echo "macOS:  brew install python@3.12" >&2
  echo "Then:   python3.12 main.py" >&2
  exit 1
fi

if ! "$PY" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)'; then
  echo "Python 3.10+ is required; found $("$PY" --version 2>&1)." >&2
  echo "macOS:  brew install python@3.12" >&2
  echo "Then:   PYTHON=\$(brew --prefix python@3.12)/bin/python3.12 ./run.sh" >&2
  exit 1
fi

exec "$PY" main.py "$@"
