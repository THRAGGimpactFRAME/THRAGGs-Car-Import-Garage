"""refit.py <car>...: fits what one can use, light and color on a finished car to the model itself. Last step after moving_parts.py and closeholes.py; once per body.glb.
  lamps   every brake, reverse and turn lamp of the model is in the body, dark (strength .001), each with a material of its own that ends in its role for the plugin (matroles.py):
            ~rlb ~rrb ~rcb brake left, right, third; ~rlv ~rrv ~rcv reverse; ~fli ~fri ~rli ~rri turn signals; ~rlB ~rrB ~rcB a tail lamp that is the brake lamp too (keeps shining); ~pl over the plate.
            The lamp joints go onto them.
  inside  rear seats belong to Seat Color; carpet and roof lining to no color; a glass roof does not follow the front window tint (~wt).
  joints  config["joints"]: exhaust smoke, door handles, engine smoke, lights inside and over the plate, where the model has them (game axes; joint_pose.py place()).
  seats   config: seat_preview, steering_target, steering_normal, apply_seat_anchors (seat_group.py).
Needs vehicle.glb (or the file named "from" in settings.json) next to body.glb. A folder outside of cars/ works too. body.glb and body.vehicle are copied to backups/2026-12-26_before-refit/<car>/ first (--no-backup: not). --look: says what it would do and changes nothing."""
import sys,json,re,copy,shutil,io
from pathlib import Path
import numpy as np
R=Path(__file__).resolve().parents[2]; F=R/"src/vehicle-forge"
for p in (F,F/"studio",F/"compiler",F/"research",R/"tools/scripts"):
    if str(p) not in sys.path: sys.path.insert(0,str(p))
import lightglass
from gta5paint import lin,srgb
from lightglass import Car,kind,islands,joined,UNLIT
BACK=R/"backups/2026-12-26_before-refit"
SIG=re.compile(r" (indicator|brakelight|reverse) \d+$"); NODE=re.compile(r"^(brakelight|reversinglight|indicator)_",re.I); LIT=re.compile(r" (headlight|daytime|taillight) \d+$| launcher ")
ROLE=re.compile(r"^(r[lrc][bv]|[fr][lr]i)$"); COLOR={"b":(1.,.015,.01),"i":(1.,.3,.01),"v":(1.,1.,1.)}
area=lambda t:np.linalg.norm(np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]),axis=1)/2
def base(n): return n.rsplit(" ~",1)[0]
def tag(n): return n.rsplit(" ~",1)[1] if " ~" in n else ""
def clear(m): return kind(m)=="glass" or bool(re.search("glass|badge",m.get("name",""),re.I))      # badges: the game cuts holes where their picture is clear
def power(m): return m.get("extensions",{}).get("KHR_materials_emissive_strength",{}).get("emissiveStrength",1)
def job(node,m):
    """"b", "v" or "i" for a lamp that only shines now and then"""
    n=base(m.get("name",""))
    if kind(m)!="lamp" or LIT.search(n) or tag(m.get("name",""))[2:]=="B": return ""
    s=SIG.search(n)
    if s: return dict(indicator="i",brakelight="b",reverse="v")[s[1]]
    s=NODE.match(node)
    if s: return dict(indicator="i",brakelight="b",reversinglight="v")[s[1].lower()]
    return "i" if power(m)<=.0011 and not n.endswith(UNLIT) else ""

class Near:
    """which of the points P lie within r of a point"""
    def __init__(s,P,r): s.P=P; s.r=r; k=s.key(np.floor(P/r).astype(np.int64)); s.o=np.argsort(k,kind="stable"); s.k=k[s.o]
    def key(s,c): return ((c[:,0]+65536)<<40)+((c[:,1]+65536)<<20)+c[:,2]+65536
    def __call__(s,Q):
        c=np.floor(Q/s.r).astype(np.int64); out=[[] for _ in Q]
        for d in np.stack(np.meshgrid(*[[-1,0,1]]*3),-1).reshape(-1,3):
            k=s.key(c+d); a=np.searchsorted(s.k,k); b=np.searchsorted(s.k,k,side="right")
            for i in np.flatnonzero(b>a): w=s.o[a[i]:b[i]]; out[i]+=w[np.linalg.norm(s.P[w]-Q[i],axis=1)<s.r].tolist()
        return out

def open_to(o,d,T,skip=.006):
    """which of the points o see free sky along d (the game draws only what faces you): nothing of the triangles T farther than skip in front of them"""
    d=np.asarray(d,float); d=d/np.linalg.norm(d); u=np.cross(d,[0,1.,0]); u/=np.linalg.norm(u); w=np.cross(d,u); B=np.stack([u,w,d]); q=o@B.T; t=T@B.T; lo,hi=t.min(1),t.max(1)
    t=t[(lo[:,0]<=q[:,0].max())&(hi[:,0]>=q[:,0].min())&(lo[:,1]<=q[:,1].max())&(hi[:,1]>=q[:,1].min())&(hi[:,2]>=q[:,2].min())]; free=np.ones(len(o),bool)
    a,e,f=t[:,0],t[:,1]-t[:,0],t[:,2]-t[:,0]; det=e[:,0]*f[:,1]-e[:,1]*f[:,0]; ok=det>1e-14; a,e,f,det=a[ok],e[ok],f[ok],det[ok]
    for i in range(0,len(q),64):
        p=q[i:i+64,None]-a[None]; s=(p[...,0]*f[:,1]-p[...,1]*f[:,0])/det; r=(e[:,0]*p[...,1]-e[:,1]*p[...,0])/det; z=s*e[:,2]+r*f[:,2]-p[...,2]
        free[i:i+64]=~((s>=0)&(r>=0)&(s+r<=1)&(z>skip)).any(1)
    return free

class Body:
    def __init__(s,path):
        s.c=c=Car(str(path)); s.at={}; s.name={}; s.above={}
        def visit(i,m,up):
            x=c.j["nodes"][i]; m=m@lightglass.turn(x); s.at[i]=m; s.above[i]=up; s.name.setdefault(x.get("name",""),i)
            for k in x.get("children",[]): visit(k,m,i)
        for i in c.j["scenes"][c.j.get("scene",0)]["nodes"]: visit(i,np.eye(4),None)
        s.nodeof={x["mesh"]:i for i,x in enumerate(c.j["nodes"]) if "mesh" in x and i in s.at}; s.P=[]
        for mi,M in enumerate(c.j["meshes"]):
            if mi in c.where and mi not in c.shared:
                for p in M["primitives"]: s.read(mi,p)
        T=np.concatenate([x["t"] for x in s.P]); s.lo,s.hi=T.reshape(-1,3).min(0),T.reshape(-1,3).max(0); s.mid=(s.lo+s.hi)/2; s.half=(s.hi-s.lo)[0]/2
    def read(s,mi,p):
        c=s.c
        if "material" not in p or p.get("mode",4)!=4: return None
        w=s.at[s.nodeof[mi]]; v=c.raw(p["attributes"]["POSITION"]).astype(float)@w[:3,:3].T+w[:3,3]; ix=(c.raw(p["indices"]) if "indices" in p else np.arange(len(v))).reshape(-1,3).astype(np.int64)
        if not len(ix): return None
        x=dict(mi=mi,p=p,node=c.j["nodes"][s.nodeof[mi]].get("name",""),ix=ix,t=v[ix],back=np.linalg.det(w[:3,:3])<0); s.P.append(x); return x
    def mat(s,x): return s.c.M[x["p"]["material"]]
    def free(s):
        used={x["p"]["material"] for x in s.P}|{p.get("material") for mi in s.c.where for p in s.c.j["meshes"][mi]["primitives"]}
        return [i for i,m in enumerate(s.c.M) if i not in used and not re.search(r"carpaint|livery|emblem|zone| ~s\d\d$",m.get("name",""))]
    def new(s,m):
        """a material: in the place of one that nothing uses any more, so that the car does not get more of them"""
        f=[i for i in s.free() if i not in s.taken]
        if f: i=f[0]; s.c.M[i]=m
        else:
            i=len(s.c.M); s.c.M.append(m)
            if i>224: raise ValueError("more than 225 materials")
        s.taken.add(i); return i
    taken=set()
    def split(s,x,rows,material):
        """these triangles of a part get another material -> the part that has it"""
        c=s.c; p=x["p"]; rows=np.asarray(rows)
        if rows.dtype==bool: rows=np.flatnonzero(rows)
        if len(rows)==len(x["ix"]): p["material"]=material; return x
        q=copy.deepcopy(p); some,again=np.unique(x["ix"][rows],return_inverse=True); q["attributes"]={}
        for k,i in p["attributes"].items():
            d=c.raw(i)[some]; n=c.add(d if d[0].nbytes%4==0 else np.pad(d,((0,0),(0,-d.shape[1]%4))),c.A[i],34962)
            if d[0].nbytes%4: c.V[c.A[n]["bufferView"]]["byteStride"]=(d[0].nbytes+3)//4*4
            if k=="POSITION": c.A[n].update(min=d.min(0).tolist(),max=d.max(0).tolist())
            q["attributes"][k]=n
        like=dict(componentType=5125,type="SCALAR"); q["indices"]=c.add(again.reshape(-1).astype("<u4"),like,34963); q["material"]=material; left=np.ones(len(x["ix"]),bool); left[rows]=False
        y=dict(x,p=q,ix=again.reshape(-1,3),t=x["t"][rows]); p["indices"]=c.add(x["ix"][left].reshape(-1).astype("<u4"),like,34963); x["ix"]=x["ix"][left]; x["t"]=x["t"][left]; s.c.j["meshes"][x["mi"]]["primitives"].append(q); s.P.append(y); return y
    def turn_over(s,x): x["ix"]=x["ix"][:,::-1]; x["t"]=x["t"][:,::-1]; x["p"]["indices"]=s.c.add(x["ix"].reshape(-1).astype("<u4"),dict(componentType=5125,type="SCALAR"),34963); x["p"]["attributes"].pop("NORMAL",None)

def shine(c,p,ix,m):
    """average light of a lamp material where this part uses it (linear)"""
    f=np.array(m.get("emissiveFactor",[0]*3),float); r=m.get("emissiveTexture"); k=f"TEXCOORD_{(r or {}).get('texCoord',0)}"
    if not r or k not in p["attributes"]: return f
    im=c.picture(r); u=c.raw(p["attributes"][k]).astype(float)[ix]; u=np.concatenate([u.mean(1),*(u[:,k]*.6+u[:,(k+1)%3]*.2+u[:,(k+2)%3]*.2 for k in range(3))])%1
    return lin(im[(u[:,1]*im.shape[0]).astype(int)%im.shape[0],(u[:,0]*im.shape[1]).astype(int)%im.shape[1]]/255.).mean(0)*f
def right_color(m,what,now):
    """a brake lamp is red, a turn signal amber or red, a reverse lamp white; many models leave that to the old game and have a white or empty picture"""
    r,g,b=now; top=max(now); want=COLOR[what]
    if top>.04 and dict(b=g<.3*r and b<.3*r,i=r>=top-1e-9 and b<.4*r and g<.8*r,v=min(now)>.55*top)[what]: return
    if top>.04 and min(now)>.6*top: m["emissiveFactor"]=list(want); return     # a white picture: colored, keeps its pattern
    m.pop("emissiveTexture",None); m["emissiveFactor"]=list(want)

# ---------- lamps ----------
def side(B,x,mid=.0): return "l" if x<B.mid[0] else "r"
def lamps(B,src,left_out,config,say):
    """-> {role: [(part)]}"""
    c=B.c; moves={}
    for r,rows in config.get("panels",{}).items():
        for k in rows: moves[k["node"]]=r
    m=config.get("moving_parts",{}); [moves.setdefault(n,r) for t in ("loose","panes") for r,L in m.get(t,{}).items() for n in L]; [moves.setdefault(n,r) for r,x in m.get("extra",{}).items() for n in x["nodes"]]
    owner=np.concatenate([np.full(len(x["t"]),i) for i,x in enumerate(B.P)]); number=np.concatenate([np.arange(len(x["t"])) for x in B.P]); C=np.concatenate([x["t"].mean(1) for x in B.P]); kinds=[kind(B.mat(x)) or "solid" for x in B.P]; jobs=[job(x["node"],B.mat(x)) for x in B.P]; solid=np.array([k=="solid" for k in kinds])
    span=B.hi-B.lo; first=list(B.P); near=None; n=dict(back=0,double=0); extra={}
    def where(q,node,what):
        z=(q[2]-B.lo[2])/span[2]; s=side(B,q[0])
        if what=="i": return "f"+s+"i" if z<.27 else "r"+s+"i" if z>.73 else ""      # the ones on the sides stay as they are: nothing can light them
        return "r"+s+what if z>.5 else ""
    def roles(t,node,what):
        """role of each triangle"""
        g=islands(np.arange(3*len(t)).reshape(-1,3),t.reshape(-1,3)); out=np.full(len(t),"",object)
        for i in range(g.max()+1):
            k=g==i; q=t[k]; m=(q.min((0,1))+q.max((0,1)))/2; off=abs(m[0]-B.mid[0])
            if what=="b" and (re.search("_m$|third|high_?mount",node,re.I) or off<.15*B.half and not joined(q,B.mid[0])): out[k]="rcb" if (m[2]-B.lo[2])/span[2]>.5 else ""
            elif off<.15*B.half and np.ptp(q[...,0])>.1: out[k]=[where(x,node,what) for x in q.mean(1)]
            else: out[k]=where(m,node,what)
        return out
    fresh={}
    un={}; used_=set()      # the builder's names, as in config["panels"]: the second part of one name is "<name>__vf_<number>"
    for k,x in enumerate(c.j["nodes"]): q=x.get("name",""); un[k]=q if q.strip() and q not in used_ else f"{q or 'node'}__vf_{k}"; used_.add(un[k])
    # 1. lamps of the source that are missing here
    for mi,M in enumerate(src.j["meshes"]) if src else ():
        node=src.node.get(mi,"")
        if mi not in src.where or mi in src.shared or node in left_out or node.startswith("wheel_"): continue
        for p in M["primitives"]:
            if "material" not in p or p.get("mode",4)!=4: continue
            i=p["material"]; m=src.M[i]; what=job(node,m)
            if not what or i>=len(c.M): continue
            w=src.where[mi]; v=src.raw(p["attributes"]["POSITION"]).astype(float)@w[:3,:3].T+w[:3,3]; ix=(src.raw(p["indices"]) if "indices" in p else np.arange(len(v))).reshape(-1,3).astype(np.int64)
            if not len(ix): continue
            t=v[ix]; a=area(t); near=near or Near(C,.004); hit=near(t.mean(1)); has=np.zeros(len(t),bool); on=np.zeros(len(t),bool); under={}; glow=[]
            for k,h in enumerate(hit):
                for z in h:
                    o=owner[z]
                    if jobs[o]: has[k]=True
                    elif kinds[o]=="lamp" and power(B.mat(first[o]))>.0011: on[k]=True; glow.append(z)
                    elif kinds[o]=="solid": under[o]=under.get(o,0)+a[k]
            if a[has].sum()>.5*a.sum(): continue
            tags=roles(t,node,what)
            if a[on].sum()>.5*a.sum():                       # it lies on a lamp that shines anyway
                if what!="b": continue
                z=np.unique(glow)
                for o in np.unique(owner[z]):
                    x=first[o]; q=number[z[owner[z]==o]]; T=roles(x["t"][q],node,what)
                    for r in set(T)-{""}: extra.setdefault(id(x),(x,{}))[1].setdefault(r,[]).extend(q[T==r])
                n["double"]+=1; continue
            keep=~has&(tags!="")
            if not keep.any(): continue
            o=max(under,key=under.get) if under else None
            same=[k for k,x in enumerate(c.j["nodes"]) if x.get("name","")==node and k in B.at]      # a file may have several parts with one name (a lamp on the lid and one on the fender): the one that is there
            at_=next((k for k,x in enumerate(src.j["nodes"]) if x.get("mesh")==mi),None)      # the same node in body.glb as in the file it was made from: bodyonly.py and moving_parts.py only add at the end
            if at_ in same: same=[at_]
            elif len(same)>1:
                q_=t.mean(1)[::max(1,len(t)//50)]
                def far(k): return min((float(np.linalg.norm(q_[:,None]-x["t"].reshape(-1,3)[::max(1,len(x["t"])//1000)][None],axis=2).min(1).mean()) for x in first if B.nodeof[x["mi"]]==k),default=1e9)
                same.sort(key=far)
            i_=same[0] if same else None; u_=B.nodeof[first[o]["mi"]] if o is not None else None
            if u_ is not None and un[u_] in moves and (i_ is None or un[i_] not in moves): i_=u_     # on a lid or bumper: it moves with that
            elif i_ is None: i_=B.name["chassis"] if "chassis" in B.name else B.nodeof[first[0]["mi"]]
            X=c.j["nodes"][i_]; home=X.get("name","")
            if "mesh" not in X: c.j["meshes"].append(dict(primitives=[])); X["mesh"]=len(c.j["meshes"])-1; B.nodeof[X["mesh"]]=i_; c.where[X["mesh"]]=B.at[i_]; c.node[X["mesh"]]=home
            inv=np.linalg.inv(B.at[i_]); dark=None
            if o is not None: dark=average(c,first[o]["p"],first[o]["ix"],B.mat(first[o]))
            now=shine(src,p,ix[keep],m); back=np.linalg.det(w[:3,:3])*np.linalg.det(B.at[i_][:3,:3])<0
            f=ix[keep][:,::-1] if back else ix[keep]; used,again=np.unique(f,return_inverse=True); q=dict(copy.deepcopy(p),attributes={}); pos=v[used]; tri=pos[again.reshape(-1,3)]; N=np.zeros_like(pos); fn=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])*(-1 if np.linalg.det(B.at[i_][:3,:3])<0 else 1)
            for k in range(3): np.add.at(N,again.reshape(-1,3)[:,k],fn)
            N/=np.maximum(np.linalg.norm(N,axis=1,keepdims=True),1e-12)
            q.pop("targets",None); q["_out"]=N; loc=lambda P:(P@inv[:3,:3].T+inv[:3,3]).astype("<f4"); d=loc(pos); vec=dict(componentType=5126,type="VEC3"); k=c.add(d,vec,34962); c.A[k].update(min=d.min(0).tolist(),max=d.max(0).tolist()); q["attributes"]["POSITION"]=k
            for key,z in p["attributes"].items():
                if key.startswith("TEXCOORD"): q["attributes"][key]=c.add(src.raw(z)[used].astype("<f4"),dict(componentType=5126,type="VEC2"),34962)
            q["attributes"]["NORMAL"]=c.add((N@B.at[i_][:3,:3]/np.linalg.norm(N@B.at[i_][:3,:3],axis=1,keepdims=True).clip(1e-12)).astype("<f4"),vec,34962); q["indices"]=c.add(again.reshape(-1).astype("<u4"),dict(componentType=5125,type="SCALAR"),34963)
            new=copy.deepcopy(m); new["name"]=base(m["name"]); new["alphaMode"]="OPAQUE"; new.setdefault("extensions",{}).setdefault("KHR_materials_emissive_strength",{})["emissiveStrength"]=.001
            if dark is not None: new["pbrMetallicRoughness"]=dict(baseColorFactor=[*map(float,dark),1.],metallicFactor=0.,roughnessFactor=.35)     # unlit it looks like what lies under it
            key=(i,json.dumps(new,sort_keys=True))
            if key not in fresh: fresh[key]=B.new(new)
            q["material"]=fresh[key]; q["_job"]=what; q["_pos"]=pos; c.j["meshes"][X["mesh"]]["primitives"].append(q); x=B.read(X["mesh"],q); x["fresh"]=True; x["src"]=node; n["back"]+=1
    # 2. every one gets its role and a material of its own
    out={}; done={}; B.taken=set()
    for x in list(B.P):
        m=B.mat(x); node=x.get("src") or x["node"]; what=x["p"].pop("_job",None) or job(node,m); x["p"].pop("_pos",None)
        if not what: continue
        T=roles(x["t"],node,what)
        for r in sorted(set(T)-{""}):
            rows=np.flatnonzero(T==r) if x["ix"].shape[0]==len(T) else None
            if rows is None: T2=roles(x["t"],node,what); rows=np.flatnonzero(T2==r)
            now=shine(c,x["p"],x["ix"][rows],m); key=(x["p"]["material"],r,x.get("fresh",False),tuple(np.round(now,1)))
            if key not in done: q=copy.deepcopy(m); q["name"]=base(m["name"])+" ~"+r; right_color(q,what,now); q.setdefault("extensions",{}).setdefault("KHR_materials_emissive_strength",{})["emissiveStrength"]=.001; done[key]=B.new(q)
            y=B.split(x,rows,done[key]); out.setdefault(r,[]).append(y)
            if y is x: break
    # 3. they face outwards, and one that lay on another surface stands 1 mm in front of it
    B.taken=set()
    solids=np.concatenate([x["t"] for x in B.P if not clear(B.mat(x)) and kind(B.mat(x))!="lamp"]+[x["t"] for x in B.P if kind(B.mat(x))=="lamp" and not ROLE.match(tag(B.mat(x)["name"]))])
    def seen(x,r,t):
        o=t.mean(1); N=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]); N/=np.maximum(np.linalg.norm(N,axis=1,keepdims=True),1e-12); s=-1. if r[1]=="l" else 1.; e=-1. if r[0]=="f" else 1.
        D=[(0,0,1.),(0,.25,1.)] if r[1]=="c" else [(0,0,e),(s*.7,0,e),(s,0,.2*e)]; ok=np.zeros(len(t),bool)
        for d in D:
            f=N@(np.array(d)/np.linalg.norm(d))>.12
            if f.any(): ok[f]|=open_to(o[f],d,solids)
        return area(t)[ok].sum()*1e4
    report={}
    for r,L in out.items():
        for x in L:
            N=x["p"].pop("_out",None); a=seen(x,r,x["t"]); b=seen(x,r,x["t"][:,::-1])
            if b>1.5*a+.2: B.turn_over(x); a=b; n["turned"]=n.get("turned",0)+1; N=-N if N is not None else None
            if x.get("fresh"): lift(B,x)
            x["seen"]=a; report[r]=report.get(r,0)+a
    for p in (p for M in c.j["meshes"] for p in M["primitives"]): p.pop("_out",None)
    # 4. without a brake lamp of its own the tail lamp does it
    def both(x,r):
        i=x["p"]["material"]; m=B.mat(x); name=base(m["name"])+f" ~r{r}B"
        if any(y["p"]["material"]==i and y is not x for y in B.P): m=copy.deepcopy(m); m["name"]=name; x["p"]["material"]=B.new(m)
        else: m["name"]=name
        report[f"r{r}B"]=report.get(f"r{r}B",0)+area(x["t"]).sum()*1e4; out.setdefault(f"r{r}B",[]).append(x)
    for x,R_ in extra.values():
        for r,q in R_.items():
            q=np.unique(q)
            if len(q)==len(x["ix"]): both(x,r[1])
            elif len(R_)==1: m=copy.deepcopy(B.mat(x)); both(B.split(x,q,B.new(m)),r[1])
    tails=[x for x in B.P if kind(B.mat(x))=="lamp" and power(B.mat(x))>.0011 and re.fullmatch("r[lrm]",tag(B.mat(x)["name"])) and not over_plate(B,x)]
    if min(report.get("rlb",0)+report.get("rlB",0),report.get("rrb",0)+report.get("rrB",0))<4:
        for x in tails: both(x,tag(B.mat(x)["name"])[1].replace("m","c"))
    for x in B.P:
        if kind(B.mat(x))=="lamp" and re.fullmatch("r[lrm]",tag(B.mat(x)["name"])) and over_plate(B,x): m=B.mat(x); m["name"]=base(m["name"])+" ~pl"
    say("  lamps: "+", ".join(f"{k} {v:.0f} cm2" for k,v in sorted(report.items()))+f"; brought back {n['back']}, turned over {n.get('turned',0)}")
    return out,report
def tidy(B,say):
    """last touches on lamps with a role; also for cars that went through refit.py before (--tidy). A second run changes nothing.
    red tail and brake lamps with some green in their picture shine orange once they are bright: less green and blue; a gray strip that brakes too or is a tail light gets red light; turn signals too small to see lose their role, the plugin then blinks with the daytime lamp"""
    L=[(x,tag(B.mat(x).get("name",""))) for x in B.P if kind(B.mat(x))=="lamp"]; n=dict(redder=0,strip=0,small=0); sums={}
    for x,t in L:
        if re.fullmatch("r[lrm]|r[lrc][bB]",t) and not over_plate(B,x): a=area(x["t"]).sum(); q=sums.setdefault(x["p"]["material"],[0.,np.zeros(3)]); q[0]+=a; q[1]+=a*shine(B.c,x["p"],x["ix"],B.mat(x))
    total=lambda w:sum(area(x["t"]).sum() for x,t in L if t==w); own={k:total(f"r{k}b") for k in "lrcm"}; keeps={k:total(f"r{k}B") for k in "lrcm"}
    for i,(a,q) in sums.items():
        m=B.c.M[i]; r,g,b=q/max(a,1e-12); f=list(m.get("emissiveFactor",[0]*3)); t=tag(m["name"])
        if (t[-1]=="B" or re.search(r" taillight \d+$",base(m["name"]))) and r<1.5*g and r<1.5*b and max(f)>0 and t[-1]=="B" and own[t[1]]>0 and a>keeps[t[1]]-a:      # the car has brake lamps, only small ones: the strip is one of them, dark until it brakes or blinks
            m["name"]=base(m["name"])+f" ~{t[:2]}b"; right_color(m,"b",(r,g,b)); m.setdefault("extensions",{}).setdefault("KHR_materials_emissive_strength",{})["emissiveStrength"]=.001; n["strip"]+=1
        elif (t[-1]=="B" or re.search(r" taillight \d+$",base(m["name"]))) and r<1.5*g and r<1.5*b and max(f)>0: m["emissiveFactor"]=[max(f),max(f)*.015,max(f)*.01]; n["strip"]+=1
        elif r>2*g and r>2*b and max(g,b)>.021*r: m["emissiveFactor"]=[f[0],f[1]*min(1,.02*r/max(g,1e-9)),f[2]*min(1,.02*r/max(b,1e-9))]; n["redder"]+=1
    for e in "fr":
        P={s_:[x for x,t in L if t==e+s_+"i"] for s_ in "lr"}; size={s_:sum(area(x["t"]).sum() for x in P[s_])*1e4 for s_ in P}
        if any(P.values()) and min(size.values())<3:
            for x in P["l"]+P["r"]: m=B.mat(x); m["name"]=base(m["name"]); n["small"]+=1
    say(f"  lamps: {n['redder']} made redder, {n['strip']} gray strips made red, {n['small']} turn signals too small to see"); return any(n.values())

def over_plate(B,x):
    m=B.mat(x); t=x["t"]; q=t.reshape(-1,3)
    if re.search("plate_?li|placa|licen",x["node"],re.I): return True
    return bool(re.search(r" headlight \d+$",base(m["name"]))) and q[:,2].mean()>B.mid[2]
def lift(B,x,by=.001):
    c=B.c; i=x["p"]["attributes"]["POSITION"]; d=c.raw(i).astype(float); w=B.at[B.nodeof[x["mi"]]]; v=d@w[:3,:3].T+w[:3,3]; N=np.zeros_like(v); fn=np.cross(x["t"][:,1]-x["t"][:,0],x["t"][:,2]-x["t"][:,0])
    _,same=np.unique(np.round(v,5),axis=0,return_inverse=True); same=same.reshape(-1); S=np.zeros((same.max()+1,3))
    for k in range(3): np.add.at(S,same[x["ix"][:,k]],fn)
    N=S[same]; N/=np.maximum(np.linalg.norm(N,axis=1,keepdims=True),1e-12); v=v+N*by; inv=np.linalg.inv(w); d=(v@inv[:3,:3].T+inv[:3,3]).astype("<f4")
    k=c.add(d,dict(componentType=5126,type="VEC3"),34962); c.A[k].update(min=d.min(0).tolist(),max=d.max(0).tolist()); x["p"]["attributes"]["POSITION"]=k; x["p"]["attributes"]["NORMAL"]=c.add((N@w[:3,:3]).astype("<f4"),dict(componentType=5126,type="VEC3"),34962); x["t"]=v[x["ix"]]
def average(c,p,ix,m):
    q=m.get("pbrMetallicRoughness",{}); f=np.array(q.get("baseColorFactor",[1]*4)[:3],float); r=q.get("baseColorTexture"); k=f"TEXCOORD_{(r or {}).get('texCoord',0)}"
    if not r: return f
    im=c.picture(r)
    if k not in p["attributes"]: return lin(im/255.).mean((0,1))*f
    u=c.raw(p["attributes"][k]).astype(float)[ix].mean(1)%1; return lin(im[(u[:,1]*im.shape[0]).astype(int)%im.shape[0],(u[:,0]*im.shape[1]).astype(int)%im.shape[1]]/255.).mean(0)*f

PAIRS=[("brakelight_l","brakelight_r","rlb","rrb"),("reversinglight_l","reversinglight_r","rlv","rrv"),("indicator_lf","indicator_rf","fli","fri"),("indicator_lr","indicator_rr","rli","rri"),("taillight_l","taillight_r",None,None),("headlight_l","headlight_r",None,None)]
def lamp_joints(B,out,say):
    """the joints where the lamps shine from: in the middle of the lamp, on its surface; a missing one mirrors its twin"""
    c=B.c; nodes=c.j["nodes"]; root=c.j["scenes"][c.j.get("scene",0)]["nodes"]; low={}
    for i,x in enumerate(nodes):
        if x.get("name") and i in B.at: low.setdefault(x["name"].lower(),[]).append(i)
    lit={e+s:[x for x in B.P if tag(B.mat(x)["name"]) in (e+s,e+s+"B") and power(B.mat(x))>.0011 and kind(B.mat(x))=="lamp"] for e in "fr" for s in "lr"}
    def other(r):
        """where a lamp shines from that has no surface of its own"""
        L=lit[r[:2]]
        if r[2]=="b": return out.get(r[:2]+"B") or L
        if r[2]=="i": return ([x for x in L if " daytime " in B.mat(x)["name"]] or L) if r[0]=="f" else out.get(r[:2]+"b") or L
        return []
    def spot(L):
        L=[x for x in L if x.get("seen",1)>.5] or L
        if not L: return None
        t=np.concatenate([x["t"] for x in L]); a=area(t); q=t.mean(1); m=(q*a[:,None]).sum(0)/a.sum(); k=np.linalg.norm(q-m,axis=1).argmin(); N=np.cross(t[k,1]-t[k,0],t[k,2]-t[k,0]); return q[k]+.02*N/max(np.linalg.norm(N),1e-12)
    flip=lambda p:p*[-1,1,1]+[2*B.mid[0],0,0]; moved=[]
    for a,b,ra,rb in PAIRS:
        have=[next((np.array(nodes[i]["extras"]["pivot"],float) for i in low.get(n,[]) if (nodes[i].get("extras") or {}).get("pivot")),None) for n in (a,b)]
        if ra:
            P=[spot(out.get(k) or other(k)) for k in (ra,rb)]
            if P[0] is None and P[1] is None: P=have
        else: P=list(have)
        ok=[p is not None and (p[0]-B.mid[0])*s>.05 and np.isfinite(p).all() for p,s in zip(P,(-1,1))]
        if not any(ok): continue
        if ok[0] and ok[1] and np.linalg.norm(P[0]-flip(P[1]))>.06:       # not alike: the one that lies better on its lamps counts
            L=[x for x in B.P if kind(B.mat(x))=="lamp" and ((tag(B.mat(x)["name"])[:1]=="r")==(a[0]=="t"))]; q=np.concatenate([x["t"].mean(1) for x in L]) if L and not ra else None
            if q is not None and len(q): d=[np.linalg.norm(q-p,axis=1).min() for p in P]; ok[int(np.argmax(d))]=False
        if not ok[0]: P[0]=flip(P[1])
        if not ok[1]: P[1]=flip(P[0])
        for n,p,h in zip((a,b),P,have):
            p=np.clip(p,B.lo+.01,B.hi-.01); ids=low.get(n,[])
            if h is not None and np.linalg.norm(h-p)<.03 : continue
            if ids:
                for i in ids: nodes[i].setdefault("extras",{}).pop("pivot",None)
                e=nodes[ids[0]]["extras"]
            else: nodes.append(dict(name=n,extras={})); root.append(len(nodes)-1); B.at[len(nodes)-1]=np.eye(4); e=nodes[-1]["extras"]
            e["pivot"]=[round(float(v),5) for v in p]; e.setdefault("sourceJoint",n); moved.append(f"{n} {'new' if h is None else '%.2f m'%np.linalg.norm(h-p)}")
    if moved: say("  lamp joints: "+", ".join(moved))

# ---------- inside ----------
def bone(B,n):
    for x in B.c.j["nodes"]:
        if (x.get("name") or "").lower()==n and (x.get("extras") or {}).get("pivot"): return np.array(x["extras"]["pivot"],float)
def rename(B,x,rows,t):
    """another tag for these triangles; t "" = none"""
    m=copy.deepcopy(B.mat(x)); b,old=base(m["name"]),tag(m["name"]); new=b+(f" ~{t}{old[2:]}" if t in ("is","id","it") else f" ~{t}" if t else "")
    if t in ("is","id","it") and len(old)!=8: f=np.clip(average(B.c,x["p"],x["ix"],m),0,1); new=f"{b} ~{t}"+"".join("%02x"%int(round(255*float(srgb(v)))) for v in f)
    key=(x["p"]["material"],new)
    if key not in B.names: m["name"]=new; B.names[key]=B.new(m)
    return B.split(x,rows,B.names[key])
def inside(B,say):
    B.names={}; B.taken=set(); L,Rr=bone(B,"seat_dside_f"),bone(B,"seat_pside_f"); w=[x["t"] for x in B.P if re.search(r"steer(ing)?[ _-]*wheel",x["node"],re.I)]
    if L is None or Rr is None or not w: say("  inside: no seat joints or steering wheel in the model, colors as they were"); return
    s=(L+[-Rr[0],Rr[1],Rr[2]])/2; roof=B.hi[1]; n=dict(rear=0.,floor=0.,roof=0.,glass=0.); T=np.concatenate([x["t"] for x in B.P if re.match("bodyshell|chassis$",x["node"])] or [x["t"] for x in B.P]); q=T[(np.abs(T[...,0]).max(1)<.5)&(np.abs(T[...,2]-s[2]-.2).max(1)<.6)]
    if len(q): roof=np.percentile(q[...,1],99.8)
    hand=set((B.c.j["asset"].get("extras",{}).get("select") or {}).get("manual",()))
    cloth={base(B.mat(x)["name"]) for x in B.P if tag(B.mat(x)["name"])[:2]=="is"}
    for x in list(B.P):
        m=B.mat(x); t0=tag(m["name"]); what=kind(m)
        if x["mi"] in B.c.shared or re.search(r" launcher (inside |window |off$)",base(m["name"])): continue      # picked by hand: stays what it is
        if what=="glass" and t0 in ("wf","wr"):
            t=x["t"]; N=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]); g=islands(np.arange(3*len(t)).reshape(-1,3),t.reshape(-1,3)); a=area(t)+1e-12; up=np.bincount(g,np.abs(N[:,1])/2)/np.bincount(g,a); top=np.bincount(g,a*t[...,1].mean(1))/np.bincount(g,a); z=np.bincount(g,a*t[...,2].mean(1))/np.bincount(g,a); k=g.max()+1; lo=np.full(k,9.); hi=-lo; np.minimum.at(lo,g,t[...,1].min(1)); np.maximum.at(hi,g,t[...,1].max(1)); lid=(up>.85)&(top>roof-.16)&(z>s[2]-.75)&(hi-lo<.2); rows=lid[g]     # flat; a windscreen can lie down that far too, but is higher from edge to edge
            if rows.any(): n["glass"]+=a[rows].sum(); rename(B,x,rows,"wt")
            continue
        plain=not t0 and what=="solid" and base(m["name"]) in cloth and not re.search("carpaint|livery|emblem",m["name"])     # a small piece of a seat that no color had
        if not plain and not re.fullmatch("(is|id|it)[0-9a-f]{6}",t0): continue
        t=x["t"]; g=islands(np.arange(3*len(t)).reshape(-1,3),t.reshape(-1,3)); k=g.max()+1; a=area(t)+1e-12; A=np.bincount(g,a); N=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]); c=t.mean(1); lo=np.full((k,3),9.); hi=-lo; np.minimum.at(lo,g,t.min(1)); np.maximum.at(hi,g,t.max(1)); mid=(lo+hi)/2
        share=lambda ok:np.bincount(g,a*ok)/A; ground=min(s[1]-.24,B.lo[1]+.42*(B.hi[1]-B.lo[1])); level=np.abs(N[:,1])/2>.6*a
        box=(np.abs(c[:,0]-B.mid[0])<.66)&(c[:,2]>s[2]+.55)&(c[:,2]<s[2]+1.6)&(c[:,1]>s[1]-.30)&(c[:,1]<s[1]+.68); part=share(box); bench=part>.75
        joined=(part>.35)&(part<=.75)&(A>1.5)&(t0[:2]=="it")                # the whole cabin is one piece: the bench is cut out of it
        floor=(share((c[:,1]<ground)&(np.abs(c[:,0]-B.mid[0])<.85))>.7)&((share(level)>.45)|(hi[:,1]<ground)); lining=(share(c[:,1]>roof-.13)>.7)&(share(level)>.4)
        if re.search("carpet|tapete|teppich|floor_?mat",base(m["name"]),re.I) and share(c[:,1]<ground).mean()>.5: floor[:]=True
        if re.search(r"head_?liner|roof_?lin",base(m["name"]),re.I): lining[:]=True
        if "color_seats" in hand: bench[:]=joined[:]=plain=False
        bench&=~floor&~lining&(hi[:,1]-lo[:,1]>.04)&(t0[:2]!="is"); goal=np.where(floor|lining,1,np.where(bench,2,0))[g]
        cut=joined[g]&box&(np.abs(c[:,0]-B.mid[0])<.62)&(goal==0); goal=np.where(cut,2,goal); n["rear"]+=a[cut].sum()
        if not plain: n["floor"]+=a[floor[g]].sum(); n["roof"]+=a[(lining&~floor)[g]].sum()
        n["rear"]+=a[bench[g]].sum()
        if plain: goal=np.where(goal==2,2,0)
        for k,new in ((1,""),(2,"is")):
            rows=goal==k
            if rows.any(): whole=rows.all(); y=rename(B,x,rows,new); B.bench=getattr(B,'bench',set())|({id(y)} if k==2 else set()); goal=goal[~rows] if not whole else goal*0
    say("  inside: "+", ".join(f"{v:.2f} m2 {k}" for k,v in (("rear seats to Seat Color",n["rear"]),("carpet left alone",n["floor"]),("roof lining left alone",n["roof"]),("roof glass without front tint",n["glass"]))))

def trim(B,say):
    """what can be seen from outside the closed car (window frames, seals, pillar covers) does not follow the inside colors"""
    import outside
    if (B.c.j["asset"].get("extras",{}).get("select") or {}).get("open"): say("  no roof: the whole inside follows the inside colors"); return
    B.names={}; B.taken=set(); S=outside.parts(B); n={}
    for x in list(B.P):
        t0=tag(B.mat(x)["name"])
        if id(x) not in S or x["mi"] in B.c.shared or not re.fullmatch("(is|id|it)[0-9a-f]{6}",t0): continue
        real=t0[:2]=="is" and id(x) not in getattr(B,"bench",())
        t=x["t"]; bad=outside.shows(t,*S[id(x)][:3 if t0[:2]=="it" else 2])
        if not bad.any(): continue
        a=area(t)+1e-12; g=islands(np.arange(3*len(t)).reshape(-1,3),t.reshape(-1,3)); share=np.bincount(g,a*bad)/np.bincount(g,a); bad=(share>.6)[g] if real else bad|(share>.3)[g]     # a frame or cover: all of it; real seats stay seats, whatever hole one sees them through
        if not bad.any(): continue
        _,v=np.unique(np.round(t.reshape(-1,3),4),axis=0,return_inverse=True); v=np.sort(v.reshape(-1,3)[:,[0,1,1,2,2,0]].reshape(-1,2),1); _,e=np.unique(v,axis=0,return_inverse=True); e=e.reshape(-1,3)
        for _ in range(3):                                   # no single triangles left in between
            near=(np.bincount(e.ravel(),np.repeat(bad,3).astype(float))[e]-bad[:,None]>0).sum(1)>=2
            if not (near&~bad).any(): break
            bad|=near
        n[t0[:2]]=n.get(t0[:2],0)+a[bad].sum(); rename(B,x,bad,"")
    say("  seen from outside, keeps its own color: "+(", ".join(f"{v:.3f} m2 {dict(it='trim',id='dashboard').get(k,'seats')}" for k,v in n.items()) or "nothing"))

# ---------- joints and seats ----------
class Place:
    def __init__(s,B,config,path):
        s.path=path
        from complex_drawable import scene_instances; from reference_data import reference; from vehicle_scene import affine
        ref=reference("phoenix_hi.zft")[1]
        try: s.M=np.asarray(scene_instances(B.c.j,config,ref,placement_only=True))
        except KeyError:                                     # the wheels are known by the names that Forge gives them while it reads the file
            from glb_geometry import read_geometry_source; s.M=np.asarray(scene_instances(read_geometry_source(s.path)[0],config,ref,placement_only=True))
        s.O=np.asarray(affine({"rotation":config["orientation"]})); s.D={b["name"]:np.array(b["pivot"],float) for b in ref["drawable"]["skeleton"]}
    def game(s,p): q=s.M@s.O@np.r_[p,1.]; return np.array([q[0],-q[2],q[1]])
    def source(s,g): return (np.linalg.inv(s.M)@np.array([g[0],g[2],-g[1],1.]))[:3]
def joints(B,P,config,say):
    out={}; names={}
    for x in B.c.j["nodes"]:
        p=(x.get("extras") or {}).get("pivot")
        if p is not None and x.get("name"): names.setdefault(x["name"].lower(),P.game(p))
    lo,hi=P.game([B.lo[0],B.lo[1],B.hi[2]]),P.game([B.hi[0],B.hi[1],B.lo[2]]); inside_=lambda p:(p>lo-.1).all() and (p<hi+.1).all()
    pipes=[p for n,p in names.items() if re.fullmatch(r"exhaust(_\d+)?",n) and inside_(p) and p[1]<.5*lo[1]]
    if pipes:
        for ends,s in ((("exhaust","exhaust_2"),-1),(("exhaust_3","exhaust_4"),1)):
            L=sorted((p for p in pipes if p[0]*s>-.02),key=lambda p:-abs(p[0])) or sorted(pipes,key=lambda p:-abs(p[0]))
            for k,n in enumerate(ends): out[n]=L[min(k,len(L)-1)]
    for n in ("handle_dside_f","handle_pside_f","interiorlight","engine","platelight"):
        if n in names and inside_(names[n]): out[n]=names[n]
    hot=[names[n] for n in ("overheat","overheat_2") if n in names and inside_(names[n])]
    mine=[n for n in ("overheat","overheat_2") if n in P.D]
    for n in mine:
        if hot: out[n]=min(hot,key=lambda p:abs(p[0]-P.D[n][0]))
    lamp=[x for x in B.P if kind(B.mat(x))=="lamp" and over_plate(B,x)]
    if "platelight" not in out and lamp: t=np.concatenate([x["t"] for x in lamp]).reshape(-1,3); out["platelight"]=P.game((t.min(0)+t.max(0))/2)
    out={n:p for n,p in out.items() if n in P.D and np.linalg.norm(p-P.D[n])<1.2}
    config["joints"]={n:[round(float(v),4) for v in p] for n,p in out.items()}; say("  joints: "+", ".join(f"{n} {np.linalg.norm(p-P.D[n]):.2f}" for n,p in out.items())+" m from the game's place")

def rim(p):
    """middle, axis, radius of a steering wheel: a circle through its outer edge"""
    c=p.mean(0); a=np.linalg.svd(p-c,full_matrices=False)[2][2]
    for _ in range(6):
        u=np.cross(a,[1.,0,0]); u/=np.linalg.norm(u); v=np.cross(a,u); q=np.stack([(p-c)@u,(p-c)@v],1); turn=((np.arctan2(q[:,1],q[:,0])+np.pi)/np.pi*18).astype(int)%36; r=np.linalg.norm(q,axis=1); far=np.zeros(36); np.maximum.at(far,turn,r)
        e=(r>.9*far[turn])&(r>.75*np.median(far[far>0])); s=np.linalg.lstsq(np.c_[2*q[e],np.ones(e.sum())],(q[e]**2).sum(1),rcond=None)[0]; rad=float(np.sqrt(max(s[2]+s[0]**2+s[1]**2,0))); c=c+u*s[0]+v*s[1]; z=p[e]; m=z.mean(0); b=np.linalg.svd(z-m,full_matrices=False)[2][2]; a=b if b@a>0 else -b; c=c+a*((m-c)@a)
    fit=np.abs(np.linalg.norm(np.stack([(p[e]-c)@u,(p[e]-c)@v],1),axis=1)-rad).mean(); return c,a,rad,fit
def ray(T,o,d,far):
    e,f=T[:,1]-T[:,0],T[:,2]-T[:,0]; h=np.cross(d,f); a=(e*h).sum(1); a=np.where(np.abs(a)<1e-12,np.nan,a); s=o-T[:,0]; u=(s*h).sum(1)/a; q=np.cross(s,e); v=(q@np.asarray(d,float))/a; t=(f*q).sum(1)/a; on=(u>=0)&(v>=0)&(u+v<=1)&(t>0)&(t<far); return t[on].min() if on.any() else np.nan
LIMIT=.60                                                    # seat_group.py refuses more
def seats(B,P,config,say):
    D=P.D; W=[x["t"] for x in B.P if re.search(r"steer(ing)?[ _-]*wheel",x["node"],re.I)]; at=None; text=[]
    if W:
        p=np.unique(np.concatenate(W).reshape(-1,3),axis=0); g=np.array([P.game(q) for q in p]); c,a,r,fit=rim(g)
        if .11<r<.24 and fit<.02 and abs(a[0])<.3 and abs(c[0])>.15 and np.linalg.norm(c-D["steeringwheel"])<LIMIT:
            at=c; config["steering_target"]=[round(float(v),5) for v in P.source(c)]; q=P.source(c+a*.1)-P.source(c); config["steering_normal"]=[round(float(v),5) for v in P.normal(a)]; text.append(f"steering wheel r {r:.3f} at {c.round(3).tolist()}, {np.linalg.norm(c-D['steeringwheel']):.3f} from the game's")
        else: text.append(f"steering wheel not clear (r {r:.2f}, fit {fit:.3f}), stays")
    T=np.concatenate([x["t"] for x in B.P if kind(B.mat(x))!="lamp" and not re.search(r"steer(ing)?[ _-]*wheel",x["node"],re.I)]); A=(P.M@P.O)[:3]; T=(T.reshape(-1,3)@A[:,:3].T+A[:,3])[:,[0,2,1]]*[1,-1,1]; T=T.reshape(-1,3,3); T=T[(np.abs(T[:,:,1]).min(1)<1.6)&(T[:,:,2].max(1)>-.6)]; have={}
    want=D["steeringwheel"][1]-D["seat_dside_f"][1]; ahead=0.
    for s,n,b in (("left","seat_dside_f",-1),("right","seat_pside_f",1)):
        p=bone(B,n)
        if p is None: continue
        p=P.game(p)
        if p[0]*b<.15: text.append(f"{n}: on the wrong side, stays"); continue
        near=T[(np.abs(T[:,:,0].mean(1)-p[0])<.6)]; cushion=np.nanmedian([p[2]+.3-ray(near,p+[dx,dy,.3],[0,0,-1.],.9) for dx in (-.1,-.05,.05,.1) for dy in (-.05,0,.05)])-p[2]
        if s=="left" and at is not None and p[0]*at[0]>0: ahead=float(np.clip(at[1]-want-p[1],0,.10))     # both games put the marker at another place of the body: arms and back fit when it is as far from the wheel as on the game's car
        shift=np.array([0,ahead,.5*np.clip(cushion+.10,-.05,.05) if cushion==cushion else 0]); q=next((p+shift*k for k in (1,.5,0) if np.linalg.norm(p+shift*k-D[n])<LIMIT-.01),p); up=lambda q:np.nanmedian([.0]+[ray(near,q+[dx,-.2+dy,.35],[0,0,1.],1.2) for dx in (-.06,.06) for dy in (-.1,0,.1)])+.35
        head=up(q); far=np.linalg.norm(q-D[n]); ok=head>.62 and far<LIMIT; text.append(f"{n} {far:.3f} from the game's, {np.linalg.norm(q-p)*100:.0f} cm from the model's, headroom {head:.2f}"+("" if ok else ": does not fit, stays"))
        if ok: have[s]=dict(position=[round(float(v),5) for v in P.source(q)],source="refit")
    old=config.get("seat_preview",{})
    if have: config["seat_preview"]={s:{**old.get(s,{}),**x} for s,x in have.items()}
    else: config.pop("seat_preview",None)
    config["apply_seat_anchors"]=bool(have or at is not None); say("  seats: "+"; ".join(text))
def _normal(s,a):
    """a direction of the game as config["steering_normal"] wants it (seat_group.py steering_orientation turns it back)"""
    f=np.array([a[0],a[2],-a[1]]); n=s.M[:3,:3].T@f; return n/np.linalg.norm(n)
Place.normal=_normal

def retone(B,say):
    """the colors in the names of the inside parts (~is ~id ~it), again from what the parts look like now"""
    S={}
    for x in B.P:
        i=x["p"]["material"]; m=B.c.M[i]
        if re.fullmatch("(is|id|it)[0-9a-f]{6}",tag(m["name"])): w=area(x["t"]).sum()+1e-12; o=S.setdefault(i,[0,0]); o[0]=o[0]+average(B.c,x["p"],x["ix"],m)*w; o[1]+=w
    n=0
    for i,(c,w) in S.items():
        m=B.c.M[i]; old=tag(m["name"]); h=np.array([int(old[k:k+2],16) for k in (2,4,6)]); new=np.round(255*srgb(np.clip(c/w,0,1))).astype(int)
        if np.abs(h-new).max()>3: m["name"]=f"{base(m['name'])} ~{old[:2]}"+"".join("%02x"%v for v in new); n+=1
    say(f"  original paint: {n} of {len(S)} inside colors changed")
def refit(car,backup=True,say=print,look=False):
    """one car; when a step fails both files are as they were"""
    glb,veh=Path(car)/"body.glb",Path(car)/"body.vehicle"; old=[(f,f.read_bytes()) for f in (glb,veh)]
    try: return refit_(car,backup,say,look)
    except BaseException:
        for f,b in old:
            if f.read_bytes()!=b: f.write_bytes(b)
        raise
def merge(B):
    """parts whose materials are the same in everything, name too, share one (the game takes 225): makes room for the new ones. Paint, lamps and glass stay apart"""
    if len(B.c.M)<200: return
    first={}; no=re.compile(r"carpaint|livery|emblem|zone|light|lamp|glass|indicator|launcher| ~(?!is|id|it)",re.I)
    for M in B.c.j["meshes"]:
        for p in M["primitives"]:
            i=p.get("material")
            if i is not None and not no.search(B.c.M[i].get("name","")): p["material"]=first.setdefault(json.dumps(B.c.M[i],sort_keys=True),i)
def refit_(car,backup,say,look):
    car=Path(car); glb,veh=car/"body.glb",car/"body.vehicle"; project=json.loads(veh.read_text(encoding="utf-8-sig")); config=project["config"]; B=Body(glb); X=B.c.j["asset"].setdefault("extras",{})
    if X.get("refit"): say(f"{car.name}: already done"); return False
    if backup and not look:
        to=BACK/car.name; to.mkdir(parents=True,exist_ok=True)
        for f in (glb,veh):
            if not (to/f.name).exists(): shutil.copy2(f,to/f.name)
    say(car.name)
    if (R/"tools/scripts/gta5paint.py").is_file():            # first the model's own paint colors, the groups below take their color from them
        if look: say("  --look: without the original paint (gta5paint.py writes the file)")
        else: import gta5paint; gta5paint.apply(car,write=True); B=Body(glb); X=B.c.j["asset"].setdefault("extras",{}); project=json.loads(veh.read_text(encoding="utf-8-sig")); config=project["config"]; retone(B,say)
    merge(B); B.taken=set(); s=car/"settings.json"; s=json.loads(s.read_text(encoding="utf-8")) if s.is_file() else {}; src=car/s.get("from","vehicle.glb"); src=Car(str(src)) if src.is_file() else None
    if src is None: say("  the file of the model is missing: only lamps that are still in the body")
    left=set(s.get("exclude") or config.get("exclude_nodes") or ()); P=Place(B,config,glb)
    out,_=lamps(B,src,left,config,say); tidy(B,say); lamp_joints(B,out,say); inside(B,say); trim(B,say); joints(B,P,config,say); seats(B,P,config,say)
    X["refit"]=1; used={p["material"] for M in B.c.j["meshes"] for p in M["primitives"] if "material" in p}; say(f"  materials {len(B.c.M)}, used {len(used)}")
    if look: return True
    B.c.save(str(glb)); veh.write_text(json.dumps(project,indent=1),encoding="utf-8"); return True

if __name__=="__main__":
    a=sys.argv[1:]
    for p in a:
        if "--tidy" in a:
            if p[:2]!="--": f=(Path(p) if Path(p).is_dir() else R/"cars"/p)/"body.glb"; B=Body(f); print(f.parent.name); tidy(B,print) and "--look" not in a and B.c.save(str(f))
        elif p[:2]!="--": refit(p if Path(p).is_dir() else R/"cars"/p,"--no-backup" not in a,look="--look" in a)
