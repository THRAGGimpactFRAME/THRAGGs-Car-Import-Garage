#!/bin/bash
# passenger.sh <car=hash>...: Jason as front passenger, Lucia (hidden) at the wheel: where both sit, photo from inside -> tools/logs/check/passenger.png
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; export PLUG="$PWD/build/main/rehearsal/bin/plugins"; S=tools/scripts/say.sh; R=build/main/rehearsal/bin/scripts/rcb_rider.luau; L=build/main/rehearsal/bin/vise.log; N=""
b(){ WAIT=1 bash $S "probe probe.dll body" | tail -1 | tr '|' '\n' | grep -E "pelvis|head" | tr -s ' ' | tr '\n' ' '; }
cp tools/scripts/rcb_seats.luau build/main/rehearsal/bin/scripts/
for a in "$@"; do c=${a%%=*}; N="$N $c"; rm -f $R; bash tools/scripts/fresh.sh ${a#*=} >/dev/null 2>&1; WAIT=1 bash $S "probe probe.dll noon 36a83d84" >/dev/null; echo "$c driver: $(b)"; cp tools/scripts/rcb_rider.luau $R; sleep 1
  for t in 1 2 3; do WAIT=7 bash $S "probe probe.dll leave" >/dev/null; WAIT=6 bash $S "probe probe.dll sit 0" >/dev/null; x=$(grep 'rcb_seats: seats' $L | tail -1); [[ "$x" == *"mine 0"* ]] && break; done
  echo "$c passenger (try $t): $(b)"; echo "   ${x#*passengers }" | cut -c1-170; [ -n "$DUMP" ] && WAIT=2 bash $S "probe probe.dll skel dump pas-$c" >/dev/null
  WAIT=1 bash $S "probe probe.dll cam -.37 .31 .85 .37 0 .55 80" >/dev/null; powershell -NoProfile -ExecutionPolicy Bypass -File tools/scripts/shot.ps1 "$(pwd -W)/pictures/test/pas-$c-0.png" >/dev/null; WAIT=1 bash $S "probe probe.dll cam .35 .95 .9 .37 -.1 .55 75" >/dev/null; powershell -NoProfile -ExecutionPolicy Bypass -File tools/scripts/shot.ps1 "$(pwd -W)/pictures/test/pas-$c-1.png" >/dev/null; WAIT=1 bash $S "probe probe.dll cam" >/dev/null; done; rm -f $R
tools/venv/Scripts/python.exe -B - $N <<'P'
import sys; from PIL import Image, ImageDraw
N=sys.argv[1:]; W=Image.new("RGB",(1280,362*len(N))); d=ImageDraw.Draw(W)
for r,n in enumerate(N):
    for j in (0,1): W.paste(Image.open(f"pictures/test/pas-{n}-{j}.png").convert("RGB").resize((638,360)),(640*j,362*r))
    d.text((250,362*r+4),n,fill=(0,255,0))
W.save("tools/logs/check/passenger.png")
P
echo "passenger done"
