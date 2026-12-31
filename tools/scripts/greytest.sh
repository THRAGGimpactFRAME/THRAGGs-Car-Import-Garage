#!/bin/bash
# OUT=n: seconds between getting out and removing (1 = still climbing out)
# greytest.sh <tag> <seconds between removing and spawning> <hash>...: spawns each in turn (the old one is removed first), one small picture each -> tools/logs/check/grey-<tag>.png; looks for the grey fallback shape of the '77 Phoenix
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; export PLUG="$PWD/build/main/rehearsal/bin/plugins"; S=tools/scripts/say.sh; T=$1; G=$2; shift 2; i=0; rm -f pictures/test/grey-[0-9]*.png
for h in "$@"; do WAIT=${OUT:-1} bash $S "probe probe.dll leave" >/dev/null; WAIT=1 bash $S "probe probe.dll clear all" | tail -1; sleep $G; WAIT=${UP:-4} bash $S "spawn $h" "enter" >/dev/null; WAIT=1 bash $S "probe probe.dll cam 2.6 5 1.6 0 1 .35 45" >/dev/null
 powershell -NoProfile -ExecutionPolicy Bypass -File tools/scripts/shot.ps1 "$(pwd -W)/pictures/test/grey-$i.png" >/dev/null; i=$((i+1)); done
tools/venv/Scripts/python.exe -B - $T $i <<'Q'
import sys; from PIL import Image; n=int(sys.argv[2]); W=Image.new("RGB",(6*320,((n+5)//6)*182))
for i in range(n): W.paste(Image.open(f"pictures/test/grey-{i}.png").convert("RGB").resize((318,180)),(320*(i%6),182*(i//6)))
W.save(f"tools/logs/check/grey-{sys.argv[1]}.png")
Q
