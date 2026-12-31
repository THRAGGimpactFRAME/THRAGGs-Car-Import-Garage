"""outline.py: smooth edges for drawings and letters (used by livery_c.py, the proposal for livery.py). Instead of square cells the edge
of the drawing is followed as a line, the outline around it lies at an exact distance, and both are cut into one net of
triangles that share their points: no steps, no gaps, no overlap."""
import numpy as np
def follow(F,level=.5):
    """edges of F > level as closed loops of points (x, y = column, row), larger values on the left hand side of the walk"""
    F=np.pad(np.asarray(F,float),1,constant_values=-1e3 if level<=0 else 0.)-level; F[F==0]=1e-9; a,b,c,d=F[:-1,:-1],F[:-1,1:],F[1:,1:],F[1:,:-1]; code=(a>0)*1+(b>0)*2+(c>0)*4+(d>0)*8; ys,xs=np.nonzero((code>0)&(code<15)); nxt={}; at={}
    def cross(e,y,x):   # edge of a cell -> name of the grid line and the point on it
        if e in (0,2): y=y+(e==2); f,g=F[y,x],F[y,x+1]; k=(0,y,x); p=(x+f/(f-g),y)
        else: x=x+(e==1); f,g=F[y,x],F[y+1,x]; k=(1,y,x); p=(x,y+f/(f-g))
        at[k]=p; return k
    way={1:[(3,0)],2:[(0,1)],3:[(3,1)],4:[(1,2)],6:[(0,2)],7:[(3,2)],8:[(2,3)],9:[(2,0)],11:[(2,1)],12:[(1,3)],13:[(1,0)],14:[(0,3)]}
    for y,x in zip(ys.tolist(),xs.tolist()):
        k=int(code[y,x])
        if k in (5,10): m=F[y:y+2,x:x+2].mean()>0; w={(5,True):[(1,0),(3,2)],(5,False):[(3,0),(1,2)],(10,True):[(0,3),(2,1)],(10,False):[(0,1),(2,3)]}[k,bool(m)]
        else: w=way[k]
        for i,o in w: nxt[cross(i,y,x)]=cross(o,y,x)
    loops=[]
    while nxt:
        k,v=nxt.popitem(); o=[k]
        while v!=o[0]: o.append(v); v=nxt.pop(v)
        loops.append(np.array([at[q] for q in o],float)-1)
    return loops
def area(o): x,y=o.T; return float((x*np.roll(y,-1)-np.roll(x,-1)*y).sum()/2)
def calm(o,k=4): return sum(np.roll(o,j,0) for j in range(-k,k+1))/(2*k+1) if len(o)>12*k else o   # single stray pixels of the picture smoothed out
def thin(o,tol):
    """fewer points: nothing moves by more than tol"""
    n=len(o); i0=int(np.hypot(*(o-o.mean(0)).T).argmax()); o=np.roll(o,-i0,0); i1=int(np.hypot(*(o-o[0]).T).argmax()); q=np.r_[o,o[:1]]; keep={0,i1}; todo=[(0,i1),(i1,n)]
    while todo:
        a,b=todo.pop()
        if b-a<2: continue
        e=q[b]-q[a]; l=np.hypot(*e); r=q[a+1:b]-q[a]; t=np.clip((r@e)/(l*l+1e-30),0,1); d=np.hypot(*(r-t[:,None]*e).T); j=int(d.argmax())
        if d[j]>tol: j+=a+1; keep.add(j); todo+=[(a,j),(j,b)]
    return o[sorted(keep)]
def inside(loops,p):
    k=np.zeros(len(p),int); x,y=p[:,0:1],p[:,1:2]
    for o in loops:
        a,b=o,np.roll(o,-1,0)
        for s in range(0,len(p),4000):
            X,Y=x[s:s+4000],y[s:s+4000]; h=(a[:,1]>Y)!=(b[:,1]>Y); d=np.where(b[:,1]==a[:,1],1e-30,b[:,1]-a[:,1]); k[s:s+4000]+=(h&(X<(b[:,0]-a[:,0])*(Y-a[:,1])/d+a[:,0])).sum(1)
    return k%2>0
def away(loops,p,far):
    """distance of the points p to the nearest line of the loops; farther than 'far' is only roughly right"""
    A=np.concatenate(loops); B=np.concatenate([np.roll(o,-1,0) for o in loops]); out=np.full(len(p),1e9); box=np.floor(p/(4*far)).astype(int); u,ix=np.unique(box,axis=0,return_inverse=True); ix=ix.ravel(); lo,hi=np.minimum(A,B),np.maximum(A,B)
    for n,q in enumerate(u):
        l,h=q*4*far-far,q*4*far+5*far; k=((hi>=l)&(lo<=h)).all(1)
        if not k.any(): continue
        a,e=A[k],(B-A)[k]; m=np.flatnonzero(ix==n)
        for s in range(0,len(m),2000): i=m[s:s+2000]; r=p[i][:,None]-a; t=np.clip((r*e).sum(2)/((e*e).sum(1)+1e-30),0,1); out[i]=np.sqrt(((r-t[...,None]*e)**2).sum(2)).min(1)
    return out
def ring(loops,r,step=1.,tol=.1,hole=0.):
    """loops at distance r outside (r < 0: inside) the shape; holes smaller than 'hole' (area) are closed"""
    P=np.concatenate(loops); m=abs(r)+3*step; lo=P.min(0)-m; n=np.ceil((P.max(0)+m-lo)/step).astype(int)+1; X,Y=np.meshgrid(np.arange(n[0]),np.arange(n[1])); p=np.c_[X.ravel(),Y.ravel()]*step+lo
    d=away(loops,p,m)*np.where(inside(loops,p),1,-1); o=[thin(q*step+lo,tol) for q in follow(d.reshape(n[1],n[0])+r,0.)]; big=max(abs(area(q)) for q in o); s=np.sign(area(max(o,key=lambda q:abs(area(q)))))
    return [q for q in o if len(q)>2 and (area(q)*s>0 or -area(q)*s>hole) and abs(area(q))>1e-6*big]
def pieces(fill,outer=None,inner=None):
    """one net over all loops: triangles of the fill, triangles between inner (or the fill's own edge) and outer"""
    import roundel; L=[*(fill or []),*(outer or []),*(inner or [])]; P=np.concatenate(L); E=[]; i=0
    for o in L: j=np.arange(len(o))+i; E+=zip(j.tolist(),np.roll(j,-1).tolist()); i+=len(o)
    c=(P.min(0)+P.max(0))/2; k=np.ptp(P,axis=0).max()/2; T=roundel.net((P-c)/k,E); m=P[T].mean(1); f=inside(fill,m) if fill else np.zeros(len(T),bool); e=(inside(outer,m)&~(inside(inner,m) if inner else f)) if outer else np.zeros(len(T),bool)
    return P[T[f]],P[T[e&~f]]
def polys(T,size):   # for lay(): triangles in picture space and their boxes
    T=T/np.array(size,float); return list(T),T.min(1),T.max(1)
