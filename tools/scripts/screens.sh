#!/bin/bash
# screens.sh <tag>: windscreen and rear window of the car I sit in, front, back, side: tools/logs/check/screens-<tag>.png
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; export PLUG="$PWD/build/main/rehearsal/bin/plugins"
s(){ WAIT=1 bash tools/scripts/say.sh "probe probe.dll cam $1" >/dev/null; powershell -NoProfile -ExecutionPolicy Bypass -File tools/scripts/shot.ps1 "$(pwd -W)/pictures/test/scr-$2.png" >/dev/null; }
s "1.2 3.4 1.5 0 .3 .6 32" 0; s "-1.2 -3.8 1.6 0 -1 .6 32" 1; s "2.6 1.6 1.2 0 .3 .6 45" 2; WAIT=1 bash tools/scripts/say.sh "probe probe.dll cam" >/dev/null
tools/venv/Scripts/python.exe - $1 <<'P'
import sys; from PIL import Image
W=Image.new("RGB",(3*670,470))
for j in range(3): a=Image.open(f"pictures/test/scr-{j}.png").convert("RGB"); w,h=a.size; W.paste(a.crop((int(w*.17),int(h*.12),int(w*.83),int(h*.95))).resize((668,470)),(670*j,0))
W.save(f"tools/logs/check/screens-{sys.argv[1]}.png")
P
