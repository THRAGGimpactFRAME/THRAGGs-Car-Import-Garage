"""lensbones.py [car...]: glass parts of the newest build of each car (_hi) and the bone they hang on. 0 body, 17 trunk, 2/.. doors; a lens on any other bone is not drawn by the game. Reads only."""
import sys,struct,json,glob,numpy as np; sys.path.insert(0,"tools/scripts"); import insideglass as G
from pathlib import Path
for c in sys.argv[1:] or sorted(Path(p).parent.name for p in glob.glob("cars/*/settings.json")):
    model=json.load(open(f"cars/{c}/settings.json",encoding="utf-8")).get("model"); B=[Path(p) for p in glob.glob(f"appdata/Local/VehicleForge/Builds/{model}-*/native") if (Path(p)/"package.json").exists()]
    if not B: continue
    d=max(B,key=lambda p:p.stat().st_mtime); names=[r["name"] for r in json.loads((d/"package.json").read_text(encoding="utf-8"))["materials"]]; f=next(d.glob("*_hi.zft")); t=[]
    data=f.read_bytes(); vs,=struct.unpack_from("<I",data,8); n=16+(vs&~15); b=data[16:n]; out=memoryview(data)[n:]; base,S=G.shaders(b,len(names)); m=G.ptr(b,G.ptr(b,G.ptr(b,G.ptr(b,24)+80))); k=struct.unpack_from("<H",b,m+16)[0]; there=struct.unpack_from(f"<{k}H",b,G.ptr(b,m+32))
    for i in range(k):
        s=there[i]
        if s<base or not names[s-base].endswith(("~lt","~lf")): continue
        g=G.ptr(b,G.ptr(b,m+8)+8*i); vb=G.ptr(b,g+8); at=struct.unpack_from("<Q",b,vb+24)[0]-0x60000000; p=struct.unpack_from("<Q",b,G.ptr(b,vb+64)+312)[0]>>10; w,=struct.unpack_from("<I",out,at+32); o=(w>>7)&~3
        after=min([(x>>7)&~3 for x in struct.unpack_from("<20I",out,at) if x and (x>>7)&~3>o] or [o+p]); bone=int(np.frombuffer(out,"<u2" if after-o>=2*p and p>4 else "u1",1,at+o)[0]); t.append((i,names[s-base][-3:],bone))
    print(f"{c:20}",sorted({(x[1],x[2]) for x in t}))
