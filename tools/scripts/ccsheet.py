"""ccsheet.py <out.png> <car>..: the pictures of colorcheck.py, front enlarged: mesh black | mesh silver | exhaust chrome | stripes front | stripes rear, one line per car"""
import sys; from pathlib import Path; from PIL import Image
C=Path(__file__).resolve().parents[1]/"logs/check"; k=sys.argv[2:]; o=Image.new("RGB",(2000,240*len(k)))
for i,x in enumerate(k):
    a=Image.open(C/f"cc-{x}.jpg")
    for q,b in enumerate(((180,70,600,322),(980,70,1400,322),(960,640,1460,900),(200,1020,620,1330),(980,1020,1400,1330))): o.paste(a.crop(b).resize((396,236)),(400*q,240*i))
o.save(sys.argv[1])
