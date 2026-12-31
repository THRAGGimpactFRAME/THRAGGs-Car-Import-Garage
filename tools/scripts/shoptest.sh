#!/bin/bash
# shoptest.sh <keys and snaps...>: car I sit in -> into the shop, these keys, then the plugin's log of it, and the pictures c0..c5 on one sheet (tools/scratch-view/pp.png)
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; export PLUG="${RPLUG:-$PWD/build/main/rehearsal/bin/plugins}"; L="$PLUG/modded_bodies.log"; n=$(( $(wc -l < "$L") + 1 )); rm -f tools/scratch-view/c[0-9].png
WAIT=1 bash tools/scripts/say.sh "watch 1" >/dev/null; [ -z "$STAY" ] && { bash tools/scripts/inshop.sh 2>&1 | tail -1; sleep ${SLEEP:-7}; }
powershell -NoProfile -ExecutionPolicy Bypass -File tools/scripts/keys.ps1 "$@" | tail -1
tail -n +$n "$L" | tr '|' '\n' | sed 's/^ *//' | cut -c1-150 | grep -E "^L ac5|^[AWS] |car |done|names|tiles|chosen|upgrades|wheels|refused|color|livery|tracker" | uniq -c | tail -${MAX:-30}
tools/venv/Scripts/python.exe -B - <<'P'
from PIL import Image; from pathlib import Path
f=[Path(f"tools/scratch-view/c{i}.png") for i in range(10)]; f=[x for x in f if x.is_file()]
w=Image.new("RGB",(1600,450*((len(f)+1)//2) or 1))
for i,x in enumerate(f): w.paste(Image.open(x).convert("RGB").resize((800,450)),(800*(i%2),450*(i//2)))
w.save("tools/scratch-view/pp.png")
P
