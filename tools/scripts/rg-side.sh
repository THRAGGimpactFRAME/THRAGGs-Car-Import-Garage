#!/bin/bash
# rg-side.sh <tag> <hash> [speed]: a fresh car at the marked crash start, its left side to the wall, slides into it; which windows are whole, picture tools/logs/check/side-<tag>.png
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; export PLUG="$PWD/build/main/rehearsal/bin/plugins"; T=$1; H=$2; V=${3:-20}; say(){ WAIT=$1 bash tools/scripts/say.sh "$2" | grep -v "^>"; }
read x y z a < tools/logs/crash-start.txt; say 2 "probe probe.dll leave" >/dev/null; say 1 "probe probe.dll clear all" >/dev/null; say 5 "spawn $H" >/dev/null; say 2 enter >/dev/null; say 1 "probe probe.dll clear" >/dev/null
h=$(python -c "import sys; p=[float(v) for v in sys.argv[1].split()[1:4]]; print('%.2f %.2f %.2f'%(float(sys.argv[2])-p[0],float(sys.argv[3])-p[1],float(sys.argv[4])+.3-p[2]))" "$(say 1 "probe probe.dll where" | grep "^at" | tail -1)" $x $y $z)
say 1 "probe probe.dll hop $h" >/dev/null; say 1 "probe probe.dll turn 0" >/dev/null; say 2 "probe probe.dll drop" >/dev/null; echo "$T before: $(say 1 "probe probe.dll glass" | grep whole)"
say 4 "probe rg_probe.dll slide -$V 0 0" >/dev/null; say 1 "probe probe.dll health"; echo "$T hit on the left side at $V m/s: $(say 1 "probe probe.dll glass" | grep whole)"
say 1 "probe probe.dll hop 5 0 .3" >/dev/null; say 2 "probe probe.dll drop" >/dev/null; n=0
for c in "-4.4 .2 1.4 0 -.3 .5 44" "-3 -2.6 1.3 0 -.7 .6 42"; do say 1 "probe probe.dll cam $c" >/dev/null; powershell -NoProfile -ExecutionPolicy Bypass -File tools/scripts/shot.ps1 "$(pwd -W)/pictures/test/side-$n.png" >/dev/null; n=1; done; say 1 "probe probe.dll cam" >/dev/null
tools/venv/Scripts/python.exe -B - $T <<'Q'
import sys; from PIL import Image; W=Image.new("RGB",(1504,422))
for j in range(2): W.paste(Image.open(f"pictures/test/side-{j}.png").convert("RGB").resize((750,422)),(753*j,0))
W.save(f"tools/logs/check/side-{sys.argv[1]}.png"); print("tools/logs/check/side-%s.png"%sys.argv[1])
Q
