"""nodeinfo.py <car> <part>...: each piece of a part: material, triangles, box (metres), biggest triangle"""
import json,struct,sys,pathlib; import numpy as np
src=pathlib.Path(__file__).with_name("leftover.py").read_text(encoding="utf-8"); code=src[src.index("T={"):src.index("parts=[]")]
d=(pathlib.Path("cars")/sys.argv[1]/"body.glb").read_bytes(); n=struct.unpack('<I',d[12:16])[0]; g=json.loads(d[20:20+n]); ns=dict(np=np,g=g,b=d[28+n:]); exec(code,ns); acc,local=ns['acc'],ns['local']
def walk(i,m):
    x=g['nodes'][i]; m=m@local(x)
    if 'mesh' in x and x.get('name') in sys.argv[2:]:
        for p in g['meshes'][x['mesh']]['primitives']:
            v=acc(p['attributes']['POSITION']); v=(np.c_[v,np.ones(len(v))]@m.T)[:,:3]; f=acc(p['indices']).reshape(-1,3); t=v[f]; ar=np.linalg.norm(np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]),axis=1)/2; u=v[np.unique(f)]
            print(x['name'],p['material'],g['materials'][p['material']]['name'][:40],"tris",len(f),"box",u.min(0).round(2).tolist(),u.max(0).round(2).tolist(),"biggest %.3f m2"%ar.max())
    for k in x.get('children',[]): walk(k,m)
for r in g['scenes'][g.get('scene',0)]['nodes']: walk(r,np.eye(4))
