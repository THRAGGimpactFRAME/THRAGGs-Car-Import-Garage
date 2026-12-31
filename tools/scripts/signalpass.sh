#!/bin/bash
# signalpass.sh <name=hash>...: at night: both signals from ahead, both from behind, rolling back (two photos): tools/logs/check/signals-<n>.png, 6 cars a sheet
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; export PLUG="$PWD/build/main/rehearsal/bin/plugins"; S=tools/scripts/say.sh; export SPOT="${SPOT:--1393.4 1082.1 22.1 0}"; N=""
sh(){ powershell -NoProfile -ExecutionPolicy Bypass -File tools/scripts/shot.ps1 "$(pwd -W)/pictures/test/sg-$1.png" >/dev/null; }
for a in "$@"; do n=${a%%=*}; N="$N $n"; bash tools/scripts/fresh.sh ${a#*=} >/dev/null 2>&1; WAIT=2 bash $S enter engine >/dev/null; WAIT=1 bash $S "probe probe.dll night 0" "lights 2" "turnforce 7" "probe probe.dll cam 0 5.4 1.0 0 1.0 .5 30" >/dev/null; sh $n-0; WAIT=1 bash $S "probe probe.dll cam 0 -5.2 1.0 0 -1.5 .7 30" >/dev/null; sh $n-1
 WAIT=1 bash $S "turnforce -1" "probe probe.dll cam .5 -13 1.3 0 -2.2 .7 15" >/dev/null; ( for k in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16; do WAIT=0 bash $S "probe probe.dll roll -1.4" >/dev/null; sleep .1; done ) & sleep .7; sh $n-2; sh $n-3; wait; WAIT=1 bash $S "probe probe.dll cam" "lights 0" >/dev/null; echo "$n done"; done
tools/venv/Scripts/python.exe - $N <<'P'
import sys; from PIL import Image, ImageDraw
N=sys.argv[1:]
for s in range(0,len(N),6):
    M=N[s:s+6]; W=Image.new("RGB",(4*500,len(M)*290)); d=ImageDraw.Draw(W)
    for r,n in enumerate(M):
        for j in range(4): im=Image.open(f"pictures/test/sg-{n}-{j}.png").convert("RGB"); w,h=im.size; W.paste(im.crop((int(w*.16),int(h*.18),int(w*.84),int(h*.86))).resize((498,280)),(500*j,290*r))
        d.text((6,290*r+4),n+" | both front, both rear, rolling back x2",fill=(255,60,200))
    W.save(f"tools/logs/check/signals-{s//6}.png")
P
echo "signals done"
