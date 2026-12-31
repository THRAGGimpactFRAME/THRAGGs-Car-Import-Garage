#!/bin/bash
# views.sh <sheet name> "<right ahead up> <look right ahead up> <fov>"...: pictures of the car I sit in, one sheet (2 per row) in tools/logs/badge/game-<name>.png
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; S=tools/scripts/say.sh; n=$1; shift; mkdir -p tools/logs/badge pictures/test; k=0
for v in "$@"; do WAIT=1 bash $S "probe probe.dll cam $v" >/dev/null; powershell -NoProfile -ExecutionPolicy Bypass -File tools/scripts/shot.ps1 "$(pwd -W)/pictures/test/vw-$k.png" >/dev/null; k=$((k+1)); done
WAIT=1 bash $S "probe probe.dll cam" >/dev/null
tools/venv/Scripts/python.exe -c "
from PIL import Image
k=$k; W=Image.new('RGB',(1600,453*((k+1)//2)))
for j in range(k):
    im=Image.open(f'pictures/test/vw-{j}.png').convert('RGB'); w,h=im.size; W.paste(im.crop((int(w*.1),int(h*.1),int(w*.9),int(h*.9))).resize((798,450)),(802*(j%2),453*(j//2)))
W.save('tools/logs/badge/game-$n.png')"
