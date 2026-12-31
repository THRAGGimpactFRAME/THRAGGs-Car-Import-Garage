"""wheelspace.py <car folder>...: size of the model's own wheels, and the room its arches leave (metres)"""
import json,struct,sys,pathlib
import numpy as np
def load(p):
    d=p.read_bytes(); n=struct.unpack('<I',d[12:16])[0]; return json.loads(d[20:20+n]),d[28+n:]
src=pathlib.Path(__file__).with_name("leftover.py").read_text(encoding="utf-8")
code=src[src.index("T={"):src.index("parts=[]")]
for a in sys.argv[1:]:
    car=pathlib.Path(a); g,b=load(car/"body.glb"); ns=dict(np=np,g=g,b=b); exec(code,ns); acc,local=ns['acc'],ns['local']; P=[]
    def walk(i,m,wh):
        x=g['nodes'][i]; m=m@local(x); nm=x.get('name','?'); wh=nm if nm.startswith('wheel_') else wh
        if 'mesh' in x:
            for p in g['meshes'][x['mesh']]['primitives']:
                v=acc(p['attributes']['POSITION']); v=(np.c_[v,np.ones(len(v))]@m.T)[:,:3]; P.append((wh or nm,bool(wh),v,acc(p['indices']).reshape(-1,3)))
        for k in x.get('children',[]): walk(k,m,wh)
    for r in g['scenes'][g.get('scene',0)]['nodes']: walk(r,np.eye(4),None)
    v=json.loads((car/"body.vehicle").read_text(encoding="utf-8")); c=v.get("config",v)
    print("==",car.name,json.dumps(c['wheel_measurements'])[:700]); print({k:c[k] for k in c if 'wheel' in k and k!='wheel_measurements'})
    for k,w in c['wheel_measurements'].items():
        w=np.array(w.get('center') or w['point'],float); own=[p for p in P if p[1] and p[0].startswith('wheel_'+k)]
        if own:
            q=np.concatenate([p[2] for p in own]); r=np.hypot(q[:,1]-w[1],q[:,2]-w[2]); s=np.sign(w[0]); x=q[:,0]*s
            print(k,"centre",w.round(3).tolist(),"own wheel radius %.3f width %.3f outer face x %.3f"%(np.percentile(r,99.5),np.ptp(x),x.max()))
        t=np.concatenate([p[2][p[3]].mean(1) for p in P if not p[1]]); s=np.sign(w[0]); x=t[:,0]*s; r=np.hypot(t[:,1]-w[1],t[:,2]-w[2]); ang=np.degrees(np.arctan2(t[:,1]-w[1],t[:,2]-w[2]))
        top=(ang>60)&(ang<120)&(r<.6); e=[]
        for lo in np.arange(abs(w[0])-.2,abs(w[0])+.25,.05):
            h=top&(x>=lo)&(x<lo+.05); e.append("%.2f:%s"%(lo,"%.3f"%r[h].min() if h.any() else "-"))
        side=(x>abs(w[0])-.1)&(r<.6)&(ang>-20)&(ang<200); print(k,"arch above the wheel, sideways position:clearance",*e,"| nearest any side %.3f | body widest at arch x %.3f"%(r[side].min(),x[top].max()))
