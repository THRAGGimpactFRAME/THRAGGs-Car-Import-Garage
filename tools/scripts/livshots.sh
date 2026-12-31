#!/bin/bash
# livshots.sh <name>=<hash>...: each car on the parking lot without a livery and with two of the game's liveries, front and rear, into tools/scratch-091/liv/<name>.jpg (practice copy only)
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; export PLUG="$PWD/build/main/rehearsal/bin/plugins" RPLUG="$PWD/build/main/rehearsal/bin/plugins"; S=tools/scripts/say.sh
shot(){ powershell -NoProfile -ExecutionPolicy Bypass -File tools/scripts/shot.ps1 "$(pwd -W)/tools/scratch-091/liv/$1.png" >/dev/null; }
for x in "$@"; do c=${x%%=*}; bash tools/scripts/fresh.sh ${x#*=} 2>/dev/null | tail -1 | cut -c1-90; WAIT=1 bash $S "probe probe.dll noon 43f7d610 14" >/dev/null; i=0
 for it in none ${ITEMS:-5da70d2a 85f4faf8}; do [ $it = none ] || { WAIT=1 bash $S "probe probe.dll standin $it" >/dev/null; sleep 3.5; }
  for v in "3.6 5.2 1.5 0 0 .4 45" "-4.4 -4.6 2.6 0 -.3 .5 45"; do WAIT=1 bash $S "probe probe.dll cam $v" >/dev/null; sleep .7; shot _$i; i=$((i+1)); done; done
 WAIT=1 bash $S "probe probe.dll camoff" "probe probe.dll render 0" >/dev/null
 tools/venv/Scripts/python.exe -B -c "
import sys; from PIL import Image
w=Image.new('RGB',(1920,900))
for i in range(6): w.paste(Image.open(f'tools/scratch-091/liv/_{i}.png').convert('RGB').crop((400,200,1520,990)).resize((638,450)),(640*(i//2),450*(i%2)))
w.save(f'tools/scratch-091/liv/{sys.argv[1]}.jpg',quality=88)" $c; done
