"""wheelshow.py <file>: numbers next to the wheel radius"""
import struct,sys
import numpy as np
def load(n):
    d=open(rf"tools\logs\{n}","rb").read(); i=0; r={}
    while i<len(d): a,p,n=struct.unpack_from("<QQQ",d,i); r[a]=(p,np.frombuffer(d,"<f4",n//4,i+24)); i+=24+n
    return r


np.set_printoptions(precision=4,suppress=True,linewidth=170)
P=lambda *a:sum((x+1)<<(16*(len(a)-1-i)) for i,x in enumerate(a))
r=load(sys.argv[1])
for path,off,n in ((P(0xd8,0x18,0x30),0,40),(P(0x38,0x200,0x188),0,16)):
    if path in r: print([hex(q) for q in (path,r[path][0])]); print(np.where((abs(r[path][1][off:off+n])<1e-4)|(abs(r[path][1][off:off+n])>1e4),0,r[path][1][off:off+n]))
    else: print("path missing")
