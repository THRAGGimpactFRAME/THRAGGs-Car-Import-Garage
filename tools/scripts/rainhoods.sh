#!/bin/bash
# rainhoods.sh <sheet> <game car hash or -> <kBodies number>:<name>... : the hood of each body in the sun right after rain (when the plain material shows its rain layer). Sheet tools/logs/check/rain-<sheet>.png
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; S=tools/scripts/say.sh; o=$1; g=$2; shift 2; names=""
[ "$g" = - ] || bash tools/scripts/street.sh "$g" | grep -iE "done|fail|not" | tail -1
for a in "$@"; do i=${a%%:*}; n=${a#*:}; names="$names $n"; WAIT=5 bash $S "swap $i" | tail -1; WAIT=9 bash $S "probe probe.dll noon 54a69840" >/dev/null; WAIT=4 bash $S "probe probe.dll noon 36a83d84" >/dev/null; k=0
  for c in ".25 2.9 .95 .15 1.9 .45 40" "-2.0 2.6 1.6 -.1 1.6 .6 34"; do WAIT=1 bash $S "probe probe.dll cam $c" >/dev/null; powershell -NoProfile -ExecutionPolicy Bypass -File tools/scripts/shot.ps1 "$(pwd -W)/pictures/test/rain-$n-$k.png" >/dev/null; k=$((k+1)); done; done
WAIT=1 bash $S "probe probe.dll cam" >/dev/null
tools/venv/Scripts/python.exe -B - "$o" $names <<'P'
import sys; from PIL import Image, ImageDraw
o,*N=sys.argv[1:]; W=Image.new("RGB",(1800,508*len(N))); d=ImageDraw.Draw(W)
for r,n in enumerate(N):
    for j in range(2): W.paste(Image.open(f"pictures/test/rain-{n}-{j}.png").convert("RGB").resize((898,505)),(901*j,508*r))
    d.text((200,508*r+6),n,fill=(255,60,200))
W.save(f"tools/logs/check/rain-{o}.png")
P
