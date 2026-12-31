"""glassparts.py <build folder>...: every glass part of the finished car per detail level: name, points, tint slot (5 = tail lamps), alpha of points, middle. Reads only."""
import sys,json,struct
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent)); import insideglass as G
for d in sys.argv[1:]:
    d=Path(d)/"native"; names=[r["name"] for r in json.loads((d/"package.json").read_text(encoding="utf-8"))["materials"]]
    for f in sorted(d.glob("*.zft")):
        data=f.read_bytes(); vs,=struct.unpack_from("<I",data,8); n=16+(vs&~15); b,out=data[16:n],bytearray(data[n:]); base,S=G.shaders(b,len(names)); draw=G.ptr(b,24)
        for lod in range(4):
            q=draw+80+8*lod
            if not struct.unpack_from("<Q",b,q)[0]: continue
            m=G.ptr(b,G.ptr(b,G.ptr(b,q))); k=struct.unpack_from("<H",b,m+16)[0]; there=struct.unpack_from(f"<{k}H",b,G.ptr(b,m+32)); print("==",f.name,"lod",lod,"parts",k)
            for i,s in enumerate(there):
                if s<base or struct.unpack_from("<I",b,S[s])[0]!=0xfa9cc069: continue
                vb=G.ptr(b,G.ptr(b,G.ptr(b,m+8)+8*i)+8); at=struct.unpack_from("<Q",b,vb+24)[0]-0x60000000; size=4*struct.unpack_from("<I",b,vb+8)[0]; pts=struct.unpack_from("<Q",b,G.ptr(b,vb+64)+312)[0]>>10
                w=[struct.unpack_from("<I",out,at+4*c)[0] for c in range(16)]; a=G.channel(out,at,size,pts,1)[:,3]
                slot=(out[at+91],"fixed") if w[13]==(88//2<<8|6) else tuple(sorted(set(G.channel(out,at,size,pts,13)[:,3].tolist())))
                step=w[0]>>3&60; o=(w[0]>>7)&~3; p=np.ndarray((pts,3),"<f4",out,at+o,(step,4)) if w[0]&15 in (2,3) or step>=12 else None
                mid="" if p is None else str(np.round((p.min(0)+p.max(0))/2,2).tolist())
                print(f"  part {i:3} {names[s-base][-38:]:38} points {pts:5} slot {slot} alpha {sorted(set(a.tolist()))[:4]} w0 {w[0]:x} w13 {w[13]:x} {mid}")
