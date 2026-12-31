#!/bin/bash
# revact.sh <car=hash>...: at night from behind: standing, then the driver really reverses (that alone lights the game's reverse lamps), three photos -> tools/logs/check/reva-<n>.png, 6 cars a sheet
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; export PLUG="$PWD/build/main/rehearsal/bin/plugins"; S=tools/scripts/say.sh; N=""
sh(){ powershell -NoProfile -ExecutionPolicy Bypass -File tools/scripts/shot.ps1 "$(pwd -W)/pictures/test/ra-$1.png" >/dev/null; }
for a in "$@"; do n=${a%%=*}; N="$N $n"; bash tools/scripts/fresh.sh ${a#*=} >/dev/null 2>&1; WAIT=1 bash $S "probe probe.dll night 36a83d84" "lights 2" "probe probe.dll cam .5 -9 1.3 0 -2.2 .7 24" >/dev/null; sleep 1; sh $n-0
 WAIT=0 bash $S "probe probe.dll act 3 5000" >/dev/null; sleep .7; sh $n-1; sh $n-2; sh $n-3; sleep 1.5; WAIT=1 bash $S "probe probe.dll cam" "lights 0" >/dev/null; echo "$n done"; done
tools/venv/Scripts/python.exe -B - $N <<'P'
import sys; from PIL import Image, ImageDraw
N=sys.argv[1:]
for s in range(0,len(N),6):
    M=N[s:s+6]; W=Image.new("RGB",(4*500,len(M)*290)); d=ImageDraw.Draw(W)
    for r,n in enumerate(M):
        for j in range(4): im=Image.open(f"pictures/test/ra-{n}-{j}.png").convert("RGB"); w,h=im.size; W.paste(im.crop((int(w*.16),int(h*.18),int(w*.84),int(h*.86))).resize((498,280)),(500*j,290*r))
        d.text((6,290*r+4),n+" | standing, reversing x3",fill=(255,60,200))
    W.save(f"tools/logs/check/reva-{s//6}.png")
P
echo "revact done"
