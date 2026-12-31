#!/bin/bash
# compileall.sh <at a time> <car>... : compile car bodies in parallel; logs in tools/logs/c-<car>.log
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; source tools/env.sh
n=$1; shift; printf '%s\n' "$@" | xargs -P "$n" -I{} sh -c 's=$(date +%s); tools/venv/Scripts/python.exe tools/scripts/forge.py compile cars/{}/body.vehicle > tools/logs/c-{}.log 2>&1; echo "{} $(($(date +%s)-s)) s: $(grep ^PACKAGE tools/logs/c-{}.log || tail -1 tools/logs/c-{}.log)"'
