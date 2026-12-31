#!/bin/bash
# lastcheck.sh <sheet> <game car hash or -> <kBodies number>:<name>... : final round. Gets the game car (- = stay in the car I sit in), swaps through the bodies of that family, for each: axles, 6 pictures (front and back corner, side, front, back, 18 m), new errors in vise.log. Sheet tools/logs/check/last-<sheet>.png, one row per car. About 13 s per car: at most 4 per call.
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; S=tools/scripts/say.sh; mkdir -p tools/logs/check pictures/test; V=build/r1/evaluation-pair/vise.log; o=$1; g=$2; shift 2; names=""
[ "$g" = - ] || bash tools/scripts/street.sh "$g" | grep -iE "done|fail|not" | tail -1
for a in "$@"; do i=${a%%:*}; n=${a#*:}; names="$names $n"; e0=$(grep -ci error $V); r=$(WAIT=5 bash $S "swap $i" | tail -1); x=$(WAIT=2 bash $S "probe probe.dll drop" "probe probe.dll axles $n" | grep -E "^axles" | cut -c1-150); k=0
  for c in "3.2 4.2 1.3 .4 .4 .3 36" "-3.4 -4.4 1.4 -.4 -.4 .3 36" "6.4 0 .7 0 0 .15 40" "0 4.9 .95 0 0 .5 26" "-2.2 -4.3 1.2 0 -2.3 .75 36" "11 14 2.5 0 0 .3 12"; do
    WAIT=1 bash $S "probe probe.dll cam $c" >/dev/null; powershell -NoProfile -ExecutionPolicy Bypass -File tools/scripts/shot.ps1 "$(pwd -W)/pictures/test/last-$n-$k.png" >/dev/null; k=$((k+1)); done
  echo "$n: $r | $x | new errors $(($(grep -ci error $V)-e0))"; done
WAIT=1 bash $S "probe probe.dll cam" >/dev/null
tools/venv/Scripts/python.exe -B - "$o" $names <<'P'
import sys; from PIL import Image, ImageDraw
o,*N=sys.argv[1:]; W=Image.new("RGB",(6*403,len(N)*228)); d=ImageDraw.Draw(W)
for r,n in enumerate(N):
    for j in range(6):
        im=Image.open(f"pictures/test/last-{n}-{j}.png").convert("RGB"); w,h=im.size; W.paste(im.crop((int(w*.12),int(h*.12),int(w*.88),int(h*.88))).resize((400,225)),(403*j,228*r))
    d.text((6,228*r+4),n,fill=(255,60,200))
W.save(f"tools/logs/check/last-{o}.png")
P
