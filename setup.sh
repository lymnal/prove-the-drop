#!/bin/sh
# Local physics dependencies. For replay alone use judge.sh.
set -eu
cd "$(dirname "$0")"
REQ=catalog/source/requirements.txt
if command -v python3.12 >/dev/null; then
  python3.12 -m venv .venv
  .venv/bin/python -m pip install -q -r "$REQ"
elif command -v uv >/dev/null; then
  uv venv -q --python 3.12 .venv
  uv pip install --python .venv/bin/python -q -r "$REQ"
else
  echo "Install Python 3.12 or uv first" >&2; exit 1
fi
.venv/bin/python catalog/source/fetch_catalog.py
cp catalog/source/model/CybModSO101.urdf harness/inbox/
(cd catalog/source && ../../.venv/bin/python -c 'import camera; camera.compile_renderer()')
echo "Ready. Run ./check.sh"
