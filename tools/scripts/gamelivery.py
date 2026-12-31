"""gamelivery.py <package folder> <new folder>: makes a finished car ready for the game's own picture liveries (shop slot 805d8f10). No build needed; the old package stays as it is.
Why: a livery of the game is one picture with flat views of the Phoenix (top, two sides, front, rear). The paint shader finds its place with the 3rd picture layout (UV2, slot 14) and asks a list with the panel number
of the point (4th byte of slot 12): 63 or a number above 116 = no livery. Our builder writes UV2 = (0,0) and 63 everywhere, so no livery was ever seen on our bodies.
What it does, for the outer body paint (part number 0) of all detail levels: each triangle gets a view (top, left, right, front, rear), its place in the Phoenix's sheet and the panel number that is there.
Stripes (29 Dec): the game's stripe designs stopped at the hood's and the trunk lid's end, so the MIDDLE of both ends (hood stripes' width and a bit more) reads the top view instead: the stripes run on
down over the bumpers. Those points keep their panel number and UV3; only the place in the picture (UV2) differs. Picture liveries keep their front and rear design outside the middle.
Points on the border of two views or panels are doubled. Colors, zones, inside, lamps and all other parts are not touched, so the car without a livery looks the same.
In a build: forge.py calls package(folder) on the finished folder."""
import sys,struct,json,hashlib; from pathlib import Path; import numpy as np
R=Path(__file__).resolve().parents[2] if (Path(__file__).resolve().parents[2]/"src/vehicle-forge").exists() else Path(__file__).resolve().parents[3]
sys.path[:0]=[str(R/"src/vehicle-forge/compiler")]
from position_buffer import decode_positions; import fastmesh; from meshlet_buffer import encode_meshlets
KEEP=Path(__file__).with_name("gamelivery.npz")      # made from it once
def donor():      # the Phoenix that the first setup read from the user's own game; the folder has another name on each PC
    found=sorted((R/"appdata/Local/VehicleForge/References").glob("tmp*/phoenix_hi.zft"),key=lambda f:f.stat().st_mtime)
    if not found: raise FileNotFoundError("References/*/phoenix_hi.zft: the first setup is missing")
    return found[-1]
N=1024; NONE=63; LAST=116; PAINT=(0x4aa38282,0x476ac73a); BODY=(0,1,2,3,5,12,59,60,61,62,78,79,80); GLASS=0xfa9cc069; V0,P0=0x50000000,0x60000000
TOP,LEFT,RIGHT,FRONT,REAR=range(5)
BAND=.095                                                       # half width of the middle of both ends that carries the hood stripes on: in the sheet (.095 = about 0.47 m on the car)
class Car:                                                      # one .zft file
    def __init__(self,data):
        vs,ps=(x&~15 for x in struct.unpack_from("<II",data,8)); assert data[:4]==b"RSC8" and 16+vs+ps==len(data); self.head=bytearray(data[:16]); self.V=bytearray(data[16:16+vs]); self.P=bytearray(data[16+vs:])
    def u8(s,o): return struct.unpack_from("<Q",s.V,o)[0]
    def ptr(s,o): return s.u8(o)-V0
    def parts(s,lod):                                           # (shader, geometry record) in the order of the file
        d=s.ptr(24); f=d+80+8*lod
        if not s.u8(f): return
        tab=s.ptr(s.ptr(d+16)+16); lv=s.ptr(f)
        for k in range(max(1,struct.unpack_from("<H",s.V,lv+8)[0])):
            m=s.ptr(s.ptr(lv)+8*k); n=struct.unpack_from("<H",s.V,m+16)[0]
            for i,x in enumerate(struct.unpack_from(f"<{n}H",s.V,s.ptr(m+32))): yield struct.unpack_from("<I",s.V,s.ptr(tab+8*x))[0],s.ptr(s.ptr(m+8)+8*i)
    def mesh(s,g):                                              # points, triangles, streams of one part
        vb=s.ptr(g+8); decl=s.ptr(vb+64); st=s.u8(vb+24)-P0; n=s.u8(decl+312)>>10; size=4*struct.unpack_from("<I",s.V,vb+8)[0]; w=struct.unpack_from("<20I",s.P,st); ch={}
        for c in range(52):
            wd=s.V[decl+208+c]
            if wd: o=struct.unpack_from("<I",s.V,decl+4*c)[0]; k=next(k for k,x in enumerate(w) if x and (x>>8)*2==o and k not in ch); ch[k]=(c,wd,w[k]&255,np.frombuffer(bytes(s.P[st+o:st+o+wd*n]),"u1").reshape(n,wd))
        ib=s.ptr(s.ptr(g+64)); at=s.u8(ib+24)-P0; m,nt,e=struct.unpack_from("<III",s.P,at); m&=0xffff; tri=np.empty((nt,3),int); words=at+12+16*m; ids=words+4*nt; k=0
        for i in range(m):
            c,v0,t0=struct.unpack_from("<IHH",s.P,at+12+16*i); a=((c>>7)&127)+1; b=(c&127)+1; x=np.frombuffer(s.P,"<u4",a,words+4*t0); idx=np.frombuffer(s.P,"<u2",b,ids+2*v0); tri[k:k+a]=np.stack([idx[x&127],idx[(x>>7)&127],idx[(x>>14)&127]],1); k+=a
        assert k==nt; return dict(g=g,vb=vb,decl=decl,ib=ib,st=st,size=size,at=at,isize=4*struct.unpack_from("<I",s.V,ib+8)[0],n=n,ch=ch,tri=tri,pts=np.array(decode_positions(s.P,st,size,n),float),head=bytes(s.P[st:st+128]))
    def bones(s):                                               # name -> place in the car
        k=s.ptr(s.ptr(24)+24); n=struct.unpack_from("<H",s.V,k+108)[0]; b=s.ptr(k+40); loc=np.frombuffer(bytes(s.V),"<f4",n*16,s.ptr(k+56)).reshape(n,4,4)[:,:,:3].astype(float); W=np.tile(np.eye(4),(n,1,1)); W[:,:,:3]=loc; out={}
        for i in range(n):
            a=s.ptr(b+80*i+48); name=bytes(s.V[a:a+96]).split(b"\0")[0].decode("ascii"); up=struct.unpack_from("<H",s.V,b+80*i+70)[0]
            if i: W[i]=W[i]@W[up]
            out[name]=W[i,3,:3].copy()
        return out
    def swap(s,jobs):                                           # jobs: (mesh, vertex bytes, index bytes, streams' places, points); new buffers go where the old ones were, the rest to the end
        free=[]
        for a,b in sorted(x for m,*_ in jobs for x in ((m["st"],m["st"]+m["size"]),(m["at"],m["at"]+m["isize"]))):
            s.P[a:b]=bytes(b-a)
            if free and a<=free[-1][1]+15: free[-1][1]=max(b,free[-1][1])
            else: free.append([a+15&~15,b])
        def put(d):
            for h in free:
                if h[1]-h[0]>=len(d): at=h[0]; s.P[at:at+len(d)]=d; h[0]=min(h[1],at+len(d)+15&~15); return at
            s.P.extend(bytes(-len(s.P)%16)); at=len(s.P); s.P.extend(d); return at
        for m,vb,ib,place,n in sorted(jobs,key=lambda j:-len(j[1])):
            struct.pack_into("<I",s.V,m["vb"]+8,len(vb)//4); struct.pack_into("<Q",s.V,m["vb"]+24,P0+put(vb)); struct.pack_into("<I",s.V,m["ib"]+8,len(ib)//4); struct.pack_into("<Q",s.V,m["ib"]+24,P0+put(ib))
            for c,o in place: struct.pack_into("<I",s.V,m["decl"]+4*c,o)
            k=s.u8(m["decl"]+312); struct.pack_into("<Q",s.V,m["decl"]+312,n<<10|k&1023); h=s.ptr(m["g"]+64); a,b,c=struct.unpack_from("<III",ib); struct.pack_into("<HHI",s.V,h+8,a&65535,b,c<<8|s.V[h+12])
            struct.pack_into("<Q",s.V,m["g"]+48,int.from_bytes(hashlib.sha256(vb+ib).digest()[:8],"little"))
        s.P.extend(bytes(-len(s.P)%65536)); struct.pack_into("<I",s.head,12,len(s.P)|struct.unpack_from("<I",s.head,12)[0]&15)
    def data(s): return bytes(s.head)+bytes(s.V)+bytes(s.P)
def nearest(have):                                              # for each pixel the nearest one that is set (jumps of 512, 256 ... 1)
    Y,X=np.mgrid[:N,:N]; sy,sx=np.where(have,Y,-9*N),np.where(have,X,-9*N); k=N//2
    for k in [512>>i for i in range(10)]+[2,1]:
        for dy in (-k,0,k):
            for dx in (-k,0,k): y,x=(Y+dy).clip(0,N-1),(X+dx).clip(0,N-1); cy,cx=sy[y,x],sx[y,x]; m=(cy-Y)**2+(cx-X)**2<(sy-Y)**2+(sx-X)**2; sy[m],sx[m]=cy[m],cx[m]
    return sy.astype("<i2"),sx.astype("<i2")
def atlas():                                                    # the Phoenix's sheet: panel number at (or nearest to) each place; nearest place that is painted
    if KEEP.exists(): z=np.load(KEEP); return z["panel"],z["y"],z["x"]
    from PIL import Image,ImageFilter
    c=Car(donor().read_bytes()); T=[]
    for sh,g in c.parts(0):
        if sh!=PAINT[0]: continue
        m=c.mesh(g); z=m["ch"][12][3][:,3]; p=m["ch"][1][3][:,3]; u=m["ch"][14][3].copy().view("<i2").reshape(-1,2)/8192; t=m["tri"]; e,f=u[t[:,1]]-u[t[:,0]],u[t[:,2]]-u[t[:,0]]; a=np.abs(e[:,0]*f[:,1]-e[:,1]*f[:,0])
        ok=(z[t[:,0]]!=NONE)&(z[t[:,0]]<=LAST)&np.isin(p[t[:,0]],BODY)&(u[t]>=0).all((1,2))&(u[t]<=1).all((1,2))&(a>1e-7)&(np.ptp(u[t],axis=1).max(1)<.25); T+=[(int(z[q[0]]),u[q],w) for q,w in zip(t[ok],a[ok])]
    size={}
    for z,u,a in T: size[z]=size.get(z,0)+a
    M=np.full((N,N),NONE,"u1")
    for z,u,_ in sorted(T,key=lambda x:size[x[0]]):            # large panels last: they win
        a,b,c=u*N; x0,y0=np.floor(np.min((a,b,c),0)).astype(int).clip(0,N-1); x1,y1=np.ceil(np.max((a,b,c),0)).astype(int).clip(0,N-1); X,Y=np.meshgrid(np.arange(x0,x1+1)+.5,np.arange(y0,y1+1)+.5); D=(b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
        p=((X-a[0])*(c[1]-a[1])-(Y-a[1])*(c[0]-a[0]))/D; q=((b[0]-a[0])*(Y-a[1])-(b[1]-a[1])*(X-a[0]))/D; k=(p>=-.02)&(q>=-.02)&(p+q<=1.02); M[y0:y1+1,x0:x1+1][k]=z
    M[int(.945*N):,int(.71*N):]=np.where(np.isin(M[int(.945*N):,int(.71*N):],(71,)),71,NONE); have=M!=NONE; y,x=nearest(have); panel=M[y,x]
    im=Image.fromarray((have*255).astype("u1")).filter(ImageFilter.MaxFilter(25)).filter(ImageFilter.MinFilter(25)); ok=np.asarray(im)>0; ok=ok.copy()
    for u0,v0,u1,v1 in ((.47,.487,.7,.739),(.18,.57,.27,.655),(.012,.004,.332,.166),(.62,.016,.955,.134)): ok[int(v0*N):int(v1*N),int(u0*N):int(u1*N)]=True      # roof hatches, hole of the hood, lamps in front and rear strip: painted in the picture
    y,x=nearest(ok); new=KEEP.with_name("gamelivery.new.npz"); np.savez_compressed(new,panel=panel,y=y,x=x,ok=ok); new.replace(KEEP); return panel,y,x
def paint(c,lod):                                               # outer body paint of one level
    for sh,g in c.parts(lod):
        if sh in PAINT:
            m=c.mesh(g); 
            if (m["ch"][1][3][:,3]==0).mean()>.5: yield m
def area(P,T): n=np.cross(P[T[:,1]]-P[T[:,0]],P[T[:,2]]-P[T[:,0]]); a=np.linalg.norm(n,axis=1); return n/(a[:,None]+1e-15),a/2
def share(v,w,q): i=np.argsort(v); c=np.cumsum(w[i]); return np.interp(np.array(q)*c[-1],c,v[i])
class Plan:                                                     # the landmarks of a car, from its best level
    def __init__(s,c):
        b=c.bones(); s.fw=(b["wheel_lf"][1]+b["wheel_rf"][1])/2; s.rw=(b["wheel_lr"][1]+b["wheel_rr"][1])/2
        A=[]; 
        for m in paint(c,0): n,a=area(m["pts"],m["tri"]); A.append(np.c_[m["pts"][m["tri"]].mean(1),n,a])
        A=np.concatenate(A); s.y0,s.y1=share(A[:,1],A[:,6],(.002,.998)); s.xm=share(np.abs(A[:,0]),A[:,6],(.99,))[0]; s.z0,s.z1=share(A[:,2],A[:,6],(.005,.999))
        G=[]
        for sh,g in c.parts(0):
            if sh==GLASS: m=c.mesh(g); n,a=area(m["pts"],m["tri"]); G.append(np.c_[m["pts"][m["tri"]].mean(1),n,a,m["pts"][m["tri"]][:,:,1].min(1),m["pts"][m["tri"]][:,:,1].max(1)])
        G=np.concatenate(G); h=s.z0+.45*(s.z1-s.z0); G=G[(G[:,2]>h)&(G[:,6]>1e-7)]; mid=(s.fw+s.rw)/2; q=G[np.abs(G[:,0])<.3]
        side=G[(np.abs(G[:,3])>.6)&(np.abs(G[:,0])>.5*s.xm)]; e=np.linspace(*share(side[:,1],side[:,6],(.03,.97)),13); low=np.array([share(k[:,2],k[:,6],(.02,))[0] if len(k:=side[(side[:,1]>=a)&(side[:,1]<b)]) else np.nan for a,b in zip(e,e[1:])]); y=(e[1:]+e[:-1])/2; ok=~np.isnan(low); s.by,s.bz=y[ok],low[ok]
        k=np.polyfit(s.by,s.bz,1); res=s.bz-np.polyval(k,s.by); ok=res<np.median(res)+.06; s.k=np.polyfit(s.by[ok],s.bz[ok],1); s.ya,s.yb=s.by[0],s.by[-1]
        w=q[(np.abs(q[:,4])>.35)&(np.abs(q[:,5])>.25)&(q[:,1]>mid)]; r=q[(q[:,4]<-.25)&(q[:,1]<s.rw+.9)&(q[:,2]>s.belt(q[:,1])-.03)]
        def pane(q):                                            # the largest piece of glass there: from .. to along the car (roof hatches and lamps are other pieces)
            q=q[np.argsort(q[:,7])]; new=np.r_[True,q[1:,7]>np.maximum.accumulate(q[:,8])[:-1]+.03]; k=np.cumsum(new)-1; b=np.bincount(k,q[:,6]).argmax(); return q[k==b,7].min(),q[k==b,8].max()
        s.roof1,s.cowl=pane(w); s.trunk,s.roof0=pane(r) if len(r) else (s.y0+.1,s.y0+.3)
        z=A[:,2]; up=A[:,5]>.75; roof=up&(z>s.z0+.8*(s.z1-s.z0))&(A[:,1]<s.roof1+.1)&(A[:,1]>s.roof0-.2); s.xr=share(np.abs(A[roof,0]),A[roof,6],(.97,))[0]; hood=up&(A[:,1]>s.cowl)&(z>s.belt(A[:,1])-.35); s.xh=share(np.abs(A[hood,0]),A[hood,6],(.985,))[0] if hood.any() else .8
        gh=(z>s.belt(A[:,1])+.02)&(A[:,1]<s.cowl); s.smax=1.; s.smax=share(s.fold(A[gh]),A[gh,6],(.995,))[0]; g=gh&(A[:,4]>-.6)&(A[:,1]<s.roof1); y=min(share(A[g,1],A[g,6],(.004,))[0],s.roof0-.05); s.house=[y,s.roof1,s.cowl],[-1.19,.02,.315]     # roof and pillars: only the roof and windshield pillars of the picture, never its rear window
        for n,sg in (("zf",1),("zr",-1)):
            e=(A[:,4]*sg>.6)&((A[:,1]>s.y1-.35) if sg>0 else (A[:,1]<s.y0+.45)); setattr(s,n,share(A[e,2],A[e,6],(.01,.99)))
        s.side=[s.y0,s.rw,s.fw,s.y1],[-2.42,-1.395,1.335,2.33]
        d=lambda y:float(np.interp(y,*s.side)); t=min(s.trunk,s.roof0-.05); s.top=[s.y0,t,s.roof0,s.roof1,s.cowl,max(s.cowl+.05,s.fw),s.y1],[-2.45,min(d(t),-1.88) if t>s.y0+.12 else -2.3,-1.24,.02,max(d(s.cowl),.47),max(1.335,.9),2.2]
        if s.cowl+.05>=s.fw: s.top=[*s.top[0][:5],s.y1],[*s.top[1][:5],2.2]
    def belt(s,y): return np.polyval(s.k,np.clip(y,s.ya,s.yb))
    def fold(s,p): return np.abs(p[:,0])+.8*np.maximum(s.z1-.1-p[:,2],0)
    def say(s): return " ".join(f"{k} {np.round(getattr(s,k),2)}" for k in ("y0","rw","trunk","roof0","roof1","cowl","fw","y1","z0","z1","xm","xr","xh","smax","zf","zr"))+f" belt {s.belt(s.ya):.2f}..{s.belt(s.yb):.2f}"
    def views(s,P,T):                                           # view of each triangle; second answer: above the window line
        n,a=area(P,T); c=P[T].mean(1); x,y,z=c.T; L=s.y1-s.y0; bel=s.belt(y); ax=np.abs(n[:,0]); side=np.where(x<0,LEFT,RIGHT)
        def cls(n):
            ax,ay,az=np.abs(n).T; up=n[:,2]>0; v=np.full(len(T),TOP); lat=(ax>.8*az)&(ax>.75*ay); v[lat]=side[lat]; e=~lat&(ay>.9*az); v[e&(y>s.y1-.12*L)]=FRONT; v[e&(y<s.y0+.2*L)]=REAR
            low=(v==TOP)&((~up&(z<bel-.2))|(z<bel-.3)|((z<bel-.12)&(np.abs(x)>.86*s.xm)&(y<s.fw+.3)&(y>s.rw-.3))); v[low]=np.where((y>s.fw+.45)&(np.abs(x)<.75*s.xm),FRONT,np.where((y<s.rw-.45)&(np.abs(x)<.75*s.xm),REAR,side))[low]
            if s.trunk>s.y0+.3: v[(y<s.roof0)&(y>s.y0+.22)&(np.abs(x)<.8*s.xm)&(z>bel-.3)]=TOP      # edges between rear window and trunk lid
            return v
        v=cls(n)
        key=np.unique(np.round(P*2000).astype(int),axis=0,return_inverse=True)[1].ravel()[T]; E=np.sort(np.concatenate([key[:,[0,1]],key[:,[1,2]],key[:,[2,0]]]),1); F=np.tile(np.arange(len(T)),3); o=np.lexsort((E[:,1],E[:,0])); E,F=E[o],F[o]; same=(E[1:]==E[:-1]).all(1); i,j=F[:-1][same],F[1:][same]
        for _ in range(6):                                      # smooth borders: each triangle goes with its neighbours
            H=np.zeros((len(T),5)); H[np.arange(len(T)),v]=1.2*a; np.add.at(H,(i,v[j]),np.minimum(a[j],4*a[i])); np.add.at(H,(j,v[i]),np.minimum(a[i],4*a[j])); v=H.argmax(1)
        lid=(v!=REAR)&(v!=FRONT)&((v==TOP)|((np.abs(x)<.5)&(z>bel-.1)))&((y<s.trunk-.02)|((y<s.trunk+.15)&(z<s.z1-.25)))      # trunk lid and the lip under the rear window: never read as roof, or stripes pinch and break there
        gh=(z>bel+.02)&(y<s.cowl)&(v!=REAR)&(v!=FRONT); gh|=(v==TOP)&(y<s.cowl-.05)&(y>s.trunk-.02)&(z>bel-.2); gh&=~lid; v[gh|lid]=TOP; return v,gh
    def slope(s): return .203*min(1,.143/(.203*s.xh))             # sheet per metre across, on hood and trunk lid
    def ends(s,P,T,v):                                          # per triangle: 1 = middle of the front end, 2 = middle of the rear end, 0 = as before
        x=P[T][:,:,0]; y=P[T].mean(1)[:,1]; near=(np.abs(x).min(1)<BAND/s.slope())|((x.min(1)<0)&(x.max(1)>0)); side=(v==LEFT)|(v==RIGHT)
        return np.where(near&((v==FRONT)|(side&(y>s.fw+.45))),1,np.where(near&((v==REAR)|(side&(y<s.rw-.45))),2,0))
    def down(s,p,e):                                            # place in the TOP view for points of the two ends: straight across as on the hood; along, a piece of the hood's / trunk lid's own end (not mirrored)
        x,y,z=p.T; o=np.zeros((len(p),2)); o[:,1]=.612-s.slope()*np.clip(x,-s.xm,s.xm)
        for n,(lo,hi),base,sg,most in ((1,s.zf,.045,1,.13),(2,s.zr,.965,-1,.10)):
            k=e==n; o[k,0]=base+sg*np.clip((z[k]-lo)/max(hi-lo,.05),0,1)*min(.203*(hi-lo),most)
        return o.clip(0,.9995)
    def place(s,p,v,gh):                                        # point p, its view -> place in the sheet (UV2)
        x,y,z=p.T; o=np.empty((len(p),2)); yd=np.interp(y,*s.side); yt=np.interp(y,*s.top); ut=.4765-.203*np.where(gh,np.interp(y,*s.house),yt); bel=s.belt(y)
        kx=min(1,.143/(.203*s.xh)); hood=.203*kx*x
        inn,w=np.interp(ut,[.4126,.472,.477],[.181,.127,.110]),np.interp(ut,[.4126,.472,.477,.67,.692,.73],[.191,.136,.121,.122,.171,.169]); f=s.fold(p); off=np.where(f<s.xr,f/s.xr*inn,inn+(w-inn)*((f-s.xr)/max(s.smax-s.xr,.05)).clip(0,1)); hood=np.where(gh,np.sign(x)*off,hood)
        k=v==TOP; o[k]=np.c_[ut,.612-hood][k]
        t=((z-s.z0)/(bel-s.z0)).clip(0,1); us=.494-.203*yd; low=np.interp(us,[.06,.30,.305,.70,.85,.96],[.944,.95,.957,.957,.935,.912]); vl=low-t*(low-np.interp(us,[.06,.15,.23,.40,.43,.62,.66,.72],[.83,.80,.788,.793,.806,.80,.794,.790])); k=v==LEFT; o[k]=np.c_[us,vl][k]; k=v==RIGHT; o[k]=np.c_[us,1.227-vl][k]
        xx=x*min(1,.84/s.xm); k=v==FRONT; o[k]=np.c_[.172-.197*xx,np.interp(z,s.zf,(.163,.008))][k]; k=v==REAR; o[k]=np.c_[.784+.209*xx,np.interp(z,s.zr,(.132,.020))][k]
        return o.clip(0,.9995)
def third(u,v):                                                 # the 4th layout (UV3), measured on the Phoenix: the same views a little smaller
    o=np.empty_like(u)
    for k,(A,c) in enumerate((((.888,0,0,.888),(.037,.068)),((.887,0,0,.888),(.057,.133)),((.887,0,0,.889),(.034,.274)),((0,-.888,.887,0),(.176,.585)),((0,.973,-.89,0),(.873,1.465)))): m=v==k; o[m]=u[m]@np.array(A).reshape(2,2).T+c
    return o
def change(c,plan):
    M,ny,nx=atlas(); jobs=[]; count=[0,0,0]; used=set()
    for lod in range(4):
        L=list(paint(c,lod))
        if not L: continue
        at=np.cumsum([0]+[m["n"] for m in L]); P=np.concatenate([m["pts"] for m in L]); T=np.concatenate([m["tri"]+a for m,a in zip(L,at)]); view,gh=plan.views(P,T); end=plan.ends(P,T,view); ti=0       # all parts together, so that borders agree
        for m in L:
            t=m["tri"]; k=slice(ti,ti+len(t)); ti+=len(t); v,g=view[k],gh[k]; idx=t.ravel(); vv=np.repeat(v,3); gg=np.repeat(g,3); ee=np.repeat(end[k],3); uv=plan.place(m["pts"][idx],vv,gg)
            def painted(uv): q=(uv*N).astype(int); y,x=ny[q[:,1],q[:,0]],nx[q[:,1],q[:,0]]; d=np.hypot(y-q[:,1],x-q[:,0]); return np.where((d>1.5)[:,None],np.c_[x+.5,y+.5]/N,uv)
            uv=painted(uv); seen=np.where((ee>0)[:,None],painted(plan.down(m["pts"][idx],ee)),uv)       # uv: the flat view (panel number, UV3); seen: what UV2 reads
            mid=(uv.reshape(-1,3,2).mean(1)*N).astype(int); z=np.repeat(M[mid[:,1],mid[:,0]],3); used|=set(z.tolist())
            key=np.c_[idx,vv*2+gg,z,ee]; _,first,inv=np.unique(key,axis=0,return_index=True,return_inverse=True); order=np.argsort(first); rank=np.empty(len(order),int); rank[order]=np.arange(len(order)); inv=rank[inv.ravel()]; first=first[order]; old=idx[first]; n=len(old); assert n<65536
            S={s:(ch,wd,f,b[old]) for s,(ch,wd,f,b) in m["ch"].items()}; col=S[12][3].copy(); col[:,3]=z[first]; assert S[12][2]==0x26 and S[14][2]==S[15][2]==0x28
            enc=lambda a:np.rint(a*8192).clip(-32768,32767).astype("<i2").view("u1").reshape(n,4); S[12]=(*S[12][:3],col); S[14]=(*S[14][:3],enc(seen[first])); S[15]=(*S[15][:3],enc(third(uv[first],vv[first])))
            vb=bytearray(m["head"]); place=[]; seen={}
            for s,(ch,wd,f,b) in S.items():
                b=b.tobytes(); o=seen.get(b)
                if o is None: vb.extend(bytes(-len(vb)%4)); o=len(vb); vb.extend(b); seen[b]=o
                struct.pack_into("<I",vb,4*s,(o//2)<<8|f); place.append((ch,o))
            vb.extend(bytes(-len(vb)%4)); pts=m["pts"][old]; r=fastmesh.geometry(pts,np.tile([0.,0.,1.],(n,1)),inv); ib=r[4] if r else encode_meshlets(pts.tolist(),inv.tolist()); jobs.append((m,bytes(vb),ib,place,n)); count[0]+=m["n"]; count[1]+=n; count[2]+=len(t)
    if jobs: c.swap(jobs)
    return count,used
def write(f,d): t=f.with_name(f.name+".new"); t.write_bytes(d); t.replace(f)      # never into a file that another folder may share
def package(folder,to=None):                                    # to=None: change the folder itself (only for a build that has just been written)
    a=Path(folder); b=Path(to) if to else a; man=json.loads((a/"package.json").read_text(encoding="utf-8")); 
    if man.get("gameLiveries"): print("already done"); return
    if man.get("donor","phoenix")!="phoenix": print("not on the Phoenix: its liveries do not fit"); return
    if to: b.mkdir(parents=True,exist_ok=False)
    name=man["modelId"]; plan=Plan(Car((a/f"{name}_hi.zft").read_bytes())); print(name,plan.say()); new={}
    for f in sorted(a.iterdir()):
        d=f.read_bytes()
        if f.suffix==".zft": c=Car(d); n,used=change(c,plan); d=c.data(); print(f"  {f.name}: points {n[0]} -> {n[1]}, triangles {n[2]}, panels {sorted(used)}, {f.stat().st_size/1e6:.1f} -> {len(d)/1e6:.1f} MB")
        if f.name in man["files"]: man["files"][f.name]=hashlib.sha256(d).hexdigest()
        if f.name!="package.json": new[f.name]=d
    for k,d in new.items():
        if to or k.endswith(".zft"): write(b/k,d)
    man["gameLiveries"]=1; write(b/"package.json",(json.dumps(man,indent=2)+"\n").encode()); o=a.parent/"occupant-fit.json"
    if not to and o.is_file(): x=json.loads(o.read_text(encoding="utf-8")); x["revision"]=hashlib.sha256(json.dumps(man,sort_keys=True,separators=(",",":")).encode()).hexdigest(); write(o,json.dumps(x,indent=2).encode())     # the seat notes of a build name the package they belong to
    return b
if __name__=="__main__": print("PACKAGE",package(sys.argv[1],sys.argv[2] if len(sys.argv)>2 else None))
