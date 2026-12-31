"""memdiff.py a b c lo hi: floats (lo..hi) that differ between three copies made by `mem`"""
import struct,sys
import numpy as np
def load(n):
    d=open(rf"tools\logs\{n}","rb").read(); i=0; r={}
    while i<len(d): a,p,n=struct.unpack_from("<QQQ",d,i); r[a]=(p,np.frombuffer(d,"<f4",n//4,i+24)); i+=24+n
    return r
R=[load(n) for n in sys.argv[1:4]]; lo,hi=map(float,sys.argv[4:6]); np.seterr(all="ignore")
name=lambda k:"/".join(hex(((k>>s)&0xffff)-1) for s in (32,16,0) if (k>>s)&0xffff) or "car"
for k in R[0]:
    if not all(k in r for r in R): continue
    v=np.array([r[k][1] for r in R]); w=abs(v); m=((w>lo)&(w<hi)).all(0)&(abs(v[1]-v[0])>.003)&(abs(v[2]-v[1])>.003)
    for j in np.nonzero(m)[0]: print(name(k),hex(R[0][k][0]),"+"+hex(j*4),v[:,j].round(4).tolist())
