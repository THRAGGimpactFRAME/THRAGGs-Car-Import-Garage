#!/bin/bash
# crashseries.sh <tag> <speed m/s> <car>...: one car after another into the roof wall (names of tools/logs/hashes23.txt or name=hash); one sheet with a row of four pictures for each: tools/logs/check/series-<tag>.png. Stops when the game is gone.
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; T=$1; V=$2; shift 2; n=0; L=
for c in "$@"; do h=${c#*=}; c=${c%%=*}; [ "$h" = "$c" ] && h=$(tr -d '\r' < tools/logs/hashes23.txt | grep "^$c=" | cut -d= -f2); tasklist | grep -qi "larp" || { echo "GAME GONE before $c"; break; }
 echo "$(date +%T) $c: $(bash tools/scripts/crashpair.sh s-$T-$n $V $h | grep "^body" | cut -c1-200)"; L="$L $c"; n=$((n+1)); done
tools/venv/Scripts/python.exe -B - $T $L <<'Q'
import sys; from PIL import Image,ImageDraw; t,L=sys.argv[1],sys.argv[2:]; I=[Image.open(f"tools/logs/check/crash-s-{t}-{k}.png").convert("RGB") for k in range(len(L))]; W=Image.new("RGB",(I[0].width,284*len(L))); d=ImageDraw.Draw(W)
for k,(c,i) in enumerate(zip(L,I)): W.paste(i,(0,284*k)); d.text((6,284*k+4),c,fill=(255,0,0))
W.save(f"tools/logs/check/series-{t}.png"); print("series",t,len(L))
Q
tasklist | grep -qi "larp" && echo "game runs" || echo "GAME GONE"
