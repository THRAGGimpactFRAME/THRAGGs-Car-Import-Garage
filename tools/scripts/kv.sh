#!/bin/bash
# kv.sh <sheet name> <keys and snap:sN...>: menu keys in the practice copy, then the snapped pictures s1..s6 on one sheet tools/scratch-091/shop/<name>.jpg, and the plugin's new log lines
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; L="build/main/rehearsal/bin/plugins/modded_bodies.log"; n=$(( $(wc -l < "$L")+1 )); name=$1; shift; touch tools/logs/kv-stamp
powershell -NoProfile -ExecutionPolicy Bypass -File tools/scripts/keys.ps1 "$@" | tail -1
tools/venv/Scripts/python.exe -B - "$name" <<'P'
import sys,os
from PIL import Image
t=os.path.getmtime("tools/logs/kv-stamp"); f=[f"tools/scratch-view/s{i}.png" for i in range(1,9)]; f=[x for x in f if os.path.exists(x) and os.path.getmtime(x)>=t]
if f:
    w=Image.new("RGB",(1600,450*((len(f)+1)//2)))
    for i,x in enumerate(f): w.paste(Image.open(x).convert("RGB").resize((800,450)),(800*(i%2),450*(i//2)))
    w.save(f"tools/scratch-091/shop/{sys.argv[1]}.jpg",quality=86)
print(len(f),"pictures")
P
tail -n +$n "$L" | grep -v "^>\|^at \|asked" | cut -c1-200 | tail -${MAX:-14}
