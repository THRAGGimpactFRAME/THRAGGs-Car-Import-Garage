#!/bin/bash
# crashpair.sh <tag> <speed m/s> <hash>: the car I sit in is replaced by a fresh one of this kind at the marked start (tools/logs/crash-start.txt: x y z heading), driven into the wall ahead, then four pictures: tools/logs/check/crash-<tag>.png
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; export PLUG="$PWD/build/main/rehearsal/bin/plugins"; S=tools/scripts/say.sh; T=$1; V=$2; H=$3
read x y z a < tools/logs/crash-start.txt; [ -n "$REAR" ] && { a=$(python -c "print($a+${TURN:-3.14159265})"); V=-$V; }   # REAR=1: backwards into the wall, pictures from behind
WAIT=6 bash $S "probe probe.dll leave" >/dev/null; WAIT=6 bash $S "probe probe.dll clear all" >/dev/null;   # a car removed while somebody climbs out stays for some seconds as the grey low shape of the 77 Phoenix, and "enter" would take that one
 WAIT=5 bash $S "spawn $H" >/dev/null; WAIT=2 bash $S enter >/dev/null; WAIT=1 bash $S "probe probe.dll clear" >/dev/null
h=$(python -c "import sys; p=[float(v) for v in sys.argv[1].split()[1:4]]; print('%.2f %.2f %.2f'%(float(sys.argv[2])-p[0],float(sys.argv[3])-p[1],float(sys.argv[4])+.3-p[2]))" "$(WAIT=1 bash $S "probe probe.dll where" | grep "^at" | tail -1)" $x $y $z)
WAIT=1 bash $S "probe probe.dll hop $h" "probe probe.dll turn $a" >/dev/null; WAIT=2 bash $S "probe probe.dll drop" >/dev/null
WAIT=4 bash $S "probe probe.dll push $V" >/dev/null; WAIT=1 bash $S "probe probe.dll health" | grep "^body"; WAIT=1 bash $S "probe probe.dll hop ${BACK:-5 0 .3}" >/dev/null; WAIT=2 bash $S "probe probe.dll drop" >/dev/null   # pulled back from the wall for the pictures
s(){ WAIT=1 bash $S "probe probe.dll cam $1" >/dev/null; powershell -NoProfile -ExecutionPolicy Bypass -File tools/scripts/shot.ps1 "$(pwd -W)/pictures/test/crash-$2.png" >/dev/null; }
if [ -n "$REAR" ]; then s "2.4 -4.6 1.5 0 -1.2 .35 38" 0; s "-2.4 -4.6 1.5 0 -1.2 .35 38" 1; s "0 -3.9 3.2 0 -1.4 .4 42" 2; else s "2.4 4.6 1.5 0 1.2 .35 38" 0; s "-2.4 4.6 1.5 0 1.2 .35 38" 1; s "0 3.9 3.2 0 1.4 .4 42" 2; fi; s "4.6 .4 1.3 0 .4 .4 48" 3; WAIT=1 bash $S "probe probe.dll cam" >/dev/null
tools/venv/Scripts/python.exe -B - $T <<'Q'
import sys; from PIL import Image; W=Image.new("RGB",(4*503,283))
for j in range(4): im=Image.open(f"pictures/test/crash-{j}.png").convert("RGB"); w,h=im.size; W.paste(im.crop((int(w*.1),int(h*.1),int(w*.9),int(h*.9))).resize((500,283)),(503*j,0))
W.save(f"tools/logs/check/crash-{sys.argv[1]}.png"); print("tools/logs/check/crash-%s.png"%sys.argv[1])
Q
