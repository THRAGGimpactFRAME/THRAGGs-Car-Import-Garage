#!/bin/bash
# regrow.sh <tag> <hash>...: each car is spawned, left and taken away; 3 s later a picture and the list: does the game put it back, and in which shape? -> tools/logs/check/rg-<tag>.png
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; export PLUG="$PWD/build/main/rehearsal/bin/plugins"; S=tools/scripts/say.sh; q(){ WAIT=$1 bash $S "${@:2}" | grep -v "^>" | tail -1; }; T=$1; shift; i=0
for h in "$@"; do WAIT=5 bash $S "spawn $h" >/dev/null; WAIT=2 bash $S enter >/dev/null; case "$(q 1 "probe probe.dll where")" in *"in a car") ;; *) echo "$h NOT INSIDE";; esac; WAIT=1 bash $S "probe probe.dll cam 4.5 8 3.2 -1 0 .3 58" >/dev/null; WAIT=6 bash $S "probe probe.dll leave" >/dev/null; r=$(q 3 "probe probe.dll clear all"); echo "$h $r | $(WAIT=1 bash $S "probe probe.dll clear look" | grep mine | awk '{print $1,$5,$7}' | sort -u | tr '\n' ';')"
 powershell -NoProfile -ExecutionPolicy Bypass -File tools/scripts/shot.ps1 "$(pwd -W)/pictures/test/rg-$i.png" >/dev/null; i=$((i+1)); sleep 3; q 4 "probe probe.dll clear all" >/dev/null; done
tools/venv/Scripts/python.exe -B - $T $i <<'Q'
import sys; from PIL import Image; n=int(sys.argv[2]); W=Image.new("RGB",(4*480,((n+3)//4)*272))
for i in range(n): W.paste(Image.open(f"pictures/test/rg-{i}.png").convert("RGB").resize((478,270)),(480*(i%4),272*(i//4)))
W.save(f"tools/logs/check/rg-{sys.argv[1]}.png")
Q
