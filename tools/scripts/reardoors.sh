#!/bin/bash
# reardoors.sh <at a time> <car>... : finished hand-made bodies get rear doors and a sunroof that open (2026-12-26). A copy from before is in $KEEP. Then: compileall.sh, all22.py
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; source tools/env.sh
export KEEP=${KEEP:-backups/2026-12-26_before-rear-doors/bodies} PY=tools/venv/Scripts/python.exe; mkdir -p $KEEP; n=$1; shift
one() { c=$1; [ -d "$KEEP/$c" ] || { mkdir -p "$KEEP/$c"; cp cars/$c/body.glb cars/$c/body.vehicle "$KEEP/$c/"; }
  { $PY -B src/vehicle-forge/compiler/moving_parts.py cars/$c write && $PY -B tools/scripts/closeholes.py --panels cars/$c && $PY -B tools/scripts/closeholes.py --bays cars/$c; } > tools/logs/rd-$c.log 2>&1; echo "$c exit $? |$(grep -o 'extra:.*' tools/logs/rd-$c.log | cut -c7-)"; }
export -f one; printf '%s\n' "$@" | xargs -P "$n" -I{} bash -c 'one {}'
