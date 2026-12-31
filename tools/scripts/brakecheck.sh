#!/bin/bash
# brakecheck.sh <name> : the rear of the car the player sits in, at night: lights off, lights on, braking, reversing. Sheet tools/logs/check/brake-<name>.png
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; S=tools/scripts/say.sh; n=$1; s(){ powershell -NoProfile -ExecutionPolicy Bypass -File tools/scripts/shot.ps1 "$(pwd -W)/pictures/test/br-$n-$1.png" >/dev/null; }
WAIT=2 bash $S "engine" "lights 1" "probe probe.dll cam -1.1 -4.4 1.15 0 -1.6 .55 34" >/dev/null; s 0; WAIT=1 bash $S "lights 2" >/dev/null; s 1
WAIT=1 bash $S "probe probe.dll act 1 4000" | tail -1; s 2; sleep 4; WAIT=1 bash $S "probe probe.dll act 3 2500" >/dev/null; s 3; sleep 2; WAIT=1 bash $S "lights 0" "probe probe.dll cam" >/dev/null
python - "$n" <<'P'
import sys; from PIL import Image, ImageDraw
n=sys.argv[1]; W=Image.new("RGB",(2012,283)); d=ImageDraw.Draw(W)
for j,t in enumerate(("lights off","lights on","braking","reversing")):
    im=Image.open(f"pictures/test/br-{n}-{j}.png").convert("RGB"); w,h=im.size; W.paste(im.crop((int(w*.12),int(h*.12),int(w*.88),int(h*.88))).resize((500,283)),(503*j,0)); d.text((503*j+6,4),n+": "+t,fill=(255,60,200))
W.save(f"tools/logs/check/brake-{n}.png")
P
