#!/bin/sh
# All hosted tests, in parallel. No network, no account.
cd "$(dirname "$0")" || exit 1; PY=${PY:-../../.venv/bin/python}; export PYTHONDONTWRITEBYTECODE=1; OUT=$(mktemp -d); bad=0; pids=
S=test_guards.Stops
for t in test_check test_scene test_export.Light test_export.FirstTrial test_export.Exported.test_six_runs_in_half_light test_export.Exported.test_near_darkness_stops_at_the_trial test_export.Exported.test_fingers_never_touch_the_tray test_export.Exported.test_changed_download_is_refused test_guards.Saved test_guards.Order $S.test_failures_in_a_released_run $S.test_failures_in_a_held_run \
  "$S.test_failures_before_the_start $S.test_live_mode_never_starts $S.test_commands_disguised_as_reports $S.test_normal_runs_reject_rebroadcast_commands $S.test_stop_that_fails_is_reported_loudly $S.test_time_limit $S.test_missing_block_position_blocks_the_claim $S.test_slow_pictures_do_not_flip_a_verdict" $S.test_a_slip_in_the_jaw_does_not_change_the_result; do
  n=$(echo "$t" | shasum | cut -c1-8); "$PY" -m unittest $t >"$OUT/$n" 2>&1 & pids="$pids $!"; done
SDK=../../.venv-cyberwave/bin/python; [ -x "$SDK" ] && { "$SDK" setup_real_sdk.py >"$OUT/sdk" 2>&1 & pids="$pids $!"; }
for p in $pids; do wait "$p" || bad=1; done
[ $bad = 0 ] || grep -hE '^(FAIL|ERROR|[A-Za-z.]*Error)' "$OUT"/*
echo "Ran $(cat "$OUT"/* | sed -n 's/^Ran \([0-9]*\) test.*/\1/p' | paste -sd+ - | bc) hosted tests, exit $bad. $(grep -h identical "$OUT"/*)"
rm -rf "$OUT"; exit $bad
