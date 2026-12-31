#!/bin/bash
# inout.sh <car> <hash>: Jason gets out through the door and in again, photos from the side -> tools/logs/check/inout-<car>.png
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; export PLUG="$PWD/build/main/rehearsal/bin/plugins"; S=tools/scripts/say.sh; O="$(pwd -W)/pictures/test"
bash tools/scripts/fresh.sh $2; WAIT=2 bash $S "probe probe.dll noon 36a83d84" "probe probe.dll cam -3.6 1.6 1.5 -.4 0 .5 45" >/dev/null
sh(){ powershell -NoProfile -ExecutionPolicy Bypass -File tools/scripts/shot.ps1 "$O/io-$1.png" >/dev/null; }
WAIT=0 bash $S "probe probe.dll leave" >/dev/null; for i in 0 1 2 3 4 5; do sh $i; done; sleep 1.5
WAIT=0 bash $S "probe probe.dll walkin -1" >/dev/null; for i in 6 7 8 9 10 11 12 13; do sh $i; done; sleep 3; sh 14; WAIT=1 bash $S "probe probe.dll where" | tail -1; WAIT=1 bash $S "probe probe.dll body" | tail -1 > tools/logs/bd-io-$1.txt; WAIT=1 bash $S "probe probe.dll cam" >/dev/null
tools/venv/Scripts/python.exe -B - "$1" "$O" <<'P'
import sys; from PIL import Image,ImageDraw
c,O=sys.argv[1:]; W=Image.new("RGB",(5*400,3*226))
for i in range(15): W.paste(Image.open(f"{O}/io-{i}.png").convert("RGB").resize((398,224)),(400*(i%5),226*(i//5)))
ImageDraw.Draw(W).text((160,3),c,fill=(0,255,0)); W.save(f"tools/logs/check/inout-{c}.png")
P
