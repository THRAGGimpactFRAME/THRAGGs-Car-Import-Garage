"""lampfix.py <car>... : which lamps glow, in the finished body.glb. Run after bodyonly.py / livery.py / hoodpaint.py; does nothing the second time.
The game lights these surfaces whenever the engine runs, so turn signals, brake and reverse lights would always be on. They are:
  removed, when they lie exactly on another surface (a layer of the old game that was only visible while lit; here it hides the lamp below), or
  dimmed to nothing (strength .001, not 0: with 0 the tool no longer treats them as lamps and the light positions move).
Head, day and tail lamps keep glowing, unless the player picked the lights of that end by hand (launcher/edits.py): then only those glow, and all others
at that end are dimmed the same way (lightglass.darken, their materials end in " unlit"). Many cars reuse the name of one material for other parts, so special cases are listed by number."""
import sys,json,struct,io,re,copy; from pathlib import Path
import numpy as np
from PIL import Image
DROP={"m5-cs":[74,75,76]}                       # head-up display: see-through in the old game, would be solid here
DARK={"m5-cs":[54,57]}                          # screen behind the wheel that the old game filled with a live picture: a solid red plate at night here
DIM={"charger-redeye":[9]}                      # second copy of the front turn signal
STRIP={"m5-cs":(98,[1.,.72,.06],True),"m2-g87":(45,[1.,1.,1.],False),"m240i":(19,[1.,1.,1.],False)}   # its front part is the daytime light: material, color, keep the picture
ROLE=re.compile(r" (indicator|brakelight|reverse) \d+$"); T={5126:"<f4",5125:"<u4",5123:"<u2",5121:"u1"}; K={"SCALAR":1,"VEC2":2,"VEC3":3,"VEC4":4}
for c in sys.argv[1:]:
    path=f"cars/{c}/body.glb"; b=open(path,"rb").read(); n=struct.unpack_from("<I",b,12)[0]; j=json.loads(b[20:20+n]); rest=b[20+n:]; B=rest[8:]; A=j["accessors"]; V=j["bufferViews"]; mats=j["materials"]
    if j["asset"].get("extras",{}).get("lampfix"): print(c,"already done"); continue
    def acc(i):
        a=A[i]; v=V[a["bufferView"]]; k=K[a["type"]]; d=np.dtype(T[a["componentType"]]); s=v.get("byteStride") or d.itemsize*k
        return np.ndarray((a["count"],k),d,B,v.get("byteOffset",0)+a.get("byteOffset",0),(s,d.itemsize)).astype(float if d.kind=="f" else int)
    def tris(p): return acc(p["indices"]).reshape(-1,3) if "indices" in p else np.arange(A[p["attributes"]["POSITION"]]["count"]).reshape(-1,3)
    mem={}
    def middle(p):
        if id(p) not in mem: mem[id(p)]=acc(p["attributes"]["POSITION"])[tris(p)].mean(1)
        return mem[id(p)]
    def seen(p,m):   # how solid the picture is where this part uses it
        if not m.get("emissiveTexture") or "TEXCOORD_0" not in p["attributes"]: return 255
        v=V[j["images"][j["textures"][m["emissiveTexture"]["index"]]["source"]]["bufferView"]]; o=v.get("byteOffset",0); im=np.asarray(Image.open(io.BytesIO(B[o:o+v["byteLength"]])).convert("RGBA"))
        w=acc(p["attributes"]["TEXCOORD_0"])[tris(p)].mean(1)%1; return im[(w[:,1]*im.shape[0]).astype(int)%im.shape[0],(w[:,0]*im.shape[1]).astype(int)%im.shape[1],3].mean()
    glow=lambda m,x: m.setdefault("extensions",{}).setdefault("KHR_materials_emissive_strength",{}).update(emissiveStrength=x)
    count=dict(strip=0,removed=0,dimmed=0); every=[p for M in j["meshes"] for p in M["primitives"]]
    if c in STRIP:
        i,color,picture=STRIP[c]; m=copy.deepcopy(mats[i]); m["name"]=re.sub(r" indicator \d+$","",m["name"])+" daytime 900"; m["emissiveFactor"]=color; m["pbrMetallicRoughness"]["baseColorFactor"]=[*color,1.]; glow(m,20)
        if not picture: m.pop("emissiveTexture",None); m["pbrMetallicRoughness"].pop("baseColorTexture",None)
        mats.append(m)
        for p in every:
            if p.get("material")==i and A[p["attributes"]["POSITION"]]["max"][2]<-1.5: p["material"]=len(mats)-1; count["strip"]+=1
        glow(mats[i],.001)
    signal={i for i,m in enumerate(mats) if ROLE.search(m["name"])}; soft=signal|{i for i,m in enumerate(mats) if m.get("alphaMode")=="BLEND"}; gone=set(DROP.get(c,[])); out=set()
    solid=[(A[p["attributes"]["POSITION"]],p) for p in every if p.get("material") not in soft|gone]
    for p in every:
        i=p.get("material")
        if i in gone: out.add(id(p))
        if i not in signal: continue
        q=middle(p); lo,hi=q.min(0)-.02,q.max(0)+.02; N=[middle(x) for a,x in solid if all(a["max"][k]>=lo[k] and a["min"][k]<=hi[k] for k in range(3))]; on=0
        if N:
            N=np.concatenate(N); N=N[((N>lo)&(N<hi)).all(1)]
            if len(N): on=np.mean([np.abs(N-t).max(1).min()<.004 for t in q[:600]])
        if on>=.8 or ("alpha" in mats[i]["name"] and seen(p,mats[i])<30): out.add(id(p))
    for i in signal|set(DIM.get(c,[])): glow(mats[i],.001); count["dimmed"]+=1
    for i in DARK.get(c,[]): glow(mats[i],0); mats[i].setdefault("pbrMetallicRoughness",{})["baseColorFactor"]=[.01,.01,.01,1.]
    for k,M in enumerate(j["meshes"]):
        keep=[p for p in M["primitives"] if id(p) not in out]; count["removed"]+=len(M["primitives"])-len(keep)
        if keep: M["primitives"]=keep
        else:
            for x in j["nodes"]:
                if x.get("mesh")==k: x.pop("mesh")
    j["asset"].setdefault("extras",{})["lampfix"]=1
    s=json.dumps(j,separators=(",",":")).encode(); s+=b" "*(-len(s)%4); half=Path(path+".new"); half.write_bytes(struct.pack("<4sII",b"glTF",2,20+len(s)+len(rest))+struct.pack("<I4s",len(s),b"JSON")+s+rest); half.replace(path); print(c,count)
    ends=[e for e,k in (("f","light_front"),("r","light_rear")) if k in (j["asset"].get("extras",{}).get("select") or {}).get("manual",())]
    if ends: import lightglass; print(c,"lights chosen by hand, others dimmed (triangles):",lightglass.darken(path,ends))
