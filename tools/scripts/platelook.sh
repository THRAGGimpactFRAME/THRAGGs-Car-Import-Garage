#!/bin/bash
# platelook.sh <car> <hash>: the game's license plate on a body: rear from behind, close from the side, with the trunk open, front -> pictures/test/pl-<car>.png
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; export PLUG="$PWD/build/main/rehearsal/bin/plugins"; S=tools/scripts/say.sh; D=${DLL:-probe.dll}; O="$(pwd -W)/pictures/test"
bash tools/scripts/fresh.sh $2; WAIT=3 bash $S "probe $D noon 36a83d84" >/dev/null
read Y Z FY FZ < <(python - "$1" <<'P'
import json,sys
p=json.load(open(f"cars/{sys.argv[1]}/body.vehicle",encoding="utf-8"))["config"]["plates"]; r=p["rear"]["at"]; f=p.get("front",{"at":[0,2.2,.2]})["at"]; print(r[1],r[2],f[1],f[2])
P
); up(){ python -c "print(round($1+($2),3))"; }
shot(){ n=$1; shift; WAIT=1 bash $S "probe $D cam $*" >/dev/null; powershell -NoProfile -ExecutionPolicy Bypass -File tools/scripts/shot.ps1 "$O/pl-tmp-$n.png" >/dev/null 2>&1; }
shot 0 0 $(up $Y -1.6) $(up $Z .35) 0 $Y $(up $Z .05) 50; shot 1 .75 $(up $Y -.55) $(up $Z .3) 0 $Y $Z 45; shot 2 0 $(up $FY 1.7) $(up $FZ .4) 0 $FY $(up $FZ .1) 50
WAIT=2 bash $S "door 5" >/dev/null; shot 3 1.3 $(up $Y -1.9) $(up $Z .8) 0 $(up $Y .1) $(up $Z .45) 60; WAIT=2 bash $S "door 5" "probe $D night 36a83d84" "lights 2" >/dev/null; sleep 1; shot 4 .4 $(up $Y -1.3) $(up $Z .35) 0 $Y $(up $Z .05) 50
WAIT=1 bash $S "lights 0" "probe $D noon 36a83d84" "probe $D cam" >/dev/null
tools/venv/Scripts/python.exe -B - "$1" "$O" <<'P'
import sys; from PIL import Image,ImageDraw
c,O=sys.argv[1:]; W=Image.new("RGB",(1920,724)); d=ImageDraw.Draw(W)
for i in range(5): W.paste(Image.open(f"{O}/pl-tmp-{i}.png").convert("RGB").resize((640,362)),(640*(i%3),362*(i//3)))
d.text((330,3),c,fill=(0,255,0)); W.save(f"{O}/pl-{c}.png")
P
