"""outside.py <car or body.glb>... : which triangles of a finished body can be seen from outside the closed car (glass counts as solid).
The car is drawn on the graphics card (without a window) from about 200 places around it, as the game does it: only sides that face the viewer.
refit.py takes the inside colors off what is seen; the compiler keeps the rain off what is not (dry()). Alone: says how much of each inside color shows."""
import sys,os
from pathlib import Path
import numpy as np
R=Path(__file__).resolve().parents[2]
for p in (R/"tools/scripts",): 
    if str(p) not in sys.path: sys.path.insert(0,str(p))
SIZE=2048; _card=None
def views(lo,hi):
    from holes import turned
    mid=(lo+hi)/2; h=(hi-lo)/2; ground=lo[1]-.2; L=[]
    for k in range(24):
        a=2*np.pi*(k+.35)/24; d=np.array([np.cos(a),0,np.sin(a)])
        for y,far in ((ground+.35,4.6),(ground+1.05,4.4),(ground+1.7,4.4),(ground+2.9,4.2)): e=mid+d*far; e[1]=y; L.append(turned(e,mid,.66))
    for x in (-1,1):                                              # close to the side windows, along the car
        for z in np.linspace(-.75,.85,9):
            for y,out in ((ground+.9,.9),(ground+1.35,.7),(ground+1.8,.8)): e=mid+h*[x,0,z]; e[0]+=x*out; e[1]=y; L.append(turned(e,mid+h*[x*.75,.45,z*.9],.8))
    for z in (-1,1):                                              # windscreen and rear window
        for x in (-.8,0,.8):
            for y in (ground+1.5,ground+2.2): e=mid+h*[x,0,z*.95]; e[1]=y; L.append(turned(e,mid+h*[x*.5,.5,z*.25],.8))
    for x in (-.6,.6):
        for z in (-.7,0,.7): L.append(turned(mid+h*[x,0,z]+[0,3.6,.01],mid+h*[x*.5,0,z*.7],.7))
    return L
def seen(T,glass,back=None,cover=None):
    """T triangles (n,3,3) y up, glass (n) -> (largest surface of each one seen from a single place in m2, number of places, share of it that lies right behind glass when seen through glass)
    cover: glass of a lamp, all that lies up to 35 cm behind it belongs to the lamp"""
    global _card
    from holes import Card
    if _card is None: _card=Card(SIZE)
    deep=np.where(cover,.35,.025) if cover is not None else np.full(len(T),.025); c=_card; c.resize(SIZE); T=T if back is None else np.where(back[:,None,None],T[:,::-1],T); m=c.mesh(T.reshape(-1,3),np.arange(3*len(T)).reshape(-1,3),np.where(glass,1,0)); best=np.zeros(len(T)); n=np.zeros(len(T),np.int64); close=np.zeros(len(T)); through=np.zeros(len(T))
    q=T.reshape(-1,3); lo,hi=np.percentile(q,.05,0),np.percentile(q,99.95,0)
    for look in views(lo,hi):
        a,_,z=c.draw(look,[(m,(0,),False)]); g,_,zg=c.draw(look,[(m,(1,),True)]); ok=(a>=0)&(z<=zg+1e-4)
        i=a[ok]; w=(z[ok].astype(float)*2*look[2]/SIZE)**2; s=np.bincount(i,w,len(T)); p=np.bincount(i,minlength=len(T)); s[p<2]=0; best=np.maximum(best,s); n+=p>1
        k=(a>=0)&(z>zg+1e-4); i=a[k]; through+=np.bincount(i,minlength=len(T)); close+=np.bincount(i,(z[k]-zg[k]<deep[g[k]]).astype(float),len(T))
    c.free(m); return best,n,np.where(through>5,close/np.maximum(through,1),0)
def area(t): return np.linalg.norm(np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]),axis=1)/2
def parts(B):
    """for a refit.Body: list of (surface seen, places) per part, badges and meshes with holes count as open"""
    from refit import clear,kind,tag
    L=[x for x in B.P if not (clear(B.mat(x)) and kind(B.mat(x))!="glass")]; T=np.concatenate([x["t"] for x in L]); gl=np.concatenate([np.full(len(x["t"]),kind(B.mat(x))=="glass") for x in L]); bk=np.concatenate([np.full(len(x["t"]),x["back"]) for x in L])
    cv=np.concatenate([np.full(len(x["t"]),tag(B.mat(x)["name"])[:2] in ("lf","lt")) for x in L]); s,n,e=seen(T,gl,bk,cv); at=np.cumsum([0]+[len(x["t"]) for x in L]); return {id(x):(s[a:b],n[a:b],e[a:b]) for x,a,b in zip(L,at,at[1:])}
def shows(t,s,n,close=None):
    """seen well enough to matter: 1 cm2, or a good part of a small triangle. With close: also the frames that lie right behind the glass"""
    k=(n>0)&((s>1e-4)|(s>.06*area(t))); return k if close is None else k|(close>.6)
if __name__=="__main__":
    from refit import Body,tag
    for p in sys.argv[1:]:
        q=Path(p); q=q if q.suffix==".glb" else (q if q.is_dir() else R/"cars"/p)/"body.glb"; B=Body(q); S=parts(B); D={}
        for x in B.P:
            t=tag(B.mat(x)["name"])
            if id(x) in S and t[:2] in ("is","id","it"): k=shows(x["t"],*S[id(x)][:2]); d=D.setdefault(t[:2],[0,0,{},0]); a=area(x["t"]); d[0]+=a.sum(); d[1]+=a[k].sum(); d[3]+=a[S[id(x)][2]>.6].sum(); d[2][x["node"]]=d[2].get(x["node"],0)+a[k].sum()
        print(q.parent.name,{k:(round(v[0],2),round(v[1],3),'behind glass',round(v[3],3),{a:round(b,3) for a,b in sorted(v[2].items(),key=lambda z:-z[1])[:5]}) for k,v in D.items()})
