"""windcheck.py <body.glb>.. [--old <folder with <car>/body.glb>] [--fix]: painted or new pieces whose triangles are wound against their normals are invisible in the game (paint is drawn from one side). Lists them; --fix turns their triangles round in the file. With --old only pieces that the older file does not have"""
import json,struct,sys,numpy as np; from pathlib import Path
T={5120:'i1',5121:'u1',5122:'i2',5123:'u2',5125:'u4',5126:'f4'}; N={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4}
def load(p):
    b=bytearray(Path(p).read_bytes()); n=struct.unpack("<I",b[12:16])[0]; return b,json.loads(b[20:20+n]),28+n
def where(j,base,i):
    a=j["accessors"][i]; v=j["bufferViews"][a["bufferView"]]; k=N[a["type"]]; dt=np.dtype(T[a["componentType"]]); st=v.get("byteStride",0) or dt.itemsize*k
    return a,base+v.get("byteOffset",0)+a.get("byteOffset",0),k,dt,st
def read(b,j,base,i):
    a,o,k,dt,st=where(j,base,i); return np.ndarray((a["count"],k),dt,bytes(b[o:o+st*(a["count"]-1)+dt.itemsize*k]),0,(st,dt.itemsize)).copy()
def bad(p):
    b,j,base=load(p); out=[]
    for i,no in enumerate(j["nodes"]):
        if "mesh" not in no: continue
        for q,pr in enumerate(j["meshes"][no["mesh"]]["primitives"]):
            if "indices" not in pr or "NORMAL" not in pr["attributes"]: continue
            P=read(b,j,base,pr["attributes"]["POSITION"]); X=read(b,j,base,pr["attributes"]["NORMAL"]); I=read(b,j,base,pr["indices"]).reshape(-1,3).astype(int)
            A=P[I]; g=np.cross(A[:,1]-A[:,0],A[:,2]-A[:,0]); a=np.linalg.norm(g,axis=1); s=(g*X[I].mean(1)).sum(1)
            if a.sum()>1e-5 and ((s<0)*a).sum()/a.sum()>.9: out.append((no.get("name"),j["materials"][pr["material"]]["name"],len(I),round(float(a.sum()/2),4),pr["indices"]))
    return b,j,base,out
if __name__=="__main__":
    a=sys.argv[1:]; fix="--fix" in a; old=a[a.index("--old")+1] if "--old" in a else ""; files=[x for x in a if x.endswith(".glb")]
    for p in files:
        b,j,base,o=bad(p); have=set()
        if old and (Path(old)/Path(p).parent.name/Path(p).name).is_file(): have={x[:4] for x in bad(Path(old)/Path(p).parent.name/Path(p).name)[3]}
        o=[x for x in o if x[:4] not in have]; print(Path(p).parent.name,Path(p).name,len(o),"wound the wrong way;",len(have),"were so before"); [print("   ",*x[:4]) for x in o]
        if fix and o:
            for ix in {x[4] for x in o}:
                ac,off,k,dt,st=where(j,base,ix); assert st==dt.itemsize; I=read(b,j,base,ix).reshape(-1,3)[:,[0,2,1]]; b[off:off+dt.itemsize*ac["count"]]=I.astype(dt).tobytes()
            uses=[pr.get("indices") for m in j["meshes"] for pr in m["primitives"]]; assert all(uses.count(x[4])==1 for x in o),"indices shared"
            Path(p).write_bytes(b); left=[x for x in bad(p)[3] if x[:4] not in have]; print("    turned round, left:",len(left))
