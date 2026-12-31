#!/bin/bash
# badgetour.sh <kBodies number>:<name>:<front height>:<rear height>...: badges front and rear from close by and from 4 m, one sheet per car in tools/logs/badge/game-<name>.png (I sit in a car of the same family)
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; S=tools/scripts/say.sh; mkdir -p tools/logs/badge pictures/test
shot(){ powershell -NoProfile -ExecutionPolicy Bypass -File tools/scripts/shot.ps1 "$(pwd -W)/pictures/test/$1.png" >/dev/null; }
for a in "$@"; do IFS=: read i n f r <<< "$a"; WAIT=8 bash $S "swap $i" | tail -1; WAIT=2 bash $S "probe probe.dll drop" >/dev/null
  while [ -n "$ZONES" ] && IFS= read -r z; do WAIT=5 bash $S "$z" | tail -1; done <<< "$(tr ';' '\n' <<< "$ZONES")"   # ZONES="zone 180 4;zone 180000 7": colors first
  WAIT=1 bash $S "probe probe.dll cam .25 3.1 $(python -c "print($f+.35)") 0 2.25 $f 11" >/dev/null; shot bd-a; WAIT=1 bash $S "probe probe.dll cam .25 -3.1 $(python -c "print($r+.15)") 0 -2.25 $r 11" >/dev/null; shot bd-b
  WAIT=1 bash $S "probe probe.dll cam .8 6.4 $(python -c "print($f+.8)") 0 2.25 $f 7" >/dev/null; shot bd-c; WAIT=1 bash $S "probe probe.dll cam .8 -6.4 $(python -c "print($r+.4)") 0 -2.25 $r 7" >/dev/null; shot bd-d
  WAIT=1 bash $S "probe probe.dll cam" >/dev/null
  tools/venv/Scripts/python.exe -c "
from PIL import Image
W=Image.new('RGB',(1600,904))
for j,v in enumerate('abcd'):
    im=Image.open(f'pictures/test/bd-{v}.png').convert('RGB'); w,h=im.size; W.paste(im.crop((int(w*.2),int(h*.2),int(w*.8),int(h*.8))).resize((798,450)),(802*(j%2),453*(j//2)))
W.save('tools/logs/badge/game-$n.png')"
done
