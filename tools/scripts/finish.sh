#!/bin/bash
# finish.sh <at a time> <car>... : last steps for the hand-made cars, after bodyonly/livery/hoodpaint/lampfix/lampbright and before compileall.sh:
# see-through places closed, lamps/windows/seats sorted, doors+hood+trunk split and their inner sides closed. A copy of each body from before is in backups/$KEEP
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; source tools/env.sh
export KEEP=${KEEP:-backups/2026-12-26_bodies-before-finish} PY=tools/venv/Scripts/python.exe; mkdir -p $KEEP; n=$1; shift
one() { c=$1; [ -d "$KEEP/$c" ] || { mkdir -p "$KEEP/$c"; cp cars/$c/body.glb cars/$c/body.vehicle "$KEEP/$c/"; }
  { $PY -B tools/scripts/closeholes.py $c && $PY -B tools/scripts/lightglass.py cars/$c/body.glb && $PY -B src/vehicle-forge/compiler/moving_parts.py cars/$c write && $PY -B tools/scripts/closeholes.py --panels cars/$c && $PY -B tools/scripts/closeholes.py --bays cars/$c; } > tools/logs/fin-$c.log 2>&1 && echo "$c ok: $(grep 'opens:' tools/logs/fin-$c.log)" || echo "$c FAILED: $(tail -1 tools/logs/fin-$c.log)"; }
export -f one; printf '%s\n' "$@" | xargs -P "$n" -I{} bash -c 'one {}'
