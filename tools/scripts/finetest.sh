#!/bin/bash
# finetest.sh <sheet> <step>...: a step is a command for the plugin ("swap 4", "front 1", "tune doom 8") or "shot"; after each "swap"/"front" it waits W8 seconds (7). Sheet tools/logs/fine-<sheet>.png, pictures numbered in the order of the shots
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; S=tools/scripts/say.sh; n=$1; shift; k=0
for i in "$@"; do case "$i" in
  shot) WAIT=1 bash $S "probe probe.dll cam 3.2 4.2 1.3 .6 .6 .35 34" >/dev/null; powershell -NoProfile -ExecutionPolicy Bypass -File tools/scripts/shot.ps1 "$(pwd -W)/pictures/test/fn-$k.png" >/dev/null; k=$((k+1)); WAIT=1 bash $S "probe probe.dll cam" >/dev/null;;
  wait*) sleep ${i#wait };;
  tune*|probe*) WAIT=1 bash $S "$i" | tail -1;;
  *) WAIT=${W8:-7} bash $S "$i" | tail -1;; esac; done
tools/venv/Scripts/python.exe -c "
from PIL import Image
k=$k; W=Image.new('RGB',(1605,453*((k+1)//2)))
for j in range(k): W.paste(Image.open(f'pictures/test/fn-{j}.png').convert('RGB').resize((800,450)),(805*(j%2),453*(j//2)))
W.save('tools/logs/fine-$n.png')"
