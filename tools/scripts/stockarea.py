"""Area, place and size of each colour entry on a stock car. usage: stockarea.py <name.zft>"""
import sys,struct
from collections import defaultdict
import numpy as np
F=r"src\vehicle-forge"
sys.path[:0]=[F,F+r"\compiler",F+r"\research",F+r"\studio"]
from reference_data import reference
d=open(reference(sys.argv[1])[0],"rb").read(); vs,gs=struct.unpack_from("<II",d,8); e=16+(vs&~15); sec,g=d[16:e],d[e:]
q=lambda o:struct.unpack_from("<Q",sec,o)[0]
ptr=lambda o:q(o)-0x50000000
draw=ptr(24); table=ptr(ptr(draw+16)+16)
model=ptr(ptr(ptr(draw+80))); n=struct.unpack_from("<H",sec,model+16)[0]
slots=struct.unpack_from(f"<{n}H",sec,ptr(model+32))
box=defaultdict(list)
for i,s in enumerate(slots):
    geo=ptr(ptr(model+8)+8*i); vb=ptr(geo+8); st=q(vb+24)-0x60000000; cnt=q(ptr(vb+64)+312)>>10
    words=[struct.unpack_from("<I",g,st+4*c)[0] for c in range(16)]
    if i==0: print([(c,hex(w&255),w>>8) for c,w in enumerate(words)],cnt)
    w=words[1]; col=np.frombuffer(g,"u1",cnt*4,st+2*(w>>8)).reshape(-1,4)
    w=words[0]; f=w&255
    if f!=0x42: continue
    pos=np.frombuffer(g,"<i2",cnt*4,st+2*(w>>8)).reshape(-1,4)[:,:3]/32767.
    if pos is None: continue
    for p in np.unique(col[:,3]): box[int(p)].append(pos[col[:,3]==p])
for p,v in sorted(box.items(),key=lambda x:-sum(map(len,x[1])))[:22]:
    v=np.concatenate(v); print(p,len(v),v.min(0).round(2),v.max(0).round(2),'spread',(np.percentile(v,75,axis=0)-np.percentile(v,25,axis=0)).round(2))
