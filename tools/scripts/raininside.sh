#!/bin/bash
# raininside.sh <sheet> <name=hash>...: rain seen from inside, driver's place and back seats, 10 s after it starts; the game's own cars next to ours: tools/logs/check/rainin-<sheet>.png
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; export PLUG="$PWD/build/main/rehearsal/bin/plugins"; S=tools/scripts/say.sh; o=$1; shift; N=""
for a in "$@"; do n=${a%%=*}; N="$N $n"; bash tools/scripts/fresh.sh ${a#*=} >/dev/null 2>&1; WAIT=2 bash $S enter engine "probe probe.dll drop" >/dev/null; WAIT=10 bash $S "probe probe.dll noon 54a69840" >/dev/null; k=0
 for c in "0 -.75 .95 0 1.2 .55 70" "0 .55 .95 0 -1.5 .5 70"; do WAIT=1 bash $S "probe probe.dll cam $c" >/dev/null; powershell -NoProfile -ExecutionPolicy Bypass -File tools/scripts/shot.ps1 "$(pwd -W)/pictures/test/ri-$n-$k.png" >/dev/null; k=$((k+1)); done; WAIT=1 bash $S "probe probe.dll cam" "probe probe.dll noon 36a83d84" >/dev/null; done
tools/venv/Scripts/python.exe -B - "$o" $N <<'P'
import sys; from PIL import Image, ImageDraw
o,*N=sys.argv[1:]; W=Image.new("RGB",(1800,508*len(N))); d=ImageDraw.Draw(W)
for r,n in enumerate(N):
    for j in range(2): W.paste(Image.open(f"pictures/test/ri-{n}-{j}.png").convert("RGB").resize((898,505)),(901*j,508*r))
    d.text((300,508*r+130),n,fill=(255,60,200))
W.save(f"tools/logs/check/rainin-{o}.png"); print(f"tools/logs/check/rainin-{o}.png")
P
