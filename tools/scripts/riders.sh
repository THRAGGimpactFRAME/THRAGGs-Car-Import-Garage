#!/bin/bash
# riders.sh <car=hash>...: Lucia on the front passenger seat, behind the driver, behind the passenger: one photo each -> tools/logs/check/riders-<n>.png, 6 cars a sheet
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; export PLUG="$PWD/build/main/rehearsal/bin/plugins"; S=tools/scripts/say.sh; N=""
sh(){ powershell -NoProfile -ExecutionPolicy Bypass -File tools/scripts/shot.ps1 "$(pwd -W)/pictures/test/rd-$1.png" >/dev/null; }
seat(){ sed "s/^local SEAT = .*/local SEAT = $1/" tools/scripts/rcb_rider.luau > build/main/rehearsal/bin/scripts/rcb_rider.luau; }
for a in "$@"; do n=${a%%=*}; N="$N $n"; seat 0; bash tools/scripts/fresh.sh ${a#*=} >/dev/null 2>&1; WAIT=1 bash $S "probe probe.dll noon 36a83d84" "probe probe.dll cam ${CAM0:--.25 1.05 1.0 .45 0 .75 62}" >/dev/null; sleep 3; sh $n-0
 WAIT=1 bash $S "probe probe.dll cam ${CAM1:-.45 .55 1.05 -.3 -1 .75 68}" >/dev/null; seat 1; sleep 5; sh $n-1
 WAIT=1 bash $S "probe probe.dll cam ${CAM2:--.45 .55 1.05 .3 -1 .75 68}" >/dev/null; seat 2; sleep 5; sh $n-2; WAIT=1 bash $S "probe probe.dll cam" >/dev/null; echo "$n done"; done
tools/venv/Scripts/python.exe -B - $N <<'Q'
import sys; from PIL import Image, ImageDraw
N=sys.argv[1:]
for s in range(0,len(N),6):
    M=N[s:s+6]; W=Image.new("RGB",(3*640,len(M)*362)); d=ImageDraw.Draw(W)
    for r,n in enumerate(M):
        for j in range(3): W.paste(Image.open(f"pictures/test/rd-{n}-{j}.png").convert("RGB").resize((638,360)),(640*j,362*r))
        d.text((250,362*r+4),n+" | front, behind the driver, behind the passenger",fill=(0,255,0))
    W.save(f"tools/logs/check/riders-{s//6}.png")
Q
echo "riders done"
