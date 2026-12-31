"""lampcheck.py [<car>...]: rear and front lamp parts of the finished bodies: size of each kind left/right in cm2 and the color of its glow (sRGB, weighted by size)."""
import io,json,re,struct,sys
from pathlib import Path
import numpy as np
from PIL import Image
P=Path(__file__).resolve().parents[2]; T={5126:("f4",4),5123:("u2",2),5125:("u4",4),5121:("u1",1)}; C={"SCALAR":1,"VEC2":2,"VEC3":3,"VEC4":4}
def car(name,model):
    d=(P/f"cars/{name}/body.glb").read_bytes(); n=struct.unpack("<I",d[12:16])[0]; j=json.loads(d[20:20+n]); b=d[28+n:]
    row=next((r for r in (P/"plugin/modded_bodies.txt").read_text().splitlines() if r.startswith("look|"+model)),"").split("|"); roles={int(x.split(":")[0]):x.split(":")[1] for x in (row[3].split(",") if len(row)>3 else [])}
    def acc(i):
        a=j["accessors"][i]; v=j["bufferViews"][a["bufferView"]]; t,s=T[a["componentType"]]; c=C[a["type"]]; o=v.get("byteOffset",0)+a.get("byteOffset",0); st=v.get("byteStride",0) or s*c
        return np.ndarray((a["count"],c),t,b,o,(st,s))
    pics={}; out={}
    live=set(); st=list(j["scenes"][j.get("scene",0)]["nodes"])     # only meshes that a node of the car uses: the files also hold unused leftovers
    while st: i=st.pop(); st+=j["nodes"][i].get("children",[]); live.add(j["nodes"][i].get("mesh"))
    for k_,M in enumerate(j["meshes"]):
        if k_ not in live: continue
        for p in M["primitives"]:
            r=roles.get(p.get("material"),"")
            if len(r)!=3 or r[0] not in "rf" or r[2] not in "ibBtdh": continue
            V=acc(p["attributes"]["POSITION"]).astype(float); I=acc(p["indices"]).astype(int).ravel().reshape(-1,3); a=np.linalg.norm(np.cross(V[I[:,1]]-V[I[:,0]],V[I[:,2]]-V[I[:,0]]),axis=1)/2*1e4
            m=j["materials"][p["material"]]; t=m.get("emissiveTexture"); f=np.array(m.get("emissiveFactor",[1,1,1])); col=np.full((len(I),3),255.)
            if t:
                k=j["textures"][t["index"]]["source"]
                if k not in pics: v=j["bufferViews"][j["images"][k]["bufferView"]]; pics[k]=np.asarray(Image.open(io.BytesIO(b[v.get("byteOffset",0):][:v["byteLength"]])).convert("RGB")).astype(float)
                q=pics[k]; h,w=q.shape[:2]; c=acc(p["attributes"]["TEXCOORD_0"])[I].mean(1)%1; col=q[(c[:,1]*h).astype(int)%h,(c[:,0]*w).astype(int)%w]
            o=out.setdefault(r,[0,np.zeros(3),0]); o[0]+=a.sum(); o[1]+=(((col/255)**2.2*f)*a[:,None]).sum(0)
    return {r:(round(o[0]),[int(255*max(x,0)**(1/2.2)) for x in o[1]/max(o[0],1e-9)]) for r,o in out.items()}
if __name__=="__main__":
    for s in sorted((P/"cars").glob("*/settings.json")):
        n=s.parent.name; m=json.loads(s.read_text(encoding="utf-8")).get("model")
        if not m or not (s.parent/"body.glb").is_file() or sys.argv[1:] and n not in sys.argv[1:]: continue
        sys.path.insert(0,str(P/"launcher")); import steps
        for k,v in sorted(car(n,steps.model_hash(m)).items()): print(f"{n:22} {k} {v[0]:6} cm2 {v[1]}")
