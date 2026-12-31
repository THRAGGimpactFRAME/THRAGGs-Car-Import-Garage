"""bonecheck.py [car...]: parts of the newest build of each car whose bone number needs two bytes (above 255). Reads only."""
import sys,struct,json,glob,numpy as np; sys.path.insert(0,"tools/scripts"); import insideglass as G
from pathlib import Path
from collections import Counter
total=0
for c in sys.argv[1:] or sorted(Path(p).parent.name for p in glob.glob("cars/*/settings.json")):
    model=json.load(open(f"cars/{c}/settings.json",encoding="utf-8")).get("model"); B=[Path(p) for p in glob.glob(f"appdata/Local/VehicleForge/Builds/{model}-*/native") if (Path(p)/"package.json").exists()]
    if not B: continue
    d=max(B,key=lambda p:p.stat().st_mtime); names=[r["name"] for r in json.loads((d/"package.json").read_text(encoding="utf-8"))["materials"]]; found=Counter()
    for f in sorted(d.glob("*.zft")):
        data=f.read_bytes(); vs,=struct.unpack_from("<I",data,8); n=16+(vs&~15); b=data[16:n]; out=memoryview(data)[n:]; base,S=G.shaders(b,len(names)); draw=G.ptr(b,24)
        for lod in range(4):
            if not struct.unpack_from("<Q",b,draw+80+8*lod)[0]: continue
            m=G.ptr(b,G.ptr(b,G.ptr(b,draw+80+8*lod))); k=struct.unpack_from("<H",b,m+16)[0]; there=struct.unpack_from(f"<{k}H",b,G.ptr(b,m+32))
            for i in range(k):
                g=G.ptr(b,G.ptr(b,m+8)+8*i); vb=G.ptr(b,g+8); at=struct.unpack_from("<Q",b,vb+24)[0]-0x60000000; p=struct.unpack_from("<Q",b,G.ptr(b,vb+64)+312)[0]>>10; w,=struct.unpack_from("<I",out,at+32)
                if not w: continue
                o=(w>>7)&~3; after=min([(x>>7)&~3 for x in struct.unpack_from("<20I",out,at) if x and (x>>7)&~3>o] or [o+p]); 
                if after-o>=2*p and p>4: q=np.frombuffer(out,"<u2",p,at+o); found[(f.name[-8:],lod,i,(names[there[i]-base] if there[i]>=base else "donor")[-30:],tuple(sorted(set(q.tolist())))[:4],f"{w&127:x}",p)]+=1
    total+=len(found); print("==",c,d.parent.name,len(found)); [print("   ",*x) for x in found]
print("parts:",total)
