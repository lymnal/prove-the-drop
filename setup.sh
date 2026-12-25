#!/bin/sh
# One time. Needs Python 3.12 (or uv), a C++17 compiler and internet for pinned PyPI packages and the pinned public robot file.
set -eu
cd "$(dirname "$0")"; REQ=catalog/source/requirements.txt
if command -v python3.12 >/dev/null; then python3.12 -m venv .venv && .venv/bin/python -m pip install -q -r $REQ
elif command -v uv >/dev/null; then uv venv -q --python 3.12 .venv && uv pip install -q -r $REQ
else echo "Install Python 3.12 or uv first"; exit 1; fi
(cd catalog/source && ../../.venv/bin/python fetch_catalog.py)
cp catalog/source/model/CybModSO101.urdf harness/inbox/
echo "Ready. Run ./check.sh"
