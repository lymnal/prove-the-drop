#!/bin/sh
# No Cyberwave connection. Same Python environment and compiled renderer as the earlier study.
set -eu
cd "$(dirname "$0")/.."
[ -x .venv/bin/python ] || ./setup.sh
PY=.venv/bin/python
export PYTHONDONTWRITEBYTECODE=1
"$PY" catalog/source/fetch_catalog.py
(cd catalog/source && ../../.venv/bin/python -c 'import camera; camera.compile_renderer()')
"$PY" -m proof.replay
"$PY" -m proof.experiment reproduce --workers "${WORKERS:-3}"
"$PY" -m proof.confirm reproduce --workers "${WORKERS:-3}"
"$PY" -m proof.incident
"$PY" -m proof.settle reproduce --workers "${WORKERS:-3}"
"$PY" -m proof.locked reproduce --workers "${WORKERS:-3}"
"$PY" -m proof.examples
"$PY" -m proof
