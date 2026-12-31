"""whatis.py <car> x0 x1 zA yA zB yB [eye x y z]: which parts and materials a viewer sees on the strip from (zA,yA) to (zB,yB), x0..x1 (model metres; front = -z)"""
import json,struct,pathlib,collections,sys
import numpy as np
c=sys.argv[1]; x0,x1,zA,yA,zB,yB=map(float,sys.argv[2:8]); eye=np.array(list(map(float,sys.argv[8:11])) or [-3.,1.7,-5.5])
d=open(f"cars/{c}/body.glb","rb").read(); n=struct.unpack('<I',d[12:16])[0]; g=json.loads(d[20:20+n]); b=d[28+n:]
src=pathlib.Path("tools/scripts/leftover.py").read_text(encoding="utf-8"); ns=dict(np=np,g=g,b=b); exec(src[src.index("T={"):src.index("parts=[]")],ns); acc,local=ns['acc'],ns['local']; T=[];L=[]
def walk(i,m):
    x=g['nodes'][i]; m=m@local(x)
    if 'mesh' in x and not x['name'].startswith('wheel_'):
        for p in g['meshes'][x['mesh']]['primitives']:
            v=acc(p['attributes']['POSITION']); v=(np.c_[v,np.ones(len(v))]@m.T)[:,:3]; t=v[acc(p['indices']).reshape(-1,3)]; T.append(t); L.extend([(x['name'],p['material'])]*len(t))
    for k in x.get('children',[]): walk(k,m)
for r in g['scenes'][0]['nodes']: walk(r,np.eye(4))
T=np.concatenate(T); A=T[:,0]; E1=T[:,1]-A; E2=T[:,2]-A; S=eye-A; Q=np.cross(S,E1); eq=(E2*Q).sum(1); C=collections.Counter()
for x in np.linspace(x0,x1,16):
    for f in np.linspace(0,1,12):
        D=np.array([x,yA+f*(yB-yA),zA+f*(zB-zA)])-eye; P=np.cross(D,E2); det=(E1*P).sum(1); ok=np.abs(det)>1e-12; inv=1/np.where(ok,det,1); u=(S*P).sum(1)*inv; v=(Q@D)*inv; t=eq*inv; h=ok&(u>=0)&(v>=0)&(u+v<=1)&(t>0)
        for i in np.flatnonzero(h)[np.argsort(t[h])][:2]: C[L[i]]+=1
for k,q in C.most_common(12): print(k,q,g['materials'][k[1]]['name'][:55],json.dumps(g['materials'][k[1]].get('pbrMetallicRoughness',{}))[:120],g['materials'][k[1]].get('alphaMode'))
