#!/bin/bash
# rimshow.sh <first> <step> <count> <out>: puts rims of the game on the car I sit in, one after the other, and makes one picture of them (numbers = line in tools/logs/rimlist.txt)
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; S=tools/scripts/say.sh; mkdir -p pictures/rims; L=""
WAIT=1 bash $S "probe probe.dll cam 2.6 1.37 .1 .8 1.37 -.06 26" >/dev/null
for ((k=0;k<$3;k++)); do n=$(($1+k*$2)); i=$(sed -n "${n}p" tools/logs/rimlist.txt | tr -d '\r'); [ -n "$i" ] || break; WAIT=1 bash $S "probe probe.dll fit 5fbd8e4d $i" >/dev/null; powershell -NoProfile -ExecutionPolicy Bypass -File tools/scripts/shot.ps1 "$(pwd -W)/pictures/rims/$n.png" >/dev/null; L="$L $n"; done
tools/venv/Scripts/python.exe - "$4" $L <<'P'
import sys; from PIL import Image,ImageDraw
L=sys.argv[2:]; W=Image.new("RGB",(1500,310*-(-len(L)//6)))
for j,n in enumerate(L):
    im=Image.open(f"pictures/rims/{n}.png").convert("RGB"); w,h=im.size; W.paste(im.crop((w//2-h//2,0,w//2+h//2,h)).resize((248,300)),(250*(j%6),310*(j//6))); ImageDraw.Draw(W).text((250*(j%6)+8,310*(j//6)+6),n,fill=(255,60,60),font_size=26)
W.save(sys.argv[1])
P
