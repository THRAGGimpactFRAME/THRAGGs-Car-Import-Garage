"""wheelart.py <out.png> <car>...: the front wheel of each source model, seen from outside (to pick the closest rims of the game)"""
import json,struct,sys,pathlib; import numpy as np
from PIL import Image, ImageDraw
src=pathlib.Path(__file__).with_name("leftover.py").read_text(encoding="utf-8"); code=src[src.index("T={"):src.index("parts=[]")]
S=300; tiles=[]
for car in sys.argv[2:]:
    d=(pathlib.Path("cars")/car/"vehicle.glb").read_bytes(); n=struct.unpack('<I',d[12:16])[0]; g=json.loads(d[20:20+n]); ns=dict(np=np,g=g,b=d[28+n:]); exec(code,ns); acc,local=ns['acc'],ns['local']; T=[]
    def walk(i,m,on):
        x=g['nodes'][i]; m=m@local(x); on=on or x.get('name')=='wheel_lf'
        if on and 'mesh' in x:
            for p in g['meshes'][x['mesh']]['primitives']:
                v=acc(p['attributes']['POSITION']); v=(np.c_[v,np.ones(len(v))]@m.T)[:,:3]; T.append(v[acc(p['indices']).reshape(-1,3)])
        for k in x.get('children',[]): walk(k,m,on)
    for r in g['scenes'][g.get('scene',0)]['nodes']: walk(r,np.eye(4),False)
    im=Image.new("RGB",(S,S),(90,95,100))
    if T:
        t=np.concatenate(T); c=(t.reshape(-1,3).min(0)+t.reshape(-1,3).max(0))/2; side=-1 if c[0]<0 else 1; R=max(np.ptp(t.reshape(-1,3)[:,1]),np.ptp(t.reshape(-1,3)[:,2]))/2
        a,b,e=t[:,0],t[:,1],t[:,2]; nn=np.cross(b-a,e-a); ar=np.linalg.norm(nn,axis=1)/2; ok=ar>1e-12; a,b,e,nn,ar=a[ok],b[ok],e[ok],nn[ok]/(2*ar[ok,None]),ar[ok]
        k=np.clip(np.ceil(ar/(4*R*R)*S*S*5).astype(int),2,20000); i=np.repeat(np.arange(len(a)),k); q=np.random.default_rng(1).random((len(i),2)); s=q.sum(1)>1; q[s]=1-q[s]
        p=a[i]+(b-a)[i]*q[:,:1]+(e-a)[i]*q[:,1:]; X=((p[:,2]-c[2])/R*side*.48+.5)*S; Y=(.5-(p[:,1]-c[1])/R*.48)*S; z=p[:,0]*side
        L=np.abs(nn[i]@np.array([.8*side,.5,.3])); shade=np.clip(.15+.75*L,0,1)*np.clip(1-(z.max()-z)*3.2,.12,1); o=np.argsort(z); buf=np.array(im); buf[np.clip(Y[o].astype(int),0,S-1),np.clip(X[o].astype(int),0,S-1)]=(shade[o,None]*255).astype(np.uint8); im=Image.fromarray(buf)
        ImageDraw.Draw(im).text((4,4),f"{car} r {R:.3f} w {np.ptp(t.reshape(-1,3)[:,0]):.3f}",fill="yellow")
    else: ImageDraw.Draw(im).text((4,4),f"{car}: no wheel",fill="yellow")
    tiles.append(im)
w=min(5,len(tiles)); W=Image.new("RGB",(w*S,((len(tiles)+w-1)//w)*S))
for i,im in enumerate(tiles): W.paste(im,(i%w*S,i//w*S))
W.save(sys.argv[1])
