"""Is any wheel part left on a body? usage: leftover.py <car folder>
Counts triangles of the body model inside each wheel's space: closer to the axle than 0.26 m
(rim, disc, caliper, hub) and across the wheel's width. Names, node by node and by material."""
import json,struct,sys,pathlib
import numpy as np
car=pathlib.Path(sys.argv[1]); d=(car/"body.glb").read_bytes(); n=struct.unpack('<I',d[12:16])[0]
g=json.loads(d[20:20+n]); b=d[28+n:]
veh=json.loads((car/"body.vehicle").read_text(encoding="utf-8")); c=veh.get("config",veh)
T={5121:'u1',5123:'<u2',5125:'<u4',5126:'<f4'}; W={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4}
def acc(i):
    a=g['accessors'][i]; v=g['bufferViews'][a['bufferView']]; o=v.get('byteOffset',0)+a.get('byteOffset',0); t=np.dtype(T[a['componentType']]); w=W[a['type']]; s=v.get('byteStride') or t.itemsize*w
    r=np.ndarray((a['count'],w),t,b,o,(s,t.itemsize)); return r.copy()
def local(x):
    if 'matrix' in x: return np.array(x['matrix'],float).reshape(4,4).T
    q=x.get('rotation',[0,0,0,1]); X,Y,Z,w=q; m=np.eye(4)
    m[:3,:3]=[[1-2*(Y*Y+Z*Z),2*(X*Y-Z*w),2*(X*Z+Y*w)],[2*(X*Y+Z*w),1-2*(X*X+Z*Z),2*(Y*Z-X*w)],[2*(X*Z-Y*w),2*(Y*Z+X*w),1-2*(X*X+Y*Y)]]
    m[:3,:3]*=np.array(x.get('scale',[1,1,1])); m[:3,3]=x.get('translation',[0,0,0]); return m
parts=[]
def walk(i,m):
    x=g['nodes'][i]; m=m@local(x)
    if 'mesh' in x:
        for p in g['meshes'][x['mesh']]['primitives']:
            v=acc(p['attributes']['POSITION']); v=(np.c_[v,np.ones(len(v))]@m.T)[:,:3]; f=acc(p['indices']).reshape(-1,3); parts.append((x.get('name','?'),p.get('material',-1),v[f].mean(1)))
    for k in x.get('children',[]): walk(k,m)
for r in g['scenes'][g.get('scene',0)]['nodes']: walk(r,np.eye(4))
print("== ",car.name,"| parts with geometry:",sorted({p[0] for p in parts}))
wheels={k:(v.get('center') or v['point']) for k,v in c['wheel_measurements'].items()}
for k,w in wheels.items():
    w=np.array(w,float); out={}
    for name,mat,t in parts:
        if name.startswith('wheel_'): continue   # Forge drops these four; the build is checked separately
        r=np.hypot(t[:,1]-w[1],t[:,2]-w[2]); hit=(r<.26)&(abs(t[:,0]-w[0])<.16)
        if hit.any(): q=t[hit]; out[(name,g['materials'][mat]['name'][:34])]=(int(hit.sum()),[round(float(z),2) for z in (abs(q[:,0]).min(),abs(q[:,0]).max(),r[hit].min(),r[hit].max())])
    print(k,w.round(3).tolist(),"LEFT:" if out else "clean"); 
    for a,z in sorted(out.items(),key=lambda e:-e[1][0])[:10]: print("   ",a,z[0],"triangles; |x| from-to, distance from axle from-to",z[1])
