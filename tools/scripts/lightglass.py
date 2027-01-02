"""lightglass.py <body.glb>... : gives lamps, windows and the inside of a finished car their own materials, so the plugin can color them one by one.
Last step before forge.py compile (after bodyonly, livery, hoodpaint, lampfix, lampbright); does nothing the second time. Works from the shape of the car
only, so it needs no list per car. Nothing looks different after it: the new materials are copies, only the triangles are sorted into them.
From another script: import lightglass; lightglass.apply("cars/x/body.glb").   Look only: lightglass.py --look <body.glb>...
  lightglass.find(path) -> {tag: [(node name, material, numbers of the triangles)]}, numbers as in launcher/edits.py; changes nothing.
Lamps chosen by the player (launcher/edits.py marks them: asset.extras.select.manual and the names CHOSEN) get their tag whatever their shape or place, and
nothing else at that end gets one. The part "engine_user" (an engine put in by the launcher) is left alone.
The end of the material's name says what it is (it survives in the package.json of the built car, see matroles.py):
  ~fl ~fr ~fm  front lamps left, right, across both sides      ~rl ~rr ~rm  the same at the back
  ~wf ~wr      windows: windscreen and front doors / the rest  ~lf ~lt      clear covers over front lamps / tail lamps
  ~sNN         a glass pane that nobody sees, NN % dark: the plugin takes its picture for darker windows
  ~is.. ~id.. ~it..  seats / dashboard / other trim, with the average color of the picture (sRGB hex) behind it"""
import sys,json,struct,io,re,copy,os
import numpy as np
from PIL import Image
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from gta5paint import lin,srgb
SHADES=(20,35,50,65,75,85,90,95,98)
T={5126:"<f4",5125:"<u4",5123:"<u2",5121:"u1",5122:"<i2",5120:"i1"}; K={"SCALAR":1,"VEC2":2,"VEC3":3,"VEC4":4}
KEEP=re.compile(r"dash_emissive|dial|gauge|screen|radar|symbol|badge|carplay|navi|display|sign|mirror|chrome|steel|metal|speaker|emissive|plate|tire|decal|logo|engine|chassis|light|glass|carpaint|livery|button|clock|needle",re.I)
LAMP=re.compile(r" (taillight|brakelight|reverse|indicator) \d+$")     # lamps found by lampfix.py: they are on the outside, also where a long rear window reaches over them (SUVs)
CHOSEN=re.compile(r" launcher (cover front|cover rear|light daytime|light headlight|light taillight|window front|window rear|inside seats|inside dashboard|inside trim|off)\b"); FOR={"cover front":"lf","cover rear":"lt","window front":"wf","window rear":"wr","inside seats":"is","inside dashboard":"id","inside trim":"it"}; UNLIT=" unlit"     # materials of edits.py; and of lampfix.py for the lamps that were not chosen
NOSEAT=re.compile(r"carpet|floor(?!l)|\bbelt|seat_?belt|pillar|headliner|roof",re.I)     # never a seat or the dashboard
MOST=220        # materials of a car in all: with the donor's 25 and a few of the car tool it stays below 256
FEW=24          # fewer triangles than this do not get a material of their own

def turn(n):
    if "matrix" in n: return np.array(n["matrix"],float).reshape(4,4).T
    m=np.eye(4); x,y,z,w=n.get("rotation",[0,0,0,1]); s=n.get("scale",[1,1,1])
    m[:3,:3]=np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])*s; m[:3,3]=n.get("translation",[0,0,0]); return m

def islands(ix,pts):
    """number of the connected piece of each triangle; corners at the same place count as one"""
    q=np.round(np.asarray(pts,float)*1e4).astype(np.int64)+(1<<20)      # one number per place, in the same order as the rows of round(pts,4): sorting rows of three is slow
    _,same=np.unique(q[:,0]<<42|q[:,1]<<21|q[:,2],return_inverse=True); t=same.reshape(-1)[ix]; up=np.arange(t.max()+1)
    while True:
        low=up[t].min(1); new=up.copy()
        for k in range(3): np.minimum.at(new,up[t[:,k]],low); np.minimum.at(new,t[:,k],low)
        while (new[new]!=new).any(): new=new[new]
        if (new==up).all(): break
        up=new
    return np.unique(up[t[:,0]],return_inverse=True)[1].reshape(-1)

class Car:
    def __init__(self,path):
        """path: a file, or (its description, its data) of one that is in memory"""
        if isinstance(path,tuple): self.j,self.B=path; b=b""; n=0
        else: b=open(path,"rb").read(); n,=struct.unpack_from("<I",b,12); self.j=json.loads(b[20:20+n]); self.B=bytearray(b[28+n:])
        j=self.j; self.A,self.V,self.M=j["accessors"],j["bufferViews"],j["materials"]; self.rest=b[20+n:]
        self.where={}; self.shared=set(); self.node={}; self.first={}; count={}
        def visit(i,m):
            x=j["nodes"][i]; m=m@turn(x)
            if "mesh" in x: self.shared.add(x["mesh"]) if x["mesh"] in self.where else None; self.where.setdefault(x["mesh"],m); self.node.setdefault(x["mesh"],x.get("name",""))
            for k,p in enumerate(j["meshes"][x["mesh"]]["primitives"]) if "mesh" in x else ():      # triangles are counted through all primitives with one node name and material
                if p.get("mode",4)==4: q=x.get("name",""),p.get("material",-1); self.first.setdefault((x["mesh"],k),count.get(q,0)); count[q]=count.get(q,0)+(self.A[p["indices"]] if "indices" in p else self.A[p["attributes"]["POSITION"]])["count"]//3
            for c in x.get("children",[]): visit(c,m)
        for i in j["scenes"][j.get("scene",0)]["nodes"]: visit(i,np.eye(4))
        self.pics={}
    def raw(self,i):
        a=self.A[i]; v=self.V[a["bufferView"]]; k=K[a["type"]]; d=np.dtype(T[a["componentType"]]); s=v.get("byteStride") or d.itemsize*k
        return np.ndarray((a["count"],k),d,self.B,v.get("byteOffset",0)+a.get("byteOffset",0),(s,d.itemsize)).copy()
    def add(self,data,like,target):
        self.B+=bytes(-len(self.B)%4); self.V.append(dict(buffer=0,byteOffset=len(self.B),byteLength=data.nbytes,target=target)); self.B+=data.tobytes()
        a={k:v for k,v in like.items() if k not in ("bufferView","byteOffset","count","min","max","sparse")}; a.update(bufferView=len(self.V)-1,count=len(data)); self.A.append(a); return len(self.A)-1
    def picture(self,ref):
        i=self.j["textures"][ref["index"]]["source"]
        if i not in self.pics:
            v=self.V[self.j["images"][i]["bufferView"]]; o=v.get("byteOffset",0); im=Image.open(io.BytesIO(bytes(self.B[o:o+v["byteLength"]]))).convert("RGB"); im.thumbnail((256,256)); self.pics[i]=np.asarray(im)
        return self.pics[i]
    def save(self,path):
        self.B+=bytes(-len(self.B)%4); self.j["buffers"][0]["byteLength"]=len(self.B); s=json.dumps(self.j,separators=(",",":")).encode(); s+=b" "*(-len(s)%4)
        with open(path+".new","wb") as f: f.write(struct.pack("<4sII",b"glTF",2,28+len(s)+len(self.B))+struct.pack("<I4s",len(s),b"JSON")+s+struct.pack("<I4s",len(self.B),b"BIN\0")); f.write(self.B)
        os.replace(path+".new",path)

def kind(m):
    if m.get("alphaMode")=="BLEND" or m.get("extensions",{}).get("KHR_materials_transmission",{}).get("transmissionFactor"): return "glass"
    x=m.get("extensions",{}).get("KHR_materials_emissive_strength",{}).get("emissiveStrength",1)
    if any(m.get("emissiveFactor",())) and x: return "lamp"
    p=m.get("pbrMetallicRoughness",{})
    return "solid" if not KEEP.search(m.get("name","")) and m.get("alphaMode","OPAQUE")=="OPAQUE" and not (p.get("metallicFactor",1)>=.6 and "metallicRoughnessTexture" not in p) else ""

def joined(t,mid):
    """is this one piece really two lamps that hang together, one on each side? Then little of it lies around the middle. A light bar has its even share there"""
    k=12; w=np.array([(i+1/3,j+1/3,k-i-j-2/3) for i in range(k) for j in range(k-i)])/k; x=np.abs(t[:,:,0]@w.T-mid); a=np.linalg.norm(np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]),axis=1); far=x.max()
    return bool(a.sum()>0 and (a[:,None]*(x<.3*far)).sum()/(a.sum()*len(w))<.1)

OUT=re.compile(r" (indicator|brakelight|reverse) \d+$")          # lampfix.py lets these stay dark
def find(path):
    """the lamps and windows of a file, as apply() would sort them: {tag: [(node name, material, numbers of the triangles)]}. Changes nothing"""
    c=Car(path); got={}
    for mi,pi,mat,t,rows in apply(c,look="rows"):
        if t[0]!="i" and not (t[0] in "fr" and OUT.search(c.M[mat].get("name",""))): got.setdefault(t,[]).append((c.node[mi],mat,rows+c.first[mi,pi]))
    return got

def darken(path,ends):
    """ends "f", "r": every lamp there that the player did not choose goes out (strength .001, not 0: see lampfix.py). Own glow edits of the player stay. -> triangles"""
    c=Car(str(path)); by={}; made={}; n={}
    for mi,pi,mat,t,rows in apply(path,look="rows"):
        if t[0] in ends and not re.search(r" launcher (light |daytime |taillight )",c.M[mat].get("name","")): by.setdefault((mi,pi),[]).append(rows); n[t[0]]=n.get(t[0],0)+len(rows)
    for (mi,pi),L in by.items():
        prims=c.j["meshes"][mi]["primitives"]; p=prims[pi]; mat=p["material"]
        if mat not in made: m=copy.deepcopy(c.M[mat]); m["name"]=m.get("name","")+UNLIT; m.setdefault("extensions",{}).setdefault("KHR_materials_emissive_strength",{})["emissiveStrength"]=.001; made[mat]=len(c.M); c.M.append(m)
        k=(c.A[p["indices"]] if "indices" in p else c.A[p["attributes"]["POSITION"]])["count"]//3; on=np.zeros(k,bool); on[np.concatenate(L)]=True
        if on.all(): p["material"]=made[mat]; continue
        ix=(c.raw(p["indices"]) if "indices" in p else np.arange(3*k)).reshape(-1,3); q=copy.deepcopy(p); q["material"]=made[mat]; like=dict(componentType=5125,type="SCALAR")
        q["indices"]=c.add(ix[on].reshape(-1).astype("<u4"),like,34963); p["indices"]=c.add(ix[~on].reshape(-1).astype("<u4"),like,34963); prims.append(q)
    if by: c.save(str(path))
    return {dict(f="front",r="rear")[k]:v for k,v in n.items()}

def apply(path,out=None,look=False,tails=False):
    """tails: only the rear lamps that were left out before (until 2026-12-26 the outer ones of most SUVs), on a body that is finished"""
    c=path if isinstance(path,Car) else Car(str(path)); X=c.j["asset"].setdefault("extras",{})
    if bool(X.get("lightglass"))!=tails: return {}
    hand=set((X.get("select") or {}).get("manual",()))         # roles that the player picked by hand
    P=[]                                                     # every part: mesh, place in it, corners in the car, triangles, kind
    for mi,M in enumerate(c.j["meshes"]):
        if mi not in c.where: continue
        w=c.where[mi]
        for pi,p in enumerate(M["primitives"]):
            if "material" not in p or p.get("mode",4)!=4: continue
            v=c.raw(p["attributes"]["POSITION"]).astype(float)@w[:3,:3].T+w[:3,3]; ix=(c.raw(p["indices"]) if "indices" in p else np.arange(len(v))).reshape(-1,3).astype(np.int64)
            if len(ix): P.append((mi,pi,v,ix,kind(c.M[p["material"]])))
    t=np.concatenate([x[2][x[3]] for x in P]); lo=np.array([t[...,k].min() for k in range(3)]); hi=np.array([t[...,k].max() for k in range(3)]); area=np.linalg.norm(np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]),axis=1); y=t[...,1].max(1); o=np.argsort(y); hi[1]=min(hi[1],y[o][np.searchsorted(np.cumsum(area[o]),.985*area.sum())]+.05)     # the roof, not a rod or an antenna on it
    span=hi-lo; mid=(lo+hi)/2; half=span[0]/2     # x: right, y: up, z: back
    ISL={}
    def pieces(k):
        if k not in ISL:
            _,_,v,ix,_=P[k]; g=islands(ix,v); n=g.max()+1; a=np.full((n,3),np.inf); b=-a; t=v[ix]
            for q in range(3): np.minimum.at(a[:,q],g,t[:,:,q].min(1)); np.maximum.at(b[:,q],g,t[:,:,q].max(1))      # one column at a time: many times faster
            ISL[k]=g,a,b
        return ISL[k]
    # the windows of the cabin: glass whose top is in the upper part of the car
    forced=[CHOSEN.search(c.M[c.j["meshes"][x[0]]["primitives"][x[1]]["material"]].get("name","")) if hand else None for x in P]
    cab=[]
    for k,x in enumerate(P):
        if x[4]=="glass" and not forced[k]: _,a,b=pieces(k); up=(b[:,1]>lo[1]+.80*span[1])&((b-a).max(1)>.2)&(np.abs((a+b)[:,0]/2-mid[0])<.88*half); cab+=list(zip(a[up],b[up]))
    if not cab: cab=[(np.full(3,1e9),np.full(3,-1e9))]        # a test shape without windows: only its lamps
    zf=min(a[2] for a,_ in cab); zr=max(b[2] for _,b in cab); top=max(b[1] for _,b in cab); zm=(zf+zr)/2
    new={}; moves=[]; count={}
    def tag(mat,t):
        if (mat,t) not in new: m=copy.deepcopy(c.M[mat]); m["name"]=m.get("name","")+" ~"+t; new[mat,t]=m
        return mat,t
    def average(k,rows):
        mi,pi,v,ix,_=P[k]; p=c.j["meshes"][mi]["primitives"][pi]; m=c.M[p["material"]].get("pbrMetallicRoughness",{}); f=np.array(m.get("baseColorFactor",[1]*4)[:3],float); t=v[ix[rows]]; area=np.linalg.norm(np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]),axis=1)+1e-12; ref=m.get("baseColorTexture")
        if not ref: return f*area.sum(),area.sum()
        im=c.picture(ref); key=f"TEXCOORD_{ref.get('texCoord',0)}"
        if key not in p["attributes"]: return lin(im/255.).mean((0,1))*f*area.sum(),area.sum()
        u=c.raw(p["attributes"][key]).astype(float)[ix[rows]]; u=np.concatenate([u.mean(1),u[:,0]*.6+u[:,1]*.2+u[:,2]*.2,u[:,1]*.6+u[:,0]*.2+u[:,2]*.2])%1; w=np.tile(area,3)
        return (lin(im[(u[:,1]*im.shape[0]).astype(int)%im.shape[0],(u[:,0]*im.shape[1]).astype(int)%im.shape[1]]/255.)*w[:,None]).sum(0)/3*f,area.sum()
    tone={}
    for k,(mi,pi,v,ix,what) in enumerate(P):
        if forced[k] and forced[k][1]=="off": continue         # the player says that it is nothing
        if not (what or forced[k]) or mi in c.shared or c.node.get(mi,"").startswith("engine_user"): continue
        if forced[k]:
            t=forced[k][1]; mat=c.j["meshes"][mi]["primitives"][pi]["material"]
            if t in FOR: tri=np.full(len(ix),FOR[t],object)
            else:
                g,a,b=pieces(k); e="r" if t=="light taillight" else "f"; one=np.where(b[:,0]<mid[0]+.02,e+"l",np.where(a[:,0]>mid[0]-.02,e+"r",e+"m")).astype(object); tri=one[g]
                for i in np.flatnonzero(one==e+"m"):
                    rows=np.flatnonzero(g==i)
                    if joined(v[ix[rows]],mid[0]): tri[rows]=np.where(v[ix[rows]][...,0].mean(1)<mid[0],e+"l",e+"r")
            for t in sorted(set(tri)): rows=np.flatnonzero(tri==t); moves.append((k,mat,t,rows)); count[mat,t]=count.get((mat,t),0)+max(len(rows),FEW)
            if t[0]=="i" and look!="rows": s,w=average(k,rows); o=tone.setdefault((mat,t),[0,0]); o[0]=o[0]+s; o[1]+=w
            continue
        own=c.M[c.j["meshes"][mi]["primitives"][pi]["material"]].get("name",""); known=bool(LAMP.search(own))
        if tails and not (what=="lamp" and known): continue
        g,a,b=pieces(k); m=(a+b)/2; z=(m[:,2]-lo[2])/span[2]; y=(m[:,1]-lo[1])/span[1]; deep=(b[:,2]-a[:,2])<.35*span[2]; name=np.full(len(a),"",object)
        side=np.where(b[:,0]<mid[0]+.02,"l",np.where(a[:,0]>mid[0]-.02,"r","m"))
        inside=(np.abs(m[:,0]-mid[0])<.80*half)&(m[:,2]>zf+.15)&(m[:,2]<zr-.1)&(m[:,1]<top-.03)&(m[:,1]>lo[1]+.12*span[1])
        if what=="lamp":
            name[deep&(z<.27)&(y<.89)&~inside]="f"; name[deep&(z>.73)&(y<.97)&(~inside|known)]="r"; name[(name=="f")&(np.abs(m[:,0]-mid[0])<.45*half)]="fm"
            for i in np.flatnonzero((name=="fm")&(side!="m")&(np.abs(m[:,0]-mid[0])>.15*half)):     # ... but a lamp close to the middle with its twin on the other side is a left or right one (Durango)
                if ((np.abs(m-(m[i]*[-1,1,1]+[2*mid[0],0,0]))<.03).all(1)&(np.abs((b-a)-(b-a)[i])<.03).all(1)&(side!="m")&(side!=side[i])).any(): name[i]="f"
            one=np.array([len(x)==1 for x in name]); name[one]+=side[one]     # a lit badge in the middle belongs to no side
        elif what=="glass":
            pane=(b[:,1]>lo[1]+.70*span[1])&(m[:,1]>lo[1]+.5*span[1])&(np.abs(m[:,0]-mid[0])<.88*half)&(m[:,2]>=zf-.02)&(m[:,2]<=zr+.02)&~((z>.78)&(np.abs(m[:,0]-mid[0])>.4*half)&(y<.74))     # a tail lamp may reach under the rear window
            name[pane]=np.where(m[pane,2]<zm,"wf","wr"); name[~pane&(z<.27)]="lf"; name[~pane&(z>.73)]="lt"
        else:
            t=v[ix]; q=t.mean(1); ok=(np.abs(q[:,0]-mid[0])<.84*half)&(q[:,2]>zf+.05)&(q[:,2]<zr-.05)&(q[:,1]<top-.02)&(q[:,1]>lo[1]+.12*span[1]); share=np.bincount(g,ok,len(a))/np.bincount(g,minlength=len(a))
            x=np.abs(m[:,0]-mid[0])/half; h=(m[:,1]-lo[1])/span[1]; q=(share>.9)&~((h<.45)&(m[:,2]>zf+2.2)); name[q]="it"     # low and far back: axle, exhaust, bumper
            name[q&(m[:,2]<zf+.95)&(h>.36)&(x<.66)]="id"; name[q&((m[:,2]>=zf+.95)|((m[:,2]>=zf+.72)&(h<.36)))&(x>.10)&(x<.62)&(h>.20)&(h<.80)&((b-a)[:,1]>.04)]="is"
            d=b-a; strip=(d[:,0]<.14)&((d[:,1]>.64)|(d[:,2]>.8))|(d[:,0]<.3)&(np.sort(d,1)[:,1]<.09)&(d.max(1)>.5)     # belts, pillars, door seals
            bench=q&(x<=.10)&(m[:,2]>zf+1.65)&(h>.20)&(h<.80)&(d[:,2]<1)&((d[:,0]>.9)&(d[:,1]>.08)&(d[:,2]>.15)|(d[:,0]>.2)&(d[:,1]>.3)&(d[:,2]<.5)&(m[:,2]>zf+1.95)); name[bench]="is"     # the rear bench goes over the middle
            name[(name=="is")&(strip|(d[:,2]>1.2)|(m[:,2]>zf+2.8)|(d[:,1]<.1)&(d[:,0]*d[:,2]>.12)&(h<.36)|bool(NOSEAT.search(own)))]="it"     # the floor, its mats, the boot
            name[(name=="id")&(strip|(m[:,1]>lo[1]+.80*span[1])|(b[:,1]>top-.05)|(d[:,1]<.1)&(d[:,2]>.5)&(h<.45)|bool(NOSEAT.search(own)))]="it"     # the pillars and the front of the roof
        if hand:                                              # chosen by hand: nothing else at that end is a lamp or its cover
            if what=="lamp" and own.endswith(UNLIT): continue
            if what=="glass": name[[("glass_front" in hand and x=="lf") or ("glass_rear" in hand and x=="lt") for x in name]]=""
        tri=name[g]
        for t in sorted(set(tri)-{""}):
            rows=np.flatnonzero(tri==t); mat=c.j["meshes"][mi]["primitives"][pi]["material"]
            moves.append((k,mat,t,rows)); count[mat,t]=count.get((mat,t),0)+len(rows)
            if t[0]=="i" and look!="rows": s,w=average(k,rows); o=tone.setdefault((mat,t),[0,0]); o[0]=o[0]+s; o[1]+=w      # the colors are only for the materials
    # rear seats that hang together with the rest of the inside (one long piece, so "trim"): only when no rear bench was found, then what is made of the front seats' materials and lies where the rear seats are
    if not hand&{"color_seats","color_trim","seats_rear"}:
        def surface(k,rows):
            e=P[k][2][P[k][3][rows]]; return e.mean(1),np.linalg.norm(np.cross(e[:,1]-e[:,0],e[:,2]-e[:,0]),axis=1)/2
        got={}; rear=0
        for k,mat,t,rows in moves:
            if t=="is": q,s=surface(k,rows); got[mat]=got.get(mat,0)+s.sum(); rear+=s[(q[:,2]>zf+1.9)&(np.abs(q[:,0]-mid[0])<.6*half)].sum()
        seat={mat for mat,s in got.items() if s>1 and not NOSEAT.search(c.M[mat].get("name",""))} if rear<1 else set()      # 1 m2
        more=[]
        for n,(k,mat,t,rows) in enumerate(moves):
            if t!="it" or mat not in seat or forced[k]: continue
            q,_=surface(k,rows); h=(q[:,1]-lo[1])/span[1]
            back=(np.abs(q[:,0]-mid[0])<.66*half)&(q[:,2]>zf+1.65)&(q[:,2]<zf+2.8)&(h>.2)&(h<.8)
            if back.sum()<FEW: continue
            moves[n]=(k,mat,t,rows[~back]); more.append((k,mat,"is",rows[back])); count[mat,t]-=int(back.sum()); count[mat,"is"]=count.get((mat,"is"),0)+int(back.sum())
            if look!="rows": s,w=average(k,rows[back]); o=tone.setdefault((mat,"is"),[0,0]); o[0]=o[0]+s; o[1]+=w
        moves=[x for x in moves if len(x[3])]+more
    if look=="rows": return [(*P[k][:2],mat,t,rows) for k,mat,t,rows in moves]
    small={x for x,n in count.items() if x[1][0]=="i" and n<FEW}; moves=[x for x in moves if (x[1],x[2]) not in small]
    room=MOST-len(c.M)-len(SHADES)-len({(x[1],x[2]) for x in moves if x[2][0]!="i"}); some=sorted({(count[x[1],x[2]],x[1],x[2]) for x in moves if x[2][0]=="i"},reverse=True); drop={(m,t) for _,m,t in some[max(room,0):]}     # the smallest pieces of the inside stay as they are
    moves=[x for x in moves if (x[1],x[2]) not in drop]; result={}
    for _,mat,t,rows in moves: r=result.setdefault(t,[0,set()]); r[0]+=len(rows); r[1].add(mat)
    summary={t:(n,len(s)) for t,(n,s) in sorted(result.items())}; summary["cabin"]=[round(float(x),2) for x in (zf,zr,top)]
    if look: return summary
    names={}
    for mat,t in sorted({(x[1],x[2]) for x in moves}):
        full=t
        if t[0]=="i": s,w=tone[mat,t]; full+="".join("%02x"%int(round(255*float(srgb(min(1,max(0,x/w)))))) for x in s)
        m=copy.deepcopy(c.M[mat]); m["name"]=m.get("name","")+" ~"+full; names[mat,t]=len(c.M); c.M.append(m)
    by={}
    for k,mat,t,rows in moves: by.setdefault(k,[]).append((mat,t,rows))
    for k,L in by.items():
        mi,pi,v,ix,_=P[k]; prims=c.j["meshes"][mi]["primitives"]; p=prims[pi]; left=np.ones(len(ix),bool)
        for _,_,rows in L: left[rows]=False
        L.sort(key=lambda x:-len(x[2])); keep=None
        if not left.any(): mat,t,keep=L.pop(0); p["material"]=names[mat,t]          # nothing stays: the part itself changes its material
        if not L: continue
        for mat,t,rows in L:
            some=ix[rows]; used,again=np.unique(some,return_inverse=True); q=copy.deepcopy(p); q["attributes"]={}
            for key,i in p["attributes"].items():
                d=c.raw(i)[used]; n=c.add(d if d[0].nbytes%4==0 else np.pad(d,((0,0),(0,-d.shape[1]%4))),c.A[i],34962)
                if d[0].nbytes%4: c.V[c.A[n]["bufferView"]]["byteStride"]=(d[0].nbytes+3)//4*4
                if key=="POSITION": c.A[n].update(min=d.min(0).tolist(),max=d.max(0).tolist())
                q["attributes"][key]=n
            q["indices"]=c.add(again.reshape(-1).astype("<u4"),dict(componentType=5125,type="SCALAR"),34963); q["material"]=names[mat,t]; prims.append(q)
        rest=ix[left] if keep is None else ix[keep]
        p["indices"]=c.add(rest.reshape(-1).astype("<u4"),dict(componentType=5125,type="SCALAR"),34963)
    for s in () if tails else SHADES: c.M.append(dict(name=f"vehicle_vehglass shade ~s{s:02d}",alphaMode="BLEND",pbrMetallicRoughness=dict(baseColorFactor=[.004,.004,.005,s/100],metallicFactor=0.,roughnessFactor=.2)))
    X["lightglass"]=1; summary["materials"]=len(c.M); c.save(str(out or path)); return summary

if __name__=="__main__":
    a=sys.argv[1:]; look="--look" in a; tails="--tails" in a
    for p in a:
        if p[:2]!="--": print(p,apply(p,look=look,tails=tails) or "already done")
