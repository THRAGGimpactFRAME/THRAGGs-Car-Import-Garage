#!/bin/bash
# lookpass.sh <name=hash>...: every changeable look of a car, 10 pictures each: tools/logs/check/look-<name>.png; afterwards everything is original again
# 0 original outside | 1 seats white, dashboard red, trim blue: outside (nothing outside may be colored) | 2 the same inside, from the back | 3 the same from the front | 4 darkest glass and tail lamps | 5 the same from behind
# 6 night: colored headlights | 7 night: one headlight off | 8 rain: inside, driver's place | 9 rain: outside
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; export PLUG="$PWD/build/main/rehearsal/bin/plugins"; S=tools/scripts/say.sh; mkdir -p tools/logs/check pictures/test; O="look 0=0 1=0 2=0 3=0 4=0 5=0 6=0 7=0"
sh(){ powershell -NoProfile -ExecutionPolicy Bypass -File tools/scripts/shot.ps1 "$(pwd -W)/pictures/test/lk-$n-$1.png" >/dev/null; }
s(){ WAIT=1 bash $S "probe probe.dll cam $1" >/dev/null; sh $2; }
p(){ WAIT=${W:-1} bash $S "$@" >/dev/null; }
F="3.2 4.4 1.5 0 .2 .3 40"; B="-3.2 -4.6 1.6 0 -.3 .3 40"; D="0 -.75 .95 0 1.2 .55 70"; Q="0 .55 .95 0 -1.5 .5 70"
for a in "$@"; do n=${a%%=*}; bash tools/scripts/fresh.sh ${a#*=} >/dev/null 2>&1; W=2 p enter engine "probe probe.dll drop"; W=2 p "$O" "probe probe.dll noon 36a83d84" "lights 1"; s "$F" 0
  W=2 p "look 5=5 6=11 7=19"; s "$F" 1; s "$D" 2; s "$Q" 3
  W=2 p "$O"; W=2 p "look 2=${TAIL:-9} 3=${GF:-9} 4=${GR:-9}"; s "$F" 4; s "$B" 5; W=2 p "$O"
  W=2 p "probe probe.dll night 36a83d84" "lights 2" "look 0=11"; s "1.4 4.6 1.0 0 1.0 .4 40" 6; W=2 p "look 0=0 1=1"; s "1.4 4.6 1.0 0 1.0 .4 40" 7; W=1 p "$O" "lights 1"
  W=9 p "probe probe.dll noon 54a69840"; s "$D" 8; s "$F" 9; W=1 p "probe probe.dll noon 36a83d84"
  tools/venv/Scripts/python.exe -B - $n <<'P'
import sys; from PIL import Image,ImageDraw
n=sys.argv[1]; W=Image.new("RGB",(2000,4*375)); d=ImageDraw.Draw(W); T=("original","colored inside","colored inside","colored inside","darkest glass+tail","darkest glass+tail","headlight color","one headlight","rain inside","rain")
for k in range(10): im=Image.open(f"pictures/test/lk-{n}-{k}.png").convert("RGB").resize((664,374)); W.paste(im,(666*(k%3),375*(k//3))); d.text((666*(k%3)+6,375*(k//3)+100),f"{n} {k} {T[k]}",fill=(255,60,200))
W.save(f"tools/logs/check/look-{n}.png")
P
  echo "$n looks done"; done; WAIT=1 bash $S "probe probe.dll cam" >/dev/null
