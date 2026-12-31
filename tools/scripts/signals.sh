#!/bin/bash
# signals.sh <out> <noon|night> <left> <right> <name=hash>...: turn signals of these cars, front and rear, two pictures each (one lit, one dark): tools/logs/check/<out>.png
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; export PLUG="$PWD/build/main/rehearsal/bin/plugins"; S=tools/scripts/say.sh; O=$1; T=$2; L=$3; R=$4; shift 4; N=""
q(){ for i in 0 1 2 3 4; do powershell -NoProfile -ExecutionPolicy Bypass -File tools/scripts/shot.ps1 "$(pwd -W)/pictures/test/si-$1-$i.png" >/dev/null; done; }
for a in "$@"; do n=${a%%=*}; N="$N $n"; [ "${a#*=}" = same ] || { bash tools/scripts/fresh.sh ${a#*=} >/dev/null 2>&1; }; WAIT=1 bash $S enter engine "probe probe.dll $T 0" "lights $([ $T = night ] && echo 2 || echo ${LAMPS:-0})" >/dev/null; WAIT=1 bash $S "probe probe_sig.dll ind $L $R" "probe probe.dll cam ${FRONT:-.9 5.2 1.0 0 1.6 .6 42}" >/dev/null; q $n-f
  WAIT=1 bash $S "probe probe.dll cam ${REAR:-.8 -5.0 1.1 0 -1.5 .7 42}" >/dev/null; q $n-r; WAIT=0 bash $S "probe probe_sig.dll ind 0 0" "probe probe.dll cam" >/dev/null; done
tools/venv/Scripts/python.exe - $O $N <<'P'
import sys, numpy as np; from PIL import Image, ImageDraw
O,*N=sys.argv[1:]; W=Image.new("RGB",(4*560,len(N)*316)); d=ImageDraw.Draw(W)
for r,n in enumerate(N):
    for k,e in enumerate("fr"):
        I=[Image.open(f"pictures/test/si-{n}-{e}-{i}.png").convert("RGB").resize((960,540)) for i in range(5)]; A=[np.asarray(i,int) for i in I]; b=[(a[100:480,100:860,0]-a[100:480,100:860,2]).clip(0).astype(float).mean() for a in A]; hi,lo=int(np.argmax(b)),int(np.argmin(b))
        for j,i in enumerate((hi,lo)): W.paste(I[i].crop((140,90,820,474)).resize((558,315)),(560*(2*k+j),316*r))
    d.text((6,316*r+4),n,fill=(255,60,200))
W.save(f"tools/logs/check/{O}.png")
P
