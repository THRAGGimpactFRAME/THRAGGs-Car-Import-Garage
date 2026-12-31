"""glassnormals.py <car>...: per window and lamp cover of cars/<car>/body.glb: share of the outward surface whose point normals agree with the face (100 % = fine). Reads only."""
import json,struct,pathlib,numpy as np,sys
T={5121:"u1",5123:"<u2",5125:"<u4",5126:"<f4"}; K=dict(SCALAR=1,VEC2=2,VEC3=3,VEC4=4)
for c in sys.argv[1:]:
    d=pathlib.Path(f"cars/{c}/body.glb").read_bytes(); n=struct.unpack_from("<I",d,12)[0]; g=json.loads(d[20:20+n]); B=d[28+n:]; print("==",c)
    def acc(i):
        a=g["accessors"][i]; v=g["bufferViews"][a["bufferView"]]; o=v.get("byteOffset",0)+a.get("byteOffset",0); k=K[a["type"]]; t=np.dtype(T[a["componentType"]]); s=v.get("byteStride",t.itemsize*k)
        return np.ndarray((a["count"],k),t,B,o,(s,t.itemsize)).copy()
    for nd in g["nodes"]:
        if "mesh" not in nd: continue
        for p in g["meshes"][nd["mesh"]]["primitives"]:
            m=g["materials"][p["material"]].get("name","")
            if not m.endswith(("~lt","~lf","~wf","~wr")): continue
            P=acc(p["attributes"]["POSITION"]).astype(float); V=acc(p["attributes"]["NORMAL"]).astype(float); F=acc(p["indices"]).reshape(-1,3).astype(int); q=P[F]; N=np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0]); a=np.linalg.norm(N,axis=1)/2; s=np.einsum("ij,ij->i",N,V[F].mean(1)); L=np.linalg.norm(V,axis=1)
            good=100*a[s>0].sum()/max(a.sum(),1e-12); print(f"  {nd.get('name','')[:20]:20} {m[-30:]:30} {len(F):5} tris {a.sum()*1e4:8.1f} cm2  agree {good:5.1f} %  length {L.min():.2f}..{L.max():.2f}{'   <--' if good<90 else ''}")
