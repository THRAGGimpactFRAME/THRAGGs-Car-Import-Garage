#!/bin/bash
# revlamps.sh <night|noon> <name=hash>...: from behind, far camera: standing, rolling backwards (pushed all the time while the photo is taken), standing again: tools/logs/check/rev-<night|noon>.png
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; export PLUG="$PWD/build/main/rehearsal/bin/plugins"; S=tools/scripts/say.sh; T=$1; shift; N=""; export SPOT="${SPOT:--1393.4 1082.1 22.1 0}"
sh(){ powershell -NoProfile -ExecutionPolicy Bypass -File tools/scripts/shot.ps1 "$(pwd -W)/pictures/test/rv-$1.png" >/dev/null; }
for a in "$@"; do n=${a%%=*}; N="$N $n"; bash tools/scripts/fresh.sh ${a#*=} >/dev/null 2>&1; WAIT=2 bash $S enter engine >/dev/null; WAIT=1 bash $S "probe probe.dll $T 0" "lights $([ $T = night ] && echo 2 || echo 1)" "probe probe.dll cam .5 -12 1.3 0 -2.2 .7 20" >/dev/null; sh $n-0
  ( for k in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20; do WAIT=0 bash $S "probe probe.dll roll -1.6" >/dev/null; sleep .12; done ) & sleep .4; sh $n-1; sh $n-1b; sh $n-1c; wait; sleep 1.5; sh $n-2; WAIT=1 bash $S "probe probe.dll cam" "lights 0" >/dev/null; done
tools/venv/Scripts/python.exe - $T $N <<'P'
import sys; from PIL import Image, ImageDraw
T,*N=sys.argv[1:]; W=Image.new("RGB",(5*600,len(N)*340)); d=ImageDraw.Draw(W)
for r,n in enumerate(N):
    for j,q in enumerate(("0","1","1b","1c","2")): im=Image.open(f"pictures/test/rv-{n}-{q}.png").convert("RGB"); w,h=im.size; W.paste(im.crop((int(w*.14),int(h*.16),int(w*.86),int(h*.84))).resize((598,318)),(600*j,340*r))
    d.text((6,340*r+4),n+" | standing, rolling back x3, standing",fill=(255,60,200))
W.save(f"tools/logs/check/rev-{T}.png")
P
echo "rev $T done"
