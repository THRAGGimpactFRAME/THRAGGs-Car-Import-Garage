#!/bin/bash
# logocheck.sh <sheet> <game car hash or -> <kBodies number>:<name>... : per car: front and rear as built, then front (fill white, outline red) and rear (fill yellow, outline blue); everything back to the original. Sheet tools/logs/check/logo-<sheet>.png. About 14 s per car.
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; S=tools/scripts/say.sh; o=$1; g=$2; shift 2; names=""
s(){ WAIT=1 bash $S "probe probe.dll cam $1" >/dev/null; powershell -NoProfile -ExecutionPolicy Bypass -File tools/scripts/shot.ps1 "$(pwd -W)/pictures/test/$2.png" >/dev/null; }
[ "$g" = - ] || bash tools/scripts/street.sh "$g" | grep -iE "done|fail|not" | tail -1
F=".5 3.9 .85 0 2.1 .42 26"; R="-1.1 -3.7 1.1 0 -2.2 .62 30"
for a in "$@"; do i=${a%%:*}; n=${a#*:}; names="$names $n"; r=$(WAIT=5 bash $S "swap $i" | tail -1); s "$F" lg-$n-0; s "$R" lg-$n-1
  for z in "80 3" "10000 4" "100 7" "20000 11"; do WAIT=1 bash $S "zone $z" >/dev/null; done; s "$F" lg-$n-2; s "$R" lg-$n-3; WAIT=1 bash $S "zone 1fffff -1" >/dev/null; echo "$n: $r"; done
WAIT=1 bash $S "probe probe.dll cam" >/dev/null
tools/venv/Scripts/python.exe -B - "$o" $names <<'P'
import sys; from PIL import Image, ImageDraw
o,*N=sys.argv[1:]; W=Image.new("RGB",(4*503,len(N)*286)); d=ImageDraw.Draw(W)
for r,n in enumerate(N):
    for j in range(4):
        im=Image.open(f"pictures/test/lg-{n}-{j}.png").convert("RGB"); w,h=im.size; W.paste(im.crop((int(w*.12),int(h*.12),int(w*.88),int(h*.88))).resize((500,283)),(503*j,286*r))
    d.text((6,286*r+4),n,fill=(255,60,200))
W.save(f"tools/logs/check/logo-{o}.png")
P
