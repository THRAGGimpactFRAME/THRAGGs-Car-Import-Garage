"""roundel.py: the BMW roundel as exact shapes (no picture masks). Used by livery.py for zones with "roundel".
Everything is one flat net in badge coordinates (circle of radius 1, y up, seen from outside): black ring with the letters
B M W left open, two blue and two white quarters, and the silver in between (rims, cross, letters). All neighbours share
the same points, so there are no gaps, no overlaps and no loose cells.
usage: roundel.py glyphs <raw.json>     letters (Arial Bold, points from System.Drawing) -> roundel_letters.json
       roundel.py measure <car>...      reads circles and letters out of the car's own badge picture -> "roundels" in settings.json
       roundel.py check <car>...        measures and draws the badges in body.glb -> tools/logs/badge/<car>-front.png, -rear.png"""
import json,math,sys; from pathlib import Path; import numpy as np
HERE=Path(__file__).parent; LETTERS=HERE/"roundel_letters.json"
# ---------- flat net: Delaunay by point insertion and edge flips, then the outlines forced in ----------
def net(P,E):
    """P points, E edges that must exist. Returns triangles (counterclockwise) of the outline's inside."""
    rng=np.random.default_rng(3); n=len(P); Q=[tuple(p) for p in P+rng.uniform(-2e-7,2e-7,P.shape)]+[(-40.,-30.),(41.,-31.),(.5,45.)]   # a hair of noise only for the decisions
    area=lambda a,b,c:(Q[b][0]-Q[a][0])*(Q[c][1]-Q[a][1])-(Q[b][1]-Q[a][1])*(Q[c][0]-Q[a][0])
    def inside(a,b,c,d):
        ax,ay=Q[a][0]-Q[d][0],Q[a][1]-Q[d][1]; bx,by=Q[b][0]-Q[d][0],Q[b][1]-Q[d][1]; cx,cy=Q[c][0]-Q[d][0],Q[c][1]-Q[d][1]
        return (ax*ax+ay*ay)*(bx*cy-cx*by)-(bx*bx+by*by)*(ax*cy-cx*ay)+(cx*cx+cy*cy)*(ax*by-bx*ay)>1e-13
    edge={}   # directed edge -> the point opposite
    def add(a,b,c): edge[a,b]=c; edge[b,c]=a; edge[c,a]=b
    def cut(a,b,c): [edge.pop(e) for e in ((a,b),(b,c),(c,a))]
    fixed=set()
    def legal(todo):
        while todo:
            a,b=todo.pop()
            if (a,b) in fixed or (b,a) in fixed or (a,b) not in edge or (b,a) not in edge: continue
            c,d=edge[a,b],edge[b,a]
            if inside(a,b,c,d) and area(c,d,b)>0 and area(d,c,a)>0: cut(a,b,c); cut(b,a,d); add(c,d,b); add(d,c,a); todo+=[(a,d),(d,b),(b,c),(c,a)]
    add(n,n+1,n+2)
    for p in rng.permutation(n).tolist():
        a,b=next(iter(edge)); c=edge[a,b]
        for _ in range(9999):   # walk to the triangle that holds p
            for u,v in ((a,b),(b,c),(c,a)):
                if area(u,v,p)<0: a,b=v,u; c=edge[a,b]; break
            else: break
        cut(a,b,c); add(a,b,p); add(b,c,p); add(c,a,p); legal([(a,b),(b,c),(c,a)])
    cross=lambda a,b,c,d: len({a,b,c,d})==4 and area(a,b,c)*area(a,b,d)<0 and area(c,d,a)*area(c,d,b)<0
    for a,b in E:
        a,b=int(a),int(b); todo=[e for e in edge if e[0]<e[1] and cross(a,b,*e)]; new=[]
        while todo:
            c,d=todo.pop(0); u,v=edge[c,d],edge[d,c]
            if area(u,v,d)>0 and area(v,u,c)>0:
                cut(c,d,u); cut(d,c,v); add(u,v,d); add(v,u,c); (todo if cross(a,b,u,v) else new).append((u,v))
            else: todo.append((c,d))
        assert (a,b) in edge,("outline not in the net",a,b); fixed.add((a,b)); legal([e for e in new if e!=(a,b) and e!=(b,a)])
    T=[(a,b,c) for (a,b),c in edge.items() if a<b and a<c and max(a,b,c)<n]
    return np.array(T)
# ---------- the shapes ----------
def letters(f):
    """outlines of B, M and W on the badge: list of (letter, [outer, holes..])"""
    out=[]; raw=json.loads(LETTERS.read_text())
    for k,turn in (("B",f["letter_turn"]),("M",0.),("W",-f["letter_turn"])):
        t=math.radians(turn); c,s=math.cos(t),math.sin(t); L=[]
        for o in raw[k]:
            q=np.array(o)*[f["cap"]*f.get("wide",1.),f["cap"]]+[0,f["base"]]; L.append(q@np.array([[c,s],[-s,c]]))
        out.append((k,L))
    return out
def circle(r,n): t=np.arange(n)*2*math.pi/n+math.pi/2; return np.c_[r*np.cos(t),r*np.sin(t)]
def quarter(r,g,k,n):
    """quarter k (0 = right top, then counterclockwise) of a circle r with half the cross width g cut off"""
    a=math.asin(g/r); t=np.linspace(a,math.pi/2-a,n+1); p=np.r_[[[g,g]],np.c_[r*np.cos(t),r*np.sin(t)]]; c,s=[(1,0),(0,1),(-1,0),(0,-1)][k]; return p@np.array([[c,s],[-s,c]])
def inpoly(o,q):
    x,y=q[:,0:1],q[:,1:2]; a,b=o,np.roll(o,-1,0); k=(a[:,1]>y)!=(b[:,1]>y); d=np.where(b[:,1]==a[:,1],1e-30,b[:,1]-a[:,1]); return ((k&(x<(b[:,0]-a[:,0])*(y-a[:,1])/d+a[:,0])).sum(1)%2)>0
def shapes(f,extra=None,N=96):
    """f: ring_out, ring_in, quarter, cross (half its width), cap, base, letter_turn, wide; all in parts of the outer circle.
    Returns points, {"ring","blue","white","silver"[,"outer"]: triangles}, exact areas, outer loop. extra: an outer band up to that radius (> 1)."""
    P=[]; E=[]; loops={}
    def loop(name,o):
        i=sum(map(len,P)); P.append(o); j=np.arange(len(o))+i; E.extend(zip(j,np.roll(j,-1))); loops.setdefault(name,[]).append(o); return j
    if extra: rim=loop("extra",circle(extra,N)); loop("outer",circle(1.,N))
    else: rim=loop("outer",circle(1.,N))
    loop("ring_out",circle(f["ring_out"],N)); loop("ring_in",circle(f["ring_in"],N))
    for _,L in letters(f): loop("letter",L[0]); [loop("hole",h) for h in L[1:]]
    for k in range(4): loop("white" if k%2==0 else "blue",quarter(f["quarter"],f.get("cross",.013),k,N//4-2))
    S=[]   # a few points inside, so the net follows the dome
    for k in range(4):
        for r,m in ((.36,2),(.68,3)):
            t=math.pi/2*(k+(np.arange(m)+.5)/m); S.append(f["quarter"]*r*np.c_[np.cos(t),np.sin(t)])
    t=np.radians(np.arange(150,391,12)); S.append((f["ring_in"]+f["ring_out"])/2*np.c_[np.cos(t),np.sin(t)])
    if extra: S.append(circle((1+extra)/2,N//2))
    V=np.concatenate(P+S); T=net(V,E); c=V[T].mean(1); r=np.hypot(*c.T); at=lambda n: np.any([inpoly(o,c) for o in loops[n]],0)
    ring_o,ring_i=inpoly(loops["ring_out"][0],c),inpoly(loops["ring_in"][0],c); let=at("letter")&~at("hole"); out=~inpoly(loops["outer"][0],c); b,w=at("blue"),at("white"); ring=ring_o&~ring_i&~let
    Z=dict(ring=T[ring],blue=T[b],white=T[w],silver=T[~ring&~b&~w&~out]); A=lambda o: abs(np.sum(o[:,0]*np.roll(o[:,1],-1)-o[:,1]*np.roll(o[:,0],-1)))/2; a=lambda n: sum(map(A,loops[n]))
    X=dict(ring=a("ring_out")-a("ring_in")-a("letter")+a("hole"),blue=a("blue"),white=a("white")); X["silver"]=a("outer")-sum(X.values())
    if extra: Z["outer"]=T[out]; X["outer"]=a("extra")-a("outer")
    return V,Z,X,rim
if __name__=="__main__" and sys.argv[1]=="glyphs":
    raw=json.loads(Path(sys.argv[2]).read_text(encoding="utf-8-sig")); out={}
    for k in "BMW":
        p=np.array(raw[k]["pts"]); t=[v&7 for v in raw[k]["types"]]; starts=[i for i,v in enumerate(t) if v==0]+[len(p)]; L=[]
        for a,e in zip(starts,starts[1:]):
            o=[p[a]]; i=a+1
            while i<e:
                if t[i]==1: o.append(p[i]); i+=1
                else:
                    c=[o[-1],*p[i:i+3]]; m=max(1,round(math.degrees(abs((lambda u,v: math.atan2(u[0]*v[1]-u[1]*v[0],u@v))(c[1]-c[0],c[3]-c[2])))/15))   # a step every 15 degrees of bend
                    o+=[(1-s)**3*c[0]+3*s*(1-s)**2*c[1]+3*s*s*(1-s)*c[2]+s**3*c[3] for s in np.arange(1,m+1)/m]; i+=3
            o=np.array(o); L.append(o[np.linalg.norm(o-np.roll(o,1,0),axis=1)>1])
        q=np.concatenate(L); y1,h=905.273,905.273-189.453; x0=(q[:,0].min()+q[:,0].max())/2
        def lean(o):   # points on a straight line go
            while True:
                u,v=o-np.roll(o,1,0),np.roll(o,-1,0)-o; s=abs(u[:,0]*v[:,1]-u[:,1]*v[:,0])/np.linalg.norm(u+v,axis=1); i=s.argmin()
                if s[i]>.8: return o
                o=np.delete(o,i,0)
        out[k]=[np.round(np.c_[(o[:,0]-x0)/h,(y1-o[:,1])/h],5).tolist() for o in map(lean,L)]; print(k,[len(o) for o in out[k]])
    LETTERS.write_text(json.dumps(out)); sys.exit()
# ---------- on the car ----------
def build(f,t,u,N=88):
    """f: one entry of "roundels"; t: the model's own badge triangles in car space (n,3,3), u: their picture coordinates (n,3,2).
    f["disc"] radius in mm; f["side"] rolled edge [[radius mm, mm below the edge],..]; f["mount"] {"mat","side"} the holder around it; f["band"] radius of an outer
    band that keeps the car's picture. Returns {name: (points (m,3,3), normals, uv)} in car space, and the frame."""
    basis=lambda x,y:np.stack([np.ones_like(x),x,y,x*x-y*y,x*y],-1)
    if "at" in f:   # a car without a badge: f["at"] {"center","normal"} in car space, t = the body around it; the disc follows the body, a last side depth of null reaches down to it all round
        n=np.array(f["at"]["normal"],float); n[0]=0; n/=np.linalg.norm(n); right=np.cross([0,1,0],n); right/=np.linalg.norm(right); B=np.stack([right,np.cross(n,right),n],1); c=np.array(f["at"]["center"],float); q=(t-c)@B; R=Ro=f["disc"]/1000; band=None; old=f["disc"]; turn=0.
        def ground(p):   # highest body surface under each point
            x,y=p[:,0:1],p[:,1:2]; a,b_,c_=q[:,0],q[:,1],q[:,2]; d=(b_[:,0]-a[:,0])*(c_[:,1]-a[:,1])-(b_[:,1]-a[:,1])*(c_[:,0]-a[:,0]); k=abs(d)>1e-12; a,b_,c_,d=a[k],b_[k],c_[k],d[k]
            u_=((x-a[:,0])*(c_[:,1]-a[:,1])-(y-a[:,1])*(c_[:,0]-a[:,0]))/d; v_=((b_[:,0]-a[:,0])*(y-a[:,1])-(b_[:,1]-a[:,1])*(x-a[:,0]))/d; z=a[:,2]+u_*(b_[:,2]-a[:,2])+v_*(c_[:,2]-a[:,2])
            z=np.where((u_>-1e-6)&(v_>-1e-6)&(u_+v_<1+1e-6)&(abs(z)<.012),z,-np.inf).max(1); assert np.isfinite(z).all(),"no body under the badge"; return z
        s=circle(R,72); C=np.linalg.lstsq(basis(*s.T),ground(s),rcond=None)[0]; dome=f.get("dome",2.6)/1000; s=np.concatenate([circle(R*k,72) for k in np.arange(.04,1.001,.04)]); lift=(ground(s)-basis(*s.T)@C-dome*(1-(s**2).sum(1)/R**2)).max()+f.get("clear",1.2)/1000
        k=circle(f["side"][-1][0]/1000,360); e=circle(R,360); drop=(basis(*e.T)@C+lift-ground(k)).max()*1000+.4; f=dict(f,side=[[r_,drop if h_ is None else h_] for r_,h_ in f["side"]]); print("   on the body: lift %.2f mm, side %.2f mm deep"%(lift*1000,drop))
    else:
        nr=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]); n=nr.sum(0); n/=np.linalg.norm(n); assert abs(n[0])<.03,n; n[0]=0; n/=np.linalg.norm(n); right=np.cross([0,1,0],n); right/=np.linalg.norm(right); B=np.stack([right,np.cross(n,right),n],1)
        p=t.reshape(-1,3); c=(p.min(0)+p.max(0))/2; q=(p-c)@B; d=np.hypot(*q[:,:2].T)
        a_=np.radians(np.arange(0,360,3)); way=np.c_[np.cos(a_),np.sin(a_)]
        for _ in range(3): x=fitcircle(q[np.unique((q[:,:2]@way.T).argmax(0))][:,:2]*1000); q[:,:2]-=np.array(x[:2])/1000; c=c+B[:,0]*x[0]/1000+B[:,1]*x[1]/1000   # the outermost points
        old=x[2]; R=f["disc"]/1000; band=f.get("band"); assert .9<(band or f["disc"])/old<1.03,("disc and old badge differ",f["disc"],old)
        flat=(nr@n)/np.linalg.norm(nr,axis=1)>.8; uv=u[flat].reshape(-1,2); xy=q.reshape(-1,3,3)[flat].reshape(-1,3)[:,:2]; w=np.array([f["cx"],f["cy"]])/f["size"]; k=np.hypot(*(uv-w).T)<1.6*(band or f["disc"])/f["disc"]*f["r_outer"]/f["size"]; k&=np.hypot(*xy.T)>.3*R
        M=np.linalg.lstsq(np.c_[uv[k]-w,np.ones(k.sum())],xy[k],rcond=None)[0]; turn=math.degrees(math.atan2(M[1,0],-M[1,1])); assert M[0,0]*-M[1,1]>0 and abs(turn)<2,("badge turned or mirrored",M,turn)
        A,rng=q.reshape(-1,3,3)[flat],np.random.default_rng(1); s=np.einsum("kj,tjc->tkc",rng.dirichlet([1,1,1],80),A).reshape(-1,3); s=np.r_[s,A.reshape(-1,3)]; r=np.hypot(*s[:,:2].T)/((band or f["disc"])/1000); top=s[r<.12][:,2].max(); k=(r>.9)&(r<1.0); s=s[k]
        basis=lambda x,y:np.stack([np.ones_like(x),x,y,x*x-y*y,x*y],-1); C=np.linalg.lstsq(basis(s[:,0],s[:,1]),s[:,2],rcond=None)[0]; Ro=(band or f["disc"])/1000; dome=min(max(.8*(top-C[0]),.0012),f.get("dome",3.6)/1000); lift=f.get("lift",0)/1000
    hgt=lambda x,y: basis(x,y)@C+dome*(1-(x*x+y*y)/Ro**2)+lift
    def nor(x,y): g=np.stack([-(C[1]+2*C[3]*x+C[4]*y-2*dome*x/Ro**2),-(C[2]-2*C[3]*y+C[4]*x-2*dome*y/Ro**2),np.ones_like(x)],-1); return g/np.linalg.norm(g,axis=-1)[...,None]
    V,Z,X,rim=shapes(f,band/f["disc"] if band else None,N); G=np.c_[V*R,hgt(*(V*R).T)]; H=nor(*(V*R).T); pic=np.c_[f["cx"]+V[:,0]*f["r_outer"],f["cy"]-V[:,1]*f["r_outer"]]/f["size"]; out={}
    car=lambda a: np.round(c+a@B.T,6)
    for k,T in Z.items(): out[k]=(car(G[T]),H[T]@B.T,pic[T] if k=="outer" else V[T]/2+.5)
    b_=np.concatenate([circle(.97,44),circle(.6,16),circle(.28,6)]); T=net(b_,[(i,(i+1)%44) for i in range(44)]); g_=np.c_[b_*R,hgt(*(b_*R).T)-.0007]; out["back"]=(car(g_[T]),nor(*(b_*R).T)[T]@B.T,np.full((len(T),3,2),.5))   # silver floor .7 mm under it: never seen close by, but the far-away versions of the car are thinned part by part and may open a gap
    lay=[(G[rim],H[rim])]; ring=V[rim]/np.linalg.norm(V[rim],axis=1)[:,None]
    def strips(name,side,soft):
        L=[]; K=[]; e=G[rim][:,2]; j=np.roll(np.arange(N),-1)
        for i,(r_,h_) in enumerate(side):
            a,na=lay[-1]; b=np.c_[ring*r_/1000,e-h_/1000]; nx=side[i+1] if i+1<len(side) else None; g=b-a; sl=np.c_[ring*-g[:,2:],np.hypot(g[:,0],g[:,1])]; sl/=np.linalg.norm(sl,axis=1)[:,None]   # outward normal of this strip
            if nx: b2=np.c_[ring*nx[0]/1000,e-nx[1]/1000]-b; s2=np.c_[ring*-b2[:,2:],np.hypot(b2[:,0],b2[:,1])]; s2/=np.linalg.norm(s2,axis=1)[:,None]; nb=sl+s2; nb/=np.linalg.norm(nb,axis=1)[:,None]
            else: nb=sl
            na=na if i or soft else sl; L.append(np.concatenate([np.stack([a,b,b[j]],1),np.stack([a,b[j],a[j]],1)])); K.append(np.concatenate([np.stack([na,nb,nb[j]],1),np.stack([na,nb[j],na[j]],1)])); lay.append((b,nb))
        L,K=np.concatenate(L),np.concatenate(K); w=np.repeat(np.concatenate([np.stack([rim,rim,rim[j]],1),np.stack([rim,rim[j],rim[j]],1)])[None],len(side),0).reshape(-1,3); out[name]=(car(L),K@B.T,(pic[w]-f_c)*.985+f_c if band else V[w]/2+.5)
    f_c=np.array([f["cx"],f["cy"]])/f["size"]; strips("side",f["side"],True)
    if f.get("mount"): strips("mount",f["mount"]["side"],False)
    return out,dict(c=c,B=B,R=R,old=old,turn=turn,dome=dome*1000,edge=G[rim][:,2].min()*1000,edge_to=G[rim][:,2].max()*1000,areas={k:v*R*R for k,v in X.items()})
def redraw(f,S=1024,over=4):
    """a sharp picture of the whole badge with its outer bands: f["bands"] [[radius from, to, degrees from, to, color],..] in pixels of the old picture"""
    import io; from PIL import Image,ImageDraw
    W=S*over; k=W/f["size"]; im=Image.new("RGB",(W,W),(255,255,255)); d=ImageDraw.Draw(im); c=np.array([f["cx"],f["cy"]])*k
    for r0,r1,a0,a1,col in f["bands"]:
        t=np.radians(np.linspace(a0,a1,361)); w=np.c_[np.cos(t),-np.sin(t)]; d.polygon([tuple(p) for p in np.r_[c+w*r0*k,(c+w*r1*k)[::-1]]],fill=tuple(col))
    V,Z,_,_=shapes(f)
    for n,col in (("silver",(186,189,193)),("ring",(22,24,23)),("blue",(0,121,193)),("white",(255,255,255))):
        for q in V[Z[n]]: d.polygon([tuple(p) for p in c+q*[1,-1]*f["r_outer"]*k],fill=col)
    im=im.resize((S,S),Image.BOX); y,x=np.mgrid[:S,:S]; al=Image.fromarray(((np.hypot(x+.5-c[0]/over,y+.5-c[1]/over)<127*k/over)*255).astype("u1")); im.putalpha(al); o=io.BytesIO(); im.save(o,"PNG"); return o.getvalue()
# ---------- reading a badge picture ----------
def picture(car,mat):
    import io,struct; from PIL import Image
    d=(HERE.parent.parent/"cars"/car/"vehicle.glb").read_bytes(); n=struct.unpack_from("<I",d,12)[0]; g=json.loads(d[20:20+n]); b=d[28+n:]; im=g["images"][g["textures"][g["materials"][mat]["pbrMetallicRoughness"]["baseColorTexture"]["index"]]["source"]]; v=g["bufferViews"][im["bufferView"]]; o=v.get("byteOffset",0)
    return np.asarray(Image.open(io.BytesIO(d[28+n+o:28+n+o+v["byteLength"]])).convert("RGB")).astype(float)
def sample(a,x,y):
    x,y=x-.5,y-.5; i=np.clip(np.floor(x).astype(int),0,a.shape[1]-2); j=np.clip(np.floor(y).astype(int),0,a.shape[0]-2); u,v=x-i,y-j
    return a[j,i]*(1-u)*(1-v)+a[j,i+1]*u*(1-v)+a[j+1,i]*(1-u)*v+a[j+1,i+1]*u*v
def fitcircle(p):
    for _ in range(4):
        s=np.linalg.lstsq(np.c_[2*p,np.ones(len(p))],(p**2).sum(1),rcond=None)[0]; r=math.sqrt(s[2]+s[0]**2+s[1]**2); e=abs(np.hypot(*(p-s[:2]).T)-r); p=p[e<=max(.3,3*np.median(e))]
    return s[0],s[1],r,float(np.sqrt(np.mean((np.hypot(*(p-s[:2]).T)-r)**2))),len(p)
def measure(car,mat,guess):
    """circles of the picture in pixels (subpixel): centre, outer edge, black ring outside/inside, quarters; then the letters"""
    from PIL import Image,ImageDraw
    A=picture(car,mat); L=A.max(2); cx,cy,rq=guess; th=np.radians(np.arange(0,360,1.5)); deg=np.degrees(th); clean=((deg>12)&(deg<78))|((deg>102)&(deg<168))   # lower half: no letters, no cross
    r=np.arange(0,2.3*rq,.25); prof=lambda t: sample(L,cx+np.outer(np.cos(t),r),cy+np.outer(np.sin(t),r)); m=np.median(prof(th[clean&(deg<78)]),0)
    k=(r>1.02*rq)&(r<1.75*rq); dark=np.percentile(m[k],20); rim=m[(r>1.0*rq)&(r<1.75*rq)]; lvl=dark+.5*(min(m[(r>.9*rq)&(r<.96*rq)].max(),max(33.,dark+22))-dark); i=np.flatnonzero((r>1.3*rq)&(m<lvl))[0]; a=i; e=i
    while m[a-1]<lvl: a-=1
    while m[e+1]<lvl: e+=1
    def edge(at,sides=None,w=.05):   # exact place of a brightness step on every ray
        P=[]; t=th[clean]; S=prof(t); j0,j1=[int(round((at+q*rq*w)/.25)) for q in(-1,1)]
        for a_,s in zip(t,S):
            q=s[j0:j1+1]; lo,hi=q[:4].mean(),q[-4:].mean()
            if abs(hi-lo)<8: continue
            h=(lo+hi)/2; c=np.flatnonzero((q[:-1]-h)*(q[1:]-h)<=0)
            if len(c): c=c[abs(c-len(q)/2).argmin()]; x=r[j0+c]+.25*(h-q[c])/(q[c+1]-q[c]+1e-9); P.append((cx+x*math.cos(a_),cy+x*math.sin(a_)))
        return fitcircle(np.array(P))
    o=edge(r[e]); cx0,cy0=cx,cy; cx,cy=o[0],o[1]; o=edge(o[2]); inn=edge(r[a],w=.02); m=np.median(prof(th[clean&(deg<78)]),0)
    j=int((o[2]+.022*o[2])/.25); plate=np.median(m[j-2:j+3]); j+=1
    while abs(m[j]-plate)<.2*plate and j<len(m)-1: j+=1
    R=r[j]; sat=A.max(2)-A.min(2); S=sample(sat,cx+np.outer(np.cos(th),r),cy+np.outer(np.sin(th),r)); S=np.median(S[(deg>12)&(deg<78)],0); h=S[int(.7*rq/.25)]/2; q=r[np.flatnonzero((r>.7*rq)&(S<h))[0]]
    f=dict(cx=round(o[0],2),cy=round(o[1],2),r_outer=round(float(R),2),ring_out=round(o[2]/R,4),ring_in=round(inn[2]/R,4),quarter=round(min(float(q/R),inn[2]/R-.026),4),size=A.shape[1]); print(car,mat,f,"rest error px: outer %.2f (%d rays) inner %.2f (%d), centre of the inner circle %.2f %.2f away"%(o[3],o[4],inn[3],inn[4],inn[0]-o[0],inn[1]-o[1]))
    N=560; g=(np.arange(N)+.5)/N*2-1; X,Y=np.meshgrid(g,-g); I=sample(L,o[0]+X*R,o[1]-Y*R); D=np.hypot(X,Y); band=(D>f["ring_in"]+.03)&(D<f["ring_out"]-.03)&(Y>-.05); I=np.clip(I,None,np.percentile(I[band],97))
    def score(p):   # how well the letters lie on the drawn ones
        im=Image.new("L",(N,N)); d=ImageDraw.Draw(im); px=lambda o:[tuple(x) for x in np.c_[(o[:,0]+1)*N/2,(1-o[:,1])*N/2]]
        for _,Q in letters(dict(cap=p[0],base=p[1],letter_turn=p[2],wide=p[3])): d.polygon(px(Q[0]),fill=1); [d.polygon(px(h),fill=0) for h in Q[1:]]
        return np.corrcoef(np.asarray(im)[band],I[band])[0,1]
    best=[.25,.655,45.,1.]; b=score(best); st=[.03,.03,4.,.1]
    while st[0]>.0009:
        moved=False
        for i in range(4):
            for s_ in(-1,1):
                t=list(best); t[i]+=s_*st[i]; v=score(t)
                if v>b: b,best,moved=v,t,True
        if not moved: st=[x/2 for x in st]
    lo=max(best[1],f["ring_in"]+.04); w=.5*best[3]*best[0]; hi=min(best[1]+best[0],math.sqrt((f["ring_out"]-.035)**2-w*w)); best[1],best[0]=lo,hi-lo   # keep some black around the letters
    f.update(cap=round(best[0],4),base=round(best[1],4),letter_turn=round(best[2],2),wide=round(best[3],3)); print("   letters",best,"likeness %.3f"%b); return {k:v if isinstance(v,int) else float(v) for k,v in f.items()}
if __name__=="__main__" and sys.argv[1]=="measure":
    from PIL import Image
    for car in sys.argv[2:]:
        c=HERE.parent.parent/"cars"/car; s=json.loads((c/"settings.json").read_text(encoding="utf-8")); s.setdefault("roundels",{})
        for z in s["zones"]:
            if z["name"] not in("logo_f","logo_r"): continue
            m=np.asarray(Image.open(c/z["image"]).convert("RGBA"))[...,3]>127; ys,xs=np.nonzero(m); y0,y1=np.percentile(ys,[.2,99.8]); x0,x1=np.percentile(xs,[.2,99.8]); k=picture(car,z["mats"][0]).shape[1]/m.shape[1]
            f=measure(car,z["mats"][0],((x0+x1+1)/2*k,(y0+y1+1)/2*k,(y1-y0+x1-x0+2)/4*k)); n="front" if z["name"]=="logo_f" else "rear"; s["roundels"][n]={**s["roundels"].get(n,{}),**f}
            for y in s["zones"]:
                if y["name"] in(z["name"],z["name"].replace("logo","edge"),z["name"].replace("logo","white")): y["roundel"]=n
        (c/"settings.json").write_text(json.dumps(s,indent=1),encoding="utf-8")
# ---------- looking at the finished body.glb ----------
def check(car,S=1600,over=2):
    import io,struct; from PIL import Image,ImageDraw; sys.path.insert(0,str(HERE)); from islands import nodes
    c=HERE.parent.parent/"cars"/car; s=json.loads((c/"settings.json").read_text(encoding="utf-8")); d=(c/"body.glb").read_bytes(); n=struct.unpack_from("<I",d,12)[0]; g=json.loads(d[20:20+n]); b=d[28+n:]; acc,N=nodes(g,b); D=[]; ok=True; pics={}
    def pic(m):
        if m not in pics:
            t=g["materials"][m].get("pbrMetallicRoughness",{}).get("baseColorTexture")
            if t is None: pics[m]=None
            else: v=g["bufferViews"][g["images"][g["textures"][t["index"]]["source"]]["bufferView"]]; o=v.get("byteOffset",0); pics[m]=np.asarray(Image.open(io.BytesIO(b[o:o+v["byteLength"]])).convert("RGB")).astype(float)
        return pics[m]
    for i,x,m in N:
        for p in g["meshes"][x["mesh"]]["primitives"]:
            v=acc(p["attributes"]["POSITION"]).astype(float); w=(np.c_[v,np.ones(len(v))]@m.T)[:,:3]; f=acc(p["indices"]).reshape(-1,3).astype(int); q=acc(p["attributes"]["NORMAL"]).astype(float)@np.linalg.inv(m)[:3,:3]; D.append((x["name"],p["material"],w[f],q[f],acc(p["attributes"]["TEXCOORD_0"]).astype(float)[f] if "TEXCOORD_0" in p["attributes"] else np.zeros((len(f),3,2))))
    name=lambda m: g["materials"][m]["name"]
    for side in ("front","rear"):
        e="_f" if side=="front" else "_r"; f=s["roundels"][side]; node=next(z["node"] for z in s["zones"] if z["name"]=="edge"+e); own={}; bx=next(z["box"] for z in s["zones"] if z["name"]=="edge"+e)
        for k,z in (("ring","carpaint zone edge"+e),("blue","carpaint zone logo"+e),("white","carpaint zone white"+e)): own[k]=[t for t in D if name(t[1])==z]; assert len(own[k])==1,(car,k,len(own[k]))
        T=own["ring"][0][2]; nr=np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]).sum(0); nr[0]=0; nr/=np.linalg.norm(nr); right=np.cross([0,1,0],nr); right/=np.linalg.norm(right); B=np.stack([right,np.cross(nr,right),nr],1); a=T.reshape(-1,3)@B; cc=(a.min(0)+a.max(0))/2; ce=cc@B.T; R=f["disc"]/1000; ext=max([f.get("band",f["disc"])]+[r for r,_ in f["side"]]+[r for r,_ in f.get("mount",{}).get("side",[])])/1000
        L=[]
        for nm,m,t,q,u in D:
            a=(t-ce)@B; k=(a[...,0].min(1)<ext*1.15)&(a[...,0].max(1)>-ext*1.15)&(a[...,1].min(1)<ext*1.15)&(a[...,1].max(1)>-ext*1.15)&(a[...,2].max(1)>-.03)&(a[...,2].min(1)<.03)
            if k.any(): L.append((nm,m,a[k],q[k]@B,u[k]))
        near=lambda t: np.hypot(*t.mean(1)[:,:2].T)<ext*1.02
        disc=[(k,own[k][0][2]) for k in own]+[("silver",t) for nm,m,t,_,u_ in D if name(m)=="vehicle_mesh badge silver" and nm==node for t in [t[(np.ptp(u_,axis=1).max(1)>0)&near((t-ce)@B)&(abs(((t-ce)@B)[...,2]).max(1)<.03)]]]
        # numbers: areas, facing, one closed net
        V,Z,X,_=shapes(f,f["band"]/f["disc"] if f.get("band") else None,88); res=[]
        for k,t in disc[:3]:
            a=(t-ce)@B; q=((a[:,1]-a[:,0])[:,0]*(a[:,2]-a[:,0])[:,1]-(a[:,1]-a[:,0])[:,1]*(a[:,2]-a[:,0])[:,0])/2; r=q.sum()/(X[k]*R*R); res.append("%s %.3f%% of the exact area, %d triangles, facing in %d"%(k,100*r,len(t),(q<=0).sum())); ok&=abs(r-1)<2e-3 and (q>0).all()
        al=np.concatenate([t for _,t in disc]+[t for nm,m,t,_,_ in D if f.get("band") and nm==node and m==next(z["mats"][0] for z in s["zones"] if z["name"]=="edge"+e) for t in [t[near((t-ce)@B)&(abs(((t-ce)@B)[...,2]).max(1)<.03)]]]); key,ix=np.unique(np.round(al.reshape(-1,3)*1e6/4).astype(int),axis=0,return_inverse=True); ix=ix.ravel().reshape(-1,3); E=np.concatenate([ix[:,[0,1]],ix[:,[1,2]],ix[:,[2,0]]]); K=set(map(tuple,E.tolist())); lone=[a for a in K if a[::-1] not in K]; twice=len(E)-len(K)
        rl=np.hypot(*((key[[a[0] for a in lone]]*4e-6-ce)@B)[:,:2].T)*1000; res.append("open edges %d (only the outer end: radius %.2f to %.2f mm), doubled edges %d"%(len(lone),rl.min(),rl.max(),twice)); ok&=twice==0 and rl.min()>f["side"][-1][0]-.1
        # picture: height map from outside
        W=S*over; h=ext*1.12; Zb=np.full((W,W),-9.); Id=np.full((W,W),-1,int); C=np.zeros((W,W,3)); Nn=np.zeros((W,W,3)); Zo=np.full((W,W),-9.); mine=lambda nm,m,t: name(m).startswith("carpaint zone") or name(m)=="vehicle_mesh badge silver"
        base={"carpaint zone edge"+e:((200,40,40),(14,14,15)),"carpaint zone logo"+e:((40,180,60),(0,102,177)),"carpaint zone white"+e:((235,220,40),(238,238,238)),"vehicle_mesh badge silver":((186,189,193),)*2}; C2=np.zeros((W,W,3))
        for j,(nm,m,t,q,u) in enumerate(L):
            im=pic(m); col=base.get(name(m)); disc_piece=col is not None or (f.get("band") and nm==node and m==next(z["mats"][0] for z in s["zones"] if z["name"]=="edge"+e))
            for a,qn,uv in zip(t,q,u):
                p=np.c_[(a[:,0]/h+1)*W/2-.5,(1-a[:,1]/h)*W/2-.5]; x0,y0=np.maximum(np.ceil(p.min(0)).astype(int),0); x1,y1=np.minimum(np.floor(p.max(0)).astype(int),W-1)
                if x1<x0 or y1<y0: continue
                dn=(p[1,0]-p[0,0])*(p[2,1]-p[0,1])-(p[1,1]-p[0,1])*(p[2,0]-p[0,0])
                if abs(dn)<1e-9: continue
                gx,gy=np.meshgrid(np.arange(x0,x1+1),np.arange(y0,y1+1)); w2=((p[1,0]-p[0,0])*(gy-p[0,1])-(p[1,1]-p[0,1])*(gx-p[0,0]))/dn; w1=((gx-p[0,0])*(p[2,1]-p[0,1])-(gy-p[0,1])*(p[2,0]-p[0,0]))/dn; w0=1-w1-w2; hit=(w0>=0)&(w1>=0)&(w2>=0)
                if not hit.any(): continue
                z=w0*a[0,2]+w1*a[1,2]+w2*a[2,2]; yy,xx=gy[hit],gx[hit]; z=z[hit]
                if not disc_piece: Zo[yy,xx]=np.maximum(Zo[yy,xx],z)
                up=z>Zb[yy,xx]; yy,xx,z=yy[up],xx[up],z[up]; Zb[yy,xx]=z; Id[yy,xx]=j; ww=np.stack([w0[hit][up],w1[hit][up],w2[hit][up]],1); Nn[yy,xx]=ww@qn
                if col: C[yy,xx],C2[yy,xx]=col
                elif im is not None and "body" not in name(m): r=ww@uv; r=r-np.floor(r); C[yy,xx]=C2[yy,xx]=im[np.clip((r[:,1]*im.shape[0]).astype(int),0,im.shape[0]-1),np.clip((r[:,0]*im.shape[1]).astype(int),0,im.shape[1]-1)]
                else: C[yy,xx]=C2[yy,xx]=(70,90,110)
        gg=((np.arange(W)+.5)/W*2-1)*h; X_,Y_=np.meshgrid(gg,-gg); P=np.c_[X_.ravel(),Y_.ravel()]/R; px=2*h/W/R; rad=np.hypot(X_,Y_).ravel()/R
        ids={k:[j for j,l in enumerate(L) if name(l[1])==n_] for k,n_ in (("ring","carpaint zone edge"+e),("blue","carpaint zone logo"+e),("white","carpaint zone white"+e))}
        for k,qs in (("blue",(1,3)),("white",(0,2))):
            for qq in qs:
                o=quarter(f["quarter"]-2*px,f.get("cross",.013)+2*px,qq,20); sel=np.zeros(W*W,bool); near_=rad<f["quarter"]; sel[near_]=inpoly(o,P[near_]); bad=int((~np.isin(Id.ravel()[sel],ids[k])).sum()); ok&=bad==0; res.append("%s quarter: %d of %d inner pixels not that color"%(k,bad,sel.sum()))
        inner=rad<(f.get("band") or f["disc"])/f["disc"]*.995; gap=(Zb-Zo).ravel()[inner&(Zo.ravel()>-1)]; low=gap.min()*1000 if len(gap) else 99.; ok&=low>.5; res.append("lowest height above anything under it %.2f mm"%low)
        out=[]
        lit=np.clip(Nn/np.maximum(1e-9,np.linalg.norm(Nn,axis=2))[...,None]@(np.array([-.45,.6,.66])),0,1)[...,None]; hv=np.array([-.25,.35,.9]); hv/=np.linalg.norm(hv); gl=np.clip(Nn@hv,0,1)[...,None]**60
        for im in (C,C2,np.clip(C2*(.35+.75*lit)+90*gl,0,255)): out.append(np.asarray(Image.fromarray(im.astype("u1")).resize((S,S),Image.BOX)))
        path=HERE.parent/"logs"/"badge"/("%s-%s.png"%(car,side)); Image.fromarray(np.concatenate(out,1)).save(path)
        print(car,side,"triangles",sum(len(t) for _,t in disc)); [print("   ",r) for r in res]
    print(car,"PASS" if ok else "FAIL"); return ok
if __name__=="__main__" and sys.argv[1]=="check": sys.exit(not all([check(c) for c in sys.argv[2:]]))
