"""Which parts sit in a box? where.py <glb> x0 x1 y0 y1 z0 z1  (x = side, y = up, z = back is +)"""
import sys,pathlib,types
import numpy as np, json, struct
src=pathlib.Path(__file__).with_name("leftover.py").read_text().split('print("== "')[0].replace('car=pathlib.Path(sys.argv[1]); d=(car/"body.glb").read_bytes()','d=pathlib.Path(sys.argv[1]).read_bytes()').replace('veh=json.loads((car/"body.vehicle").read_text(encoding="utf-8")); c=veh.get("config",veh)','')
exec(src); b_=[float(a) for a in sys.argv[2:8]]; r={}
for name,mat,t in parts:
    lo,hi=t.min(0).round(2).tolist(),t.max(0).round(2).tolist()
    k=((t[:,0]>b_[0])&(t[:,0]<b_[1])&(t[:,1]>b_[2])&(t[:,1]<b_[3])&(t[:,2]>b_[4])&(t[:,2]<b_[5])).sum()
    if k: print(name,'|',mat,g['materials'][mat]['name'][:40],'| in box',int(k),'of',len(t),'| from',lo,'to',hi)
