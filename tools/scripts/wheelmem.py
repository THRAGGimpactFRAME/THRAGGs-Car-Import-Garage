"""where the wheel radius lives: step b->c must be 0.05 (radius) or 0.1 (diameter)"""
import struct,sys
import numpy as np
def load(n):
    d=open(rf"tools\logs\{n}","rb").read(); i=0; r={}
    while i<len(d): a,p,n=struct.unpack_from("<QQQ",d,i); r[a]=(p,np.frombuffer(d,"<f4",n//4,i+24)); i+=24+n
    return r

R=[load(n) for n in ("a.bin","b.bin","c.bin")]; np.seterr(all="ignore")
name=lambda k:"/".join(hex(((k>>s)&0xffff)-1) for s in (32,16,0) if (k>>s)&0xffff) or "car"
for k in R[0]:
    if not all(k in r for r in R): continue
    v=np.array([r[k][1] for r in R]); d=v[2]-v[1]; m=((abs(d-.05)<.0015)|(abs(d-.1)<.002)|(abs(d+.05)<.0015))&(v[1]>.2)&(v[1]<1.2)&(v[0]>.2)&(v[0]<v[1]+.001)
    if m.sum()>12: continue
    for j in np.nonzero(m)[0]: print(name(k),hex(R[0][k][0]),"+"+hex(j*4),v[:,j].round(4).tolist())
