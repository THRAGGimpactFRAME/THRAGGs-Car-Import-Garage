"""Second step after bodyonly.py for a car with a one-colour livery picture and dead reflectors.
usage: livery.py <car folder>   settings.json: "livery":{"image":file in the car folder,"paint":[materials],"decal":[materials],"step":pixels},
"red":[[node,material],...]
The drawing is cut out of the picture as thin real geometry just above the paint ("carpaint livery"), so the
game can colour it like paint."""
import json,struct,sys; from pathlib import Path; import numpy as np; from PIL import Image
car=Path(sys.argv[1]); s=json.loads((car/"settings.json").read_text(encoding="utf-8")); L=s.get("livery",{"plain":True,"decal":[],"paint":[]})
d=(car/"body.glb").read_bytes(); n=struct.unpack_from("<I",d,12)[0]; g=json.loads(d[20:20+n]); b=bytearray(d[28+n:28+n+struct.unpack_from("<I",d,20+n)[0]])
T={5121:'u1',5123:'<u2',5125:'<u4',5126:'<f4'}; W={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4}
def acc(i):
    a=g['accessors'][i]; v=g['bufferViews'][a['bufferView']]; o=v.get('byteOffset',0)+a.get('byteOffset',0); t=np.dtype(T[a['componentType']]); w=W[a['type']]
    return np.ndarray((a['count'],w),t,b,o,(v.get('byteStride') or t.itemsize*w,t.itemsize)).copy()
def put(a,t,ct,target):
    while len(b)%4: b.append(0)
    g["bufferViews"].append(dict(buffer=0,byteOffset=len(b),byteLength=a.nbytes,target=target)); b.extend(a.tobytes())
    x=dict(bufferView=len(g["bufferViews"])-1,componentType=ct,count=a.size if t=="SCALAR" else len(a),type=t)
    if t=="VEC3": x.update(min=a.min(0).tolist(),max=a.max(0).tolist())
    g["accessors"].append(x); return len(g["accessors"])-1
def cells(image,S):
    img=Image.open(car/image).convert("RGBA"); A=np.asarray(img)[...,3].astype(float)/255; H,Wd=A.shape
    gh,gw=H//S,Wd//S; F=np.zeros((gh+1,gw+1)); ky=np.minimum(np.arange(gh+1)*S,H-1); kx=np.minimum(np.arange(gw+1)*S,Wd-1)
    c=np.pad(np.cumsum(np.cumsum(A,0),1),((1,0),(1,0))); r=max(1,S//3)     # smooth a little, so the edge lands between points
    y0,y1=np.clip(ky-r,0,H),np.clip(ky+r+1,0,H); x0,x1=np.clip(kx-r,0,Wd),np.clip(kx+r+1,0,Wd)
    F=(c[np.ix_(y1,x1)]-c[np.ix_(y0,x1)]-c[np.ix_(y1,x0)]+c[np.ix_(y0,x0)])/np.outer(y1-y0,x1-x0)
    polys=[]                                                                # cells of the picture, cut along its edge
    for y,x in zip(*np.nonzero(np.maximum.reduce([F[:-1,:-1],F[1:,:-1],F[:-1,1:],F[1:,1:]])>.5)):
        q=[(x,y),(x+1,y),(x+1,y+1),(x,y+1)]; f=[F[j,i]-.5 for i,j in q]
        if min(f)>=0: polys.append(np.array(q,float)*S/[Wd,H]); continue
        o=[]
        for k in range(4):
            p1,p2,f1,f2=np.array(q[k],float),np.array(q[(k+1)%4],float),f[k],f[(k+1)%4]
            if f1>=0: o.append(p1)
            if (f1>=0)!=(f2>=0): o.append(p1+(p2-p1)*f1/(f1-f2))
        if len(o)>2: polys.append(np.array(o)*S/[Wd,H])
    lo=np.array([p.min(0) for p in polys]); hi=np.array([p.max(0) for p in polys]); print("picture cells",len(polys))
    return polys,lo,hi
def border(A,r,inner=2):
    A=np.asarray(A)>.5; ys,xs=np.nonzero(A); y0,y1,x0,x1=max(0,ys.min()-r-2),ys.max()+r+3,max(0,xs.min()-r-2),xs.max()+r+3; a=A[y0:y1,x0:x1]
    def grow(a,r):
        o=a.copy(); n=np.zeros_like(a)
        for dy in range(-r,r+1):
            w=int((r*r-dy*dy)**.5); c=np.cumsum(np.pad(a,((0,0),(w+1,w))).astype(int),1); row=(c[:,2*w+1:]-c[:,:-2*w-1])>0
            y=np.zeros_like(a); y[max(0,dy):a.shape[0]+min(0,dy)]=row[max(0,-dy):a.shape[0]+min(0,-dy)]; n|=y
        return n|o
    e=grow(a,r)&~(~grow(~a,inner)); out=np.zeros(A.shape,"u1"); out[y0:y1,x0:x1]=e[:out[y0:y1,x0:x1].shape[0],:out[y0:y1,x0:x1].shape[1]]*255; return out
def save_mask(o,name): q=np.zeros((*o.shape,4),"u1"); q[...,3]=o; Image.fromarray(q).save(car/name)
def clip(poly,tri):                                                     # polygon inside a triangle, both in picture space
    for k in range(3):
        a,e=tri[k],tri[(k+1)%3]; m=(e[0]-a[0])*(poly[:,1]-a[1])-(e[1]-a[1])*(poly[:,0]-a[0]); o=[]
        for i in range(len(poly)):
            j=(i+1)%len(poly)
            if m[i]>=0: o.append(poly[i])
            if (m[i]>=0)!=(m[j]>=0): o.append(poly[i]+(poly[j]-poly[i])*m[i]/(m[i]-m[j]))
        if len(o)<3: return None
        poly=np.array(o)
    return poly
G=((38/255+.055)/1.055)**2.4; mat=len(g["materials"])
if not L.get("plain"): g["materials"].append(dict(name="carpaint livery",doubleSided=True,pbrMetallicRoughness=dict(baseColorFactor=[G,G,G,1.],metallicFactor=0.,roughnessFactor=.3)))
def lay(uv,P,N,I,polys,lo,hi,mat,lift=.0015,wrap=True,fine=False):
    uv=uv.copy(); V=[]; M=[]
    for t in I:
        u=uv[t]; u=u-np.floor(u.mean(0)) if wrap else u; area=(u[1,0]-u[0,0])*(u[2,1]-u[0,1])-(u[1,1]-u[0,1])*(u[2,0]-u[0,0])
        if abs(area)<1e-12: continue
        hit=np.flatnonzero(((hi>u.min(0))&(lo<u.max(0))).all(1))
        if not len(hit): continue
        tri=u if area>0 else u[[0,2,1]]; inv=np.linalg.inv(np.array([[*u[0],1],[*u[1],1],[*u[2],1]]))
        for h in hit:
            q=clip(polys[h],tri)
            if q is None: continue
            w=np.c_[q,np.ones(len(q))]@inv; nn=w@N[t]; nn/=np.maximum(1e-9,np.linalg.norm(nn,axis=1))[:,None]; pp=w@P[t]+nn*lift
            face=np.cross(P[t[1]]-P[t[0]],P[t[2]]-P[t[0]])
            for k in range(1,len(q)-1):
                e=[0,k,k+1]; cr=np.cross(pp[k]-pp[0],pp[k+1]-pp[0])
                if np.linalg.norm(cr)<(1e-11 if fine else 2e-9): continue
                if cr@face<0: e=[0,k+1,k]
                V+=[pp[i] for i in e]; M+=[nn[i] for i in e]
    if V:
        st=.00001 if fine else .0002; V=np.round(np.array(V,float)/st)*st; M=np.array(M,float); q3=V.reshape(-1,3,3)      # no hair-thin triangles: Forge refuses them
        e1,e2,e3=q3[:,1]-q3[:,0],q3[:,2]-q3[:,0],q3[:,2]-q3[:,1]; ln=np.sqrt(np.maximum.reduce([(e*e).sum(1) for e in (e1,e2,e3)])); ok=np.linalg.norm(np.cross(e1,e2),axis=1)>ln*(.00003 if fine else .0005); ok=np.repeat(ok,3); V,M=V[ok].astype("<f4"),M[ok].astype("<f4")
        if not len(V): return None
        key,first,ix=np.unique(np.round(np.c_[V,M],5 if fine else 4),axis=0,return_index=True,return_inverse=True); V,M=V[first],M[first]; ix=ix.ravel().astype("<u4")
        return dict(attributes=dict(POSITION=put(V,"VEC3",5126,34962),NORMAL=put(M,"VEC3",5126,34962),TEXCOORD_0=put(np.zeros((len(V),2),"<f4"),"VEC2",5126,34962)),indices=put(ix,"SCALAR",5125,34963),material=mat)
def drawing(image,edge,tol=.25,px=None):   # smooth: the picture's edge as a line, the outline at an exact distance, one net for both (outline.py)
    import outline as O; A=np.asarray(Image.open(car/image).convert("RGBA"))[...,3]/255. if px is None else px; H,Wd=A.shape; fill=[O.thin(O.calm(o)+.5,tol) for o in O.follow(A) if abs(O.area(o))>12]; f,e=O.pieces(fill,O.ring(fill,edge,2.,tol*.6,.8*edge*edge) if edge else None); print("drawing",len(fill),"lines,",len(f),"+",len(e),"triangles"); return O.polys(f,(Wd,H)),O.polys(e,(Wd,H)) if edge else None
hawk_edge=None; smooth=L.get("smooth",True) and L.get("image") and not L.get("plain")
if smooth: hawk_fill,hawk_edge=drawing(L["image"],L.get("edge"))
if smooth and hawk_edge:
    edge_mat=len(g["materials"]); g["materials"].append(dict(name="carpaint zone edge_hawk",doubleSided=True,pbrMetallicRoughness=dict(baseColorFactor=[G,G,G,1.],metallicFactor=0.,roughnessFactor=.3)))
if L.get("edge") and not L.get("plain") and not smooth:   # the hawk's outline: a part number of its own
    save_mask(border(np.asarray(Image.open(car/L["image"]).convert("RGBA"))[...,3]/255.,L["edge"]),"edge_hawk.png"); hawk_edge=cells("edge_hawk.png",L.get("edge_step",4)); edge_mat=len(g["materials"])
    g["materials"].append(dict(name="carpaint zone edge_hawk",doubleSided=True,pbrMetallicRoughness=dict(baseColorFactor=[G,G,G,1.],metallicFactor=0.,roughnessFactor=.3)))
total={}; polys,lo,hi=hawk_fill if smooth else cells(L["image"],L.get("step",6)) if L.get("image") and not L.get("plain") else (0,0,0)
for x in g["nodes"]:
    if "mesh" not in x: continue
    mesh=g["meshes"][x["mesh"]]; new=[]; keep=[]
    for p in mesh["primitives"]:
        decal=p.get("material") in L["decal"]
        if not decal: keep.append(p)
        if L.get("plain") or x.get("name") in L.get("skip",[]) or not decal and p.get("material") not in L["paint"]: continue
        at=p["attributes"]; uv=acc(at["TEXCOORD_0" if decal else "TEXCOORD_1"]).astype(float); P=acc(at["POSITION"]).astype(float); N=acc(at["NORMAL"]).astype(float); I=acc(p["indices"]).reshape(-1,3).astype(int)
        q=lay(uv,P,N,I,polys,lo,hi,mat,fine=bool(smooth))
        if hawk_edge:
            e=lay(uv,P,N,I,*hawk_edge,edge_mat,.0015 if smooth else .0008,fine=bool(smooth))
            if e: new.append(e); total["outline"]=total.get("outline",0)+g["accessors"][e["indices"]]["count"]//3
        if q: new.append(q); total[x["name"]]=total.get(x["name"],0)+g["accessors"][q["indices"]]["count"]//3
    if new or len(keep)!=len(mesh["primitives"]): mesh["primitives"]=keep+new
print("livery triangles",total)
if s.get("red"):
    import io; buf=io.BytesIO(); Image.new("RGB",(16,16),(150,8,8)).save(buf,"PNG"); raw=np.frombuffer(buf.getvalue(),"u1")
    while len(b)%4: b.append(0)
    g["bufferViews"].append(dict(buffer=0,byteOffset=len(b),byteLength=len(raw))); b.extend(raw.tobytes()); g["images"].append(dict(bufferView=len(g["bufferViews"])-1,mimeType="image/png")); g["textures"].append(dict(source=len(g["images"])-1))
    red=len(g["materials"]); g["materials"].append(dict(name="vehicle_mesh red reflector",pbrMetallicRoughness=dict(baseColorTexture=dict(index=len(g["textures"])-1),metallicFactor=0.,roughnessFactor=.15)))
for node,m in s.get("red",[]):
    k=[p for x in g["nodes"] if x.get("name")==node and "mesh" in x for p in g["meshes"][x["mesh"]]["primitives"] if p.get("material")==m]; assert k,(node,m)
    for p in k: p["material"]=red
    print("red reflector:",node,sum(g["accessors"][p["indices"]]["count"]//3 for p in k),"triangles")
def zone_mat(name):   # material of a color zone, made when missing
    for i,t in enumerate(g["materials"]):
        if t["name"]=="carpaint zone "+name: return i
    g["materials"].append(dict(name="carpaint zone "+name,doubleSided=True,pbrMetallicRoughness=dict(baseColorFactor=[G,G,G,1.],metallicFactor=0.,roughnessFactor=.3))); return len(g["materials"])-1
def exact(mesh,m,W3,No,uv,mat):   # triangles in car space, every one of them kept: nothing may be dropped here
    im=np.linalg.inv(m); W3,No,uv=W3.reshape(-1,3),No.reshape(-1,3),uv.reshape(-1,2); P3=(np.c_[W3,np.ones(len(W3))]@im.T)[:,:3]; Q=No@m[:3,:3]; Q=Q/np.linalg.norm(Q,axis=1)[:,None]
    U,ix=np.unique(np.c_[P3,Q,uv].astype("<f4"),axis=0,return_inverse=True); t=U[ix.ravel()][:,:3].reshape(-1,3,3).astype(float); assert np.linalg.norm(np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]),axis=1).min()>1e-10,"hair-thin badge triangle"
    mesh["primitives"].append(dict(attributes=dict(POSITION=put(U[:,:3].copy(),"VEC3",5126,34962),NORMAL=put(U[:,3:6].copy(),"VEC3",5126,34962),TEXCOORD_0=put(U[:,6:].copy(),"VEC2",5126,34962)),indices=put(ix.ravel().astype("<u4"),"SCALAR",5125,34963),material=mat))
# "zones": [{"name","node","mats":[..],"box":[x0,x1,y0,y1,z0,z1]}]: triangles of a node inside a box (metres, car space) become "carpaint zone <name>"
if s.get("zones"):
    from islands import nodes, pieces
    accz,N=nodes(g,b); made={}; discs={}; spot={}; silver=None; redrawn=False
    for z in s["zones"]:
        count=0
        if "roundel" in z:   # BMW badge: exact shapes on a smooth disc of our own (roundel.py), the model's own badge goes
            import roundel; key=(z["roundel"],z["node"]); f_=s["roundels"][z["roundel"]]; q=z["box"]
            if key not in discs:
                own=[]; tri=[]; tuv=[]; home=None
                for i,x,m in N:
                    mt_=f_.get("mount",{}); here=x.get("name")==z["node"]
                    if "at" in f_:   # no badge on this car: only look at the body there
                        if here: home=(g["meshes"][x["mesh"]],m)
                        for p in g["meshes"][x["mesh"]]["primitives"]:
                            v=acc(p["attributes"]["POSITION"]).astype(float); w=(np.c_[v,np.ones(len(v))]@m.T)[:,:3]; w=w[acc(p["indices"]).reshape(-1,3).astype(int)]; k=((w.max(1)>np.array(q[::2])-.01)&(w.min(1)<np.array(q[1::2])+.01)).all(1); k&=np.cross(w[:,1]-w[:,0],w[:,2]-w[:,0])@np.array(f_["at"]["normal"])>0
                            if k.any(): tri.append(w[k]); tuv.append(np.zeros((int(k.sum()),3,2))); own.append((x.get("name"),p["material"],int(k.sum())))
                        continue
                    if not here and x.get("name")!=mt_.get("node"): continue
                    mesh=g["meshes"][x["mesh"]]; home=(mesh,m) if here else home
                    for p in list(mesh["primitives"]):
                        holder=p.get("material")==mt_.get("mat",-1) and x.get("name")==mt_.get("node",z["node"])
                        if not holder and not (here and p.get("material") in z["mats"]): continue
                        v=acc(p["attributes"]["POSITION"]).astype(float); w=(np.c_[v,np.ones(len(v))]@m.T)[:,:3]; f=acc(p["indices"]).reshape(-1,3).astype(int); c=w[f].mean(1); e=.012 if holder else 0; k=(c[:,0]>q[0]-e)&(c[:,0]<q[1]+e)&(c[:,1]>q[2]-e)&(c[:,1]<q[3]+e)&(c[:,2]>q[4]-e)&(c[:,2]<q[5]+e)
                        if not k.any(): continue
                        if not holder: tri.append(w[f[k]]); tuv.append(acc(p["attributes"]["TEXCOORD_0"]).astype(float)[f[k]])
                        own.append((p["material"],int(k.sum()),int((~k).sum()))); p["indices"]=put(f[~k].astype("<u4").ravel(),"SCALAR",5125,34963) if (~k).any() else None
                    mesh["primitives"]=[p for p in mesh["primitives"] if p["indices"] is not None]
                out,info=roundel.build(f_,np.concatenate(tri),np.concatenate(tuv)); discs[key]=out; print("roundel",z["roundel"],"body under it:" if "at" in f_ else "old pieces out (material, triangles, kept):",own,{k:round(v,2) for k,v in info.items() if isinstance(v,(int,float,np.floating))},"triangles",sum(len(v[0]) for v in out.values()))
                if f_.get("bands") and not redrawn:   # the outer colored bands sharp instead of 256 pixels; the picture keeps its place and size on the car
                    im=g["images"][g["textures"][g["materials"][z["mats"][0]]["pbrMetallicRoughness"]["baseColorTexture"]["index"]]["source"]]; raw=np.frombuffer(roundel.redraw(f_),"u1"); redrawn=True
                    while len(b)%4: b.append(0)
                    g["bufferViews"].append(dict(buffer=0,byteOffset=len(b),byteLength=len(raw))); b.extend(raw.tobytes()); im.update(bufferView=len(g["bufferViews"])-1,mimeType="image/png"); print("badge picture drawn again")
                if silver is None:   # letters, cross and rims
                    import io; o=io.BytesIO(); Image.fromarray((np.array([186,189,193])+np.random.default_rng(2).integers(-1,2,(64,64,1))).astype("u1")).save(o,"PNG"); raw=np.frombuffer(o.getvalue(),"u1")
                    while len(b)%4: b.append(0)
                    g["bufferViews"].append(dict(buffer=0,byteOffset=len(b),byteLength=len(raw))); b.extend(raw.tobytes()); g.setdefault("images",[]).append(dict(bufferView=len(g["bufferViews"])-1,mimeType="image/png")); g.setdefault("textures",[]).append(dict(source=len(g["images"])-1))
                    silver=len(g["materials"]); g["materials"].append(dict(name="vehicle_mesh badge silver",pbrMetallicRoughness=dict(baseColorTexture=dict(index=len(g["textures"])-1),metallicFactor=0.,roughnessFactor=.35)))
                for nm,mt in (("silver",silver),("back",silver),("side",z["mats"][0] if f_.get("band") else silver),("outer",z["mats"][0]),("mount",f_.get("mount",{}).get("mat"))):
                    if nm in out: exact(*home,*out[nm],mt)
                spot[key]=home
            nm={"logo":"blue","edge":"ring","white":"white"}[z["name"].split("_")[0]]; made[z["name"]]=zone_mat(z["name"]); exact(*spot[key],*discs[key][nm],made[z["name"]]); print("zone",z["name"],len(discs[key][nm][0]),"triangles, exact shape"); continue
        if "image" in z:   # the drawing of this picture on one material of a node, box = where on the car
            made[z["name"]]=made.get(z["name"],len(g["materials"])); q=z["box"]
            if made[z["name"]]==len(g["materials"]): g["materials"].append(dict(name="carpaint zone "+z["name"],doubleSided=True,pbrMetallicRoughness=dict(baseColorFactor=[G,G,G,1.],metallicFactor=0.,roughnessFactor=.3)))
            po=cells(z["image"],z.get("step",3))
            for i,x,m in N:
                if x.get("name")!=z["node"]: continue
                mesh=g["meshes"][x["mesh"]]
                for p in [p for p in mesh["primitives"] if p.get("material") in z["mats"]]:
                    at=p["attributes"]; v=acc(at["POSITION"]).astype(float); w=(np.c_[v,np.ones(len(v))]@m.T)[:,:3]; f=acc(p["indices"]).reshape(-1,3).astype(int); c=w[f].mean(1)
                    f=f[(c[:,0]>q[0])&(c[:,0]<q[1])&(c[:,1]>q[2])&(c[:,1]<q[3])&(c[:,2]>q[4])&(c[:,2]<q[5])]
                    r=lay(acc(at["TEXCOORD_0"]).astype(float),v,acc(at["NORMAL"]).astype(float),f,*po,made[z["name"]],z.get("lift",.0008),True,True) if len(f) else None
                    if r: mesh["primitives"].append(r); count+=g["accessors"][r["indices"]]["count"]//3
            assert count,z; print("zone",z["name"],count,"triangles from",z["image"]); continue
        for i,x,m in N:
            if x.get("name")!=z["node"]: continue
            mesh=g["meshes"][x["mesh"]]; add=[]
            for p in mesh["primitives"]:
                if p.get("material") not in z["mats"]: continue   # 'within': only separate pieces that lie fully between these x
                v=accz(p["attributes"]["POSITION"]).astype(float); v=(np.c_[v,np.ones(len(v))]@m.T)[:,:3]; f=accz(p["indices"]).reshape(-1,3); c=v[f.astype(int)].mean(1); q=z["box"]
                hit=(c[:,0]>q[0])&(c[:,0]<q[1])&(c[:,1]>q[2])&(c[:,1]<q[3])&(c[:,2]>q[4])&(c[:,2]<q[5])
                if z.get("whole",z["name"].startswith("grille")):   # only pieces (joined by shared points) that lie in the box as a whole: no bits of the surround
                    f_=f.astype(int); la=np.arange(len(v))
                    while True:
                        lm=la[f_].min(1); ln=la.copy(); np.minimum.at(ln,f_.ravel(),np.repeat(lm,3)); ln=ln[ln]
                        if (ln==la).all(): break
                        la=ln
                    la=la[f_[:,0]]; t3=v[f_]; ok=(t3.min(1)>np.array(q[::2])-.001).all(1)&(t3.max(1)<np.array(q[1::2])+.001).all(1); hit=ok&~np.isin(la,np.unique(la[~ok]))
                elif z["name"].startswith("grille"): x3=v[f.astype(int)][...,0]; hit&=(x3.min(1)>q[0]-.001)&(x3.max(1)<q[1]+.001)&(v[f.astype(int)][...,1].min(1)>q[2]-.001)   # no slivers between two squares
                if "facing" in z and hit.any():   # solid badge: "flat" = its face (fill), "side" = its edges (outline)
                    t=v[f.astype(int)]; nr=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]); ar=np.linalg.norm(nr,axis=1)+1e-15; out=np.sign(c[hit][:,2].mean()); k=hit&(nr[:,2]*out/ar>.6); d=nr[k].sum(0); d/=np.linalg.norm(d)+1e-15; flat=(nr@d)/ar>.88; hit&=flat if z["facing"]=="flat" else ~flat
                if "within" in z:
                    l=pieces(v,f.astype(int))
                    for a in np.unique(l[hit]):
                        t=v[f[l==a].astype(int)].reshape(-1,3)[:,0]
                        if t.min()<z["within"][0] or t.max()>z["within"][1]: hit&=l!=a
                if not hit.any(): continue
                if z["name"] not in made:
                    made[z["name"]]=len(g["materials"]); g["materials"].append(dict(name="carpaint zone "+z["name"],doubleSided=True,pbrMetallicRoughness=dict(baseColorFactor=[G,G,G,1.],metallicFactor=0.,roughnessFactor=.3)))
                if "shift" in z:   # a painted copy a little behind it; the piece itself stays
                    u=np.unique(f[hit]); ix=np.full(len(v),-1); ix[u]=np.arange(len(u)); w=v[u].copy(); w[:,2]+=z["shift"]; w=(np.c_[w,np.ones(len(w))]@np.linalg.inv(m).T)[:,:3]
                    add.append(dict(attributes=dict(POSITION=put(w.astype("<f4"),"VEC3",5126,34962),NORMAL=put(accz(p["attributes"]["NORMAL"])[u].astype("<f4"),"VEC3",5126,34962),TEXCOORD_0=put(np.zeros((len(u),2),"<f4"),"VEC2",5126,34962)),indices=put(ix[f[hit].astype(int)].astype("<u4").ravel(),"SCALAR",5125,34963),material=made[z["name"]])); count+=int(hit.sum()); continue
                add.append(dict(p,indices=put(f[hit].astype("<u4").ravel(),"SCALAR",5125,34963),material=made[z["name"]])); count+=int(hit.sum())
                p["indices"]=put(f[~hit].astype("<u4").ravel(),"SCALAR",5125,34963) if (~hit).any() else None
            mesh["primitives"]=[p for p in mesh["primitives"] if p["indices"] is not None]+add
        assert count,z; print("zone",z["name"],count,"triangles")
def patches():   # "patch": [{"node","zone","points":[[x,y,z],...]}]: flat pieces the author's model lacks, corner points in the car's space
    from islands import nodes
    _,N=nodes(g,b)
    for q in s.get("patch",[]):
        mesh,m=next((g["meshes"][x["mesh"]],m) for i,x,m in N if x.get("name")==q["node"]); v=np.array(q["points"],float); t=np.array([[v[0],v[k],v[k+1]] for k in range(1,len(v)-1)]); nn=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]).sum(0); nn/=np.linalg.norm(nn)
        if nn[2]*v[:,2].mean()<0: nn=-nn; t=t[:,::-1]
        add_tris(mesh,t.reshape(-1,3),np.tile(nn,(3*len(t),1)),m,q["zone"])
    if s.get("patch"): print("missing pieces of badges added:",len(s["patch"]))
def add_tris(mesh,W3,No,m,mat):   # loose triangles given in the car's space
    im=np.linalg.inv(m); P3=(np.c_[W3,np.ones(len(W3))]@im.T)[:,:3]; Q=No@m[:3,:3]; Q=Q/(np.linalg.norm(Q,axis=1)[:,None]+1e-12); T3=np.round(P3.reshape(-1,3,3)/1e-5)*1e-5; P3=T3.reshape(-1,3); e=[T3[:,1]-T3[:,0],T3[:,2]-T3[:,0],T3[:,2]-T3[:,1]]; ln=np.sqrt(np.maximum.reduce([(a*a).sum(1) for a in e])); ok=np.repeat(np.linalg.norm(np.cross(e[0],e[1]),axis=1)>ln*2e-6+1e-12,3); P3,Q=P3[ok],Q[ok]
    U,ix=np.unique(np.c_[P3,Q].astype("<f4"),axis=0,return_inverse=True); mesh["primitives"].append(dict(attributes=dict(POSITION=put(U[:,:3].copy(),"VEC3",5126,34962),NORMAL=put(U[:,3:].copy(),"VEC3",5126,34962),TEXCOORD_0=put(np.zeros((len(U),2),"<f4"),"VEC2",5126,34962)),indices=put(ix.ravel().astype("<u4"),"SCALAR",5125,34963),material=zone_mat(mat)))
patches()
# "wings": the winged hawk badge on the tailgate; its raised border takes the outline color and its plate the fill color
wings=None
if s.get("wings"):
    from islands import nodes
    accw,N=nodes(g,b); q=s["wings"]; T=[]; M=[]
    for i,x,m in N:
        if x.get("name")!=q["node"]: continue
        mesh=g["meshes"][x["mesh"]]; home=(mesh,m); keep=[]
        for p in mesh["primitives"]:
            if q["mat"] not in g["materials"][p["material"]]["name"]: keep.append(p); continue
            v=accw(p["attributes"]["POSITION"]).astype(float); w=(np.c_[v,np.ones(len(v))]@m.T)[:,:3]; f=accw(p["indices"]).reshape(-1,3).astype(int); T.append(w[f]); M.append((accw(p["attributes"]["NORMAL"]).astype(float)@np.linalg.inv(m[:3,:3]))[f])
        mesh["primitives"]=keep
    T,M=np.concatenate(T),np.concatenate(M); a=T.reshape(-1,3); vt=np.linalg.svd((a-a.mean(0))[::7],full_matrices=False)[2]; nn=vt[2]*np.sign(vt[2][2]); right=np.cross([0,1,0],nn); right/=np.linalg.norm(right); R=np.stack([right,np.cross(nn,right),nn],1); c=(a.min(0)+a.max(0))/2
    t=(T-c)@R; no=M@R; nr=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]); nr/=np.linalg.norm(nr,axis=1)[:,None]+1e-15; low=np.median(t[...,2].mean(1)[abs(nr[:,2])>.9][t[...,2].mean(1)[abs(nr[:,2])>.9]<0]); plate=(abs(nr[:,2])>.9)&(abs(t[...,2].mean(1)-low)<.0005)
    f=t[plate].copy(); f=np.where((nr[plate][:,2]<0)[:,None,None],f[:,::-1],f); f[...,2]=low+.0015; fn=np.zeros_like(f); fn[...,2]=1; e,en=t[~plate].copy(),no[~plate]; e[...,2]=np.maximum(e[...,2],low)
    cover=0
    for p in list(home[0]["primitives"]):   # the black panel inside the badge is what one sees of the plate
        if p["material"] not in q.get("cover",[]): continue
        v=accw(p["attributes"]["POSITION"]).astype(float); w=((np.c_[v,np.ones(len(v))]@home[1].T)[:,:3]-c)@R; f2=accw(p["indices"]).reshape(-1,3).astype(int); t2=w[f2]; k=(abs(t2[...,0]).max(1)<.115)&(abs(t2[...,1]).max(1)<.024)&(abs(t2[...,2]).max(1)<.012)
        if k.any(): cover+=int(k.sum()); home[0]["primitives"].append(dict(p,indices=put(f2[k].astype("<u4").ravel(),"SCALAR",5125,34963),material=zone_mat("logo_r"))); p["indices"]=put(f2[~k].astype("<u4").ravel(),"SCALAR",5125,34963)
    print("panel inside the tailgate wings",cover)
    for tt,nn_,mat in ((e,en,"edge_r"),)+(() if cover else ((f,fn,"logo_r"),)): add_tris(home[0],c+tt.reshape(-1,3)@R.T,nn_.reshape(-1,3)@R.T,home[1],mat); print("tailgate wings",mat,len(tt),"triangles")
    for z in (e,f): z[...,2]-=low
    wings=((e,en),(f,fn))
# "front": "none" takes the front logo off, "hawk" puts the car's own side badge (a real 3D hawk) in its place
if s.get("front"):
    from islands import nodes
    accf,N=nodes(g,b); z=next(z for z in s["zones"] if z["name"]=="logo_f"); x,m=next((x,m) for i,x,m in N if x.get("name")==z["node"]); mesh=g["meshes"][x["mesh"]]; q=z["box"]; hood=[]
    logo=next(i for i,t in enumerate(g["materials"]) if t["name"]=="carpaint zone logo_f")
    for p in mesh["primitives"]:
        if p["material"]!=logo and "carpaint body" in g["materials"][p["material"]]["name"]:
            v=accf(p["attributes"]["POSITION"]).astype(float); v=(np.c_[v,np.ones(len(v))]@m.T)[:,:3]; f=accf(p["indices"]).reshape(-1,3).astype(int); t=v[f]; c=t.mean(1); nr=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]); ar=np.linalg.norm(nr,axis=1); nr/=ar[:,None]+1e-15
            k=(abs(c[:,0])<.07)&(c[:,1]>q[2])&(c[:,1]<q[3])&(c[:,2]>q[4]-.03)&(c[:,2]<q[5]+.03)&(nr[:,2]<-.5)&(ar>1e-9); hood+=[(a,n,w) for a,n,w in zip(c[k],nr[k],ar[k])]
    mesh["primitives"]=[p for p in mesh["primitives"] if p["material"]!=logo]; print("front letters off; hood pieces",len(hood))
    if s["front"]=="wings":
        w=np.array([h[2] for h in hood]); nn=(np.array([h[1] for h in hood])*w[:,None]).sum(0); nn[0]=0; nn/=np.linalg.norm(nn); at=(np.array([h[0] for h in hood])*w[:,None]).sum(0)/w.sum(); at[0]=0
        right=np.array([-1.,0,0]); R=np.stack([right,np.cross(nn,right),nn],1); k=s.get("front_size",1.25); H=[]
        for p in mesh["primitives"]:   # the hood around it, seen along nn
            if "carpaint body" not in g["materials"][p["material"]]["name"]: continue
            v=accf(p["attributes"]["POSITION"]).astype(float); v=((np.c_[v,np.ones(len(v))]@m.T)[:,:3]-at)@R; t=v[accf(p["indices"]).reshape(-1,3).astype(int)]
            H.append(t[(t[...,0].max(1)>-.18)&(t[...,0].min(1)<.18)&(t[...,1].max(1)>-.06)&(t[...,1].min(1)<.06)&(abs(t[...,2]).max(1)<.12)])
        H=np.concatenate(H)
        def ground(q):   # height of the hood under each point
            out=np.full(len(q),np.nan); A,B_,C_=H[:,0],H[:,1],H[:,2]; d=(B_[:,0]-A[:,0])*(C_[:,1]-A[:,1])-(B_[:,1]-A[:,1])*(C_[:,0]-A[:,0]); ok=abs(d)>1e-10; A,B_,C_,d=A[ok],B_[ok],C_[ok],d[ok]
            for i0 in range(0,len(q),2000):
                x,y=q[i0:i0+2000,0:1],q[i0:i0+2000,1:2]; u=((x-A[:,0])*(C_[:,1]-A[:,1])-(y-A[:,1])*(C_[:,0]-A[:,0]))/d; w_=((B_[:,0]-A[:,0])*(y-A[:,1])-(B_[:,1]-A[:,1])*(x-A[:,0]))/d
                z=np.where((u>-1e-3)&(w_>-1e-3)&(u+w_<1.001),A[:,2]+u*(B_[:,2]-A[:,2])+w_*(C_[:,2]-A[:,2]),-np.inf).max(1); out[i0:i0+2000]=np.where(np.isfinite(z),z,np.nan)
            return out
        im=np.linalg.inv(m)
        for part,mat in ((0,"edge_f"),(1,"logo_f")):
            t,no=wings[part]; t,no=t.copy()*[k,k,.8],no.copy()
            while True:   # small enough to bend with the hood
                L2=np.stack([np.linalg.norm(t[:,(j+1)%3]-t[:,j],axis=1) for j in range(3)],1); j=L2.argmax(1); big=L2.max(1)>.012
                if not big.any(): break
                T,NN_,J=t[big],no[big],j[big]; r=np.arange(len(T)); A,B_,C_=T[r,J],T[r,(J+1)%3],T[r,(J+2)%3]; a_,b_,c_=NN_[r,J],NN_[r,(J+1)%3],NN_[r,(J+2)%3]; M_,m_=(A+B_)/2,(a_+b_)/2
                t=np.concatenate([t[~big],np.stack([A,M_,C_],1),np.stack([M_,B_,C_],1)]); no=np.concatenate([no[~big],np.stack([a_,m_,c_],1),np.stack([m_,b_,c_],1)])
            q=t.reshape(-1,3); h=ground(q); assert np.isfinite(h).all(),("wings hang over the hood",np.isnan(h).sum(),q[np.isnan(h)].min(0),q[np.isnan(h)].max(0)); q=q.copy(); q[:,2]+=h+.0012
            W3=at+q@R.T; add_tris(mesh,W3,no.reshape(-1,3)@R.T,m,mat); print("front wings",mat,len(t),"triangles, from",W3.min(0).round(3),"to",W3.max(0).round(3))
# "edge" or "outline": width in metres of the outline around the front and rear logo (one number, or {"logo_f":..,"logo_r":..}), a smooth line at that
# distance laid on the paint under it. Per zone: "edge_on" = [part, ..] that carries the paint when it is another part, or "self" = on a thin
# plate behind the logo (nothing to paint there, e.g. a mesh); "recess": true = the logo lies in a recess of the paint: that is the outline.
lines_=s.get("outline",s.get("edge"))
if lines_:
    from islands import nodes; import outline as O; from PIL import ImageDraw
    acce,N=nodes(g,b); px=.0001; done_=set()
    for z in s["zones"]:
        if z["name"] not in ("logo_f","logo_r") or "roundel" in z or "image" in z or z["name"]=="logo_f" and s.get("front") or z.get("no_edge"): continue   # wings and badges have their own border
        width=lines_.get(z["name"],0) if isinstance(lines_,dict) else lines_; key=(z["name"],z["node"],tuple(z["box"]))
        if not width or key in done_: continue
        done_.add(key); mi=zone_mat(z["name"]); T=[]; U=[]; side=-1 if z["name"]=="logo_f" else 1; q=np.array(z["box"]); on=z.get("edge_on",[z["node"]]); own=on=="self"; hold=None; T0=None
        for i,x,m in N:   # where the logo is
            if x.get("name")==z["node"]:
                for p in g["meshes"][x["mesh"]]["primitives"]:
                    if p["material"]==mi: v=acce(p["attributes"]["POSITION"]).astype(float); w=(np.c_[v,np.ones(len(v))]@m.T)[:,:3][acce(p["indices"]).astype(int).ravel()]; w=w[((w>q[::2]-.001)&(w<q[1::2]+.001)).all(1)]; w=np.r_[w,T0] if T0 is not None else w; T0=np.array([w.min(0),w.max(0)]) if len(w) else T0
        for i,x,m in N:
            here=x.get("name")==z["node"]
            if not here and (own or x.get("name") not in on): continue
            mesh=g["meshes"][x["mesh"]]; hold=(mesh,m) if here and hold is None else hold
            for p in mesh["primitives"]:
                v=acce(p["attributes"]["POSITION"]).astype(float); w=(np.c_[v,np.ones(len(v))]@m.T)[:,:3]; f=acce(p["indices"]).reshape(-1,3).astype(int)
                if here and p["material"]==mi: k=w[f].mean(1); T.append(w[f][((k>q[::2])&(k<q[1::2])).all(1)]); continue
                if own or x.get("name") not in on or "carpaint body" not in g["materials"][p["material"]]["name"]: continue
                t=w[f]; nr=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]); ar=np.linalg.norm(nr,axis=1); nr/=ar[:,None]+1e-15; e=.03
                k=(nr[:,2]*side>.3)&(ar>1e-10)&(t.max(1)>q[::2]-e).all(1)&(t.min(1)<q[1::2]+e).all(1)
                if z.get("edge_on"): k&=(t.max(1)>T0[0]-.015).all(1)&(t.min(1)<T0[1]+.015).all(1)   # the paint right under it, not a layer deeper in the car
                if k.any(): U.append((v,acce(p["attributes"]["NORMAL"]).astype(float),f[k],w,ar[k],nr[k],mesh,m,p,np.flatnonzero(k)))
        T=np.concatenate(T) if T else np.zeros((0,3,3))
        if not len(T): continue
        if own: nr=np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]); nr*=np.sign(nr[:,2:]*side); nn=nr.sum(0)
        else: assert U,("no paint under",z["name"]); nn=sum((u[4][:,None]*u[5]).sum(0) for u in U); nn[0]*=abs(T[...,0].mean())>.05   # a logo in the middle: straight
        nn/=np.linalg.norm(nn); right=np.cross([0,1.,0],nn); right/=np.linalg.norm(right); B=np.stack([right,np.cross(nn,right)],1); mat=zone_mat("edge_"+z["name"][-1]); n=0
        c=T.reshape(-1,3)@B; lo2=c.min(0)-width-.004; size=c.max(0)+width+.004-lo2; W2,H2=[int(np.ceil(a/px)) for a in size]; im=Image.new("L",(W2*2,H2*2)); D=ImageDraw.Draw(im)
        for t in (T@B-lo2)/px*2: D.polygon([(a[0]-.5,a[1]-.5) for a in t],fill=255)
        shape=np.asarray(im).reshape(H2,2,W2,2).mean((1,3))/255.
        if z.get("recess"):   # floor and walls of the recess: from under the logo outward until the paint folds back out over its rim
            for v,no,f,w,ar,nr,mesh,m,p,ix in U:
                _,wl=np.unique(np.round(w,5),axis=0,return_inverse=True); ed={}; c3=w[f].mean(1); c2=((c3@B-lo2)/px).astype(int); on_=(c2>=0).all(1)&(c2<[W2,H2]).all(1); seed=[j for j in np.flatnonzero(on_) if shape[c2[j,1],c2[j,0]]>.5]
                for j,t in enumerate(wl.ravel()[f]):
                    for a_,b_ in ((0,1),(1,2),(2,0)): ed.setdefault(frozenset((t[a_],t[b_])),[]).append(j)
                got=set(seed); todo=list(seed); near={}
                for js in ed.values():
                    for j in js: near.setdefault(j,[]).extend(k for k in js if k!=j)
                while todo:
                    j=todo.pop()
                    for k in near.get(j,[]):
                        if k in got or (nr[j]@nr[k]<np.cos(np.radians(12)) and nr[j]@(c3[k]-c3[j])<0): continue   # folds away outward: the rim
                        got.add(k); todo.append(k)
                got=np.array(sorted(got)); r_=np.ptp(w[f[got]].reshape(-1,3)@B,axis=0) if len(got) else size*9; assert (r_<size+.01).all(),("recess has no rim",z["name"],r_)
                a=acce(p["indices"]).reshape(-1,3); k=np.zeros(len(a),bool); k[ix[got]]=True; mesh["primitives"].append(dict(p,indices=put(a[k].astype("<u4").ravel(),"SCALAR",5125,34963),material=mat)); p["indices"]=put(a[~k].astype("<u4").ravel(),"SCALAR",5125,34963); n+=int(k.sum())
            assert n,z; print("outline: the recess of",z["name"],n,"triangles"); continue
        line=[O.thin(o+.5,.25) for o in O.follow(shape) if abs(O.area(o))>40]; out=O.ring(line,width/px,3.,.25,.8*(width/px)**2); inn=O.ring(line,-.0005/px,2.,.4); _,e=O.pieces(None,out,inn); po=O.polys(e,(W2,H2))
        if own:   # a plate that follows the back of the logo
            a=T.reshape(-1,3); h=a@nn; u=a@B; A_=lambda u:np.c_[np.ones(len(u)),u-u0,(u[:,0]-u0[0])**2,(u-u0).prod(1)]; u0=u.mean(0); co=np.linalg.lstsq(A_(u),h,rcond=None)[0]; d_=h-A_(u)@co; co[0]+=d_.min()-z.get("edge_back",.0006); print("plate behind",z["name"],"the logo's face lies",(d_-d_.min()).max().round(4),"m off a smooth sheet at most")
            X,Y=np.meshgrid(np.linspace(0,1,int(size[0]/.008)+2),np.linspace(0,1,int(size[1]/.008)+2)); u=np.c_[X.ravel(),Y.ravel()]*size+lo2; w=u@B.T+(A_(u)@co)[:,None]*nn; r0,c0=X.shape; i=(np.arange(r0-1)[:,None]*c0+np.arange(c0-1)).ravel(); f=np.r_[np.c_[i,i+1,i+c0+1],np.c_[i,i+c0+1,i+c0]]; im_=np.linalg.inv(hold[1]); U=[((np.c_[w,np.ones(len(w))]@im_.T)[:,:3],np.tile(nn@hold[1][:3,:3],(len(w),1)),f,w,0,0,*hold,0,0)]
        for v,no,f,w,_,_,mesh,m,*_ in U:
            r=lay((w@B-lo2)/size*[size[0]/(W2*px),size[1]/(H2*px)],v,no,f,*po,mat,z.get("edge_lift",0. if own else s.get("edge_lift",.002)),False,True)
            if r: mesh["primitives"].append(r); n+=g["accessors"][r["indices"]]["count"]//3
        assert n,z; print("outline of",z["name"],z["node"],n,"triangles")
while len(b)%4: b.append(0)
g["buffers"][0]["byteLength"]=len(b); j=json.dumps(g,separators=(",",":")).encode(); j+=b" "*(-len(j)%4)
(car/"body.glb").write_bytes(struct.pack("<4sIIII",b"glTF",2,28+len(j)+len(b),len(j),0x4E4F534A)+j+struct.pack("<II",len(b),0x4E4942)+b)
