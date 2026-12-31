#!/bin/bash
# installall.sh <car>... : put the newest compiled builds into the test copy, then start it (run in the background)
PY=tools/venv/Scripts/python.exe
for c in "$@"; do N=$(grep ^PACKAGE "tools/logs/c-$c.log" | cut -d' ' -f2- | tr -d '\r'); M=$($PY -c "import json,sys;print(json.load(open(f'cars/{sys.argv[1]}/settings.json',encoding='utf-8'))['model'])" "$c" | tr -d '\r'); [ -n "$N" ] || { echo "$c: no package"; exit 1; }
  $PY tools/scripts/forge.py install "$N" "$M" later > "tools/logs/i-$c.log" 2>&1 || { echo "$c: $(tail -2 "tools/logs/i-$c.log")"; exit 1; }; echo "$(date +%T) $c -> $M $(grep -E 'warnings|errors' "tools/logs/i-$c.log" | head -3)"; done
# TEST=1: the test plugin and probe.dll (needed for say.sh and all check scripts); otherwise the final plugin
if [ -n "$TEST" ]; then cp build/plugin/Release/modded_bodies.asi build/plugin/Release/probe.dll build/r1/evaluation-pair/plugins/; else cp build/plugin-final/Release/modded_bodies.asi build/r1/evaluation-pair/plugins/; fi && { [ -n "$NOPLAY" ] || exec $PY tools/scripts/forge.py play; }
