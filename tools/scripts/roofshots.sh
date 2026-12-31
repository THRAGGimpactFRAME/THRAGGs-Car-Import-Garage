#!/bin/bash
# roofshots.sh <car folder=hash>...: sunroof of each car with the numbers of its lids.json (no install needed): closed, on its way (3 pictures), open from above and from the side: tools/logs/check/roof.png
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; export PLUG="$PWD/build/main/rehearsal/bin/plugins"; S=tools/scripts/say.sh; N=""
sh(){ powershell -NoProfile -ExecutionPolicy Bypass -File tools/scripts/shot.ps1 "$(pwd -W)/pictures/test/rs-$1.png" >/dev/null; }
for a in "$@"; do n=${a%%=*}; h=${a#*=}; N="$N $n"; bash tools/scripts/fresh.sh $h >/dev/null 2>&1; WAIT=2 bash $S enter "probe probe.dll drop" >/dev/null
  l=$(python -c "import json,sys; x=[i for i in json.load(open(f'cars/{sys.argv[1]}/lids.json')) if i['role']=='sunroof'][0]; print('lid',x['bone'],*x['hinge'],*x['axis'],x['angle'],*x['slide'])" $n); z=$(echo $l | cut -d' ' -f5)
  WAIT=1 bash $S "probe probe.dll cam 1.9 .6 $(python -c "print(round($z+.42,2))") 0 -.7 $z 40" >/dev/null; sh $n-0; WAIT=0 bash $S "$l" >/dev/null; sh $n-1; sh $n-2; sleep 3; sh $n-3; WAIT=1 bash $S "probe probe.dll cam 3 -.7 $(python -c "print(round($z+.06,2))") 0 -.7 $z 30" >/dev/null; sh $n-4; WAIT=0 bash $S "$l" >/dev/null; echo "$n $l"; done
WAIT=1 bash $S "probe probe.dll cam" >/dev/null
tools/venv/Scripts/python.exe - $N <<'P'
import sys; from PIL import Image, ImageDraw
N=sys.argv[1:]; W=Image.new("RGB",(5*400,len(N)*300)); d=ImageDraw.Draw(W)
for r,n in enumerate(N):
    for j in range(5): im=Image.open(f"pictures/test/rs-{n}-{j}.png").convert("RGB"); w,h=im.size; W.paste(im.crop((int(w*.22),int(h*.13),int(w*.78),int(h*.88))).resize((398,298)),(400*j,300*r))
    d.text((6,300*r+6),n,fill=(255,60,200))
W.save("tools/logs/check/roof.png")
P
