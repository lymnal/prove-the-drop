#!/bin/sh
# Every fast check, in parallel. About a minute. Prints one line per check and exits nonzero if any fails.
cd "$(dirname "$0")" || exit 1
ROOT=$PWD; PY=$ROOT/.venv/bin/python; LOG=$ROOT/logs/check; export PYTHONDONTWRITEBYTECODE=1
[ -x "$PY" ] || { echo "Run ./setup.sh first"; exit 1; }
rm -rf "$LOG"; mkdir -p "$LOG"; set --
run() { name=$1; dir=$2; shift 2; (cd "$ROOT/$dir" && "$@" >"$LOG/$name.txt" 2>&1; echo $? >"$LOG/$name.code") & }
(cd catalog/source && "$PY" -c 'import camera; camera.compile_renderer()') || exit 1
run probe_unit . "$PY" -m unittest proof.test_gate
run probe_ledgers . "$PY" -m proof
run probe_replay . "$PY" -m proof.replay
run probe_incident . "$PY" -m proof.incident
run probe_frames . "$PY" -m proof.examples
run followup_report challenge "$PY" report.py
run recorded_faults challenge "$PY" shadow.py
run challenge_page challenge "$PY" build.py --check
run harness_tests harness "$PY" -m unittest test_pod test_records
run source_tests catalog/source "$PY" -m unittest discover
run study_boundary study/tests "$PY" -m unittest test_boundary
run study_evidence study/tests "$PY" -m unittest test_evidence
run equivalence study/tests "$PY" equivalence_run.py
run frozen_audit audit "$PY" audit_frozen.py
run holdout_analysis study "$PY" recheck.py
run second_tests study2 "$PY" -m unittest discover -s tests
run second_analysis study2 "$PY" recheck2.py
if command -v node >/dev/null; then
  run local_controls . node challenge/test_experiment.mjs
  run sensor_checks challenge env PYTHON="$PY" node test_pixels.mjs
  run original_page catalog/source node check_catalog.cjs
  [ -x "${CHROME:-/Applications/Google Chrome.app/Contents/MacOS/Google Chrome}" ] && run browser demo node browser_test.mjs
fi
wait
[ -d hosted ] && run hosted_tests hosted env PY="$PY" tests/run_all.sh
[ -d hosted ] && run hosted_rehearsal hosted "$PY" verify.py rehearsal rehearsal/calibration.json
[ -d hosted ] && run hosted_results hosted "$PY" verify.py evidence_v2
wait
bad=0
for c in "$LOG"/*.code; do n=$(basename "$c" .code); if [ "$(cat "$c")" = 0 ]; then s=pass; else s=FAIL; bad=1; fi
  printf '%-18s %s  %s\n' "$n" "$s" "$(grep -hE '^Ran |checks passed|"differences"|identical|passed\.$|planned episodes passed' "$LOG/$n.txt" | tail -1 | cut -c1-110)"; done
[ -f "$LOG/browser.txt" ] || echo "browser            skipped (no Chrome or Node)"
exit $bad
