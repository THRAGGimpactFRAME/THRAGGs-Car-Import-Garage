"""insideglass.py: seats, dashboard and trim that take a color, and windows that take a tint. Used by forge.py compile; changes no body.glb.
Needs the material names of lightglass.py (~is ~id ~it ~wf ~wr ~lf ~lt); a car without them is built as before.
  Look only: insideglass.py <body.glb>...   prints which materials take the color and what stays as it is.
Inside: the material moves to the paint shader with a part number of its own (PARTS). The shader multiplies the color of that part with the blue channel of
  picture cc155f4b, so a gray copy of the material's picture goes there: folds and seams stay, the color comes from the car's color list.
  Every row in package.json gets "inside": {"part", "color"}: color = what the part must have to look like the model (sRGB hex). The table of the car starts with
  the nearest plain paint of the game; the plugin sets the exact color with set_part(part, color).
Glass: darkness of a pane = coverage x value of its slot. The slot is the 4th byte of point channel 13. Coverage = picture alpha x point alpha (channel 1) / .2,
  limited to 1; above .3 the pane turns opaque, so the product must stay between .2 and .3 (LOOK).
  Channel 12, 3rd byte: 0 = the material's own pictures, anything else = its second set (1ab4ab97, 49b14848, ...). Only the Phoenix's rear window has it: heater wires,
  about .2 alpha. Our points had fe there, so all panes showed those wires (thick, our coordinates are 11x smaller) and never their own picture. Now ffff0000."""
import os,sys,io,json,struct
from pathlib import Path
import numpy as np
from PIL import Image
PARTS=dict(id=181,**{"is":182},it=188); SECOND=183         # second color of two-colored seats: a part of its own, Seat Color sets both
#                       # free in the Phoenix and in ZONES; same surface as its own inside parts 44, 45 and 177
ZONE={"is":"in_seat","id":"in_dash","it":"in_trim"}
SLOTS=dict(wf=1,wr=2,lf=4,lt=5); OTHER=7                     # the game's own numbers: windscreen 0, front doors 1, rear 2, head lamps 4, tail lamps 5; OTHER: mirrors and the like, no tint
LOOK=dict(point=56,picture=255)                              # alpha of the glass points and of the glass picture: 56/255 x 1 = .22
NEAR=17.                                                     # Lab distance to the color of the zone; what is further away (white seams, red belts, wood) stays as it is
lin=lambda x:np.where(np.asarray(x)<=.04045,np.asarray(x)/12.92,((np.asarray(x)+.055)/1.055)**2.4)
srgb=lambda x:np.where(np.asarray(x)<=.0031308,np.asarray(x)*12.92,1.055*np.clip(x,0,None)**(1/2.4)-.055)
LUM=np.array([.2126,.7152,.0722])
def lab(c):
    q=(np.atleast_2d(c)@np.array([[.4124,.3576,.1805],[.2126,.7152,.0722],[.0193,.1192,.9505]]).T)/[.9505,1,1.089]; f=np.where(q>.008856,np.cbrt(q),7.787*q+16/116)
    return np.stack([116*f[:,1]-16,500*(f[:,0]-f[:,1]),200*(f[:,1]-f[:,2])],1)
def tag(name):
    t=name.rsplit(" ~",1); return t[1] if len(t)==2 else ""

def plan(glb):
    """{material number: dict(name, zone, part, color, mean, scale)} of the inside materials that take the color of their zone, and a text per zone"""
    sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"tools/scripts")); import lightglass
    c=lightglass.Car(str(glb)); D={}
    for mi,m in enumerate(c.j["meshes"]):
        if mi not in c.where: continue
        for p in m["primitives"]:
            i=p.get("material"); t=tag(c.M[i].get("name","")) if i is not None else ""
            if t[:2] not in ZONE or len(t)!=8: continue
            v=c.raw(p["attributes"]["POSITION"]).astype(float)@c.where[mi][:3,:3].T; ix=(c.raw(p["indices"]) if "indices" in p else np.arange(len(v))).reshape(-1,3).astype(np.int64); q=v[ix]
            a=np.linalg.norm(np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0]),axis=1)/2; b=c.M[i].get("pbrMetallicRoughness",{}); f=np.array(b.get("baseColorFactor",[1]*4)[:3],float); ref=b.get("baseColorTexture"); key=f"TEXCOORD_{(ref or {}).get('texCoord',0)}"
            if ref and key in p["attributes"]:
                im=c.picture(ref); u=c.raw(p["attributes"][key]).astype(float)[ix]; u=np.concatenate([u.mean(1),*(u[:,k]*.6+u[:,(k+1)%3]*.2+u[:,(k+2)%3]*.2 for k in range(3))])%1
                s=lin(im[(u[:,1]*im.shape[0]).astype(int)%im.shape[0],(u[:,0]*im.shape[1]).astype(int)%im.shape[1]]/255.)*f; w=np.tile(a,4)/4
            else: s=np.tile(f,(len(a),1)); w=a
            D.setdefault(i,[]).append((s,w))
    R={}
    for i,L in D.items():
        s=np.concatenate([x[0] for x in L]); w=np.concatenate([x[1] for x in L])+1e-12; m=(s*w[:,None]).sum(0)/w.sum(); l=lab(s); hue=float((np.linalg.norm(l[:,1:]-lab(m)[0,1:],axis=1)*w).sum()/w.sum())
        y=s@LUM; o=np.argsort(y); top=float(y[o][min(len(o)-1,np.searchsorted(np.cumsum(w[o]),.95*w.sum()))]); R[i]=dict(mean=m,area=float(w.sum()),hue=hue,top=top/max(float(m@LUM),1e-4))
    out={}; text=[]
    for t,zone in ZONE.items():
        N=[i for i in R if tag(c.M[i]["name"])[:2]==t]; one=[i for i in N if R[i]["hue"]<14]             # a picture with several colors in it can't become one color
        hand=[i for i in N if " launcher inside " in c.M[i]["name"]]; one=[*one,*(i for i in hand if i not in one)]      # picked by hand: takes the color whatever it looks like
        if not one: text.append(f"{zone}: nothing"); continue
        Q=lab(np.array([R[i]["mean"] for i in one])); A=np.array([R[i]["area"] for i in one]); d=np.linalg.norm(Q[:,None]-Q[None],axis=2); k=int(((d<=NEAR)*A).sum(1).argmax()); mine=[x for x,e in zip(one,d[k]) if e<=NEAR or x in hand]
        a=np.array([R[i]["area"] for i in mine]); base=(np.array([R[i]["mean"] for i in mine])*a[:,None]).sum(0)/a.sum(); yb=max(float(base@LUM),1e-4)
        r={i:float(np.clip(R[i]["mean"]@LUM/yb,.75,1.25)) for i in mine}; h=max(1.,*(min(R[i]["top"],1.5)*r[i] for i in mine if R[i]["area"]>.02*a.sum())); h=min(h,max(1.,1/max(base.max(),1e-6)))     # room for the bright spots of the pictures
        color="%02x%02x%02x"%tuple(int(round(x*255)) for x in srgb(np.clip(base*h,0,1)))
        for i in mine: out[i]=dict(name=c.M[i]["name"],zone=zone,part=PARTS[t],color=color,mean=float(R[i]["mean"]@LUM),scale=r[i]/h)
        if t=="is":
            rest=[i for i in N if i not in out and R[i]["hue"]<20]; two=sum(R[i]["area"] for i in rest)
            if two>.03*sum(R[i]["area"] for i in N):
                k=max(rest,key=lambda i:R[i]["area"]); base2=R[k]["mean"]; near=[i for i in rest if np.linalg.norm(lab(R[i]["mean"])[0]-lab(base2)[0])<=2*NEAR]; w=np.array([R[i]["area"] for i in near]); base2=(np.array([R[i]["mean"] for i in near])*w[:,None]).sum(0)/w.sum(); y2=max(float(base2@LUM),1e-4)
                r2={i:float(np.clip(R[i]["mean"]@LUM/y2,.6,1.4)) for i in near}; h2=max(1.,*(min(R[i]["top"],1.5)*r2[i] for i in near)); h2=min(h2,max(1.,1/max(base2.max(),1e-6))); color2="%02x%02x%02x"%tuple(int(round(x*255)) for x in srgb(np.clip(base2*h2,0,1)))
                for i in near: out[i]=dict(name=c.M[i]["name"],zone="in_seat2",part=SECOND,color=color2,mean=float(R[i]["mean"]@LUM),scale=r2[i]/h2)
                text.append(f"in_seat2: part {SECOND}, color {color2}, {len(near)} materials, {100*w.sum()/sum(R[i]['area'] for i in N):.0f} % of the seats")
        al=sum(R[i]["area"] for i in N); text.append(f"{zone}: part {PARTS[t]}, color {color}, {len(mine)} of {len(N)} materials, {100*a.sum()/al:.0f} % of the surface")
    return out,text

def gray(data,mean,scale):
    """the picture for channel cc155f4b: blue = brightness of the picture, 1 = the color of the part itself; red and green = middle of the surface's range"""
    with Image.open(io.BytesIO(data)) as im: a=np.asarray(im.convert("RGB"),float)/255
    y=lin(a)@LUM; b=np.clip(y/mean*scale if mean>=5e-4 else np.full_like(y,scale),0,1); o=np.full((*y.shape,3),188,np.uint8); o[...,2]=np.round(srgb(b)*255)
    f=io.BytesIO(); Image.fromarray(o).save(f,"PNG"); return f.getvalue()
def full(data):
    """glass picture with one coverage everywhere"""
    with Image.open(io.BytesIO(data)) as im:
        f=io.BytesIO(); im=im.convert("RGB")
        if LOOK["picture"]<255: im.putalpha(LOOK["picture"])
        im.save(f,"PNG"); return f.getvalue()

class Watch(list):                                           # the list of materials; remembers which one the compiler works on
    now=-1
    def __iter__(self):
        for self.now,m in enumerate(list.__iter__(self)): yield m
        self.now=-1

def ptr(b,o):
    v=struct.unpack_from("<Q",b,o)[0]-0x50000000
    if not 0<=v<len(b): raise ValueError("invalid pointer")
    return v
def shaders(b,count):
    g=ptr(b,ptr(b,24)+16); n=struct.unpack_from("<H",b,g+24)[0]; t=ptr(b,g+16); return n-count,[ptr(b,t+8*i) for i in range(n)]
def place(b,q,key):
    """where a shader keeps the link to its picture <key>"""
    h=ptr(b,q+32); s=[struct.unpack_from("<I",b,h+12+8*j)[0]>>2 for j in range(b[h+4]) if struct.unpack_from("<I",b,h+8+8*j)[0]==key]
    if len(s)!=1 or s[0]>=b[h+1]: raise ValueError("picture %08x not found"%key)
    return ptr(b,q+16)+8*s[0]

def channel(out,at,size,points,k):
    """view of byte channel k of a part's points: points x step, the first 4 bytes are the value"""
    word,=struct.unpack_from("<I",out,at+4*k); step=word>>3&60; o=(word>>7)&~3
    if not word or word&15!=6 or step<4 or o<128 or o+step*points>size: raise ValueError(f"unknown layout of point channel {k}")
    return np.frombuffer(out,np.uint8,step*points,at+o).reshape(points,step)

def glass_slots(section,graphics,count,names,say=print,point=None):
    """writes the tint slot and the coverage of every glass part, all detail levels of one file. point(tag) -> alpha of the points; default LOOK"""
    tags=[tag(n) for n in names]; ours=any(t in SLOTS for t in tags)
    if not ours: return graphics
    b=section; out=bytearray(graphics); base,S=shaders(b,count); draw=ptr(b,24); done={}
    for lod in range(4):
        f=draw+80+8*lod
        if not struct.unpack_from("<Q",b,f)[0]: continue
        m=ptr(b,ptr(b,ptr(b,f))); n=struct.unpack_from("<H",b,m+16)[0]; there=struct.unpack_from(f"<{n}H",b,ptr(b,m+32))
        for i,s in enumerate(there):
            if s<base or struct.unpack_from("<I",b,S[s])[0]!=0xfa9cc069 or tags[s-base][:1]=="s": continue
            slot=SLOTS.get(tags[s-base],OTHER); vb=ptr(b,ptr(b,ptr(b,m+8)+8*i)+8); at=struct.unpack_from("<Q",b,vb+24)[0]-0x60000000; size=4*struct.unpack_from("<I",b,vb+8)[0]; points=struct.unpack_from("<Q",b,ptr(b,vb+64)+312)[0]>>10
            if not 0<=at<at+size<=len(out): raise ValueError("bad glass buffer")
            a=channel(out,at,size,points,1); a[:,1:3]=255; a[:,3]=LOOK["point"] if point is None else point(tags[s-base]); a=channel(out,at,size,points,12); a[:,:4]=(255,255,0,0); del a
            word,=struct.unpack_from("<I",out,at+52); own=88//2<<8|6
            if word==own: out[at+88:at+92]=bytes((0,0,0,slot))   # a package that went through here before
            elif not word:                                     # no such channel: the shader would read the first bytes of the buffer. One fixed value in the unused end of the header, step 0
                if any(out[at+80:at+92]): raise ValueError("header of a glass part is in use")
                struct.pack_into("<I",out,at+52,own); out[at+88:at+92]=bytes((0,0,0,slot))
            else:
                a=channel(out,at,size,points,13); a[:,3]=slot; del a
            done[slot]=done.get(slot,0)+1
    say(f"glass parts per tint slot: {dict(sorted(done.items()))}"); return bytes(out)

DRY=(0,128,128)     # second color of the points inside the game's own cars: first channel = how much rain and dirt gets there (0 inside, 30 to 250 outside)
class Shelter:
    """keeps the rain off what nobody sees from outside the closed car"""
    def __init__(s,source): s.source=Path(source); s.wet=None
    def look(s):
        import outside,refit
        B=refit.Body(s.source); P=refit.Place(B,json.loads((s.source.parent/"body.vehicle").read_text(encoding="utf-8-sig"))["config"],s.source); S=outside.parts(B); A=P.M@P.O; D={}; s.near=refit.Near
        for x in B.P:
            if id(x) not in S: D.setdefault(x["p"]["material"],[]).append(None); continue          # badges, grilles: as they were
            k=outside.shows(x["t"],*S[id(x)][:2]); q=x["t"][k].reshape(-1,3)@A[:3,:3].T+A[:3,3]; D.setdefault(x["p"]["material"],[]).append(np.stack([q[:,0],-q[:,2],q[:,1]],1))
        s.wet={m:None if any(x is None for x in L) else np.unique(np.round(np.concatenate(L),3),axis=0) for m,L in D.items()}
    def apply(s,section,graphics,count,names,inside,say):
        from position_buffer import decode_positions
        if s.wet is None: s.look()
        b=section; out=bytearray(graphics); base,S=shaders(b,count); draw=ptr(b,24); n=[0,0,0]
        for lod in range(4):
            f=draw+80+8*lod
            if not struct.unpack_from("<Q",b,f)[0]: continue
            m=ptr(b,ptr(b,ptr(b,f))); k=struct.unpack_from("<H",b,m+16)[0]; there=struct.unpack_from(f"<{k}H",b,ptr(b,m+32))
            for i,h in enumerate(there):
                j=h-base
                if j<0 or j>=len(names) or names[j].startswith("carpaint") or struct.unpack_from("<I",b,S[h])[0] not in (0x412da645,0x4aa38282): continue
                vb=ptr(b,ptr(b,ptr(b,m+8)+8*i)+8); at=struct.unpack_from("<Q",b,vb+24)[0]-0x60000000; size=4*struct.unpack_from("<I",b,vb+8)[0]; points=struct.unpack_from("<Q",b,ptr(b,vb+64)+312)[0]>>10
                try: a=channel(out,at,size,points,12)
                except ValueError: n[2]+=1; continue
                if a.shape[0]!=points or a.shape[1]!=4: n[2]+=1; continue
                free=np.ones(points,bool); w=s.wet.get(j)
                if j not in inside:
                    if j not in s.wet or w is None: continue
                    if len(w): free=np.array([not x for x in s.near(w,.02)(decode_positions(bytes(out[at:at+size]),0,size,points))],bool)
                a[free,:3]=DRY; n[0]+=int(free.sum()); n[1]+=points; del a
        say(f"dry inside: {n[0]} of {n[1]} points"+(f", {n[2]} parts without that channel" if n[2] else "")); return bytes(out)

def weave(source):
    """paint materials that show a surface (launcher/partcolordata.py): their gray picture darkens the paint -> {material: what gray() needs}"""
    import json,re,struct
    d=Path(source).read_bytes(); M=json.loads(d[20:20+struct.unpack_from("<I",d,12)[0]]).get("materials",[])
    return {i:dict(name=m["name"],mean=1.,scale=1.) for i,m in enumerate(M) if re.match(r"carpaint zone x\d+ weave\d",m.get("name",""))}

def install(source,say=print):
    """hooks for one compile. Returns (extra, finish): extra(rows) -> {material: part} for forge's part numbers, finish(section, graphics, count) after the paint."""
    import native_materials,vehicle_paint
    shelter=Shelter(source); want,text=plan(source); both={**weave(source),**want}; [say("inside  "+t) for t in text]; names=[]; C=native_materials.MaterialCompiler; old_compile,old_texture,old_bind=C.compile,C.texture,vehicle_paint.bind_vehicle_paint
    def compile_(self,appearance,root,white_leds=()):
        a=dict(appearance); self.watch=a["materials"]=Watch(appearance["materials"]); a["automotive"]=appearance.get("automotive") or __import__("automotive").plan(appearance); self.last=(-1,b"")
        any_=any(tag(m.get("name","")) in SLOTS for m in list.__iter__(self.watch))
        self.glass={i for i,(m,r) in enumerate(zip(list(list.__iter__(self.watch)),a["automotive"])) if any_ and r["shader"]=="fa9cc069" and tag(m["name"])[:1]!="s"}
        try: return old_compile(self,a,root,white_leds)
        finally: self.watch=None
    def texture(self,data,linear,two_channels=False,limit=0):
        w=getattr(self,"watch",None); i=w.now if w is not None else -1
        if i>=0 and not linear and not two_channels:
            if i in self.glass and self.last[0]!=i: data=full(data)
            self.last=(i,data)
        x=both.get(i)
        if two_channels and x and self.last[0]==i:           # the roughness picture has no place in the paint shader: its link carries the gray picture to bind()
            if list.__getitem__(w,i)["name"]!=x["name"]: raise ValueError("materials moved: "+x["name"])
            return old_texture(self,gray(self.last[1],x["mean"],x["scale"]),False,False,limit)
        return old_texture(self,data,linear,two_channels,limit)
    def bind(section,count,slots,accents=()):
        base,S=shaders(section,count); far=base==3; mine={} if far else {i:struct.unpack_from("<Q",section,place(section,S[base+i],0xc6f46e79))[0] for i in both}
        out=bytearray(old_bind(section,count,{i:p for i,p in slots.items() if not (far and i in want)} if isinstance(slots,dict) else slots,accents)); _,S=shaders(out,count)
        for i,link in mine.items(): struct.pack_into("<Q",out,place(out,S[base+i],0xcc155f4b),link)
        return bytes(out)
    C.compile,C.texture,vehicle_paint.bind_vehicle_paint=compile_,texture,bind
    def extra(rows):
        names[:]=[r["name"] for r in rows]
        for i,x in want.items():
            if rows[i]["name"]!=x["name"]: raise ValueError("materials moved: "+x["name"])
            rows[i]["role"]="paint"; rows[i]["inside"]=dict(part=x["part"],color=x["color"])
        return {i:x["part"] for i,x in want.items()}
    def finish(section,graphics,count):
        out=glass_slots(section,graphics,count,names,say)
        if os.environ.get("RCB_DRY","1")=="0": return out
        try: return shelter.apply(section,out,count,names,want,say)
        except Exception as e: say(f"Warning: the inside gets wet in the rain ({type(e).__name__}: {e})"); return out
    return want,extra,finish

if __name__=="__main__":
    for p in sys.argv[1:]:
        want,text=plan(p); print(p); [print("  ",t) for t in text]
