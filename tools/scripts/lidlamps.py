"""lidlamps.py [car...] (compares sizes, so look-alike pieces of the body can show up too): lamp pieces of a trunk lid, hood or door that hang on a fixed lamp bone in the newest build (they would stay in the air when it opens). Reads only."""
import sys,struct,json,glob,re,numpy as np; sys.path[:0]=["tools/scripts","src/vehicle-forge/compiler"]; import insideglass as G
from pathlib import Path
def moves(c):
    model=json.load(open(f"cars/{c}/settings.json",encoding="utf-8")).get("model"); B=[Path(p) for p in glob.glob(f"appdata/Local/VehicleForge/Builds/{model}-*/native") if (Path(p)/"package.json").exists()]
    if not B or c.endswith(("-none","-panels","-test")): return None
    d=max(B,key=lambda p:p.stat().st_mtime); names=[r["name"] for r in json.loads((d/"package.json").read_text(encoding="utf-8"))["materials"]]; cfg=json.load(open(d.parent/"config.json",encoding="utf-8")); f=next(d.glob("*_hi.zft"))
    v=Path(f"cars/{c}/body.glb").read_bytes(); g=json.loads(v[20:20+struct.unpack_from("<I",v,12)[0]]); A=g["accessors"]; L=[]
    own={x["node"]:r for r,t in cfg.get("panels",{}).items() for x in t if isinstance(x,dict) and "node" in x}
    for n in g["nodes"]:
        if "mesh" in n and n.get("name") in own:
            for p in g["meshes"][n["mesh"]]["primitives"]: a=A[p["attributes"]["POSITION"]]; L.append((own[n["name"]],n["name"],g["materials"][p["material"]].get("name",""),np.array(a["min"]),np.array(a["max"])))
    data=f.read_bytes(); vs,=struct.unpack_from("<I",data,8); n=16+(vs&~15); b=data[16:n]; out=memoryview(data)[n:]; base,S=G.shaders(b,len(names)); m=G.ptr(b,G.ptr(b,G.ptr(b,G.ptr(b,24)+80))); k=struct.unpack_from("<H",b,m+16)[0]; there=struct.unpack_from(f"<{k}H",b,G.ptr(b,m+32)); bb=G.ptr(b,m+24)
    J=[]
    for i in range(k):
        q=G.ptr(b,G.ptr(b,m+8)+8*i); vb=G.ptr(b,q+8); at=struct.unpack_from("<Q",b,vb+24)[0]-0x60000000; p=struct.unpack_from("<Q",b,G.ptr(b,vb+64)+312)[0]>>10; w,=struct.unpack_from("<I",out,at+32); o=(w>>7)&~3
        after=min([(x>>7)&~3 for x in struct.unpack_from("<20I",out,at) if x and (x>>7)&~3>o] or [o+p]); J.append(int(np.frombuffer(out,"<u2" if after-o>=2*p and p>4 else "u1",1,at+o)[0]))
    # one straight line per axis from the model's axes to the car's: from the parts of the panels themselves
    panel={r:max(set(js),key=js.count) for r,js in {r:[J[i] for i in t] for r,t in json.load(open(d/"package.json",encoding="utf-8"))["panelSections"][f.name].items()}.items()}; res=[]
    size=lambda lo,hi:np.sort(hi-lo)
    for i in range(k):
        s=there[i]
        if s<base or J[i] in (0,*panel.values()): continue
        box=np.array(struct.unpack_from("<8f",b,bb+32*(i+1))); e=np.array([box[4]-box[0],box[6]-box[2],box[5]-box[1]])
        for r,node,mat,lo,hi in L:
            if mat==names[s-base] and re.search("light|lamp|indicator|brake|revers",node) and np.sign(lo[0]+hi[0])==np.sign(box[0]+box[4]) and np.all(abs((hi-lo)/np.maximum(e,1e-4)-(hi[0]-lo[0])/max(e[0],1e-4))<.25*(hi[0]-lo[0])/max(e[0],1e-4)+.12): res.append((r,node,mat[-22:],J[i])); break
    return res
if __name__=="__main__":
    for c in sys.argv[1:] or sorted(Path(p).parent.name for p in glob.glob("cars/*/settings.json")):
        r=moves(c)
        if r is not None: print(f"{c:20} {len(r):2}",sorted({(x[1],x[3]) for x in r}))
