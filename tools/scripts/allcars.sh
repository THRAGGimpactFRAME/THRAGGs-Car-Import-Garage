#!/bin/bash
# allcars.sh doors|night|day|lids|open <name=hash>...: every car in my copy, one row of four pictures each, sheets of 5 cars: tools/logs/check/<what>-<n>.png
# lids: rear tint 90 % closed, then trunk open from behind (lamps must rise with the lid), into the trunk, into the engine bay. doors: everything open from the front and the back (nobody inside), then from below at the back and the front. night: engine on, front/rear with lights, then headlight color 8 + left one off, tail tint 90 %. day: the same without the headlights (engine running only: the daytime strips have a brightness of their own)
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; export PLUG="${RPLUG:-$PWD/build/main/rehearsal/bin/plugins}"; S=tools/scripts/say.sh; what=$1; shift; mkdir -p tools/logs/check pictures/test; names=""
s(){ WAIT=1 bash $S "probe probe.dll cam $1" >/dev/null; powershell -NoProfile -ExecutionPolicy Bypass -File tools/scripts/shot.ps1 "$(pwd -W)/pictures/test/$2.png" >/dev/null; }
for a in "$@"; do n=${a%%=*}; h=${a#*=}; names="$names $n"
  # the car before is removed, a fresh one goes to the same spot (SPOT="x y z": a parking lot)
  WAIT=2 bash $S "probe probe.dll leave" >/dev/null; WAIT=1 bash $S "probe probe.dll clear all" >/dev/null; WAIT=5 bash $S "spawn $h" >/dev/null; WAIT=2 bash $S enter >/dev/null; WAIT=1 bash $S "probe probe.dll clear" >/dev/null
  g=$(python -c "import sys; p=[float(v) for v in sys.argv[1].split()[1:4]]; t=[float(v) for v in sys.argv[2].split()]; print('%.2f %.2f %.2f'%tuple(t[i]-p[i] for i in range(3)))" "$(WAIT=1 bash $S "probe probe.dll where" | grep "^at" | tail -1)" "${SPOT:--630.1 1068.5 3.2}")
  WAIT=1 bash $S "probe probe.dll hop $g" "probe probe.dll turn 0" >/dev/null; WAIT=2 bash $S "probe probe.dll drop" >/dev/null
  if [ $what = doors ]; then WAIT=3 bash $S "probe probe.dll leave" >/dev/null; for d in 0 2 4 5; do WAIT=1 bash $S "door $d" >/dev/null; done; WAIT=1 bash $S "probe probe.dll doors" | grep -o "doors.*" | sed "s/^/$n /"
    s "3.4 4.9 2.0 0 .3 .3 42" al-$n-0; s "-3.2 -5.0 2.0 0 -.3 .3 42" al-$n-1; s "-1.0 -3.3 -.38 -.35 -1.2 .15 55" al-$n-2; s ".9 3.3 -.38 .3 1.2 .15 55" al-$n-3
  elif [ $what = open ]; then WAIT=1 bash $S engine >/dev/null; L=$(grep "^lid|$h|" "$PLUG/modded_bodies.txt" | tr -d '\r' | awk -F'|' '{gsub(",", " "); print "lid " $4, $5, $6, $7, $8}')   # open: rear doors and sunroof (the lines of the list, by hand): left side, right side, roof, and closed again
    s "-3.4 -3.6 1.5 0 -.4 .3 40" al-$n-3; while read -r l; do [ -n "$l" ] && WAIT=1 bash $S "$l" >/dev/null; done <<< "$L"; sleep 3; s "-3.4 -3.6 1.5 0 -.4 .3 40" al-$n-0; s "3.4 -3.6 1.5 0 -.4 .3 40" al-$n-1; s "1.4 2.8 2.7 0 -.4 .9 44" al-$n-2; WAIT=1 bash $S lid | tail -1 | sed "s/^/$n: /"
  elif [ $what = lids ]; then WAIT=1 bash $S engine >/dev/null; WAIT=1 bash $S "look 2=9" >/dev/null; s "-1.1 -4.3 1.1 0 -1.6 .45 36" al-$n-0; WAIT=1 bash $S "look 2=0" "door 4" >/dev/null; WAIT=2 bash $S "door 5" >/dev/null
    s "-.9 -4.2 1.5 0 -1.9 .35 38" al-$n-1; s ".6 -3.5 1.3 .1 -1.6 .2 50" al-$n-2; s ".7 3.7 1.6 0 1.4 .3 48" al-$n-3
  else WAIT=1 bash $S engine >/dev/null; [ $what = night ] && WAIT=2 bash $S "lights 2" >/dev/null; s "1.2 4.9 1.0 0 1.2 .35 36" al-$n-0; s "-1.1 -4.7 1.1 0 -1.6 .45 36" al-$n-1
    WAIT=1 bash $S "look 0=8 1=1 2=9" >/dev/null; s "1.2 4.9 1.0 0 1.2 .35 36" al-$n-2; s "-1.1 -4.7 1.1 0 -1.6 .45 36" al-$n-3; WAIT=1 bash $S "look 0=0 1=0 2=0" >/dev/null; fi; done
WAIT=1 bash $S "probe probe.dll cam" >/dev/null
tools/venv/Scripts/python.exe -B - "$what" $names <<'P'
import sys; from PIL import Image, ImageDraw
o,*N=sys.argv[1:]
for k in range(0,len(N),5):
    M=N[k:k+5]; W=Image.new("RGB",(4*503,len(M)*286)); d=ImageDraw.Draw(W)
    for r,n in enumerate(M):
        for j in range(4):
            im=Image.open(f"pictures/test/al-{n}-{j}.png").convert("RGB"); w,h=im.size; W.paste(im.crop((int(w*.1),int(h*.1),int(w*.9),int(h*.9))).resize((500,283)),(503*j,286*r))
        d.text((6,286*r+30),n,fill=(255,60,200))
    f=f"tools/logs/check/{o}-{N[k]}.png"; W.save(f); print(f)
P
