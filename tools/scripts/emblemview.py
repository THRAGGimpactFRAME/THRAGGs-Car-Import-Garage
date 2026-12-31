"""Look at the emblems of a finished car body without the game.
usage: emblemview.py <car or folder> <zone[,zone]|all> [out.png] [--glb file] [--own] [--w 1600] [--box a,b,c,d]
Groups for 'all': hawk_l hawk_r grille front rear. A zone name (logo_f, grille3 ...) shows its group. Orthographic along the emblem's
average normal, own z-buffer (3x3 points a pixel), every zone in a flat test color, the rest of the car in grey (--own: badge-like colors).
Prints per group: triangles, size, share of the emblem hidden by other parts, and places where two layers lie closer than 0.3 mm (flicker).
--hide = materials to leave out (33: the see-through mesh in front of the Trackhawk's squares, drawn solid here).
--box = part of the view to enlarge, 0..1: left,top,right,bottom."""
import json,struct,sys,argparse; from pathlib import Path; import numpy as np; from PIL import Image,ImageDraw
sys.path.insert(0,str(Path(__file__).parent)); from islands import nodes
TEST={"livery":(230,60,50),"edge_hawk":(40,200,255),"logo_f":(255,205,40),"logo_r":(255,205,40),"edge_f":(220,40,200),"edge_r":(220,40,200),"white_f":(60,220,90),"white_r":(60,220,90)}
R7=[(235,60,60),(245,150,40),(240,230,60),(80,210,80),(60,200,220),(80,110,250),(200,80,230)]
for i,c in enumerate(R7): TEST["grille%d"%(i+1)]=c; TEST["fill%d"%(i+1)]=tuple(int(v*.45) for v in c)
OWN={"livery":(200,20,20),"edge_hawk":(235,235,235),"logo_f":(225,225,230),"logo_r":(225,225,230),"edge_f":(20,20,20),"edge_r":(20,20,20)}
GROUPS={"hawk_l":["livery","edge_hawk"],"hawk_r":["livery","edge_hawk"],"grille":["grille%d"%i for i in range(1,8)]+["fill%d"%i for i in range(1,8)],"front":["logo_f","edge_f","white_f"],"rear":["logo_r","edge_r","white_r"]}
def load(path):
    d=Path(path).read_bytes(); n=struct.unpack_from("<I",d,12)[0]; g=json.loads(d[20:20+n]); acc,N=nodes(g,bytearray(d[28+n:])); T=[]; Q=[]; M=[]; O=[]
    for k,(i,x,m) in enumerate(N):
        for p in g["meshes"][x["mesh"]]["primitives"]:
            v=acc(p["attributes"]["POSITION"]).astype(float); v=(np.c_[v,np.ones(len(v))]@m.T)[:,:3]; f=acc(p["indices"]).reshape(-1,3).astype(int)
            no=acc(p["attributes"]["NORMAL"]).astype(float)@np.linalg.inv(m[:3,:3]) if "NORMAL" in p["attributes"] else np.zeros_like(v)
            T.append(v[f]); Q.append(no[f]); M.append(np.full(len(f),p.get("material",-1))); O.append(np.full(len(f),k))
    return g,np.concatenate(T),np.concatenate(Q),np.concatenate(M),np.concatenate(O),[x.get("name") for _,x,_ in N]
def raster(t,W,H):
    """t: triangles in pixels (x right, y down) with height z; gives per point the highest z and its triangle (-1 = none)"""
    Z=np.full(W*H,-np.inf); K=np.full(W*H,-1); a,b,c=t[:,0],t[:,1],t[:,2]; d=(b[:,0]-a[:,0])*(c[:,1]-a[:,1])-(b[:,1]-a[:,1])*(c[:,0]-a[:,0])
    x0=np.clip(np.ceil(t[...,0].min(1)-.5),0,W).astype(int); x1=np.clip(np.floor(t[...,0].max(1)-.5)+1,0,W).astype(int); y0=np.clip(np.ceil(t[...,1].min(1)-.5),0,H).astype(int); y1=np.clip(np.floor(t[...,1].max(1)-.5)+1,0,H).astype(int)
    w,h=np.maximum(0,x1-x0),np.maximum(0,y1-y0); n=w*h; idx=np.flatnonzero((n>0)&(abs(d)>1e-12)); cs=np.cumsum(n[idx]); s=0
    while s<len(idx):
        e=max(s+1,int(np.searchsorted(cs,(cs[s-1] if s else 0)+2_000_000))); I=idx[s:e]; s=e; r=np.repeat(I,n[I]); o=np.arange(len(r))-np.repeat(np.cumsum(n[I])-n[I],n[I]); px=x0[r]+o%w[r]; py=y0[r]+o//w[r]; X,Y=px+.5,py+.5
        u=((X-a[r,0])*(c[r,1]-a[r,1])-(Y-a[r,1])*(c[r,0]-a[r,0]))/d[r]; v=((b[r,0]-a[r,0])*(Y-a[r,1])-(b[r,1]-a[r,1])*(X-a[r,0]))/d[r]; k=(u>=-1e-9)&(v>=-1e-9)&(u+v<=1+1e-9)
        z=(a[r,2]+u*(b[r,2]-a[r,2])+v*(c[r,2]-a[r,2]))[k]; p=(py*W+px)[k]; q=r[k]; o=np.lexsort((z,p)); p,z,q=p[o],z[o],q[o]; last=np.r_[p[1:]!=p[:-1],True] if len(p) else np.zeros(0,bool); p,z,q=p[last],z[last],q[last]; b2=z>Z[p]; Z[p[b2]]=z[b2]; K[p[b2]]=q[b2]
    return Z.reshape(H,W),K.reshape(H,W)
def split(group,data):
    """emblems of one group that lie more than 5 cm apart sideways: list of (x from, x to)"""
    g,T,Q,M,O,names=data; sel=np.isin(M,[i for i,m in enumerate(g["materials"]) if [*m["name"].split(),"",""][2 if "zone" in m["name"] else 1] in GROUPS[group] and m["name"].startswith("carpaint")]); x=T[sel][...,0]
    if not len(x): return []
    o=np.argsort(x.min(1)); a,b=x.min(1)[o],np.maximum.accumulate(x.max(1)[o]); cut=np.flatnonzero(a[1:]>b[:-1]+.05); return list(zip(np.r_[a[0],a[cut+1]]-1e-6,np.r_[b[cut],b[-1]]+1e-6))
def view(car,group,out,colors=TEST,width=1600,ss=3,box=None,margin=.06,data=None,extra=None,span=None):
    """extra: list of (triangles, color) drawn in too"""
    g,T,Q,M,O,names=data; zn={i:m["name"].split()[2] if m["name"].startswith("carpaint zone ") else "livery" if m["name"]=="carpaint livery" else None for i,m in enumerate(g["materials"])}
    ids=[i for i,z in zn.items() if z in GROUPS[group]]; sel=np.isin(M,ids)
    if group.startswith("hawk"): sel&=(T[...,0].mean(1)<0)==(group=="hawk_l")
    if span: sel&=(T[...,0].min(1)>=span[0])&(T[...,0].max(1)<=span[1])
    if not sel.any(): return None
    t=T[sel]; nr=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]); q=Q[sel].mean(1); nr*=np.sign((nr*q).sum(1))[:,None]; nn=nr.sum(0); nn/=np.linalg.norm(nn); up=np.array([0,1.,0]); right=np.cross(up,nn); right/=np.linalg.norm(right); up=np.cross(nn,right); B=np.stack([right,up,nn],1)
    a=(t@B).reshape(-1,3); lo,hi=a.min(0),a.max(0); pad=margin*(hi-lo)[:2].max(); l0,h0=lo[:2]-pad,hi[:2]+pad
    if box: bx=np.array(box); s0=h0-l0; l0,h0=np.array([l0[0]+bx[0]*s0[0],h0[1]-bx[3]*s0[1]]),np.array([l0[0]+bx[2]*s0[0],h0[1]-bx[1]*s0[1]])
    ss=2 if group.startswith('hawk') else ss; W=width*ss; sc=W/(h0[0]-l0[0]); H=int((h0[1]-l0[1])*sc)
    p=T@B; near=(p[...,2].max(1)>lo[2]-.05)&(p[...,2].max(1)<hi[2]+.6); near&=(p[...,0].max(1)>l0[0])&(p[...,0].min(1)<h0[0])&(p[...,1].max(1)>l0[1])&(p[...,1].min(1)<h0[1]); ix=np.flatnonzero(near)
    ownside=np.cross(p[ix,1]-p[ix,0],p[ix,2]-p[ix,0])[:,2]
    def px(p): s=p.copy(); s[...,0]=(s[...,0]-l0[0])*sc; s[...,1]=(h0[1]-s[...,1])*sc; return s
    S=px(p[ix]); Mi=M[ix]; C=np.zeros((len(ix),3))
    for i in np.unique(Mi): C[Mi==i]=colors.get(zn[i],(150,150,154)) if zn[i] else (150,150,154) if "carpaint body" in g["materials"][i]["name"] else (95,95,100)
    if extra:
        for et,ec in extra: S=np.concatenate([S,px(et@B)]); C=np.concatenate([C,np.tile(np.array(ec,float),(len(et),1))]); Mi=np.r_[Mi,np.full(len(et),-9)]
    n3=np.cross(S[:,1]-S[:,0],(S[:,2]-S[:,0]))   # shading by slope
    r3=S.copy(); r3[...,2]*=sc; n3=np.cross(r3[:,1]-r3[:,0],r3[:,2]-r3[:,0]); n3/=np.linalg.norm(n3,axis=1)[:,None]+1e-15; n3*=np.sign(n3[:,2:]+1e-12); sh=np.clip(.55+.45*n3[:,2]+.12*n3[:,0]-.10*n3[:,1],.3,1.1)
    parts={}   # each zone, the drawn-in extras and the rest of the car on their own, then put together
    for i in [*ids,-9,None]:
        k=np.flatnonzero(Mi==i if i is not None else ~np.isin(Mi,[*ids,-9]))
        if len(k): z_,k_=raster(S[k],W,H); parts[i]=(z_,np.where(k_>=0,k[k_],-1))
    Z=np.full((H,W),-np.inf); K=np.full((H,W),-1)
    for z_,k_ in parts.values(): b_=z_>Z; Z[b_]=z_[b_]; K[b_]=k_[b_]
    im=np.full((H,W,3),30.); m=K>=0; im[m]=np.clip(C[K[m]]*sh[K[m]][:,None],0,255); Hh,Ww=H//ss*ss,W//ss*ss; o=im[:Hh,:Ww].reshape(Hh//ss,ss,Ww//ss,ss,3).mean((1,3)).astype("u1"); Image.fromarray(o).save(out)
    # numbers: hidden, close layers
    rep=dict(size_mm=((hi-lo)*1000).round(1).tolist(),normal=nn.round(3).tolist(),tris={zn[i]:int((sel&(M==i)).sum()) for i in ids if (sel&(M==i)).any()})
    Zs={zn[i]:parts[i][0] for i in ids if i in parts}; Zb=parts.get(None,(np.full((H,W),-np.inf),))[0]; allz=np.maximum.reduce(list(Zs.values())); f=np.isfinite(allz)
    rep["hidden_%"]=round(100.*float(((Zb>allz)&f).sum())/max(1,int(f.sum())),2); close={}; nm=list(Zs)
    for i,a_ in enumerate(nm):
        for b_,zb in [(x,Zs[x]) for x in nm[i+1:]]+[("body",Zb)]:
            za=Zs[a_]; top=np.maximum(allz,Zb); k=np.isfinite(za)&np.isfinite(zb)
            k[k]=(abs(za[k]-zb[k])<.0003)&(np.maximum(za[k],zb[k])>=top[k]-1e-9)
            if k.sum()>f.sum()*.0005: close[a_+"/"+b_]=round(100*float(k.sum())/int(f.sum()),2)
    rep["closer_than_0.3mm_%"]=close; return rep
if __name__=="__main__":
    A=argparse.ArgumentParser(); A.add_argument("car"); A.add_argument("zone"); A.add_argument("out",nargs="?"); A.add_argument("--glb"); A.add_argument("--own",action="store_true"); A.add_argument("--w",type=int,default=1600); A.add_argument("--box"); A.add_argument("--hide",help="material numbers to leave out, e.g. 33 = the Trackhawk mesh in front of the squares"); a=A.parse_args()
    root=Path(__file__).resolve().parents[2]; folder=Path(a.car) if Path(a.car).is_dir() else root/"cars"/a.car; data=load(a.glb or folder/"body.glb"); hide=[int(v) for v in a.hide.split(",")] if a.hide else []; keep=~np.isin(data[3],hide); data=(data[0],data[1][keep],data[2][keep],data[3][keep],data[4][keep],data[5]); out=Path(a.out or root/"tools/logs/emblem"/(folder.name+".png")); out.parent.mkdir(parents=True,exist_ok=True)
    want=list(GROUPS) if a.zone=="all" else []
    for z in a.zone.split(",") if not want else []: want+=[z] if z in GROUPS else [k for k,v in GROUPS.items() if z in v]
    for k in dict.fromkeys(want):
        parts=[None] if k.startswith("hawk") else split(k,data) or [None]
        for j,sp in enumerate(parts):
            f=out if len(want)*len(parts)==1 else out.with_name(out.stem+("_"+k if len(want)>1 else "")+(str(j+1) if len(parts)>1 else "")+".png"); r=view(folder,k,f,{**TEST,**OWN} if a.own else TEST,a.w,box=[float(v) for v in a.box.split(",")] if a.box else None,data=data,span=sp)
            print(k,"-" if r is None else f"{f} {r}")
