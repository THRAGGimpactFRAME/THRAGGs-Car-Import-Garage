"""lampbright.py <car>... : evens out the brightness of the tail lamps (and other lamps named in ALSO) in the finished body.glb. Run after lampfix.py; does nothing the second time.
Some cars use dark lamp pictures: their lamps glow, but a street light nearby drowns them out. Average red below 12 is raised to 12, the brightest spots stay at 40 or less."""
import sys,json,struct,io; from pathlib import Path
import numpy as np
from PIL import Image
ALSO={"rsq8-urus":(" daytime "," headlight ")}
WANT={"durango-170":30}                         # average wanted instead of 12: its light bar lies behind dark red glass
SKIP={"urus-coupe":[96]}                        # symbols inside the car use this one too
T={5126:"<f4",5125:"<u4",5123:"<u2",5121:"u1"}; K={"SCALAR":1,"VEC2":2,"VEC3":3,"VEC4":4}; rng=np.random.default_rng(1)
for c in sys.argv[1:]:
    path=f"cars/{c}/body.glb"; b=open(path,"rb").read(); n=struct.unpack_from("<I",b,12)[0]; j=json.loads(b[20:20+n]); rest=b[20+n:]; B=rest[8:]; A=j["accessors"]; V=j["bufferViews"]; X=j["asset"].setdefault("extras",{})
    if not X.get("lampfix"): sys.exit(c+": run lampfix.py first")
    if X.get("lampbright"): print(c,"already done"); continue
    def acc(i):
        a=A[i]; v=V[a["bufferView"]]; k=K[a["type"]]; d=np.dtype(T[a["componentType"]]); s=v.get("byteStride") or d.itemsize*k
        return np.ndarray((a["count"],k),d,B,v.get("byteOffset",0)+a.get("byteOffset",0),(s,d.itemsize)).astype(float if d.kind=="f" else int)
    got={}
    for M in j["meshes"]:
        for p in M["primitives"]:
            i=p.get("material"); m=j["materials"][i]
            if i in SKIP.get(c,()) or not m.get("emissiveFactor") or m["name"].endswith(" unlit") or not any(x in m["name"] for x in (" taillight ",*ALSO.get(c,()))): continue
            P=acc(p["attributes"]["POSITION"]); t=acc(p["indices"]).reshape(-1,3) if "indices" in p else np.arange(len(P)).reshape(-1,3); z=P[t].mean(1)[:,2]; a=np.linalg.norm(np.cross(P[t[:,1]]-P[t[:,0]],P[t[:,2]]-P[t[:,0]]),axis=1)*((z<-1.4)|(z>1.6))
            if not a.sum(): continue
            w=rng.dirichlet((1,1,1),(len(t),24)); col=np.ones((len(t),24,3))
            if m.get("emissiveTexture") and "TEXCOORD_0" in p["attributes"]:
                v=V[j["images"][j["textures"][m["emissiveTexture"]["index"]]["source"]]["bufferView"]]; o=v.get("byteOffset",0); im=np.asarray(Image.open(io.BytesIO(B[o:o+v["byteLength"]])).convert("RGB"))/255.
                u=np.einsum("tsk,tkc->tsc",w,acc(p["attributes"]["TEXCOORD_0"])[t])%1; col=im[(u[...,1]*im.shape[0]).astype(int)%im.shape[0],(u[...,0]*im.shape[1]).astype(int)%im.shape[1]]**2.2
            e=(col*m["emissiveFactor"]).max(2); r=got.setdefault(i,[[],[]]); r[0].append(e.ravel()); r[1].append(np.repeat(a/24,24))
    for i,(e,a) in got.items():
        e=np.concatenate(e); a=np.concatenate(a); g=j["materials"][i].setdefault("extensions",{}).setdefault("KHR_materials_emissive_strength",{}); s=g.get("emissiveStrength",1.); o=np.argsort(e); top=e[o][np.searchsorted(np.cumsum(a[o]),.98*a.sum())]; mean=(e*a).sum()/a.sum()
        if mean<=0: continue
        new=min(max(s,WANT.get(c,12)/mean),max(s,40/max(top,1e-6)),400.); print("%-22s %3d %-30s mean %5.2f top %5.2f strength %.3g -> %.3g"%(c,i,j["materials"][i]["name"][-30:],mean*s,top*s,s,new)); g["emissiveStrength"]=round(new,2)
    X["lampbright"]=1; s=json.dumps(j,separators=(",",":")).encode(); s+=b" "*(-len(s)%4); half=Path(path+".new"); half.write_bytes(struct.pack("<4sII",b"glTF",2,20+len(s)+len(rest))+struct.pack("<I4s",len(s),b"JSON")+s+rest); half.replace(path)
