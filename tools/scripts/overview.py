"""overview.py <out.png>: one picture of all bodies from the last check (pictures/test/last-<name>-0.png), grouped by game car, with readable names"""
import sys,os
from PIL import Image, ImageDraw, ImageFont
G=[("Jugular and Cypher",[("m2","BMW M2 G87"),("m240i","BMW M240i"),("m3","BMW M3 G80"),("M4-2021","BMW M4 2021"),("M4-G82","BMW M4 G82"),("m4wide","BMW M4 widebody"),("M5CS","BMW M5 CS")]),
("Gresley XT",[("trackhawk","Jeep Trackhawk"),("cherokee","Grand Cherokee Trackhawk 2017"),("durango","Dodge Durango Demon 170")]),
("'19 Buffalo and Gauntlet Hellfire",[("charger","Dodge Charger Redeye"),("challenger","Dodge Challenger")]),
("Toros",[("urus2018","Lamborghini Urus 2018"),("performante","Urus Performante"),("venatus2020","Urus Mansory Venatus 2020"),("venatuswide","Urus Venatus widebody"),("fullmansory","Urus Full Mansory"),("coupe","Urus Mansory Coupe"),("rsq8","RSQ8 with Urus front")])]
W,H,C=640,360,4; f=ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf",24); F=ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf",34)
rows=sum(-(-len(c)//C) for _,c in G); S=Image.new("RGB",(C*(W+12)+12,len(G)*64+rows*(H+52)+12),(18,20,24)); d=ImageDraw.Draw(S); y=12
for t,c in G:
    d.text((14,y+6),"On "+t,font=F,fill=(255,255,255)); y+=64
    for i,(n,l) in enumerate(c):
        x=12+(i%C)*(W+12); p=f"pictures/test/last-{n}-0.png"
        if i and i%C==0: y+=H+52
        if os.path.exists(p): im=Image.open(p).convert("RGB"); w,h=im.size; S.paste(im.crop((int(w*.1),int(h*.1),int(w*.9),int(h*.9))).resize((W,H),Image.LANCZOS),(x,y))
        d.text((x+4,y+H+6),l,font=f,fill=(215,220,228))
    y+=H+52
S.save(sys.argv[1]); print(S.size)
