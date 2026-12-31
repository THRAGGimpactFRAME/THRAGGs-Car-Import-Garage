#!/bin/bash
# rg-check.sh <tag> <hash> <car folder>: rear door windows in the game: whole / left one smashed / right one too / all / repaired with open rear doors / smashed with open doors: tools/logs/check/rear-<tag>.png; then two crashes (crashpair.sh)
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; export PLUG="$PWD/build/main/rehearsal/bin/plugins"; T=$1; H=$2; C=$3; say(){ WAIT=$1 bash tools/scripts/say.sh "$2"; }
mine(){ [ "$(cut -d' ' -f1 tools/logs/GAME_LOCK 2>/dev/null)" = rearglass ] || { echo "the game is not mine any more"; exit 1; }; }
shot(){ mine; say 1 "probe probe.dll cam $1" >/dev/null; powershell -NoProfile -ExecutionPolicy Bypass -File tools/scripts/shot.ps1 "$(pwd -W)/pictures/test/rg-$2.png" >/dev/null; }
row(){ shot "-2.9 -2.3 1.25 0 -.75 .6 36" $1a; shot "2.9 -2.3 1.25 0 -.75 .6 36" $1b; shot "-3.4 .6 1.3 0 -.5 .6 40" $1c; echo "$1 $2: $(say 1 "probe probe.dll glass" | grep whole)"; }
lids(){ tools/venv/Scripts/python.exe -c "
import json
for x in json.load(open('cars/$C/lids.json')):
    if x['role'].startswith('door'):
        for b in (x['bone'], x.get('pane', {'door_left_rear':49,'door_right_rear':48}[x['role']])): print('lid',b,*x['hinge'],*x['axis'],x['angle'],*x['slide'])"; }
mine; bash tools/scripts/fresh.sh $H >/dev/null 2>&1; say 1 "probe probe.dll noon 36a83d84" >/dev/null
row 0 whole; say 3 "probe probe.dll glass 2" >/dev/null; row 1 "left rear smashed"; say 3 "probe probe.dll glass 3" >/dev/null; row 2 "right rear too"
for k in 0 1 6 7; do say 1 "probe probe.dll glass $k" >/dev/null; done; sleep 2; row 3 "all smashed"
say 2 "probe probe.dll mend" >/dev/null; mapfile -t L < <(lids); for l in "${L[@]}"; do say 1 "$l"; done; sleep 2; row 4 "repaired, doors open"
say 3 "probe probe.dll glass 2" >/dev/null; row 5 "left smashed, doors open"; for l in "${L[@]}"; do say 1 "$l"; done; say 1 "probe probe.dll cam" >/dev/null
tools/venv/Scripts/python.exe - $T <<'Q'
import sys; from PIL import Image
W=Image.new("RGB",(3*560,6*330))
for r in range(6):
    for j,c in enumerate("abc"): a=Image.open(f"pictures/test/rg-{r}{c}.png").convert("RGB"); w,h=a.size; W.paste(a.crop((int(w*.15),int(h*.12),int(w*.85),int(h*.9))).resize((557,327)),(560*j,330*r))
W.save(f"tools/logs/check/rear-{sys.argv[1]}.png"); print("tools/logs/check/rear-%s.png"%sys.argv[1])
Q
[ -n "$NOCRASH" ] || { mine; bash tools/scripts/crashpair.sh rear-$T 40 $H; echo "after the crash: $(say 1 "probe probe.dll glass" | grep whole)"; mine; REAR=1 bash tools/scripts/crashpair.sh rear-$T-back 40 $H; echo "after the crash backwards: $(say 1 "probe probe.dll glass" | grep whole)"; }
[ -n "$NOSHOT" ] || { mine; cp build/plugin-rg/Release/rg_probe.dll "$PLUG/"; read -r y z < <(tools/venv/Scripts/python.exe -c "
import re; t=open('tools/logs/rg-$C.log',encoding='utf-8',errors='replace').read(); p=eval(re.search(r'window_lr on joint \\d+ at (\[[^]]*\])',t)[1]); print(p[1],p[2])" | tr -d '\r')
 bash tools/scripts/fresh.sh $H >/dev/null 2>&1; echo "before the bullets: $(say 1 "probe probe.dll glass" | grep whole)"
 echo "bullet, left rear: $(say 2 "probe rg_probe.dll shoot -2.6 $y $z -.2 $y $z" >/dev/null; say 1 "probe probe.dll glass" | grep whole)"; echo "bullet, right rear: $(say 2 "probe rg_probe.dll shoot 2.6 $y $z .2 $y $z" >/dev/null; say 1 "probe probe.dll glass" | grep whole)"
 echo "bullet, left front (to compare): $(say 2 "probe rg_probe.dll shoot -2.6 .05 $z -.2 .05 $z" >/dev/null; say 1 "probe probe.dll glass" | grep whole)"; shot "-2.9 -2.3 1.25 0 -.75 .6 36" bullets; cp pictures/test/rg-bullets.png tools/logs/check/rear-$T-bullets.png; say 1 "probe probe.dll cam" >/dev/null; }
[ -n "$NOROLL" ] || { mine; cp build/plugin-rg/Release/rg_probe.dll "$PLUG/"; bash tools/scripts/fresh.sh $H >/dev/null 2>&1; for k in 0 1 2 3; do say 1 "probe rg_probe.dll roll $k" >/dev/null; done; sleep 2; shot "-2.9 -2.3 1.25 0 -.75 .6 36" roll; cp pictures/test/rg-roll.png tools/logs/check/rear-$T-roll.png; echo "rolled down: $(say 1 "probe probe.dll glass" | grep whole)"; say 1 "probe probe.dll cam" >/dev/null; }
tail -3 build/main/rehearsal/bin/plugins/modded_bodies.log 2>/dev/null
