"""ch8.py <build folder> [first last]: the two bytes per point of channel 8 of every part, detail level 0 of _hi. Reads only."""
import sys,struct,json,numpy as np; sys.path.insert(0,"tools/scripts"); import insideglass as G
from pathlib import Path
from collections import Counter
d=Path(sys.argv[1])/"native"; R=json.loads((d/"package.json").read_text(encoding="utf-8")); names=[r["name"] for r in R["materials"]]; f=next(d.glob("*_hi.zft")); lo,hi=(int(sys.argv[2]),int(sys.argv[3])) if len(sys.argv)>3 else (0,10**6)
data=f.read_bytes(); vs,=struct.unpack_from("<I",data,8); n=16+(vs&~15); b=data[16:n]; out=data[n:]; base,S=G.shaders(b,len(names)); m=G.ptr(b,G.ptr(b,G.ptr(b,G.ptr(b,24)+80))); k=struct.unpack_from("<H",b,m+16)[0]; there=struct.unpack_from(f"<{k}H",b,G.ptr(b,m+32)); T=Counter()
for i in range(k):
    g=G.ptr(b,G.ptr(b,m+8)+8*i); vb=G.ptr(b,g+8); at=struct.unpack_from("<Q",b,vb+24)[0]-0x60000000; p=struct.unpack_from("<Q",b,G.ptr(b,vb+64)+312)[0]>>10; w,=struct.unpack_from("<I",out,at+32)
    if not w: T["none"]+=1; continue
    q=np.ndarray((p,2),"u1",out,at+((w>>7)&~3)); c=Counter(map(tuple,q.tolist())); mixed=any(a!=b for a,b in c); T["mixed" if mixed else "clean"]+=1
    if lo<=i<=hi: print(i,(names[there[i]-base] if there[i]>=base else "donor")[-34:],f"w {w:x}",p,c.most_common(4))
print(T)
