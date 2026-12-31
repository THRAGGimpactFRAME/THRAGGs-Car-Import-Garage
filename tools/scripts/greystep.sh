#!/bin/bash
# greystep.sh <tag> <hash>: the steps of crashpair.sh one by one with a picture and the answer after each -> tools/logs/check/gs-<tag>.png
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; export PLUG="$PWD/build/main/rehearsal/bin/plugins"; S=tools/scripts/say.sh; n=0
p(){ WAIT=1 bash $S "probe probe.dll cam 4.5 8 3.2 -1 0 .3 58" >/dev/null; powershell -NoProfile -ExecutionPolicy Bypass -File tools/scripts/shot.ps1 "$(pwd -W)/pictures/test/gs-$n.png" >/dev/null; echo "$n [$1] $(WAIT=1 bash $S "probe probe.dll where" | tail -1) | $(WAIT=1 bash $S "probe probe.dll clear look" | grep mine | awk '{print $1,$3,$5,$7}' | tr '\n' ';')"; n=$((n+1)); }
d(){ w=$1; shift; r=$(WAIT=$w bash $S "$@" | grep -v "^>" | tail -1); p "$* => $r"; }
d 6 "probe probe.dll leave"; d 6 "probe probe.dll clear all"; d 5 "spawn $2"; d 2 enter; d 1 "probe probe.dll clear"; d 1 "probe probe.dll hop 0 3 .3"; d 1 "probe probe.dll turn 1.571"; d 2 "probe probe.dll drop"; d 4 "probe probe.dll push 12"
tools/venv/Scripts/python.exe -B - $1 $n <<'Q'
import sys; from PIL import Image; n=int(sys.argv[2]); W=Image.new("RGB",(5*384,((n+4)//5)*218))
for i in range(n): W.paste(Image.open(f"pictures/test/gs-{i}.png").convert("RGB").resize((382,216)),(384*(i%5),218*(i//5)))
W.save(f"tools/logs/check/gs-{sys.argv[1]}.png")
Q
