#!/bin/bash
# seatshots.sh <name=hash>...: driver, hands and steering wheel: side view with the window down, from the passenger's side, wheel straight / left / right: tools/logs/check/seats.png
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; export PLUG="$PWD/build/main/rehearsal/bin/plugins"; S=tools/scripts/say.sh; N=""
sh(){ powershell -NoProfile -ExecutionPolicy Bypass -File tools/scripts/shot.ps1 "$(pwd -W)/pictures/test/st-$1.png" >/dev/null; }
for a in "$@"; do n=${a%%=*}; h=${a#*=}; N="$N $n"; bash tools/scripts/fresh.sh $h >/dev/null 2>&1; WAIT=2 bash $S enter engine "probe probe.dll drop" >/dev/null; WAIT=1 bash $S "probe probe.dll window down 0" "probe probe.dll window down 1" >/dev/null; WAIT=2 bash $S "probe probe.dll noon 0" >/dev/null
  WAIT=1 bash $S "probe probe.dll cam -1.9 -.1 ${H:-.95} 0 -.05 ${T:-.5} 46" >/dev/null; sh $n-0
  WAIT=1 bash $S "probe probe.dll cam .35 -.15 ${W:-.85} -.4 .55 ${V:-.55} 55" >/dev/null; sh $n-1; WAIT=0 bash $S "probe probe.dll steer 1" >/dev/null; sleep 1.2; sh $n-2; WAIT=0 bash $S "probe probe.dll steer -1" >/dev/null; sleep 1.2; sh $n-3; WAIT=1 bash $S "probe probe.dll steer 0" >/dev/null; done
WAIT=1 bash $S "probe probe.dll cam" >/dev/null
tools/venv/Scripts/python.exe - $N <<'P'
import sys; from PIL import Image, ImageDraw
N=sys.argv[1:]; W=Image.new("RGB",(4*500,len(N)*400)); d=ImageDraw.Draw(W)
for r,n in enumerate(N):
    for j in range(4): im=Image.open(f"pictures/test/st-{n}-{j}.png").convert("RGB"); w,h=im.size; W.paste(im.crop((int(w*.15),0,int(w*.85),h)).resize((498,398)),(500*j,400*r))
    d.text((6,400*r+20),n,fill=(255,60,200))
W.save("tools/logs/check/seats.png")
P
