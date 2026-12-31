"""seatfit.py <car>... [--write]: puts driver and passenger into the model's own seats, so that nobody sticks through them; chooses how the game seats people in this body and notes the room up to the roof.
Measured in game 1.0.2.1 on 27 Dec 2026 (tools/scripts/bodyin.sh, tools/scratch-interact/pose.py), all our bodies stand on the '77 Phoenix:
- the game moves the Phoenix's front seats 7.5 cm down and 2 cm back when somebody sits in them (joint seat_base_*_mover) and hangs the person there. A model's seats are part of the body and stay.
- how a person sits comes from two fields of the car's record, "layout" (+256) and the entry at +240 (one per car, all cars of a kind the same). With the Phoenix's (a low two-seater) people in a tall car lean
  back through the seat. So a body with a roof higher than TALL above the driver is seated like the game's SUVs: config["seating"]="suv", written into the record by vehicle_runtime/heads.py (no new build).
- "suv": the head never comes further than ahead+up=.63 m in the axes of the car (13 cars measured): the further ahead the seat point, the more the person leans back.
The seat point is searched so that this body touches cushion and back and goes through nothing."""
import json,os,re,struct,sys
from pathlib import Path
import numpy as np
sys.path[:0]=[str(Path(__file__).resolve().parent),str(Path(__file__).resolve().parents[2]/"launcher")]; import refit, carparts
LIVE={"left":np.array([0,-.020,-.075]),"right":np.array([0,-.020,-.075])}; JOINT={"left":"seat_dside_f","right":"seat_pside_f"}
# capsules (from, to, radius) against the seat point; the thighs only halfway: the game puts feet and knees where pedals and floor are
_two=lambda a,b,r:[(np.array([s*a[0],*a[1:]]),np.array([s*b[0],*b[1:]]),r) for s in (-1,1)]
BASE=[*_two((.075,-.135,.040),(.070,-.185,.180),.125),*_two((.070,-.185,.180),(.085,-.235,.400),.120),*_two((.09,-.09,.015),(.11,.17,.110),.085),*_two((.15,-.285,.42),(.19,-.29,.42),.065),(np.array([0,-.27,.45]),np.array([0,-.27,.64]),.075)]
LEG=(4,5); TOP=.135                                # the two thighs in BASE; from the head joint to the top of the hair
TALL=1.03                                          # roof above the driver in the axes of the game: low cars up to .99, SUVs from 1.06
# pelvis, shoulders, head, knee (ahead, up) against the live seat point, sitting freely
SIT={"classic":dict(pelvis=(-.13,.04),neck=(-.285,.405),head=(-.31,.594),knee=(.36,.23)),"suv":dict(pelvis=(.01,-.02),neck=(-.12,.37),head=(-.13,.56),knee=(.52,.06),line=.63)}
REACH=.51                                          # the hands are this far ahead of the shoulders: there the steering wheel should be
SLIDE=(0,.05,.10,.15,.20)                          # how far the front seats may be pushed back on their rails
def body(kind,at=None):
    """(capsules, head, lean) of a person seated this way; at: the live seat point, for how far he leans back there (only the back tips over, neck and head stay upright)"""
    o,q=SIT["classic"],SIT[kind]; P0,P1=np.array(o["pelvis"]),np.array(q["pelvis"]); ang=lambda w:np.arctan2(w[0],w[1]); N0,N1=np.array(o["neck"]),np.array(q["neck"]); K=np.array(q["head"])-N1; leg=ang(np.array(q["knee"])-P1)-ang(np.array(o["knee"])-P0)
    size,free=np.hypot(*(N1-P1)),ang(N1-P1); top=lambda w:P1+size*(1-.09*min(np.degrees(w)/10,1))*np.array([np.sin(free-w),np.cos(free-w)]); lean=0.
    if at is not None and "line" in q:
        for lean in np.arange(0,1.0,.01):
            if at[1]+at[2]+(top(lean)+K).sum()<=q["line"]: break
    neck=top(lean); turn=ang(neck-P1)-ang(N0-P0); k=np.hypot(*(neck-P1))/np.hypot(*(N0-P0))
    def move(p,w,k=1.):
        y,z=(p[1]-P0[0])*k,(p[2]-P0[1])*k; return np.array([p[0],P1[0]+y*np.cos(w)+z*np.sin(w),P1[1]-y*np.sin(w)+z*np.cos(w)])
    out=[(move(a,leg if i in LEG else turn,1 if i in LEG else k),move(b,leg if i in LEG else turn,1 if i in LEG else k),r) for i,(a,b,r) in enumerate(BASE[:-1])]
    a,b,r=BASE[-1]; shift=np.array([0,*(neck-N0)]); side=np.array([0,*(K-(np.array(o["head"])-N0))])/2; return out+[(a+shift+side,b+shift+side,r)],np.array([0,*(neck+K)]),lean
BODY,HEAD,_=body("classic")
def depth(p,who=None):
    """how deep points lie inside the body (below 0: outside), and the way out"""
    best=np.full(len(p),-9.); way=np.zeros_like(p)
    for a,b,r in who or BODY:
        d=b-a; t=np.clip(((p-a)@d)/max(d@d,1e-12),0,1)[:,None]; v=p-(a+t*d); n=np.linalg.norm(v,axis=1); q=r-n; on=q>best; best[on]=q[on]; way[on]=v[on]/np.maximum(n[on],1e-6)[:,None]
    return best,way
def spread(T,step=.018):
    """points all over the triangles"""
    e=np.maximum(np.linalg.norm(T[:,1]-T[:,0],axis=1),np.linalg.norm(T[:,2]-T[:,0],axis=1)); k=np.minimum(np.ceil(e/step).astype(int),40); out=[T.mean(1)]; own=[np.arange(len(T))]
    for n in np.unique(k):
        i=np.flatnonzero(k==n); g=[(a/n,b/n) for a in range(n+1) for b in range(n+1-a)]
        for u,v in g: out.append(T[i,0]+u*(T[i,1]-T[i,0])+v*(T[i,2]-T[i,0])); own.append(i)
    p=np.concatenate(out); o=np.concatenate(own); _,i=np.unique(np.floor(p/step*1.4).astype(int),axis=0,return_index=True); return p[i],o[i]
OUT=re.compile(r"steer(ing)?[ _-]*w?h?e?e?l?|column|carpaint|seat_?belt|belt",re.I)
def scene(B,P):
    A=(P.M@P.O)[:3]; rows=[]
    for x in B.P: t=x["t"].reshape(-1,3)@A[:,:3].T+A[:,3]; rows.append((x,(t[:,[0,2,1]]*[1,-1,1]).reshape(-1,3,3)))
    return rows
def usable(B,x): return refit.kind(B.mat(x)) not in ("lamp","glass") and not OUT.search(x["node"]) and "carpaint" not in B.mat(x).get("name","")
def pieces(R,q):
    """[(number of the part in R, its triangles)]: everything that belongs to the seat at q (loose pieces, joined by touching corners)"""
    rows=[]
    for k,(x,t) in enumerate(R):
        if FIXED.search(x["node"]): continue
        m=t.mean(1); on=(np.abs(m[:,0]-q[0])<.45)&(np.abs(m[:,1]-q[1])<1.)&(m[:,2]<q[2]+.8)&(m[:,2]>q[2]-.6)
        if not on.any(): continue
        g=carparts._joined(np.unique(np.round(t.reshape(-1,3)*5000).astype(np.int64),axis=0,return_inverse=True)[1].reshape(-1,3))
        for n in np.unique(g[on]): i=np.flatnonzero(g==n); c=t[i].reshape(-1,3); rows.append((k,i,c.min(0),c.max(0),t[i]))
    fits=lambda a,b:a[0]>q[0]-.36 and b[0]<q[0]+.36 and a[1]>q[1]-.85 and b[1]<q[1]+.40 and b[2]<q[2]+.78
    def core(a,b,t):
        if not fits(a,b) or b[0]-a[0]<.25 or abs((a[0]+b[0])/2-q[0])>.09: return False
        r=t.mean(1)-q; return bool(((np.abs(r[:,0])<.12)&((np.abs(r[:,1])<.22)&(r[:,2]<.06)&(r[:,2]>-.3)|(r[:,1]<-.05)&(r[:,1]>-.5)&(r[:,2]>.1)&(r[:,2]<.55))).any())
    S=[r for r in rows if core(r[2],r[3],r[4])]
    if not S: return []
    lo,hi=np.min([r[2] for r in S],axis=0)-[.03,.03,.02],np.max([r[3] for r in S],axis=0)+[.03,.02,.12]
    rest=lambda a,b:(a[:2]>lo[:2]).all() and (b[:2]<hi[:2]).all() and hi[2]-.25<a[2] and b[2]<min(hi[2]+.22,q[2]+.80) and b[0]-a[0]<.38 and b[2]-a[2]<.34       # headrest and its rods
    return [(k,i) for k,i,a,b,t in rows if (a>lo).all() and (b<hi).all() or rest(a,b)]
def slide(B,R,P,own,by):
    """pushes the pieces back by this much (m), in the open body"""
    c=B.c; step=P.source(np.array([0,-by,0.]))-P.source(np.zeros(3)); rows={}
    for k,i in own: rows.setdefault(k,[]).append(i)
    for k,i in rows.items():
        x=R[k][0]; n=np.unique(x["ix"][np.concatenate(i)]); w=B.at[B.nodeof[x["mi"]]]; d=c.raw(x["p"]["attributes"]["POSITION"]).astype("<f4").copy(); d[n]+=(np.linalg.inv(w[:3,:3])@step).astype("<f4")
        a=c.add(d,dict(componentType=5126,type="VEC3"),34962); c.A[a].update(min=d.min(0).tolist(),max=d.max(0).tolist()); x["p"]["attributes"]["POSITION"]=a; x["t"]=(d.astype(float)@w[:3,:3].T+w[:3,3])[x["ix"]]
BACK="seats_back"                                  # noted in the body file itself: a new body starts afresh
FIXED=re.compile(r"door|steer|wheel|bonnet|boot|bumper|wing|windscreen|window|roof|pedal|dash|belt",re.I)
def fit(car,f,cfg,say=print,far=None):
    """the best places; when people do not fit where the model's seats stand (too close to the wheel, or the game lays them back), the seats are tried further back, as on their rails"""
    B=refit.Body(f); P=refit.Place(B,cfg,f); R=scene(B,P); sp=cfg.get("seat_preview") or {}; q={s:P.game(np.array(sp[s]["position"],float)) if sp.get(s) else P.D[JOINT[s]].copy() for s in JOINT}
    own=[r for s in q for r in pieces(R,q[s])]; best=None
    if not any(len(i)>60 for k,i in own) or BACK in B.c.j["asset"].get("extras",{}): own=[]        # no loose seats, or already pushed
    for by in (SLIDE if own else (0,)) if far is None else (far,):
        T=R
        if by:
            T=list(R)
            for k,i in own: t=T[k][1].copy() if T[k][1] is R[k][1] else T[k][1]; t[i,:,1]-=by; T[k]=(T[k][0],t)
        r=place(car,B,P,T,cfg,q,by,quick=far is None and len(own)>0); c=r[-1]+.3*by
        if best is None or c<best[0]-.03: best=(c,by)
    if len(own) and far is None: return fit(car,f,cfg,say,best[1])
    T=R; by=best[1]
    if by: slide(B,R,P,own,by); T=scene(B,P); say(f"{car}: front seats {by*100:.0f} cm further back ({sum(len(i) for k,i in own)} triangles)")
    out,roof,kind,_=place(car,B,P,T,cfg,q,by,say=say); return B,P,T,out,roof,kind,by
def place(car,B,P,R,cfg,Q,by,quick=False,say=lambda *a:None):
    total=0.; solid=np.concatenate([t for x,t in R if usable(B,x)]); every=np.concatenate([t for x,t in R if refit.kind(B.mat(x))!="lamp" and not OUT.search(x["node"].replace("carpaint",""))]); out={}; roof=[]
    wheel=P.game(np.array(cfg["steering_target"],float)) if cfg.get("steering_target") else P.D["steeringwheel"]
    kind=seating(P,cfg,every); y0,z0=SIT[kind]["pelvis"]; y0,z0=y0+.13,z0-.04; people={}          # how far this way of sitting is shifted against the first one
    def person(at):
        k=(round(at[1],3),round(at[2],3))
        if k not in people: people[k]=body(kind,at)
        return people[k]
    for s,b in (("left",-1),("right",1)):
        q=Q[s]-[0,by,0]; live=q+LIVE[s]
        near=solid[(np.abs(solid[:,:,0].mean(1)-q[0])<.45)&(np.abs(solid[:,:,1].mean(1)-q[1])<.9)&(solid[:,:,2].min(1)<q[2]+.75)&(solid[:,:,2].max(1)>q[2]-.35)]
        if len(near)<50: say(f"{car} {s}: no seat found"); continue
        p,_=spread(near); p=p[(np.abs(p[:,0]-q[0])<.31)&(np.abs(p[:,1]-q[1])<.72)&(np.abs(p[:,2]-q[2]-.2)<.6)]; every_n=5 if quick else 1; p=p[::every_n]
        def view(at,wide=.24):
            r=p-at; front=(r[:,1]>.10+y0)&(r[:,2]>.20+z0+.35*(r[:,1]-.10-y0)); return r[~front&(np.abs(r[:,0])<wide)]
        def cost(at):
            who,_,lean=person(at); r=view(at); d,_=depth(r,who); w=np.where(np.abs(r[:,0])<.12,1.,.35); hit=(w*np.clip(d,0,.3)**2).sum()*every_n+1.2*lean**2
            under=r[(np.abs(r[:,0])<.1)&(np.abs(r[:,1]+.05-y0)<.08)&(r[:,2]<.05+z0)]; back=r[(np.abs(r[:,0])<.1)&(np.abs(r[:,2]-.3-z0)<.08)&(r[:,1]<-.1+y0)]
            gap=sum(max(0.,-depth(k,who)[0].max()) if len(k) else .1 for k in (under,back)); return hit+4*gap**2+15*(np.clip(abs(at[1]+(who[-1][0][1]+.27-.285+REACH if kind!="classic" else .23)-wheel[1])-.03,0,1)**2 if s=="left" else 0)
        def worst(at,wide=.24): d,_=depth(view(at,wide),person(at)[0]); return float(np.clip(np.sort(d)[-12:].mean(),0,1)) if len(d)>12 else 0.
        fine=.04 if quick else .02; G=GRID=[(cost(live+[0,y,z]),y,z) for y in np.arange(-.08-1.2*abs(y0),.181,fine) for z in np.arange(-.06,.121+1.2*abs(z0),fine)]; _,y,z=min(G)
        if quick: total+=min(G)[0]; continue
        G=[(cost(live+[x,y+a,z+c]),x,y+a,z+c) for x in (-.03,-.015,0,.015,.03) for a in (-.01,0,.01) for c in (-.01,0,.01)]; c1,x,y,z=min(G)
        at=live+[x,y,z]; new=at-LIVE[s]; far=np.linalg.norm(new-P.D[JOINT[s]]); k=1.
        while far>refit.LIMIT-.01 and k>0: k-=.1; new=q+(at-LIVE[s]-q)*max(k,0); far=np.linalg.norm(new-P.D[JOINT[s]])
        at=new+LIVE[s]; HEAD=person(at)[1]; col=every[(np.abs(every[:,:,0].mean(1)-at[0])<.6)&(np.abs(every[:,:,1].mean(1)-at[1]+.28)<.8)]
        up=[refit.ray(col,at+HEAD+[dx,dy,.03],[0,0,1.],1.2)+.03 for dx in (-.07,0,.07) for dy in (0,.04,.08)]; up=[u for u in up if u==u]; h=float(at[2]+HEAD[2]+np.percentile(up,35)) if len(up)>=4 else None
        head=float(at[2]+HEAD[2]+TOP)
        if h: roof.append(h-at[2])
        say(f"{car[:17]:17} {s:5} before {worst(live)*100:4.1f} cm in the seat ({worst(live,.12)*100:4.1f} in the middle) -> moved x{x*k:+.3f} y{y*k:+.2f} z{z*k:+.2f}{'' if k==1 else ' (cut)'}: {worst(at)*100:4.1f} ({worst(at,.12)*100:4.1f}) | wheel {wheel[1]-at[1]:+.2f}/{wheel[2]-at[2]:+.2f} | head up to {head:.2f}, roof {h and round(h,2)} {'' if not h else f'room {100*(h-head):+.0f} cm'}")
        out[s]=dict(grid=GRID,cost=cost,at=at,new=new,live=live,who=person(at)[0],before=person(live)[0],worst=worst(at),p=p,roof=h)
    return out,roof,kind,total
def seating(P,cfg,every):
    """suv: the roof above the driver is as high as in the game's SUVs; otherwise the Phoenix's own way of sitting"""
    want=cfg.get("seating_by_hand")
    if want in SIT: return want
    sp=(cfg.get("seat_preview") or {}).get("left"); q=P.game(np.array(sp["position"],float)) if sp else P.D[JOINT["left"]]; m=every.mean(1); near=(np.abs(m[:,0]-q[0])<.2)&(np.abs(m[:,1]-q[1]+.2)<.35)
    return "suv" if near.sum()>20 and np.percentile(every[near][:,:,2].max(1),99.5)>TALL else "classic"
def save(d,cfg,P,out,roof,kind,by=0,B=None):
    """into the car's settings, and into the copy that platefit.py starts from"""
    new={s:[round(float(v),5) for v in P.source(o["new"])] for s,o in out.items()}
    for f in (d/"body.vehicle",d/"body-own-plate.vehicle"):
        if not f.exists(): continue
        j=json.loads(f.read_text(encoding="utf-8")); c=j["config"]; old=c.get("seat_preview") or {}
        c["seat_preview"]={**old,**{s:{**old.get(s,{}),"position":v,"source":"seatfit"} for s,v in new.items()}}; c["apply_seat_anchors"]=True
        c.pop("seating",None); c.update({"seating":kind} if kind!="classic" else {})
        if roof: c["headroom"]=round(float(min(roof)),3)
        o=f.with_name(f.name+".new"); o.write_text(json.dumps(j,indent=1),encoding="utf-8"); os.replace(o,f)
    if by:                                         # the pushed seats go into the body and into the copy that platefit.py starts from
        kept=d/"body-own-plate.glb"
        if kept.exists(): b=refit.Body(kept); r=scene(b,refit.Place(b,cfg,kept)); sp=cfg.get("seat_preview") or {}; slide(b,r,P,[k for s in JOINT for k in pieces(r,P.game(np.array(sp[s]["position"],float)) if sp.get(s) else P.D[JOINT[s]].copy())],by); store(b,kept,by)
        store(B,d/"body.glb",by)
    return round(float(min(roof)),3) if roof else None
def store(B,f,by=0):
    if by: B.c.j["asset"].setdefault("extras",{})[BACK]=by
    o=f.with_name(f.name+".new"); B.c.save(str(o)); os.replace(o,f)
if __name__=="__main__":
    for car in [a for a in sys.argv[1:] if a[0]!="-"]:
        d=Path("cars")/car; car=d.name; cfg=json.loads((d/"body.vehicle").read_text(encoding="utf-8"))["config"]; B,P,R,out,roof,kind,by=fit(car,d/"body.glb",cfg)
        if "--write" in sys.argv and out: print(f"    {car}: seats of {', '.join(out)} written, seat to roof {save(d,cfg,P,out,roof,kind,by,B)}, seated as {kind}")
