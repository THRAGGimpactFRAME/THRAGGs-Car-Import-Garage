#!/bin/bash
# prep.sh <car>...: settings -> body.glb + body.vehicle (bodyonly, then livery when the car has zones or a livery); logs in tools/logs/z-<car>.log
PY=tools/venv/Scripts/python.exe
printf '%s\n' "$@" | xargs -P 4 -I{} sh -c "{ $PY -B tools/scripts/bodyonly.py cars/{} cars/{}/settings.json && { grep -qE '\"(zones|livery)\"' cars/{}/settings.json && $PY -B tools/scripts/livery.py cars/{} || true; }; } > tools/logs/z-{}.log 2>&1; echo \"{}: \$(grep -c 'dark instead' tools/logs/z-{}.log) dark, \$(tail -1 tools/logs/z-{}.log | cut -c1-150)\""
