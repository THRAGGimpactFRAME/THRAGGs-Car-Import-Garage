"""lampauto.py <car>... [look] : for cars whose lamps nobody sorted by hand (launcher). Run after lampfix.py, before lampbright.py; does nothing the second time.
1. Light spots (where beams and flares start) that lie outside the lamps move into them.
2. A car whose front (or tail) lamps would stay dark gets a glowing strip: the lamp surface that looks most like one. look = only print."""
import sys,json,struct,io,re; from pathlib import Path
import numpy as np
from PIL import Image
T={5126:"<f4",5125:"<u4",5123:"<u2",5121:"u1"}; K={"SCALAR":1,"VEC2":2,"VEC3":3,"VEC4":4}; OFF=re.compile(r" (indicator|brakelight|reverse) \d+")
class Car:
    def __init__(self,path):
        self.path=path; b=open(path,"rb").read(); n=struct.unpack_from("<I",b,12)[0]; self.j=json.loads(b[20:20+n]); self.rest=b[20+n:]; self.B=self.rest[8:]; self.pics={}
    def acc(self,i):
        a=self.j["accessors"][i]; v=self.j["bufferViews"][a["bufferView"]]; k=K[a["type"]]; d=np.dtype(T[a["componentType"]]); s=v.get("byteStride") or d.itemsize*k
        return np.ndarray((a["count"],k),d,self.B,v.get("byteOffset",0)+a.get("byteOffset",0),(s,d.itemsize)).astype(float if d.kind=="f" else int)
    def picture(self,t):
        if t not in self.pics: v=self.j["bufferViews"][self.j["images"][self.j["textures"][t]["source"]]["bufferView"]]; o=v.get("byteOffset",0); self.pics[t]=np.asarray(Image.open(io.BytesIO(self.B[o:o+v["byteLength"]])).convert("RGB"))/255.
        return self.pics[t]
    def save(self): s=json.dumps(self.j,separators=(",",":")).encode(); s+=b" "*(-len(s)%4); half=Path(self.path+".new"); half.write_bytes(struct.pack("<4sII",b"glTF",2,20+len(s)+len(self.rest))+struct.pack("<I4s",len(s),b"JSON")+s+self.rest); half.replace(self.path)
def lamps(car):
    """every glowing surface at the front and the back: material -> end -> [area left, area right, mean light, top light, middles, areas]"""
    rng=np.random.default_rng(1); j=car.j; got={}
    for M in j["meshes"]:
        for p in M["primitives"]:
            i=p.get("material"); m=j["materials"][i] if i is not None else {}
            if not m.get("emissiveFactor") or max(m["emissiveFactor"])<=0: continue
            P=car.acc(p["attributes"]["POSITION"]); t=car.acc(p["indices"]).reshape(-1,3) if "indices" in p else np.arange(len(P)).reshape(-1,3); q=P[t].mean(1); a=np.linalg.norm(np.cross(P[t[:,1]]-P[t[:,0]],P[t[:,2]]-P[t[:,0]]),axis=1)/2
            s=m.get("extensions",{}).get("KHR_materials_emissive_strength",{}).get("emissiveStrength",1.); col=np.ones((len(t),12,3))
            if m.get("emissiveTexture") and "TEXCOORD_0" in p["attributes"]:
                im=car.picture(m["emissiveTexture"]["index"]); u=np.einsum("tsk,tkc->tsc",rng.dirichlet((1,1,1),(len(t),12)),car.acc(p["attributes"]["TEXCOORD_0"])[t])%1; col=im[(u[...,1]*im.shape[0]).astype(int)%im.shape[0],(u[...,0]*im.shape[1]).astype(int)%im.shape[1]]**2.2
            e=(col*m["emissiveFactor"]).max(2)*s
            for end,on in (("front",q[:,2]<-1.35),("rear",q[:,2]>1.45)):
                on=on&(np.abs(q[:,0])>.3)
                if on.any(): r=got.setdefault(i,{}).setdefault(end,[[],[],[]]); r[0].append(q[on]); r[1].append(a[on]); r[2].append(e[on].mean(1))
    return {i:{end:tuple(np.concatenate(x) for x in r) for end,r in d.items()} for i,d in got.items()}
def show(name,car):
    for i,d in sorted(lamps(car).items()):
        for end,(q,a,e) in d.items(): l,r=a[q[:,0]<0].sum(),a[q[:,0]>0].sum(); print(f"{name:18s} {end:5s} {i:3d} {car.j['materials'][i]['name'][-34:]:34s} L {l*1e4:7.1f} R {r*1e4:7.1f} cm2  light {(a*e).sum()/a.sum():7.2f}  power {(a*e).sum()*1e4:8.1f}  x {np.abs(q[:,0]).min():.2f}..{np.abs(q[:,0]).max():.2f} y {q[:,1].min():.2f}..{q[:,1].max():.2f} z {q[:,2].min():.2f}..{q[:,2].max():.2f}")
RT=re.compile(r"script_rt|dials|\bdrl|daylight|day_?run",re.I)   # old game: a strip in the lamp that borrows the glow of the dashboard, so that it is on while somebody drives
SPOT=re.compile(r"(head|tail|brake|reversing)light_([lr])$|indicator_([lr])([fr])$",re.I)
CHOSEN={"front":" launcher light daytime ","rear":" launcher light taillight "}        # materials of the lights that the player picked by hand (launcher/edits.py)
def by_hand(car,end): return "light_"+end in (car.j["asset"].get("extras",{}).get("select") or {}).get("manual",())
def strip(car,say):
    if by_hand(car,"front"): return
    j=car.j; mats=j["materials"]; L=lamps(car)
    if any("front" in d and "daytime" in mats[i]["name"] and "launcher" not in mats[i]["name"] for i,d in L.items()): return      # a part the player made glow ("launcher") is no reason to leave the real lamps dark
    for i,d in L.items():
        if "front" not in d or not RT.search(mats[i]["name"]): continue
        q,a,_=d["front"]; l,r=a[q[:,0]<0].sum()*1e4,a[q[:,0]>0].sum()*1e4
        if not (8<l<400 and 8<r<400 and .5<l/r<2): continue
        m=json.loads(json.dumps(mats[i])); m["name"]+=" daytime 900"; m["emissiveFactor"]=[1.,1.,1.]; m.pop("emissiveTexture",None); b=m.setdefault("pbrMetallicRoughness",{}); b.pop("baseColorTexture",None); b["baseColorFactor"]=[1.,1.,1.,1.]
        m.setdefault("extensions",{})["KHR_materials_emissive_strength"]={"emissiveStrength":20}; mats.append(m); n=0
        for M in j["meshes"]:
            for p in M["primitives"]:
                if p.get("material")==i and j["accessors"][p["attributes"]["POSITION"]]["max"][2]<-1.3: p["material"]=len(mats)-1; n+=1
        if n: say(f"daytime light: {mats[i]['name']} ({l:.0f} cm2 on each side)")
        else: mats.pop()
def spots(car,say,near=.04):
    mats=car.j["materials"]; box={}
    for i,d in lamps(car).items():
        for end,(q,a,e) in d.items():
            name=mats[i]["name"]; red=max(mats[i]["emissiveFactor"][1:])<.3*mats[i]["emissiveFactor"][0]
            if end=="front" and not (re.search("headlight|daytime",name) or (a*e).sum()*1e4>300) or end=="rear" and not (re.search("taillight|brakelight",name) or red): continue
            if by_hand(car,end) and CHOSEN[end] not in name+" ": continue        # beams start at the chosen lights
            for s in (-1,1):
                on=q[:,0]*s>0
                if on.any(): r=box.setdefault((end,s),[[],[]]); r[0].append(q[on]); r[1].append(a[on])
    for x in car.j["nodes"]:
        k=SPOT.search(x.get("name","")); at=(x.get("extras") or {}).get("pivot")
        if not k or at is None: continue
        if (k[4] or "").lower()=="f": continue                # often in the mirrors, on purpose
        end="front" if (k[1] or "").lower()=="head" or (k[4] or "").lower()=="f" else "rear"; b=box.get((end,-1 if (k[2] or k[3]).lower()=="l" else 1))
        if not b: continue
        q=np.concatenate(b[0]); a=np.concatenate(b[1]); lo,hi=q.min(0),q.max(0); at=np.array(at)
        if ((at>lo-near)&(at<hi+near)).all(): continue
        new=(q*a[:,None]).sum(0)/a.sum(); new=q[np.linalg.norm(q-new,axis=1).argmin()].copy()
        if end=="front": new[2]=q[np.abs(q[:,0]-new[0])<.08,2].min()-.05   # just before the lamp: from inside, the beam burns a white star onto the rim of the lamp
        say(f"{x['name']} {np.round(at,2).tolist()} -> {np.round(new,2).tolist()}"); x["extras"]["pivot"]=[float(v) for v in new]
def run(folder,say=print,look=False):
    car=Car(f"{folder}/body.glb"); X=car.j["asset"].setdefault("extras",{})
    if X.get("lampauto"): return say("lamps already checked")
    strip(car,say); spots(car,say)
    if not look: X["lampauto"]=1; car.save()
if __name__=="__main__":
    a=[c for c in sys.argv[1:] if c not in ("look","list")]
    for c in a:
        if "list" in sys.argv: show(c,Car(f"cars/{c}/body.glb"))
        else: run(f"cars/{c}",lambda s: print(f"{c:20s} {s}"),"look" in sys.argv)
