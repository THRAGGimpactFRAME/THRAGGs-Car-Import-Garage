#!/bin/bash
# stancetour.sh <kBodies number>:<name>...: swap to each body (I sit in a car of the same family), measure the axles, picture the wheels: front quarter, side, along the side from behind and from the front
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; S=tools/scripts/say.sh; mkdir -p pictures/test
shot(){ powershell -NoProfile -ExecutionPolicy Bypass -File tools/scripts/shot.ps1 "$(pwd -W)/pictures/test/$1.png" >/dev/null; }
for a in "$@"; do i=${a%%:*}; n=${a#*:}; WAIT=7 bash $S "swap $i" | tail -1; WAIT=2 bash $S "probe probe.dll drop" "probe probe.dll axles $n" "probe probe.dll health" | grep -E "^axles|health|damage" | cut -c1-170
  WAIT=1 bash $S "probe probe.dll cam 2.6 4.6 1.3 0 .3 .1 45" >/dev/null; shot $n-a; WAIT=1 bash $S "probe probe.dll cam 6.4 0 .6 0 0 .1 45" >/dev/null; shot $n-b
  WAIT=1 bash $S "probe probe.dll cam 1.25 -4.6 .5 .85 -1.3 -.05 26" >/dev/null; shot $n-c; WAIT=1 bash $S "probe probe.dll cam 1.25 4.6 .5 .85 1.3 -.05 26" >/dev/null; shot $n-d
  tools/venv/Scripts/python.exe - $n <<'P'
import sys; from PIL import Image
n=sys.argv[1]; W=Image.new("RGB",(1500,860))
for j,(v,b) in enumerate((("a",(.2,.2,.85,.88)),("b",(.1,.25,.9,.95)),("c",(.2,.1,.8,.95)),("d",(.2,.1,.8,.95)))):
    im=Image.open(f"pictures/test/{n}-{v}.png").convert("RGB"); w,h=im.size; W.paste(im.crop((int(w*b[0]),int(h*b[1]),int(w*b[2]),int(h*b[3]))).resize((745,425)),(750*(j%2),430*(j//2)))
W.save(f"pictures/test/{n}-stance.png")
P
done
