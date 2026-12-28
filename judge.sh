#!/bin/sh
# A recorded-evidence replay only. The scoring path never sends a command.
set -eu
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
if [ -x .venv/bin/python ]; then
  PY=.venv/bin/python
elif [ -x .judge-env/bin/python ]; then
  PY=.judge-env/bin/python
elif command -v uv >/dev/null 2>&1; then
  uv venv --python 3.12 .judge-env
  PY=.judge-env/bin/python
  uv pip install --python "$PY" numpy==2.3.5 pillow==13.0.0
elif command -v python3.12 >/dev/null 2>&1; then
  python3.12 -m venv .judge-env
  PY=.judge-env/bin/python
  "$PY" -m pip install numpy==2.3.5 pillow==13.0.0
else
  echo "Open index.html directly, or install uv or Python 3.12 for the full recorded replay." >&2
  exit 1
fi
"$PY" catalog/source/fetch_catalog.py
"$PY" challenge/recordings.py
"$PY" challenge/report.py --quiet
"$PY" -m proof.replay
"$PY" -m proof
if [ "${1:-}" != --no-open ]; then
  if command -v open >/dev/null; then open index.html
  elif command -v xdg-open >/dev/null; then xdg-open index.html
  else echo "Open index.html in a browser."; fi
fi
