"""findlogo.py <car>...: separate pieces near the car's centre line at the nose and the tail that are badge sized: part, material, texture, box, where in the picture"""
import json,struct,sys,pathlib; import numpy as np
sys.path.insert(0,str(pathlib.Path(__file__).parent)); from islands import pieces,code
for a in sys.argv[1:]:
    d=(pathlib.Path("cars")/a/"body.glb").read_bytes(); n=struct.unpack('<I',d[12:16])[0]; g=json.loads(d[20:20+n]); ns=dict(np=np,g=g,b=d[28+n:]); exec(code,ns); acc,local=ns['acc'],ns['local']; R=[]; lo,hi=9,-9
    def walk(i,m):
        global lo,hi
        x=g['nodes'][i]; m=m@local(x)
        if 'mesh' in x and not x.get('name','').startswith('wheel_'):
            for p in g['meshes'][x['mesh']]['primitives']:
                v=acc(p['attributes']['POSITION']); v=(np.c_[v,np.ones(len(v))]@m.T)[:,:3]; f=acc(p['indices']).reshape(-1,3); u=acc(p['attributes']['TEXCOORD_0']) if 'TEXCOORD_0' in p['attributes'] else None; R.append((x['name'],p['material'],v,f,u)); q=v[np.unique(f)]; lo=min(lo,q[:,2].min()); hi=max(hi,q[:,2].max())
        for k in x.get('children',[]): walk(k,m)
    for r in g['scenes'][g.get('scene',0)]['nodes']: walk(r,np.eye(4))
    print("==",a,"nose %.2f tail %.2f"%(lo,hi))
    for nm,mi,v,f,u in R:
        c=v[f].mean(1); s=(abs(c[:,0])<.12)&((c[:,2]<lo+.75)|(c[:,2]>hi-.6))&(c[:,1]>-.1)
        if not s.any(): continue
        M=g['materials'][mi]; t=M.get('pbrMetallicRoughness',{}).get('baseColorTexture'); img=g['images'][g['textures'][t['index']]['source']].get('name') if t else None
        F=f[s].astype(int)
        lab=pieces(v,F)
        for idx in (np.flatnonzero(lab==q) for q in np.unique(lab)):
            P=v[np.unique(F[idx])]; b0,b1=P.min(0),P.max(0); sz=b1-b0
            if abs((b0+b1)[0])<.02 and .04<sz[0]<.22 and .025<max(sz[1],sz[2])<.2:
                uv=u[np.unique(F[idx])] if u is not None else None
                print("FRONT" if b0[2]<0 else "REAR ",nm,mi,M['name'][:34],"tex",img,"tris",len(idx),"box",np.round([b0[0],b1[0],b0[1],b1[1],b0[2],b1[2]],3).tolist(),"uv",np.round([*uv.min(0),*uv.max(0)],3).tolist() if uv is not None else "")
