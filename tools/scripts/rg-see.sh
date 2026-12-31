#!/bin/bash
# rg-see.sh <tag> <hash> <car folder>: rear windows with the finished plugin: at spawn / rear doors open by the game's own call / left smashed with open doors / doors shut / bullets / rolled down; pictures tools/logs/check/rear2-<tag>.png, then two crashes
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; export PLUG="$PWD/build/main/rehearsal/bin/plugins"; T=$1; H=$2; C=$3; say(){ WAIT=$1 bash tools/scripts/say.sh "$2" | grep -v "^>"; }
mine(){ [ "$(cut -d' ' -f1 tools/logs/GAME_LOCK 2>/dev/null)" = rearglass ] || { echo "the game is not mine any more"; exit 1; }; }
shot(){ mine; say 1 "probe probe.dll cam $1" >/dev/null; powershell -NoProfile -ExecutionPolicy Bypass -File tools/scripts/shot.ps1 "$(pwd -W)/pictures/test/rg-$2.png" >/dev/null; }
row(){ shot "-2.9 -2.3 1.25 0 -.75 .6 36" $1a; shot "2.9 -2.3 1.25 0 -.75 .6 36" $1b; shot "-3.4 .6 1.3 0 -.5 .6 40" $1c; echo "$1 $2: $(say 1 "probe probe.dll glass" | grep whole)"; }
G="probe rg_probe.dll"; mine; bash tools/scripts/fresh.sh $H >/dev/null 2>&1; say 1 "probe probe.dll noon 36a83d84" >/dev/null; say 1 "$G state" | cut -c1-260
row 0 "at spawn"; say 1 "$G door 1 1"; say 3 "$G door 3 1" >/dev/null; row 1 "rear doors open"; say 3 "probe probe.dll glass 2" >/dev/null; row 2 "left smashed, doors open"
say 1 "$G door 1 0" >/dev/null; say 3 "$G door 3 0" >/dev/null; row 3 "doors shut"; say 2 "$G up 2" >/dev/null; echo "rolled up while smashed: $(say 1 "probe probe.dll glass" | grep whole)"; say 3 "probe probe.dll mend" >/dev/null; echo "repaired: $(say 1 "probe probe.dll glass" | grep whole)"
read -r y z < <(tools/venv/Scripts/python.exe -c "
import re; t=open('tools/logs/rg-$C.log',encoding='utf-8',errors='replace').read(); p=eval(re.search(r'window_lr on joint \d+ at (\[[^]]*\])',t)[1]); print(p[1],p[2])" | tr -d '\r')
say 2 "$G shoot -2.6 $y $z -.2 $y $z" >/dev/null; echo "bullet, left rear: $(say 1 "probe probe.dll glass" | grep whole)"; say 2 "$G shoot 2.6 $y $z .2 $y $z" >/dev/null; row 4 "bullet, right rear too"
bash tools/scripts/fresh.sh $H >/dev/null 2>&1; for k in 0 1 2 3; do say 1 "$G roll $k" >/dev/null; done; sleep 1; row 5 "all four rolled down"; say 1 "probe probe.dll cam" >/dev/null
tools/venv/Scripts/python.exe - $T <<'Q'
import sys; from PIL import Image
W=Image.new("RGB",(3*560,6*330))
for r in range(6):
    for j,c in enumerate("abc"): a=Image.open(f"pictures/test/rg-{r}{c}.png").convert("RGB"); w,h=a.size; W.paste(a.crop((int(w*.15),int(h*.12),int(w*.85),int(h*.9))).resize((557,327)),(560*j,330*r))
W.save(f"tools/logs/check/rear2-{sys.argv[1]}.png"); print("tools/logs/check/rear2-%s.png"%sys.argv[1])
Q
mine; bash tools/scripts/crashpair.sh rear2-$T 40 $H; echo "after the crash: $(say 1 "probe probe.dll glass" | grep whole)"; mine; REAR=1 bash tools/scripts/crashpair.sh rear2-$T-back 40 $H; echo "after the crash backwards: $(say 1 "probe probe.dll glass" | grep whole)"
