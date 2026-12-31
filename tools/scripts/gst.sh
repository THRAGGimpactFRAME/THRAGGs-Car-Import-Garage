#!/bin/bash
# gst.sh <tag> "<seconds>;<command>" ...: does the commands one after another, a picture of my car after each (own view) -> tools/logs/check/gst-<tag>.png. The command "-" only waits.
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; export PLUG="$PWD/build/main/rehearsal/bin/plugins"; S=tools/scripts/say.sh; T=$1; shift; n=0
for a in "$@"; do w=${a%%;*}; c=${a#*;}; if [ "$c" = - ]; then sleep $w; r=waited; else r=$(WAIT=$w bash $S "$c" | grep -v "^>" | tail -1); fi
 WAIT=1 bash $S "probe probe.dll cam 3.6 6.5 2.4 0 0 .3 50" >/dev/null; powershell -NoProfile -ExecutionPolicy Bypass -File tools/scripts/shot.ps1 "$(pwd -W)/pictures/test/gst-$n.png" >/dev/null; echo "$n [$c] $r | $(WAIT=1 bash $S "probe probe.dll health" | grep ^body | cut -c1-60)"; n=$((n+1)); done
tools/venv/Scripts/python.exe -B - $T $n <<'Q'
import sys; from PIL import Image,ImageDraw; n=int(sys.argv[2]); W=Image.new("RGB",(4*480,((n+3)//4)*272)); d=ImageDraw.Draw(W)
for i in range(n): W.paste(Image.open(f"pictures/test/gst-{i}.png").convert("RGB").resize((478,270)),(480*(i%4),272*(i//4))); d.text((480*(i%4)+220,272*(i//4)+4),str(i),fill=(255,0,0))
W.save(f"tools/logs/check/gst-{sys.argv[1]}.png")
Q
