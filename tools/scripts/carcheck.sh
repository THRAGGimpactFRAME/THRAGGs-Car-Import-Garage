#!/bin/bash
# carcheck.sh <model hash or kBodies number>:<name>... : a number swaps the car I sit in to that body (same car family), a hash spawns a new one. Full look at each car in the game: spawn on the test road, axles, 12 pictures (corners, front, back, side, logos, wheels straight and steered, 18 m, 32 m), errors in the log. Sheet tools/logs/check/<name>.png. About 40 s per car: at most 2 per call.
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; S=tools/scripts/say.sh; mkdir -p tools/logs/check pictures/test; V=build/r1/evaluation-pair/vise.log
for a in "$@"; do h=${a%%:*}; n=${a#*:}; e0=$(grep -ci error $V); if [ ${#h} -lt 3 ]; then WAIT=7 bash $S "swap $h" | tail -1; else bash tools/scripts/street.sh $h | grep -iE "done|fail|not" | tail -1; fi
  WAIT=3 bash $S "probe probe.dll drop" "probe probe.dll axles $n" "probe probe.dll height" | grep -E "^axles|height" | cut -c1-170; k=0
  pic(){ WAIT=1 bash $S "probe probe.dll cam $1" >/dev/null; powershell -NoProfile -ExecutionPolicy Bypass -File tools/scripts/shot.ps1 "$(pwd -W)/pictures/test/cc-$k.png" >/dev/null; k=$((k+1)); }
  pic "3.2 4.2 1.3 .4 .4 .3 36"; pic "-3.4 -4.4 1.4 -.4 -.4 .3 36"; pic "0 5.4 .9 0 0 .35 30"; pic "0 -5.6 1.1 0 0 .45 30"; pic "6.4 0 .7 0 0 .15 40"; pic "-3 3.6 2.4 0 .6 .3 36"
  pic "0 3.9 .75 0 0 .4 22"; pic "0 -4.2 .9 0 0 .45 22"; pic "2.9 1.37 .2 .8 1.37 .05 34"; WAIT=1 bash $S "probe probe.dll steer 1" >/dev/null; pic "2.4 3.4 .5 .75 1.3 0 34"; WAIT=1 bash $S "probe probe.dll steer 0" >/dev/null
  pic "11 14 2.5 0 0 .3 12"; pic "19 25 3.5 0 0 .3 7"; WAIT=1 bash $S "probe probe.dll cam" >/dev/null
  tools/venv/Scripts/python.exe - "$n" <<'P'
import sys; from PIL import Image
W=Image.new("RGB",(1806,1360))
for j in range(12):
    im=Image.open(f"pictures/test/cc-{j}.png").convert("RGB"); w,h=im.size; W.paste(im.crop((int(w*.12),int(h*.12),int(w*.88),int(h*.88))).resize((600,338)),(603*(j%3),340*(j//3)))
W.save(f"tools/logs/check/{sys.argv[1]}.png")
P
  echo "$n: new errors in the log: $(($(grep -ci error $V)-e0))"; done
