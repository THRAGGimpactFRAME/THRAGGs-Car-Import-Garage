"""platefit.py <car>...|all [--write] : where the game's license plates go on cars/<car>/body.glb. It takes the model's own plate out (the printed plate, its frame and its back)
and writes config["plates"] into body.vehicle: place, direction and what it hangs on, in the axes of the game (compiler/plate_joints.py moves the game's joints there).
Rear: always. Front: when the game's own car that this body replaces has one there (settings.json "plates": {"front": true/false} decides otherwise) and the model has a place for it.
Without a plate in the model: settings.json "plates": {"rear": {"y": height}} or the middle of the recess below the plate light. A second run starts from the kept original."""
import sys,json,re,struct,os,shutil
from pathlib import Path
R=Path(__file__).resolve().parents[2]; sys.path[:0]=[str(R/"tools/scripts"),str(R/"launcher")]
import numpy as np, refit, carparts
SIZE=(.305,.155); THICK=.004; ROOM=.005                                   # the plate of the game: 12 x 6 inches
NAME=re.compile(r"licen|(?<![a-z])plate(?![a-z])|placa|mercosul|kennzeichen|\btank\b|numberplate|nummernschild",re.I); NOT=re.compile(r"lightplate|backplate|light_?plate",re.I)
def isle(t):
    q=np.unique(np.round(t.reshape(-1,3)*5000).astype(np.int64),axis=0,return_inverse=True)[1].reshape(-1,3); return carparts._joined(q)
def scene(B):
    """[(part, its triangles, island number of each)] near both ends"""
    out=[]
    for x in B.P:
        t=x["t"]; m=t.mean(1); on=(np.abs(m[:,0]-B.mid[0])<.45)&((m[:,2]>B.hi[2]-.75)|(m[:,2]<B.lo[2]+.75))
        if on.any(): ix=np.flatnonzero(on); out.append((x,ix,t[ix],isle(t[ix])))
    return out
def own_plate(B,S,end,extra=None):
    """the model's own plate at this end: ({part index: triangle numbers}, printed face (n,3,3)) or None"""
    seeds=[]
    for k,(x,ix,t,i) in enumerate(S):
        name=B.mat(x).get("name",""); text=name+" | "+x["node"]
        for n in range(i.max()+1):
            q=t[i==n]; a,b=q.min((0,1)),q.max((0,1)); w,h,d=b-a
            if (a[2]+b[2])*end<0 or abs((a[0]+b[0])/2-B.mid[0])>.06 or d>.13: continue
            named=(NAME.search(text) and not NOT.search(text) or extra and re.search(extra,text,re.I)) and (.15 if "licenseplate" in name else .22)<w<.56 and .06<h<.2 and "inner side" not in name
            if named: seeds.append((k,n,q,a,b,name))
    if not seeds: return None
    face=max(seeds,key=lambda s:(("licen" in s[5])+("badge" in s[5]),(s[4][:2]-s[3][:2]).prod())); a,b=np.min([s[3] for s in seeds],0),np.max([s[4] for s in seeds],0); a=a-[.025,.03,.03]; b=b+[.025,.03,.03]; gone={}
    for k,(x,ix,t,i) in enumerate(S):
        name=B.mat(x).get("name",""); zone="carpaint zone" in name
        if not zone and re.search("carpaint|lightsemissive|vehglass",name): continue            # bodywork and the lamps of the plate stay; lettering on the plate goes
        lo=np.full((i.max()+1,3),9.); hi=-lo; np.minimum.at(lo,i,t.min(1)); np.maximum.at(hi,i,t.max(1)); inside=((lo>=a+.024*zone)&(hi<=b-.024*zone)).all(1)[i]
        if inside.any(): gone[k]=ix[inside]
    return gone,face[2]
def wall(B,skip,cx,ys,end,xs):
    """how far out the car's surface is at these heights and sides (NaN: nothing)"""
    T=np.concatenate([np.delete(x["t"],skip.get(id(x),[]),0) for x in B.P if x["t"].shape[0]]); m=T.mean(1); T=T[(np.abs(T[:,:,0]-cx).min(1)<.3)&(T[:,:,2].mean(1)*end>0)&(np.abs(T[:,:,2]*end-abs(B.hi[2] if end>0 else B.lo[2])).min(1)<.9)]
    o=5.*end; e,f=T[:,1]-T[:,0],T[:,2]-T[:,0]; d=np.array([0,0,-float(end)]); h=np.cross(d,f); a=(e*h).sum(1); ok=np.abs(a)>1e-12; T,e,f,h,a=T[ok],e[ok],f[ok],h[ok],a[ok]; Z=np.full((len(ys),len(xs)),np.nan)
    for r,y in enumerate(ys):
        near=(T[:,:,1].min(1)<=y)&(T[:,:,1].max(1)>=y); t,ee,ff,hh,aa=T[near],e[near],f[near],h[near],a[near]
        for c,x in enumerate(xs):
            s=np.array([x,y,o])-t[:,0]; u=(s*hh).sum(1)/aa; q=np.cross(s,ee); v=(q@d)/aa; z=(ff*q).sum(1)/aa; hit=(u>=0)&(v>=0)&(u+v<=1)&(z>0)
            if hit.any(): Z[r,c]=5-z[hit].min()
    return Z
def plane(B,skip,cx,y,end):
    """the car's surface behind a plate at height y: (middle, direction out, unevenness, hits)"""
    w,h=SIZE[0]/2-.01,SIZE[1]/2-.008; xs,ys=cx+np.linspace(-w,w,7),y+np.linspace(-h,h,6); Z=wall(B,skip,cx,ys,end,xs); X,Y=np.meshgrid(xs-cx,ys-y); ok=np.isfinite(Z)
    if ok.sum()<24: return None
    med=np.median(Z[ok]); ok&=np.abs(Z-med)<.06
    if ok.sum()<24: return None
    A=np.c_[Y[ok],np.ones(ok.sum())]; c=np.linalg.lstsq(A,Z[ok],rcond=None)[0]; r=Z[ok]-A@c; lift=float(np.quantile(r,.97)); n=np.array([0,-c[0],1.]); n/=np.linalg.norm(n)   # left and right are alike: only leaning up or down
    return np.array([cx,y,(c[1]+lift)*end]),n*[1,1,end],float(r.max()-r.min()),float(ok.mean())
def settle(B,skip,mid,n,end,most=.010):
    """moves the plate up or down along itself, then out, until no edge of the bodywork stands in front of it: (new middle, part hidden before, part hidden after)"""
    up=np.array([0,1,0])-n*n[1]; up/=np.linalg.norm(up); u=np.linspace(-.5,.5,15)*(SIZE[0]-.004); half=(SIZE[1]-.004)/2; step=half/19; w=np.arange(-25,26)*step
    Z=wall(B,skip,mid[0],mid[1]+w*up[1],end,mid[0]+u); over=np.where(np.isfinite(Z),Z,-9)-((mid[2]+w*up[2])*end)[:,None]-THICK*abs(n[2])       # metres in front of the plate
    def hidden(dy,out): return float((over[(w>=dy-half-.0005)&(w<=dy+half+.0005)]>.001+out*abs(n[2])).mean())
    first=hidden(0,0); best=min(((round(hidden(dy,o),3),abs(dy)+3*o,dy,o) for dy in np.arange(-6,7)*step for o in np.arange(0,most+.001,.002)),key=lambda q:(q[0]>.004 and q[0],q[1]))
    _,_,dy,o=(first,0,0.,0.) if first<.004 else best; row=over[(w>=dy-half-.0005)&(w<=dy+half+.0005)]; near=-np.percentile(row,75)          # how far the metal lies behind the plate's face
    if near+o*abs(n[2])<ROOM: o+=(ROOM-near)/abs(n[2])-o                                                                                   # less and the game's plate, a little flatter than ours, disappears in it (M4 G82)
    return (mid+up*dy+n*o if dy or o else mid),first,(first if first<.004 else best[0])
def recess(B,skip,cx,end,light=None):
    """the place made for a plate: flat, and the bodywork around it stands further out"""
    best=None
    for y in np.arange(B.lo[1]+.3,B.hi[1]-.3,.01):
        q=plane(B,skip,cx,y,end)
        if q is None or q[2]>.02 or abs(q[1][1])>.5 or q[3]<.95: continue
        m,n,rough,_=q; e=wall(B,skip,cx,y+np.array([-.16,-.13,-.1,.1,.13,.16]),end,cx+np.array([-.1,0,.1])); e=np.nanmedian(e,1)-(m[2]*end+np.array([-.16,-.13,-.1,.1,.13,.16])*(-n[1]/(n[2]*end)))
        score=min(np.nanmax(e[:3]),.03)+min(np.nanmax(e[3:]),.03)-rough-(0 if light is None else .15*min(abs(light[1]-y-.1),.3))
        if best is None or score>best[0]: best=(score,y)
    return best and best[1]
def holder(cfg,node):
    mp=cfg.get("moving_parts") or {}; pan=cfg.get("panels") or {}
    if any(x["node"]==node for x in pan.get("trunk",[])) or node.endswith("__on_trunk"): return "trunk"
    if node in (mp.get("loose") or {}).get("bumper_rear",[]) or "__on_bumper_rear" in node: return "bumper"
    if node in (mp.get("loose") or {}).get("bumper_front",[]) or "__on_bumper_front" in node: return "bumper"
    return "body"
def behind(B,cfg,skip,at,end):
    """what the plate hangs on: the part whose surface is behind most of it"""
    vote={}
    for x in B.P:
        t=np.delete(x["t"],skip.get(id(x),[]),0); m=t.mean(1); d=t.reshape(-1,3); near=(np.abs(d[:,0]-at[0])<.16)&(np.abs(d[:,1]-at[1])<.09)&(np.abs(d[:,2]-at[2])<.05); near=near.reshape(-1,3).any(1)
        if near.any(): e,f=t[near][:,1]-t[near][:,0],t[near][:,2]-t[near][:,0]; h=holder(cfg,x["node"]); vote[h]=vote.get(h,0)+float(np.abs(np.cross(e,f)[:,2]).sum())
    return max(vote,key=vote.get) if vote else "body"
def look(B,skip,plates,end,path,scale=700):
    """the end of the car as a picture, straight from the model, with the plate drawn in"""
    W,H=int(1.5*scale),int(1.15*scale); y0=B.lo[1]+.05; img=np.zeros((H*W,3)); dep=np.full(H*W,-9.)
    def put(t,col,n=None):
        e,f=t[:,1]-t[:,0],t[:,2]-t[:,0]; c=np.cross(e,f); a=np.linalg.norm(c,axis=1); n=c/np.maximum(a,1e-12)[:,None] if n is None else n; k=np.clip((a*scale*scale*2).astype(int),1,40000); i=np.repeat(np.arange(len(t)),k); r=np.random.default_rng(0).random((len(i),2)); b=r.sum(1)>1; r[b]=1-r[b]; p=t[i,0]+e[i]*r[:,:1]+f[i]*r[:,1:]
        u=((p[:,0]-B.mid[0])*end*scale+W/2).astype(int); v=(H-(p[:,1]-y0)*scale).astype(int); ok=(u>=0)&(u<W)&(v>=0)&(v<H); u,v,i,z=u[ok],v[ok],i[ok],(p[ok,2]*end); o=np.argsort(z,kind="stable"); u,v,i,z=u[o],v[o],i[o],z[o]; q=v*W+u; keep=z>=dep[q]; q,i,z=q[keep],i[keep],z[keep]; dep[q]=z; img[q]=col*(.25+.75*np.abs(n[i]@np.array([.25,.55,.8*end]))[:,None])
    for x in B.P:
        t=np.delete(x["t"],skip.get(id(x),[]),0); m=t.mean(1); t=t[(m[:,2]*end>0)&(m[:,2]*end>(B.hi[2] if end>0 else -B.lo[2])-1.3)]
        if len(t): M=B.mat(x); put(t,np.array((M.get("pbrMetallicRoughness",{}).get("baseColorFactor") or [.7,.7,.7])[:3]).clip(.12,1)**.45*(.6 if "glass" in M.get("name","") else 1))
    if plates:
        at,n=np.array(plates["at"]),np.array(plates["out"]); x=np.array([1.,0,0]); u=np.cross(n,x); u*=np.sign(u[1]); w,h=SIZE[0]/2*x,SIZE[1]/2*u; c=[at-w-h,at+w-h,at+w+h,at-w+h]; put(np.array([[c[0],c[1],c[2]],[c[0],c[2],c[3]]])+n*THICK,np.array([1.,1.,.2]))
    from PIL import Image; im=Image.fromarray((img.reshape(H,W,3).clip(0,1)*255).astype(np.uint8)); im=im.resize((W*2//3,H*2//3),Image.LANCZOS); path and im.save(path); return im
def plan(car,folder=None,body=None):
    d=Path(folder or R/"cars"/car); cfg=json.loads((d/"body.vehicle").read_text(encoding="utf-8"))["config"]; f=d/"body.glb"; kept=d/"body-own-plate.glb"
    if cfg.get("plates") and kept.exists(): f=kept; cfg=json.loads((d/"body-own-plate.vehicle").read_text(encoding="utf-8"))["config"]     # done before on this very body: from the kept one again
    B=refit.Body(f); S=scene(B); st={}
    for n in ("settings.json","plates.json"):
        if (d/n).exists(): v=json.loads((d/n).read_text(encoding="utf-8")); st.update(v if n=="plates.json" else v.get("plates") or {})
    light=next((np.array(x["extras"]["pivot"]) for x in B.c.j["nodes"] if x.get("name","").lower()=="platelight" and (x.get("extras") or {}).get("pivot")),None); skip={}; out={}; how={}
    for name,end in (("rear",1),("front",-1)):
        want=st.get(name); own=own_plate(B,S,end,want.get("match") if isinstance(want,dict) else None)
        if own:
            for k,ix in own[0].items(): skip[id(S[k][0])]=np.union1d(skip.get(id(S[k][0]),[]),ix).astype(int)
        if want is False or (name=="front" and not own and not want): how[name]="none"; continue
        want=want if isinstance(want,dict) else {}
        if own and "y" not in want:
            q=own[1]; c=np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0]); a=np.linalg.norm(c,axis=1); big=a>a.max()*.2; c=c[big]*np.sign(c[big][:,2]*end)[:,None]; n=c.sum(0); n/=np.linalg.norm(n); n=np.array([0,n[1],n[2]])/np.hypot(n[1],n[2]); v=q[big].reshape(-1,3); mid=(v.min(0)+v.max(0))/2; mid[0]=B.mid[0] if abs(mid[0]-B.mid[0])<.02 else mid[0]; mid=mid+n*np.quantile((v-mid)@n,.9); how[name]="own plate"
        else:
            y=want.get("y") if "y" in want else recess(B,skip,B.mid[0],end,light if end>0 and light is not None and light[2]>B.hi[2]-.6 else None)
            q=plane(B,skip,B.mid[0],y,end) if y is not None else None
            if q is None: how[name]="no place"; continue
            mid,n=q[0],q[1]; how[name]=f"y {y:.2f}{'' if 'y' in want else ' found'}, uneven {q[2]*1000:.0f} mm"
        if "dy" not in want and "off" not in want:
            start=mid; mid,was,now=settle(B,skip,start,n,end)
            if now>.02: q=settle(B,skip,start,n,end,.022); mid,was,now=q if q[2]<now-.01 else (mid,was,now)      # a corner still sits in the bumper: up to 12 mm further out (S63, 31 Dec)
            if was!=now: how[name]+=f", {was*100:.0f} % hidden -> {now*100:.0f} %"
        mid=mid+n*want.get("off",0.)+[want.get("x",0.),0,0]+want.get("dy",0.)*np.array([0,n[2]*end,-n[1]*end]); out[name]={"at":mid,"out":n,"on":want.get("on") or behind(B,cfg,skip,mid,end)}
    return d,f,B,cfg,skip,out,how
def write(d,f,B,cfg,skip,out):
    P=refit.Place(B,cfg,f); conf={}
    for k,v in out.items(): a,b=P.game(v["at"]),P.game(v["at"]+v["out"]); n=b-a; conf[k]={"at":[round(float(x),5) for x in a],"out":[round(float(x),5) for x in n/np.linalg.norm(n)],"on":v["on"]}
    raw=bytearray(f.read_bytes()); n,=struct.unpack_from("<I",raw,12); j=json.loads(bytes(raw[20:20+n])); base=28+n; cut=0; Q={5125:"<u4",5123:"<u2",5121:"u1"}
    for m in range(len(j["meshes"])):
        prims=j["meshes"][m]["primitives"]; mine=[x for x in B.P if x["mi"]==m]
        for x in mine:
            ix=skip.get(id(x))
            if ix is None or not len(ix): continue
            pi=next(i for i,p in enumerate(B.c.j["meshes"][m]["primitives"]) if p is x["p"]); a=j["accessors"][prims[pi]["indices"]]; v=j["bufferViews"][a["bufferView"]]
            if sum(p.get("indices")==prims[pi]["indices"] for M in j["meshes"] for p in M["primitives"])>1: raise SystemExit("shared triangle list")
            I=np.ndarray((a["count"],),Q[a["componentType"]],raw,base+v.get("byteOffset",0)+a.get("byteOffset",0)); left=np.delete(I.reshape(-1,3).copy(),ix,0); cut+=len(ix); prims[pi]["_left"]=len(left)
            if len(left): I[:left.size]=left.ravel(); a["count"]=int(left.size); a.pop("min",None); a.pop("max",None)
        j["meshes"][m]["primitives"]=[p for p in prims if p.pop("_left",1)]
    empty={i for i,m in enumerate(j["meshes"]) if not m["primitives"]}
    if empty:
        new={i:k for k,i in enumerate(i for i in range(len(j["meshes"])) if i not in empty)}; j["meshes"]=[m for i,m in enumerate(j["meshes"]) if i not in empty]
        for x in j["nodes"]:
            if "mesh" in x:
                if x["mesh"] in empty: del x["mesh"]
                else: x["mesh"]=new[x["mesh"]]
    kept=d/"body-own-plate.glb"
    if f!=kept:
        if kept.exists(): kept.unlink()
        os.link(f,kept); shutil.copyfile(d/"body.vehicle",d/"body-own-plate.vehicle")
    t=json.dumps(j,separators=(",",":")).encode(); t+=b" "*(-len(t)%4); rest=bytes(raw[20+n:]); o=d/"body.new"; o.write_bytes(struct.pack("<4sII",b"glTF",2,20+len(t)+len(rest))+struct.pack("<I4s",len(t),b"JSON")+t+rest); os.replace(o,d/"body.glb")
    v=d/"body.vehicle"; c=json.loads((d/"body-own-plate.vehicle").read_text(encoding="utf-8")); c["config"]["plates"]=conf; full={x.get("name") for x in json.loads(bytes(raw[20:20+n]))["nodes"] if "mesh" in x}; gone=full-{x.get("name") for x in j["nodes"] if "mesh" in x}     # parts that were nothing but the plate
    def clean(v): return {k:clean(x) for k,x in v.items()} if isinstance(v,dict) else [clean(x) for x in v if not (isinstance(x,str) and x in gone or isinstance(x,dict) and x.get("node") in gone)] if isinstance(v,list) else v
    for k in ("panels","moving_parts"):
        if k in c["config"] and gone: c["config"][k]=clean(c["config"][k])
    if gone: print("    parts gone:",", ".join(sorted(gone)))
    o=d/"body-vehicle.new"; o.write_text(json.dumps(c,indent=1),encoding="utf-8"); os.replace(o,v); return cut,conf
if __name__=="__main__":
    a=[x for x in sys.argv[1:] if x[0]!="-"]
    for car in a:
        d,f,B,cfg,skip,out,how=plan(car); pic=R/"tools/logs/check"; print(f"{Path(car).name:22}"," | ".join(f"{k}: {how[k]}"+(f" -> {np.round(out[k]['at'],3)} out {np.round(out[k]['out'],2)} on {out[k]['on']}" if k in out else "") for k in how),"| own triangles",sum(map(len,skip.values())),flush=True)
        if "--cut" in sys.argv: print("    out:"," / ".join(sorted({f"{B.mat(x).get('name','')[:50]} in {x['node']} ({len(skip[id(x)])})" for x in B.P if len(skip.get(id(x),[]))})))
        if "--look" in sys.argv:
            for k,e in (("rear",1),("front",-1)):
                if k=="rear" or k in out: look(B,skip,out.get(k),e,pic/f"pl-{Path(car).name}-{k}.png")
        if "--write" in sys.argv: cut,conf=write(d,f,B,cfg,skip,out); print("   ",cut,"triangles of the model's own plate out;",json.dumps(conf))
