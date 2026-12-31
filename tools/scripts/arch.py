"""arch.py <car>...: true centre of each wheel arch, from the edge of the body paint around the wheel (metres, model space), against the file's wheel points"""
import json,struct,sys,pathlib; import numpy as np
src=pathlib.Path(__file__).with_name("leftover.py").read_text(encoding="utf-8"); code=src[src.index("T={"):src.index("parts=[]")]
for a in sys.argv[1:]:
    car=pathlib.Path("cars")/a; d=(car/"body.glb").read_bytes(); n=struct.unpack('<I',d[12:16])[0]; g=json.loads(d[20:20+n]); ns=dict(np=np,g=g,b=d[28+n:]); exec(code,ns); acc,local=ns['acc'],ns['local']; P=[]
    def walk(i,m):
        x=g['nodes'][i]; m=m@local(x)
        if 'mesh' in x and not x.get('name','').startswith('wheel_'):
            for p in g['meshes'][x['mesh']]['primitives']:
                if 'carpaint body' in g['materials'][p.get('material',0)]['name']:
                    v=acc(p['attributes']['POSITION']); v=(np.c_[v,np.ones(len(v))]@m.T)[:,:3]; f=acc(p['indices']).reshape(-1,3); t=v[f]
                    for w in ((1/3,1/3,1/3),(.8,.1,.1),(.1,.8,.1),(.1,.1,.8)): P.append(np.einsum('ijk,j->ik',t,w))
        for k in x.get('children',[]): walk(k,m)
    for r in g['scenes'][g.get('scene',0)]['nodes']: walk(r,np.eye(4))
    q=np.concatenate(P); c=json.loads((car/"import.vehicle").read_text(encoding="utf-8-sig"))["config"]; print("==",a,"length %.2f"%np.ptp(q[:,2]))
    for k,w in c['wheel_measurements'].items():
        w0=np.array(w['center'],float); s=np.sign(w0[0]); e=q[(q[:,0]*s>abs(w0[0])-.02)&(q[:,1]>w0[1]-.05)&(abs(q[:,2]-w0[2])<.62)]; z,y=w0[2],w0[1]
        for _ in range(12):   # nearest paint per direction = the arch's edge; circle through it
            A=np.degrees(np.arctan2(e[:,1]-y,e[:,2]-z)); r=np.hypot(e[:,1]-y,e[:,2]-z); E=[]
            for lo in range(15,165,5):
                h=(A>=lo)&(A<lo+5)
                if h.any(): i=np.flatnonzero(h)[r[h].argmin()]; E.append(e[i,1:])
            E=np.array(E); M=np.c_[2*E[:,1],2*E[:,0],np.ones(len(E))]; so=np.linalg.lstsq(M,(E**2).sum(1),rcond=None)[0]; R=np.sqrt(so[2]+so[0]**2+so[1]**2); er=abs(np.hypot(E[:,1]-so[0],E[:,0]-so[1])-R); keep=er<=np.percentile(er,80); so=np.linalg.lstsq(M[keep],(E[keep]**2).sum(1),rcond=None)[0]; z,y=.5*z+.5*so[0],.5*y+.5*so[1]
        print(k,"file z %.3f y %.3f"%(w0[2],w0[1]),"| arch z %.3f y %.3f radius %.3f error %.3f points %d"%(so[0],so[1],np.sqrt(so[2]+so[0]**2+so[1]**2),np.median(er),len(E)))
