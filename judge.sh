#!/bin/sh
# One command for judges: installs what is needed, recomputes the six Cyberwave verdicts from the saved recordings, opens the demo.
# No account, no simulator run, no robot.
set -eu
cd "$(dirname "$0")"
[ -x .venv/bin/python ] && [ -f harness/inbox/CybModSO101.urdf ] || ./setup.sh
echo; echo "Recomputing the six Cyberwave runs from their pictures and joint readings:"; echo
(cd hosted && ../.venv/bin/python verify.py evidence_v2)
echo; echo "held = the block was still in the jaw. review = the robot asked a person instead of saying done."
echo "Every other check: ./check.sh"
if [ "${1:-}" != --no-open ]; then
  if command -v open >/dev/null; then open demo/ProveTheDrop.html
  elif command -v xdg-open >/dev/null; then xdg-open demo/ProveTheDrop.html
  else echo "Now open demo/ProveTheDrop.html in a browser."; fi
fi
