#!/bin/bash
# rearlamps.sh <night|noon> <name=hash>...: from behind: as parked, braking, rolling backwards: tools/logs/check/rear-<night|noon>.png
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; export PLUG="$PWD/build/main/rehearsal/bin/plugins"; S=tools/scripts/say.sh; T=$1; shift; N=""
sh(){ powershell -NoProfile -ExecutionPolicy Bypass -File tools/scripts/shot.ps1 "$(pwd -W)/pictures/test/re-$1.png" >/dev/null; }
for a in "$@"; do n=${a%%=*}; N="$N $n"; bash tools/scripts/fresh.sh ${a#*=} >/dev/null 2>&1; WAIT=2 bash $S enter engine "probe probe.dll drop" >/dev/null; WAIT=2 bash $S "probe probe.dll $T 0" "lights $([ $T = night ] && echo 2 || echo 1)" >/dev/null; C="probe probe.dll cam .5 -4.3 1.05 0 -1.5 .7 40"; WAIT=1 bash $S "$C" >/dev/null; sh $n-0
  WAIT=0 bash $S "probe probe.dll act 1 5000" >/dev/null; sleep .8; sh $n-1; sleep 3; WAIT=0 bash $S "probe probe.dll roll -4" >/dev/null; sleep .25; WAIT=0 bash $S "$C" >/dev/null; sleep .1; sh $n-2; WAIT=1 bash $S "lights 0" >/dev/null; done; WAIT=1 bash $S "probe probe.dll cam" >/dev/null
tools/venv/Scripts/python.exe - $T $N <<'P'
import sys; from PIL import Image, ImageDraw
T,*N=sys.argv[1:]; W=Image.new("RGB",(3*660,len(N)*350)); d=ImageDraw.Draw(W)
for r,n in enumerate(N):
    for j in range(3): im=Image.open(f"pictures/test/re-{n}-{j}.png").convert("RGB"); w,h=im.size; W.paste(im.crop((int(w*.18),int(h*.2),int(w*.82),int(h*.8))).resize((658,348)),(660*j,350*r))
    d.text((6,350*r+4),n,fill=(255,60,200))
W.save(f"tools/logs/check/rear-{T}.png")
P
