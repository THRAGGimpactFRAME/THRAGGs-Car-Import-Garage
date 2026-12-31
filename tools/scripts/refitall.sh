#!/bin/bash
# refitall.sh <at a time> <car>...: refit.py on finished cars, several at once; logs in tools/logs/refit-<car>.log
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; source tools/env.sh
n=$1; shift; printf '%s\n' "$@" | xargs -P "$n" -I{} sh -c 's=$(date +%s); tools/venv/Scripts/python.exe -B tools/scripts/refit.py {} > tools/logs/refit-{}.log 2>&1; echo "{} rc $? $(($(date +%s)-s)) s: $(grep -c Traceback tools/logs/refit-{}.log) errors; $(tail -1 tools/logs/refit-{}.log | cut -c1-140)"'
