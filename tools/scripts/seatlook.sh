#!/bin/bash
# seatlook.sh <car> <hash>: does anybody go through the seats? Jason drives, Lucia sits next to him (rcb_rider.luau). Photos of both from the side, from the front and from behind -> pictures/test/seat-<car>.png
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; export PLUG="$PWD/build/main/rehearsal/bin/plugins"; S=tools/scripts/say.sh; D=${DLL:-probe.dll}; O="$(pwd -W)/pictures/test"
bash tools/scripts/fresh.sh $2; WAIT=3 bash $S "probe $D noon 36a83d84" >/dev/null
Z=$(WAIT=1 bash $S "probe $D body" | tail -1 | grep -o "| pelvis #[0-9]* [-0-9. ]*" | awk '{print $6}'); Z=${Z:-.1}; up(){ python -c "print(round($Z+($1),3))"; }
shot(){ n=$1; shift; WAIT=1 bash $S "probe $D cam $*" >/dev/null; powershell -NoProfile -ExecutionPolicy Bypass -File tools/scripts/shot.ps1 "$O/seat-tmp-$n.png" >/dev/null 2>&1; }
shot 0 .36 .18 $(up .50) -.38 -.12 $(up .18) 80; shot 1 .0 .62 $(up .62) -.38 -.25 $(up .2) 75; shot 2 .0 -.85 $(up .66) -.38 .1 $(up .3) 75
shot 3 -.36 .18 $(up .50) .38 -.12 $(up .18) 80; shot 4 .0 .62 $(up .62) .38 -.25 $(up .2) 75; shot 5 .0 -.85 $(up .66) .38 .1 $(up .3) 75
WAIT=1 bash $S "probe $D body" | tail -1 > tools/logs/bd-$1.txt; WAIT=2 bash $S "probe $D skel dump bd-$1" >/dev/null; WAIT=1 bash $S "probe $D cam" >/dev/null
tools/venv/Scripts/python.exe -B - "$1" "$O" <<'P'
import sys; from PIL import Image,ImageDraw
c,O=sys.argv[1:]; W=Image.new("RGB",(1920,724)); d=ImageDraw.Draw(W)
for i in range(6): W.paste(Image.open(f"{O}/seat-tmp-{i}.png").convert("RGB").resize((640,362)),(640*(i%3),362*(i//3)))
d.text((330,3),c,fill=(0,255,0)); W.save(f"{O}/seat-{c}.png")
P
