#!/bin/bash
# onepass.sh <name=hash>...: everything of a car in one go, 16 pictures each: tools/logs/check/pass-<name>.png
# 0 front, 1 back (day) | 2 driver's place, 3 back seats | 4 braking by day | 5 front at night, 6 back braking at night | 7 8 9 rear doors and sunroof open: left, right, roof | 10 11 doors, hood, trunk open: front, back | 12 13 all windows smashed: front, back | 14 repaired | 5 and 15 with the left turn signal lit
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; export PLUG="${RPLUG:-$PWD/build/main/rehearsal/bin/plugins}"; S=tools/scripts/say.sh; mkdir -p tools/logs/check pictures/test
sh(){ powershell -NoProfile -ExecutionPolicy Bypass -File tools/scripts/shot.ps1 "$(pwd -W)/pictures/test/op-$n-$1.png" >/dev/null; }
s(){ WAIT=1 bash $S "probe probe.dll cam $1" >/dev/null; sh $2; }
p(){ WAIT=${W:-1} bash $S "$@" >/dev/null; }
[ -f tools/logs/STOP_ROUND ] && { echo "stopped"; exit 0; }   # touch this file to end a long round after the car in work
for a in "$@"; do n=${a%%=*}; h=${a#*=}; t0=$(date +%s); bash tools/scripts/fresh.sh $h >/dev/null 2>&1; W=2 p enter engine "probe probe.dll drop"; W=2 p "probe probe.dll noon 36a83d84" "lights 1"
  s "3.2 4.4 1.5 0 .2 .3 40" 0; s "-3.2 -4.6 1.6 0 -.3 .3 40" 1
  s "0 -.75 .95 0 1.2 .55 70" 2; s "0 .55 .95 0 -1.5 .5 70" 3
  W=1 p "probe probe.dll cam .5 -4.3 1.05 0 -1.5 .7 40"; W=0 p "probe probe.dll act 1 5000"; sleep .8; sh 4; sleep 2
  W=2 p "probe probe.dll night 36a83d84" "lights 2" "turnforce 5"; s "1.4 4.6 1.0 0 1.0 .4 40" 5; s "-.6 -4.4 1.05 0 -1.5 .7 40" 15; W=1 p "turnforce -1"; W=1 p "probe probe.dll cam .5 -4.3 1.05 0 -1.5 .7 40"; W=0 p "probe probe.dll act 1 5000"; sleep .8; sh 6; sleep 2; W=2 p "lights 1" "probe probe.dll noon 36a83d84"
  L=$(grep "^lid|$h|" "$PLUG/modded_bodies.txt" | tr -d '\r'); case "$L" in *door_*) for d in 1 3; do W=1 p "door $d"; done;; esac   # rear doors: the game's own door numbers, the plugin follows them
  while read -r l; do [ -n "$l" ] && W=1 p "$l"; done <<< "$(grep -v '|door_' <<< "$L" | awk -F'|' 'NF{gsub(",", " "); print "lid " $4, $5, $6, $7, $8}')"; [ -n "$L" ] && sleep 3
  s "-3.4 -3.6 1.5 0 -.4 .3 40" 7; s "3.4 -3.6 1.5 0 -.4 .3 40" 8; s "1.4 2.8 2.7 0 -.4 .9 44" 9
  W=2 p "probe probe.dll leave"; for d in 0 2 4 5; do W=1 p "door $d"; done; sleep 1; s "3.4 4.9 2.0 0 .3 .3 42" 10; s "-2.4 -5.0 1.9 0 -.6 .3 42" 11
  bash tools/scripts/fresh.sh $h >/dev/null 2>&1; W=2 p enter "probe probe.dll drop"; G="0 1 2 3 6 7"; case "$L" in *door_*) ;; *) G="0 1 6 7";; esac
  for g in $G; do W=1 p "probe probe.dll glass $g"; done; echo "$n smashed: $(WAIT=1 bash $S "probe probe.dll glass" | grep whole)"; s "3.2 4.4 1.5 0 .2 .3 40" 12; s "-3.2 -4.6 1.6 0 -.3 .3 40" 13
  W=3 p "probe probe.dll mend"; echo "$n repaired: $(WAIT=1 bash $S "probe probe.dll glass" | grep whole)"; s "-3.2 -4.6 1.6 0 -.3 .3 40" 14
  tools/venv/Scripts/python.exe -B - $n <<'P'
import sys; from PIL import Image,ImageDraw
n=sys.argv[1]; W=Image.new("RGB",(4*500,4*283)); d=ImageDraw.Draw(W)
for i in range(16):
    im=Image.open(f"pictures/test/op-{n}-{i}.png").convert("RGB"); w,h=im.size; W.paste(im.crop((int(w*.1),int(h*.1),int(w*.9),int(h*.9))).resize((498,280)),(500*(i%4),283*(i//4)))
d.text((6,24),n,fill=(255,60,200)); W.save(f"tools/logs/check/pass-{n}.png")
P
  echo "$n $(($(date +%s)-t0)) s"; done; p "probe probe.dll cam"
