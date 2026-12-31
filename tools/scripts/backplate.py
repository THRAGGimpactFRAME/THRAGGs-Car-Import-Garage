"""backplate.py <car> <node> <material> <x0 x1 y0 y1 z0 z1>: the body has an opening under a badge: a copy of the badge's own base plate, in body color
and 1.5 mm further in, closes it ("No Logo"). After ownlogos.py; doing it twice changes nothing. Used for: cherokee-srt8 boot "carpaint zone edge_r" -.105 .095 .24 .33 2.63 2.68"""
import sys,copy,os
from pathlib import Path
import numpy as np
P=Path(__file__).resolve().parents[2]; sys.path.insert(1,str(P/"launcher")); from liveries import accessor,read_glb,scene; import liveries
def main(car,node,mat,*box):
    f=P/"cars"/car/"body.glb"; g,b=read_glb(f); lo=np.array([float(v) for v in box[::2]]); hi=np.array([float(v) for v in box[1::2]]); b=bytearray(b)
    for i,x,m in scene(g):
        if x.get("name")!=node: continue
        ps=g["meshes"][x["mesh"]]["primitives"]
        if any(p.get("extras",{}).get("backplate") for p in ps): return print("already there")
        paint=next(p["material"] for p in ps if g["materials"][p["material"]].get("name","").startswith("carpaint body"))
        for p in list(ps):
            if not g["materials"][p["material"]].get("name","").startswith(mat): continue
            v=accessor(g,b,p["attributes"]["POSITION"]).astype(float); w=v@m[:3,:3].T+m[:3,3]; I=accessor(g,b,p["indices"]).reshape(-1)
            if not ((w[I]>=lo)&(w[I]<=hi)).all() or len(I)//3>300: continue
            n=accessor(g,b,p["attributes"]["NORMAL"]).astype(float); q=(v-n*.0015).astype("<f4")
            while len(b)%4: b.append(0)
            g["bufferViews"].append(dict(buffer=0,byteOffset=len(b),byteLength=q.nbytes)); b+=q.tobytes()
            g["accessors"].append(dict(bufferView=len(g["bufferViews"])-1,componentType=5126,count=len(q),type="VEC3",min=q.min(0).tolist(),max=q.max(0).tolist()))
            o=copy.deepcopy(p); o["attributes"]["POSITION"]=len(g["accessors"])-1; o["material"]=paint; o["extras"]=dict(backplate=True); ps.append(o); print("plate",len(I)//3,"triangles")
            g["buffers"][0]["byteLength"]=len(b); liveries.write_glb(f,g,bytes(b)); return
    print("nothing found")
main(*sys.argv[1:])
