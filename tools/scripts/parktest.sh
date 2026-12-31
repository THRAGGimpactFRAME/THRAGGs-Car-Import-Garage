#!/bin/bash
# parktest.sh <tag> <hash> [metres]: parks this car, drives away in a Cypher (jumps of 140 m), comes back and looks: does the game still have the car, and in its real shape? -> tools/logs/check/park-<tag>.png
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; export PLUG="$PWD/build/main/rehearsal/bin/plugins"; S=tools/scripts/say.sh; n=0; J=$(( (${3:-560}+139)/140 ))
c(){ WAIT=1 bash $S "probe probe.dll clear look" | grep mine | awk '{print $1,$5,$7}' | tr '\n' ';'; }
p(){ powershell -NoProfile -ExecutionPolicy Bypass -File tools/scripts/shot.ps1 "$(pwd -W)/pictures/test/pk-$n.png" >/dev/null; echo "$n [$1] $(WAIT=1 bash $S "probe probe.dll where" | tail -1) | $(c)"; n=$((n+1)); }
WAIT=6 bash $S "probe probe.dll leave" >/dev/null; WAIT=8 bash $S "probe probe.dll clear all" >/dev/null; WAIT=2 bash $S "probe probe.dll clear all" >/dev/null
WAIT=5 bash $S "spawn $2" enter >/dev/null; WAIT=1 bash $S "probe probe.dll cam 4.5 8 3.2 -1 0 .3 58" >/dev/null; p "ours, sitting in it"
WAIT=6 bash $S "probe probe.dll leave" >/dev/null; WAIT=5 bash $S "spawn 321b763d05866bad" enter >/dev/null; WAIT=2 bash $S "probe probe.dll cam" "probe probe.dll cam 5 -8 3.2 0 -4 .3 62" >/dev/null; p "in a Cypher next to it"
for i in $(seq $J); do WAIT=3 bash $S "probe probe.dll hop -140 0 6" | tail -1 >/dev/null; done; sleep ${AWAY:-8}; p "$((J*140)) m away"
for i in $(seq $J); do WAIT=2 bash $S "probe probe.dll hop 140 0 -6" >/dev/null; done; WAIT=2 bash $S "probe probe.dll drop" >/dev/null; p "back"; sleep 6; p "back, 8 s later"; sleep 10; p "back, 20 s later"
tools/venv/Scripts/python.exe -B - $1 $n <<'Q'
import sys; from PIL import Image; n=int(sys.argv[2]); W=Image.new("RGB",(3*640,((n+2)//3)*362))
for i in range(n): W.paste(Image.open(f"pictures/test/pk-{i}.png").convert("RGB").resize((638,360)),(640*(i%3),362*(i//3)))
W.save(f"tools/logs/check/park-{sys.argv[1]}.png")
Q
