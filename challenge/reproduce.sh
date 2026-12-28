#!/bin/sh
# Reuse the original bench, without writing to either historical study.
set -eu
cd "$(dirname "$0")/.."
[ -x .venv/bin/python ] || ./setup.sh
.venv/bin/python catalog/source/fetch_catalog.py
(cd catalog/source && ../../.venv/bin/python -c 'import camera; camera.compile_renderer()')
mkdir -p logs
if [ -e logs/followup.jsonl ]; then
  mv logs/followup.jsonl "$(mktemp logs/previous.XXXXXX)"
fi
.venv/bin/python challenge/compare.py rerun --workers "${WORKERS:-4}"
.venv/bin/python challenge/report.py
