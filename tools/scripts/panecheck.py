"""panecheck.py [car...]: which part each breakable window of the newest build points to: must be the glass of that door in every file and detail level. Reads only."""
import sys,json,struct,glob,os
from pathlib import Path
sys.path[:0]=[str(Path(__file__).resolve().parent),"src/vehicle-forge/compiler"]; import insideglass as G, vehicle_glass as W
cars=sys.argv[1:] or sorted(Path(p).parent.name for p in glob.glob("cars/*/settings.json")); bad=0
for c in cars:
    model=json.load(open(f"cars/{c}/settings.json",encoding="utf-8")).get("model"); B=[Path(p) for p in glob.glob(f"appdata/Local/VehicleForge/Builds/{model}-*/native") if (Path(p)/"package.json").exists()]
    if not B: continue
    d=max(B,key=lambda p:p.stat().st_mtime); names=[r["name"] for r in json.loads((d/"package.json").read_text(encoding="utf-8"))["materials"]]; print("==",c,d.parent.name)
    for f in sorted(d.glob("*.zft")):
        data=f.read_bytes(); vs,=struct.unpack_from("<I",data,8); b=data[16:16+(vs&~15)]; base,S=G.shaders(b,len(names)); w=W.read_windows(b); draw=G.ptr(b,24)
        for lod in range(4):
            q=draw+80+8*lod
            if not struct.unpack_from("<Q",b,q)[0]: continue
            m=G.ptr(b,G.ptr(b,G.ptr(b,q))); k=struct.unpack_from("<H",b,m+16)[0]; there=struct.unpack_from(f"<{k}H",b,G.ptr(b,m+32)); bb=G.ptr(b,m+24); t=[]
            for child,r in sorted(w.items()):
                s=W.geometry_slot(r); n="none"
                if s<k: x=there[s]; box=struct.unpack_from("<8f",b,bb+32*(s+1)); n=(names[x-base] if x>=base else "donor")[-22:]+" box x %.2f..%.2f y %.2f..%.2f z %.2f..%.2f"%(box[0],box[4],box[1],box[5],box[2],box[6])
                ok=s<k and ("~wf" in n or "~wr" in n or "glass" in n) and ((box[5]-box[1])**2+(box[6]-box[2])**2)**.5>.4; bad+=not ok; t.append(f"{W.WINDOW_BONES[child]} -> {s} {n}{'' if ok else '  <-- WRONG'}")
            print("  ",f.name[-8:],lod,k,"|"," | ".join(t))
print("wrong:",bad)
