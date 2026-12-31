#!/bin/bash
# lightcheck.sh <sheet> <game car hash or -> <kBodies number>:<name>... : at night, per body: front and rear with the lights off (1) and on (2). The engine must run: the game switches all lamp surfaces off while it is off (found 2026-12-25 20:27). Needs the test plugin (TEST=1 installall.sh) and once "probe probe.dll night 36a83d84". Sheet tools/logs/check/light-<sheet>.png
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; S=tools/scripts/say.sh; o=$1; g=$2; shift 2; names=""
s(){ WAIT=1 bash $S "probe probe.dll cam $1" >/dev/null; powershell -NoProfile -ExecutionPolicy Bypass -File tools/scripts/shot.ps1 "$(pwd -W)/pictures/test/$2.png" >/dev/null; }
[ "$g" = - ] || bash tools/scripts/street.sh "$g" | grep -iE "done|fail|not" | tail -1
F=".9 4.9 1.0 0 1.2 .42 34"; R="-1.1 -4.4 1.15 0 -1.6 .55 34"
for a in "$@"; do i=${a%%:*}; n=${a#*:}; names="$names $n"; r=$(WAIT=5 bash $S "swap $i" | tail -1); WAIT=3 bash $S "engine" "lights 1" >/dev/null; s "$F" li-$n-0; s "$R" li-$n-1; WAIT=2 bash $S "lights 2" >/dev/null; s "$R" li-$n-3; s "$F" li-$n-2; WAIT=1 bash $S "lights 0" >/dev/null; echo "$n: $r"; done
WAIT=1 bash $S "probe probe.dll cam" >/dev/null
tools/venv/Scripts/python.exe -B - "$o" $names <<'P'
import sys; from PIL import Image, ImageDraw
o,*N=sys.argv[1:]; W=Image.new("RGB",(4*503,len(N)*286)); d=ImageDraw.Draw(W)
for r,n in enumerate(N):
    for j in range(4):
        im=Image.open(f"pictures/test/li-{n}-{j}.png").convert("RGB"); w,h=im.size; W.paste(im.crop((int(w*.12),int(h*.12),int(w*.88),int(h*.88))).resize((500,283)),(503*j,286*r))
    d.text((6,286*r+4),n,fill=(255,60,200))
W.save(f"tools/logs/check/light-{o}.png")
P
