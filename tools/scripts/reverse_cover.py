"""reverse_cover.py <car>: the model has a second layer with the same picture right on top of its reverse lamps, so their light hardly shows (Challenger).
Takes the triangles of that layer that lie over a reverse lamp out of cars/<car>/body.glb (made anew, put in place of the old one) and gives both lamps the same picture. To run again after refit.py; doing it twice changes nothing."""
import json,struct,sys,os
import numpy as np
from pathlib import Path
f=Path(__file__).resolve().parents[2]/"cars"/sys.argv[1]/"body.glb"; b=bytearray(f.read_bytes()); n,=struct.unpack_from("<I",b,12); d=json.loads(bytes(b[20:20+n])); base=28+n
T={5126:"<f4",5125:"<u4",5123:"<u2",5121:"u1"}; K={"SCALAR":1,"VEC2":2,"VEC3":3,"VEC4":4}
def acc(i):
    a=d["accessors"][i]; v=d["bufferViews"][a["bufferView"]]; k=K[a["type"]]; t=np.dtype(T[a["componentType"]]); return np.ndarray((a["count"],k),t,b,base+v.get("byteOffset",0)+a.get("byteOffset",0),(v.get("byteStride") or t.itemsize*k,t.itemsize))
name=lambda p:d["materials"][p["material"]]["name"] if "material" in p else ""
P=[p for m in d["meshes"] for p in m["primitives"]]; boxes=[]; mats=set()
for p in P:
    if name(p).endswith(("~rlv","~rrv")): v=acc(p["attributes"]["POSITION"]); boxes.append((v.min(0)-.003,v.max(0)+.003)); mats.add(p["material"])
gone=0
for p in P:
    if "badge" not in name(p): continue
    v=acc(p["attributes"]["POSITION"]).astype(float); I=acc(p["indices"]); t=I[:,0].reshape(-1,3).copy(); q=v[t]; hit=np.zeros(len(t),bool)
    for lo,hi in boxes: hit|=((q>=lo)&(q<=hi)).all((1,2))
    hit&=(t[:,0]!=t[:,1])                                      # not the ones that are out already
    if hit.any(): t[hit]=t[hit][:,:1]; I[:,0]=t.ravel(); gone+=int(hit.sum()); print(name(p),int(hit.sum()),"of",len(t),"triangles out")
best=next((d["materials"][m] for m in sorted(mats) if "baseColorTexture" in d["materials"][m]["pbrMetallicRoughness"]),None); same=0
for m in mats:
    if best and "baseColorTexture" not in d["materials"][m]["pbrMetallicRoughness"]: d["materials"][m]["pbrMetallicRoughness"]=json.loads(json.dumps(best["pbrMetallicRoughness"])); same+=1
if gone or same:
    j=json.dumps(d,separators=(",",":")).encode(); j+=b" "*(-len(j)%4); body=b[20+n:]; new=struct.pack("<4sII",b"glTF",2,20+len(j)+len(body))+struct.pack("<I4s",len(j),b"JSON")+j+body; t=f.with_name("body.new"); t.write_bytes(new); os.replace(t,f)
print(f"{gone} triangles out, {same} lamps with the other one's picture")
