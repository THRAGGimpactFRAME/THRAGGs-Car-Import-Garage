#!/bin/bash
# glasscheck.sh: M5 and Charger from the front, close by, side by side in tools/logs/p.png
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; S=tools/scripts/say.sh; shot(){ powershell -NoProfile -ExecutionPolicy Bypass -File tools/scripts/shot.ps1 "$(pwd -W)/pictures/test/$1.png" >/dev/null; }
n=1; for p in "0x321B763D05866BAD 14" "0x6FB8715D528CAE 15"; do set -- $p; timeout 35 bash tools/scripts/street.sh $1 | tail -1; WAIT=8 bash $S "swap $2" | tail -1; WAIT=1 bash $S "probe probe.dll drop" >/dev/null; WAIT=1 bash $S "probe probe.dll cam 1.4 2.6 1.5 0 .6 .75 40" >/dev/null; shot dk$n; n=$((n+1)); WAIT=1 bash $S "probe probe.dll cam" >/dev/null; WAIT=2 bash $S "probe probe.dll hop -9 1 1" "probe probe.dll land" >/dev/null; done
tools/venv/Scripts/python.exe -c "
from PIL import Image
W=Image.new('RGB',(1800,508))
for i in (1,2): W.paste(Image.open(f'pictures/test/dk{i}.png').convert('RGB').resize((900,506)),(900*(i-1),0))
W.save('tools/logs/p.png')"
