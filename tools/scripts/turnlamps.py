"""Which lamps blink orange in front. The plugin takes a body's own turn signals ("i"), else the daytime lamps ("d"), else the headlights ("h"). On some
models these can hardly be seen from the front (Durango: only small ones on the sides of the bumper; Challenger: a tiny lamp inside the headlight).
pick(body.glb) answers the letter of a better lamp ("d", or "o": all other front lamps), or "": it measures how much of each kind of lamp shows from
straight ahead, for each side, and leaves out what stands behind a solid part (the Durango's own signals are inside its bumper).
turnlamps.py <car>...: prints the numbers."""
import json,struct,re,sys
import numpy as np
from pathlib import Path
T={5126:"<f4",5125:"<u4",5123:"<u2",5121:"u1"}; K={"SCALAR":1,"VEC2":2,"VEC3":3,"VEC4":4}
WEAK,ENOUGH=10,35                                              # cm2 seen from ahead, on the weaker side: less than WEAK is hardly seen (Jetta 12 and Cherokee 13 are fine); a better lamp has ENOUGH
TAG=re.compile(r"~f([lr])"); WORD=(("i",r"indicator"),("d",r"daytime"),("h",r"headlight"))
def letter(name):
    t=TAG.search(name); return (t[1],next((k for k,w in WORD if re.search(w,name,re.I)),"o")) if t else None
CLEAR=re.compile(r"glass|badge|decal|emissive",re.I)           # nothing that hides a lamp
def seen(path):
    """{letter: [left, right]} in cm2 seen from ahead"""
    b=np.memmap(path,np.uint8,'r'); n,=struct.unpack_from("<I",bytes(b[:20]),12); d=json.loads(bytes(b[20:20+n])); raw=b[28+n:]; out={}
    def acc(i):
        a=d["accessors"][i]; v=d["bufferViews"][a["bufferView"]]; k=K[a["type"]]; t=np.dtype(T[a["componentType"]]); s=v.get("byteStride") or t.itemsize*k; return np.ndarray((a["count"],k),t,raw,v.get("byteOffset",0)+a.get("byteOffset",0),(s,t.itemsize))
    par={c:i for i,x in enumerate(d["nodes"]) for c in x.get("children",[])}
    def world(i):
        M=np.eye(4)
        while i is not None:
            x=d["nodes"][i]; L=np.eye(4)
            if "matrix" in x: L=np.array(x["matrix"],float).reshape(4,4).T
            else:
                X,Y,Z,W=x.get("rotation",[0,0,0,1]); L[:3,:3]=np.array([[1-2*(Y*Y+Z*Z),2*(X*Y-Z*W),2*(X*Z+Y*W)],[2*(X*Y+Z*W),1-2*(X*X+Z*Z),2*(Y*Z-X*W)],[2*(X*Z-Y*W),2*(Y*Z+X*W),1-2*(X*X+Y*Y)]])*np.array(x.get("scale",[1,1,1])); L[:3,3]=x.get("translation",[0,0,0])
            M=L@M; i=par.get(i)
        return M
    solid=[]; lamps=[]
    for i,x in enumerate(d["nodes"]):
        if "mesh" not in x or re.search(r"wheel|hub",x.get("name",""),re.I): continue
        M=None
        for p in d["meshes"][x["mesh"]]["primitives"]:
            m=d["materials"][p["material"]] if "material" in p else {"name":""}; t=letter(m["name"])
            if not t and (m.get("alphaMode")=="BLEND" or CLEAR.search(m["name"])): continue
            M=world(i) if M is None else M; v=acc(p["attributes"]["POSITION"]).astype(float)@M[:3,:3].T+M[:3,3]; I=(acc(p["indices"]).ravel() if "indices" in p else np.arange(len(v))).astype(int).reshape(-1,3); q=v[I]
            z=-np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0])[:,2]/2*10000*np.sign(np.linalg.det(M[:3,:3])); keep=z>1e-5   # the front of a body.glb looks to -z; cm2 seen from ahead
            (lamps.append((t,q[keep],z[keep])) if t else solid.append(q[keep]))
    S=np.concatenate(solid) if solid else np.zeros((0,3,3)); S=S[S[:,:,2].min(1)<0]; A=S[:,0,:2]; B0=S[:,1,:2]-A; C0=S[:,2,:2]-A; D0=B0[:,0]*C0[:,1]-B0[:,1]*C0[:,0]; box=S[:,:,:2].min(1),S[:,:,:2].max(1); rng=np.random.default_rng(1)
    for (side,k),q,z in lamps:
        out.setdefault(k,[0.,0.])
        if not len(q): continue
        lo,hi=q[:,:,:2].min((0,1)),q[:,:,:2].max((0,1)); near=((box[1]>=lo)&(box[0]<=hi)).all(1); A,B,C,D,Z=S[near,0,:2],B0[near],C0[near],D0[near],S[near,:,2]
        pickd=rng.choice(len(q),min(40,len(q)*4),p=z/z.sum()); free=0
        for j in pickd:
            r=rng.random(2); r=1-r if r.sum()>1 else r; o=q[j,0]+r[0]*(q[j,1]-q[j,0])+r[1]*(q[j,2]-q[j,0]); w=o[:2]-A
            u=(w[:,0]*C[:,1]-w[:,1]*C[:,0])/D; h=(B[:,0]*w[:,1]-B[:,1]*w[:,0])/D; hit=(u>=0)&(h>=0)&(u+h<=1); free+=not (Z[hit,0]+u[hit]*(Z[hit,1]-Z[hit,0])+h[hit]*(Z[hit,2]-Z[hit,0])<o[2]-.002).any()
        out.setdefault(k,[0.,0.])["lr".index(side)]+=float(z.sum()*free/len(pickd))
    return out
def pick(path):
    try: a={k:min(v) for k,v in seen(path).items() if min(v)>=0}
    except Exception: return ""
    now=next((k for k in "idh" if k in a),"")
    return "" if now in ("","h") or a[now]>=WEAK else next((k for k in "do" if k!=now and a.get(k,0)>=ENOUGH),"")
def add(look,path):
    """a "look" line with the better lamp at its end: |turn:<letter>"""
    k=pick(path) if Path(path).is_file() else ""; return look.split("|turn:")[0]+(f"|turn:{k}" if k else "")
if __name__=="__main__":
    P=Path(__file__).resolve().parents[2]
    for c in sys.argv[1:]: f=P/"cars"/c/"body.glb"; print(f"{c:22} {pick(f) or '-'}  "+"  ".join(f"{k}: {a:.0f} {b:.0f}" for k,(a,b) in sorted(seen(f).items())))
