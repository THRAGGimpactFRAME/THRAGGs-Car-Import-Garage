#!/bin/bash
# tbuild.sh <at a time> <car>...: compiles into tools/logs/t-<car>.log (test builds; myturn.sh puts them in and copies their PACKAGE line to c-<car>.log)
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; source tools/env.sh
n=$1; shift; printf '%s\n' "$@" | xargs -P "$n" -I{} sh -c 's=$(date +%s); tools/venv/Scripts/python.exe tools/scripts/forge.py compile cars/{}/body.vehicle > tools/logs/t-{}.log 2>&1; echo "{} $(($(date +%s)-s)) s: $(grep ^PACKAGE tools/logs/t-{}.log || tail -1 tools/logs/t-{}.log)"'
