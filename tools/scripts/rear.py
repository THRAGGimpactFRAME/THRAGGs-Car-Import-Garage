"""Close-up of the rear with the real base colours/textures. rear.py <glb> <out.png> [az el]"""
import sys,pathlib,io,os
import numpy as np
from PIL import Image
src=pathlib.Path(__file__).with_name("leftover.py").read_text().split('parts=[]')[0].replace('car=pathlib.Path(sys.argv[1]); d=(car/"body.glb").read_bytes()','d=pathlib.Path(sys.argv[1]).read_bytes()').replace('veh=json.loads((car/"body.vehicle").read_text(encoding="utf-8")); c=veh.get("config",veh)','')
exec(src); az,el=(float(a) for a in (sys.argv[3:5] or (180,0))); rng=np.random.default_rng(1); out=[]
def tex(i):
    m=g['materials'][i].get('pbrMetallicRoughness',{}); f=np.array(m.get('baseColorFactor',[1,1,1,1]))[:3]
    if 'baseColorTexture' not in m: return None,f
    im=g['images'][g['textures'][m['baseColorTexture']['index']]['source']]; v=g['bufferViews'][im['bufferView']]; o=v.get('byteOffset',0)
    return np.asarray(Image.open(io.BytesIO(b[o:o+v['byteLength']])).convert('RGBA')).astype(float)/255,f
cache={}
def walk(i,m):
    x=g['nodes'][i]; m=m@local(x)
    if 'mesh' in x and not (x.get('name') or '').startswith(('wheel_','hub_')):
        for p in g['meshes'][x['mesh']]['primitives']:
            v=acc(p['attributes']['POSITION']); v=(np.c_[v,np.ones(len(v))]@m.T)[:,:3]; f=acc(p['indices']).reshape(-1,3).astype(int); f=f[v[f][:,:,2].mean(1)>float(os.environ.get('ZMIN','1.4'))]
            if not len(f): continue
            uv=acc(p['attributes']['TEXCOORD_0']).astype(float) if 'TEXCOORD_0' in p['attributes'] else np.zeros((len(v),2)); k=p.get('material',0)
            if k not in cache: cache[k]=tex(k)
            t,fac=cache[k]; a,B,c=v[f[:,0]],v[f[:,1]],v[f[:,2]]; n=np.cross(B-a,c-a); ar=np.linalg.norm(n,axis=1)/2; q=np.minimum(np.maximum(1,np.ceil(ar*400000)).astype(int),60000); ii=np.repeat(np.arange(len(f)),q); r=rng.random((len(ii),2)); s=r.sum(1)>1; r[s]=1-r[s]
            pt=a[ii]+(B-a)[ii]*r[:,:1]+(c-a)[ii]*r[:,1:]; u=uv[f[:,0]][ii]*(1-r.sum(1))[:,None]+uv[f[:,1]][ii]*r[:,:1]+uv[f[:,2]][ii]*r[:,1:]
            if t is None: col=np.tile(fac,(len(pt),1)); al=np.ones(len(pt))
            else: h,w=t.shape[:2]; s4=t[(u[:,1]*h).astype(int)%h,(u[:,0]*w).astype(int)%w]; col=s4[:,:3]*fac; al=s4[:,3]
            if 'carpaint body' in g['materials'][k]['name'] or 'vehicle_paint' in g['materials'][k]['name']: col=np.tile([.15,.25,.8],(len(pt),1))
            if 'livery' in g['materials'][k]['name']: col=np.tile([1.,.3,.55],(len(pt),1))
            if 'vehglass' in g['materials'][k]['name']: al=al*(rng.random(len(pt))<.25)
            nn=(n/np.maximum(1e-12,2*ar)[:,None])[ii]; ok=al>.3; out.append((pt[ok],nn[ok],col[ok]))
    for j in x.get('children',[]): walk(j,m)
for r in g['scenes'][g.get('scene',0)]['nodes']: walk(r,np.eye(4))
P,N,C=map(np.vstack,zip(*out)); a,e=np.radians([az,el]); f=np.array([np.sin(a)*np.cos(e),np.sin(e),np.cos(a)*np.cos(e)]); r=np.array([np.cos(a),0,-np.sin(a)]); u=np.cross(f,r); W,H,S=1000,620,float(os.environ.get('SCALE','480'))
X=(W/2+P@r*S).astype(int); Y=(H*.62-(P-[0,float(os.environ.get('UP','0.05')),0])@u*S).astype(int); Z=P@f; ok=(X>=0)&(X<W)&(Y>=0)&(Y<H); o=np.argsort(Z[ok]); L=np.array([.3,.6,.75]); sh=.45+.65*np.abs(N[ok]@(L/np.linalg.norm(L))); im=np.full((H,W,3),255,np.uint8)
im[Y[ok][o],X[ok][o]]=((C[ok]**.6+.06)*sh[:,None]*255)[o].clip(0,255); Image.fromarray(im).save(sys.argv[2])
