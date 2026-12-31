"""doubles.py <car>...: per part and material: triangles, size and how many triangles lie on top of a triangle of another material (cause of speckles)"""
import json,struct,sys,pathlib,collections; import numpy as np
src=pathlib.Path(__file__).with_name("leftover.py").read_text(encoding="utf-8"); code=src[src.index("T={"):src.index("parts=[]")]
for a in sys.argv[1:]:
    d=(pathlib.Path("cars")/a/"body.glb").read_bytes(); n=struct.unpack('<I',d[12:16])[0]; g=json.loads(d[20:20+n]); ns=dict(np=np,g=g,b=d[28+n:]); exec(code,ns); acc,local=ns['acc'],ns['local']; R=[]
    def walk(i,m):
        x=g['nodes'][i]; m=m@local(x)
        if 'mesh' in x:
            for p in g['meshes'][x['mesh']]['primitives']:
                v=acc(p['attributes']['POSITION']); v=(np.c_[v,np.ones(len(v))]@m.T)[:,:3]; f=acc(p['indices']).reshape(-1,3); R.append((x.get('name',''),p.get('material',0),g['materials'][p.get('material',0)]['name'],v[f]))
        for k in x.get('children',[]): walk(k,m)
    for r in g['scenes'][g.get('scene',0)]['nodes']: walk(r,np.eye(4))
    who=collections.defaultdict(set); keys=[]
    for j,(_,_,_,t) in enumerate(R):
        k=[tuple(sorted(map(tuple,np.round(q*500).astype(int).tolist()))) for q in t]; keys.append(k)
        for q in k: who[q].add(j)
    print("==",a)
    for j,(nm,mi,mn,t) in enumerate(R):
        c=collections.Counter(o for q in keys[j] for o in who[q] if o!=j)
        if c: print(f"{nm} [{mi}] {mn[:45]} tris {len(t)} | same place as:",[(R[o][0],R[o][1],R[o][2][:30],n) for o,n in c.most_common(3)])
