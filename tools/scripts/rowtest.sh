#!/bin/bash
# rowtest.sh <n rights> <item>...: puts these parts on test page 1 (first "Variants" tile, menu of the shop open on that page or on its tile), opens it, steps right n times; prints which parts the shop shows. Then goes back to the tile.
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; export PLUG="$PWD/build/main/rehearsal/bin/plugins"; L="$PLUG/modded_bodies.log"; k=$1; shift
WAIT=1 bash tools/scripts/say.sh "standin 1 $*" | grep "^page"; n=$(( $(wc -l < "$L") + 1 )); s=(shift +1.6 snap:p1); for i in $(seq 1 $k); do s+=(right +0.35); done
powershell -NoProfile -ExecutionPolicy Bypass -File tools/scripts/keys.ps1 "${s[@]}" snap:p2 +0.3 r +0.8; sleep 0.6
tail -n +$n "$L" | tr '|' '\n' | sed 's/^ *//' | grep -E "^S " | awk '{print $2}' | sort -u > tools/logs/shown.txt; echo "shown: $(wc -l < tools/logs/shown.txt)"
python - <<'P'
import collections
R="tools/logs/"; S={l.split()[0].zfill(8):l.split()[1] for l in open(R+"all-items.txt")}
for l in open(R+"shown.txt"): print(l.strip(), "slot", S.get(l.strip().zfill(8)))
P
