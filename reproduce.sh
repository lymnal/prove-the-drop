#!/bin/sh
# Full physics again from source: the original 240 states, the 1,560 of the first test and the 1,530 of the second. 10 to 15 minutes on 8 cores.
set -eu
cd "$(dirname "$0")"; PY=$PWD/.venv/bin/python; export PYTHONDONTWRITEBYTECODE=1
rm -rf catalog/source/rerun holdout_rerun holdout2_rerun
(cd catalog/source && "$PY" validate_catalog.py rerun)
"$PY" audit/compare_rerun.py
mkdir holdout_rerun && cp holdout/plan.json holdout_rerun/
(cd study && "$PY" run.py ../holdout_rerun && "$PY" recheck.py ../holdout_rerun)
mkdir holdout2_rerun && cp holdout2/plan.json holdout2_rerun/
(cd study2 && "$PY" run2.py ../holdout2_rerun && "$PY" recheck2.py ../holdout2_rerun)
