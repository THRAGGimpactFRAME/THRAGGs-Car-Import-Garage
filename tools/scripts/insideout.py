"""insideout.py <car>...: lenses and windows that are inside out. For thin glass shells: is the skin that is drawn (front side to the viewer) the outer one? Rays from behind and from the front.
Per glass part: share of the hit surface where the first drawn skin lies behind a skin that is turned away (= inside out), and mean thickness. Reads only."""
import json,struct,pathlib,numpy as np,sys
T={5121:"u1",5123:"<u2",5125:"<u4",5126:"<f4"}; K=dict(SCALAR=1,VEC2=2,VEC3=3,VEC4=4)
def hits(q,xy):   # depth and direction of every triangle over every point (small parts only)
    a,b,c=q[:,0],q[:,1],q[:,2]; d=(b[:,0]-a[:,0])*(c[:,1]-a[:,1])-(c[:,0]-a[:,0])*(b[:,1]-a[:,1]); ok=abs(d)>1e-12; a,b,c,d=a[ok],b[ok],c[ok],d[ok]; out=[]
    for p in xy:
        u=((p[0]-a[:,0])*(c[:,1]-a[:,1])-(c[:,0]-a[:,0])*(p[1]-a[:,1]))/d; v=((b[:,0]-a[:,0])*(p[1]-a[:,1])-(p[0]-a[:,0])*(b[:,1]-a[:,1]))/d; s=(u>=0)&(v>=0)&(u+v<=1)
        out.append(sorted(zip((a[s,2]+u[s]*(b[s,2]-a[s,2])+v[s]*(c[s,2]-a[s,2])).tolist(),np.sign(d[s]).tolist()),reverse=True))
    return out
for c in sys.argv[1:]:
    d=pathlib.Path(f"cars/{c}/body.glb").read_bytes(); n=struct.unpack_from("<I",d,12)[0]; g=json.loads(d[20:20+n]); B=d[28+n:]; print("==",c)
    def acc(i):
        a=g["accessors"][i]; v=g["bufferViews"][a["bufferView"]]; o=v.get("byteOffset",0)+a.get("byteOffset",0); k=K[a["type"]]; t=np.dtype(T[a["componentType"]]); s=v.get("byteStride",t.itemsize*k)
        return np.ndarray((a["count"],k),t,B,o,(s,t.itemsize)).copy()
    for nd in g["nodes"]:
        if "mesh" not in nd: continue
        for p in g["meshes"][nd["mesh"]]["primitives"]:
            m=g["materials"][p["material"]].get("name","")
            if not m.endswith(("~lt","~lf")): continue
            q=acc(p["attributes"]["POSITION"]).astype(float)[acc(p["indices"]).reshape(-1,3).astype(int)]; o=q.mean(1); front=o[:,2].mean()<0
            if front: q=q*[-1,1,-1]     # look from the front
            lo,hi=q.reshape(-1,3).min(0),q.reshape(-1,3).max(0); r=np.random.default_rng(1); H=hits(q,lo[:2]+(hi-lo)[:2]*r.random((400,2))); H=[h for h in H if len(h)>1]
            if not H: continue
            wrong=sum(1 for h in H if h[0][1]<0); gap=np.median([h[0][0]-h[1][0] for h in H]); print(f"  {nd.get('name','')[:18]:18} {m[-30:]:30} {len(q):5} tris  hit {len(H):3}  outer skin turned away {100*wrong/len(H):5.1f} %  gap {gap*1100:6.2f} cm{'   <--' if wrong>.3*len(H) else ''}")
