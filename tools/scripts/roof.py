"""roof.py <car>...: what the roof is made of: materials of the highest upward triangles near the middle, their picture's mean color, roughness and size (reading only)"""
import sys,json,struct,pathlib,io; import numpy as np; from PIL import Image
sys.path.insert(0,"tools/scripts"); from islands import nodes
for c in sys.argv[1:]:
    d=pathlib.Path(f"cars/{c}/body.glb").read_bytes(); n=struct.unpack("<I",d[12:16])[0]; g=json.loads(d[20:20+n]); b=bytearray(d[28+n:]); acc,N=nodes(g,b); R={}
    for i,x,m in N:
        if "mesh" not in x: continue
        for p in g["meshes"][x["mesh"]]["primitives"]:
            v=acc(p["attributes"]["POSITION"]).astype(float); w=(np.c_[v,np.ones(len(v))]@m.T)[:,:3]; f=acc(p["indices"]).reshape(-1,3).astype(int); t=w[f]; q=t.mean(1); nr=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]); ar=np.linalg.norm(nr,axis=1)+1e-15
            k=(abs(nr[:,1])/ar>.85)&(abs(q[:,0])<.45)&(q[:,2]>-.2)&(q[:,2]<.9)&(q[:,1]>.45)
            if k.any(): a=R.setdefault(p["material"],[0,-9,set()]); a[0]+=ar[k].sum()/2; a[1]=max(a[1],t[k][...,1].max()); a[2].add(x.get("name"))
    print("==",c)
    for m,(a,h,nn) in sorted(R.items(),key=lambda z:-z[1][1])[:5]:
        M=g["materials"][m]; pb=M["pbrMetallicRoughness"]; t=pb.get("baseColorTexture"); s="no picture"
        if t:
            im=g["images"][g["textures"][t["index"]]["source"]]; v=g["bufferViews"][im["bufferView"]]; o=v.get("byteOffset",0); I=Image.open(io.BytesIO(b[o:o+v["byteLength"]])); s=f"{I.size} {I.mode} mean {np.asarray(I.convert('RGB')).reshape(-1,3).mean(0).round().tolist()}"
        print(f"  {m} {M['name'][:46]} area {a:.2f} top {h:.2f} {sorted(nn)} base {np.round(pb.get('baseColorFactor',[1]),3).tolist()} rough {pb.get('roughnessFactor')} metal {pb.get('metallicFactor')} | {s}")
