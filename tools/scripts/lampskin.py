"""lampskin.py <car>...: "inner side" skins (closeholes.py makes them) that lie just outside a lamp instead of inside it; the lamp then shines only weakly. Prints share of each lamp that is covered within 2 mm.
lampskin.py fix <car>: takes those triangles out of cars/<car>/body.glb (made anew, put in place of the old one)."""
import json,struct,sys,os,re
import numpy as np
from pathlib import Path
P=Path(__file__).resolve().parents[2]; T={5126:"<f4",5125:"<u4",5123:"<u2",5121:"u1"}; K={"SCALAR":1,"VEC2":2,"VEC3":3,"VEC4":4}
fix=sys.argv[1]=="fix"
for car in sys.argv[1+fix:]:
    f=P/"cars"/car/"body.glb"; b=bytearray(f.read_bytes()) if fix else np.memmap(f,np.uint8,"r"); n,=struct.unpack_from("<I",bytes(b[:20]),12); d=json.loads(bytes(b[20:20+n])); base=28+n
    def acc(i):
        a=d["accessors"][i]; v=d["bufferViews"][a["bufferView"]]; k=K[a["type"]]; t=np.dtype(T[a["componentType"]]); return np.ndarray((a["count"],k),t,b,base+v.get("byteOffset",0)+a.get("byteOffset",0),(v.get("byteStride") or t.itemsize*k,t.itemsize))
    lamps=[]; skins=[]
    for x in d["nodes"]:
        if "mesh" not in x: continue
        for p in d["meshes"][x["mesh"]]["primitives"]:
            name=d["materials"][p["material"]]["name"] if "material" in p else ""
            if "lightsemissive" in name and re.search(r"~[fr][lrc]\w?$",name): lamps.append((name,x.get("name"),p))
            elif "inner side" in name: skins.append(p)
    def tri(p): v=acc(p["attributes"]["POSITION"]).astype(float); I=acc(p["indices"]).ravel().astype(int).reshape(-1,3); return v[I]
    S=[tri(p) for p in skins]; gone=[np.zeros(len(s),bool) for s in S]; out=[]
    def normal(q): c=np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0]); a=np.linalg.norm(c,axis=1); return c/np.maximum(a,1e-12)[:,None],a/2
    N=[normal(s) for s in S]
    for name,node,p in lamps:
        q=tri(p); m,a=normal(q); c=q.mean(1); lo,hi=q.min((0,1))-.003,q.max((0,1))+.003; cov=0.
        for k,s in enumerate(S):
            near=np.flatnonzero(((s.max(1)>=lo)&(s.min(1)<=hi)).all(1)&(N[k][1]>1e-9))
            if not len(near): continue
            sc=s[near].mean(1); sn=N[k][0][near]
            e,h=q[:,1]-q[:,0],q[:,2]-q[:,0]; ee,eh,hh=(e*e).sum(1),(e*h).sum(1),(h*h).sum(1); D=ee*hh-eh*eh; D[D<1e-18]=1e18
            for i in range(0,len(near),1500):
                g=slice(i,i+1500); w=sc[g][:,None]-q[None,:,0]; we,wh=(w*e).sum(2),(w*h).sum(2); u,v=(hh*we-eh*wh)/D,(ee*wh-eh*we)/D; off=(w*m).sum(2)
                close=((u>=-.02)&(v>=-.02)&(u+v<=1.02)&(off>.0002)&(off<.002)&((sn[g]@m.T)<-.9)).any(1)   # over the lamp, turned over, on its outer side
                gone[k][near[g][close]]=True; cov+=float(N[k][1][near[g][close]].sum())
        if cov>.05*a.sum(): out.append(f"{name[-24:]} in {node}: {100*cov/a.sum():.0f}%")
    print(f"{car:22}",", ".join(out) or "free")
    if not fix: continue
    cut=0; users={}
    for m in d["meshes"]:
        for p in m["primitives"]:
            if "indices" in p: users[p["indices"]]=users.get(p["indices"],0)+1
    for m in d["meshes"]:
        keep=[]
        for p in m["primitives"]:
            k=next((i for i,x in enumerate(skins) if x is p),None); name=d["materials"][p["material"]]["name"] if "material" in p else ""
            if k is not None or "badge" in name:               # badges: reverse_cover.py empties triangles there
                I=acc(p["indices"]); t=I[:,0].reshape(-1,3).copy(); bad=(t[:,0]==t[:,1])&(t[:,1]==t[:,2])
                if k is not None: bad|=gone[k]
                if bad.any():
                    cut+=int(bad.sum()); t=t[~bad]
                    if not len(t): continue                    # nothing left of it
                    a=d["accessors"][p["indices"]]
                    if users[p["indices"]]>1: raise SystemExit("shared triangle list")
                    I[:t.size,0]=t.ravel(); a["count"]=int(t.size); a.pop("min",None); a.pop("max",None)
            keep.append(p)
        m["primitives"]=keep
    if cut:
        if any(not m["primitives"] for m in d["meshes"]):      # a mesh must keep something: its nodes lose it
            empty={i for i,m in enumerate(d["meshes"]) if not m["primitives"]}; new={}; left=[]
            for i,m in enumerate(d["meshes"]):
                if i not in empty: new[i]=len(left); left.append(m)
            for x in d["nodes"]:
                if "mesh" in x:
                    if x["mesh"] in empty: del x["mesh"]
                    else: x["mesh"]=new[x["mesh"]]
            d["meshes"]=left
        j=json.dumps(d,separators=(",",":")).encode(); j+=b" "*(-len(j)%4); rest=bytes(b[20+n:]); t=f.with_name("body.new")
        t.write_bytes(struct.pack("<4sII",b"glTF",2,20+len(j)+len(rest))+struct.pack("<I4s",len(j),b"JSON")+j+rest); os.replace(t,f)
    print("   ",cut,"triangles out")
