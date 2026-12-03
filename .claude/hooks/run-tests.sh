#!/usr/bin/env bash
# Claude Code Stop hook: a turn may not end while the test suite is failing.
#   exit 0 -> tests pass (or the gate does not apply); the turn may end
#   exit 2 -> tests fail; the failing output goes to stderr and Claude keeps working
set -u

input="$(cat)"

cd "${CLAUDE_PROJECT_DIR:-$(cd "$(dirname "$0")/../.." && pwd)}" || exit 0

PY=python3
[ -x .venv/bin/python ] && PY=.venv/bin/python

# Already continuing because of a stop hook: let the turn end so this cannot loop.
if printf '%s' "$input" | "$PY" -c '
import json, sys
try:
    active = json.load(sys.stdin).get("stop_hook_active") is True
except Exception:
    active = False
sys.exit(0 if active else 1)
'; then
  exit 0
fi

# No pytest in this environment (e.g. a fresh clone before `pip install -e ".[dev]"`):
# do not block the turn on a missing tool.
if ! "$PY" -c 'import pytest' 2>/dev/null; then
  echo "run-tests.sh: pytest is not installed; skipping the test gate" >&2
  exit 0
fi

output="$(timeout 110 "$PY" -m pytest -q 2>&1)"
status=$?
[ "$status" -eq 0 ] && exit 0
[ "$status" -eq 5 ] && exit 0   # pytest: no tests collected

# A line on stdout keeps Claude Code from mistaking the failure for a missing script.
echo "Test gate failed."
{
  if [ "$status" -eq 124 ]; then
    echo "Test gate: the test suite timed out after 110 seconds."
  else
    echo "Test gate: the test suite is failing (pytest exit $status). Fix it before ending the turn."
  fi
  printf '%s\n' "$output" | tail -n 60
} >&2
exit 2
