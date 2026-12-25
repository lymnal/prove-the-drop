#!/bin/bash
# Paid runs: asks for the key in a Mac window, checks for free, then starts runner.py.
#   ./run_hosted.sh trial     one trial
#   ./run_hosted.sh all       the scored runs that are left, in order. Stops at the first run that does not finish
# The key lives only in this process. It is not saved, printed or passed on a command line.
cd "$(dirname "$0")" || exit 1
PY=../.venv-cyberwave/bin/python
case $1 in trial|all|[1-6]) ;; *) echo "Usage: ./run_hosted.sh trial|all|1..6"; exit 1;; esac

ask_window() {
  osascript - "$1" "$2" <<'A' 2>&1
on run argv
  set answer to display dialog (item 1 of argv) default answer "" with hidden answer with title (item 2 of argv) buttons {"Cancel", "Start"} default button "Start" cancel button "Cancel" giving up after 3000
  if gave up of answer then error number -128
  return text returned of answer
end run
A
}

HOW='Copy your Cyberwave API token, then paste it here.'
WHAT='ONE simulation'
case $1 in trial) COST='up to 10 minutes, about 0.1 credits';; all) WHAT='the SIX scored simulations, one after another'; COST='up to 30 minutes, about 0.3 credits';; *) COST='up to 5 minutes, about 0.05 credits';; esac
note="$HOW

Start checks the scene for free, then begins $WHAT: $COST. It stops by itself."
for try in 1 2 3 4 5 6; do
  key=$(ask_window "$note" "Prove the Drop: hosted run ($1)") || {
    code=$(printf '%s' "$key" | grep -oE '\(-?[0-9]+\)$'); unset key
    [ "$code" = '(-128)' ] && echo "Stopped: the window was cancelled or timed out. Nothing was started." || echo "Stopped: the window failed $code. Nothing was started."
    exit 1; }
  key=$(printf '%s' "$key" | tr -d '[:space:]')
  case $key in
    cw_*...*) why='That was the shortened token. Use the copy icon to get the whole one.';;
    cw_*)
      export CYBERWAVE_API_KEY=$key; unset key
      if out=$("$PY" preflight.py 2>&1); then
        echo "$out"; echo "Starting: $1"
        [ "$1" = all ] || exec "$PY" runner.py "$1" --use-credits
        for n in 1 2 3 4 5 6; do
          [ -e "evidence_v2/run_$n" ] && { echo "Run $n is already on file."; continue; }
          echo "Run $n"; "$PY" runner.py "$n" --use-credits || { echo "Run $n did not finish. The rest were not started."; exit 1; }
        done
        echo "All six are on file."; exit 0
      fi
      unset CYBERWAVE_API_KEY
      case $out in
        *'Authentication failed'*|*'HTTP 401'*) why='Cyberwave rejected that token. The old revoked one may still be on your clipboard.';;
        *) echo "$out" | sed -E 's/cw_[A-Za-z0-9_-]+/cw_***/g'; echo "Nothing was started."; exit 1;;
      esac;;
    '') why='Nothing was pasted.';;
    *) why='That was not a Cyberwave token. They start with cw_.';;
  esac
  unset key; echo "Try $try: $why"
  note="$why

$HOW"
done
echo "Stopped after six tries. Nothing was started."; exit 1
