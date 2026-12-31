"""archlip.py <car>...: the arch lip of each wheel (outermost body point right above the tyre, by angle), in game size, next to the model's own wheel and the game's wheel. Proposes axle_out."""
import json,struct,sys,pathlib,re
import numpy as np
src=pathlib.Path(__file__).with_name("leftover.py").read_text(encoding="utf-8"); code=src[src.index("T={"):src.index("parts=[]")]
F=dict(l.split(":") for l in open("tools/fits.txt").read().split())
def load(p):
    d=p.read_bytes(); n=struct.unpack('<I',d[12:16])[0]; return json.loads(d[20:20+n]),d[28+n:]
for a in sys.argv[1:]:
    car=pathlib.Path("cars")/a; g,b=load(car/"body.glb"); ns=dict(np=np,g=g,b=b); exec(code,ns); acc,local=ns['acc'],ns['local']; c=json.loads((car/"body.vehicle").read_text(encoding="utf-8"))["config"]; skip=set(c.get("exclude_nodes",[])); B=[]; W=[]
    def walk(i,m,wh):
        x=g['nodes'][i]; m=m@local(x); nm=x.get('name','?'); wh=nm if nm.startswith('wheel_') else wh
        if nm in skip: return
        if 'mesh' in x:
            for p in g['meshes'][x['mesh']]['primitives']:
                v=acc(p['attributes']['POSITION']); v=(np.c_[v,np.ones(len(v))]@m.T)[:,:3]; t=v[acc(p['indices']).reshape(-1,3)]
                if wh: W.append((wh,t.reshape(-1,3)))
                else:   # points along each triangle, so large panels count too
                    B.append(np.concatenate([t[:,0],t[:,1],t[:,2],(t[:,0]+t[:,1])/2,(t[:,1]+t[:,2])/2,(t[:,0]+t[:,2])/2,t.mean(1)]))
        for k in x.get('children',[]): walk(k,m,wh)
    for r in g['scenes'][g.get('scene',0)]['nodes']: walk(r,np.eye(4),None)
    B=np.concatenate(B); P={k:np.array(w.get('center') or w['point'],float) for k,w in c['wheel_measurements'].items()}
    s=2.73013/abs((P['lf'][2]+P['rf'][2]-P['lr'][2]-P['rr'][2])/2); R0,R1,wd=map(float,F[a].split(",")); out=[]
    for ax,l,r_,hm in (("front","rf",R0,.79044),("rear","rr",R1,.76273)):
        q=P[l].copy(); q[0]=abs(q[0]); y=(B[:,1]-q[1])*s; z=(B[:,2]-q[2])*s; rr=np.hypot(y,z); an=np.degrees(np.arctan2(y,z)); x=B[:,0]*s; lip=[]
        near=[np.min(rr[(np.abs(an-t)<6)&(x>q[0]*s-.02)&(rr>.28)],initial=9) for t in (60,75,90,105,120)]
        for t,n in zip((60,75,90,105,120),near):
            k=(np.abs(an-t)<6)&(rr>n-.001)&(rr<n+.05)&(x>.6); lip.append(x[k].max() if k.any() else np.nan)
        own=[w for n,w in W if n.startswith("wheel_"+l[0] ) or n.startswith("wheel_"+l)] or [w for n,w in W]
        mo=np.nan
        for n,w in W:
            if abs(np.median(w[:,2])-q[2])<.4: mo=np.nanmax([mo,np.percentile(np.abs(w[:,0]),99.9)*s])
        top=np.nanmedian(lip); want=top-.006; mv=want-(hm+wd/2); out.append(round(float(mv),3))
        print(f"{a:15}{ax:6} arch lip {np.round(lip,3)} -> {top:.3f} | model's own wheel {mo:.3f} | game wheel {hm+wd/2:.3f} -> move {1000*mv:+.0f} mm | room above tyre {1000*(np.median(near)-r_):.0f} mm")
    print(f"{a:15}axle_out {out}")
