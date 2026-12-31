#!/bin/bash
# hoods.sh <out> <game car hash or -> <kBodies number>... : close pictures of the hood of each body in full sun (three angles a row), sheet tools/logs/check/hood-<out>.png. Shows flat patches on glossy parts.
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; S=tools/scripts/say.sh; o=$1; g=$2; shift 2; k=0
[ "$g" = - ] || bash tools/scripts/street.sh "$g" | grep -iE "done|fail|not" | tail -1
for n in "$@"; do WAIT=5 bash $S "swap $n" | tail -1; for c in "0 3.1 2.0 0 1.6 .5 46" ".25 2.9 .95 .15 1.9 .45 40" "-2.0 2.6 1.6 -.1 1.6 .6 34"; do WAIT=1 bash $S "probe probe.dll cam $c" >/dev/null; powershell -NoProfile -ExecutionPolicy Bypass -File tools/scripts/shot.ps1 "$(pwd -W)/pictures/test/hd-$k.png" >/dev/null; k=$((k+1)); done; done
WAIT=1 bash $S "probe probe.dll cam" >/dev/null
tools/venv/Scripts/python.exe -B - "$o" $k <<'P'
import sys; from PIL import Image
k=int(sys.argv[2]); W=Image.new("RGB",(2100,396*(k//3)))
for i in range(k): W.paste(Image.open(f"pictures/test/hd-{i}.png").convert("RGB").resize((698,393)),(701*(i%3),396*(i//3)))
W.save(f"tools/logs/check/hood-{sys.argv[1]}.png")
P
