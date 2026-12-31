#!/bin/bash
# longpark.sh <tag> <seconds>: three of our cars stand on the roof, Jason goes 560 m away for so long and comes back; pictures before and after -> tools/logs/check/lp-<tag>.png
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; export PLUG="$PWD/build/main/rehearsal/bin/plugins"; S=tools/scripts/say.sh; q(){ WAIT=$1 bash $S "${@:2}" | grep -v "^>" | tail -1; }; l(){ WAIT=1 bash $S "probe probe.dll clear look" | grep mine | awk '{print $1,$5,$7}' | sort -u | tr '\n' ';'; echo; }
shot(){ powershell -NoProfile -ExecutionPolicy Bypass -File tools/scripts/shot.ps1 "$(pwd -W)/pictures/test/lp-$1.png" >/dev/null; }
for h in 07da6b09bf265279 e00cc80577df9ca2 9c58d5a9ae89890b 321b763d05866bad; do WAIT=5 bash $S "spawn $h" >/dev/null; WAIT=2 bash $S enter >/dev/null; q 1 "probe probe.dll where"; [ $h = 321b763d05866bad ] || q 6 "probe probe.dll leave" >/dev/null; done
q 1 "probe probe.dll cam 7 -11 5 -3 -4 0 62" >/dev/null; shot 0; q 1 "probe probe.dll cam" >/dev/null; l
for i in 1 2 3 4; do q 3 "probe probe.dll hop -140 0 $([ $i = 1 ] && echo 60 || echo 0)"; done; sleep $2; shot 1; l
for i in 1 2 3 4; do q 2 "probe probe.dll hop 140 0 $([ $i = 4 ] && echo -59.5 || echo 0)"; done; q 3 "probe probe.dll drop" >/dev/null; q 1 "probe probe.dll where"; q 1 "probe probe.dll cam 7 -11 5 -3 -4 0 62" >/dev/null; shot 2; sleep 8; shot 3; l; q 1 "probe probe.dll cam" >/dev/null
tools/venv/Scripts/python.exe -B - $1 <<'Q'
import sys; from PIL import Image; W=Image.new("RGB",(1920,1084))
for i in range(4): W.paste(Image.open(f"pictures/test/lp-{i}.png").convert("RGB").resize((958,540)),(960*(i%2),542*(i//2)))
W.save(f"tools/logs/check/lp-{sys.argv[1]}.png")
Q
echo LPDONE
