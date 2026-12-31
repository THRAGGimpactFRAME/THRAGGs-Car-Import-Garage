#!/bin/bash
# finetour.sh <sheet> <kBodies number>...: swaps to each body, waits, one picture from the front corner: shows whether the fine version (_hi) loaded. Sheet tools/logs/fine-<sheet>.png
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; S=tools/scripts/say.sh; n=$1; shift; k=0
for i in "$@"; do WAIT=${W8:-7} bash $S "swap $i" | grep -c "done after" ; WAIT=1 bash $S "probe probe.dll cam 3.2 4.2 1.3 .6 .6 .35 34" >/dev/null; powershell -NoProfile -ExecutionPolicy Bypass -File tools/scripts/shot.ps1 "$(pwd -W)/pictures/test/ft-$k.png" >/dev/null; k=$((k+1)); done
WAIT=1 bash $S "probe probe.dll cam" >/dev/null
tools/venv/Scripts/python.exe -c "
from PIL import Image
k=$k; W=Image.new('RGB',(1605,453*((k+1)//2)))
for j in range(k): W.paste(Image.open(f'pictures/test/ft-{j}.png').convert('RGB').resize((800,450)),(805*(j%2),453*(j//2)))
W.save('tools/logs/fine-$n.png')"
