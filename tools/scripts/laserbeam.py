"""laserbeam.py <folder of a car> <output folder>: a copy of body.glb and body.vehicle with the two short tubes of the "Laser Eye" (plugin/laser.hpp).
laserbeam.py line <built package folder>: its "laser" line for plugin/modded_bodies.txt.
Each beam is eight thin tubes inside each other, the widest LONG m long and WIDE m thick (soft edges: a bright core, faint outside; its picture makes it weaker toward the ground). It starts exactly at a joint that the Phoenix does not need (under the hood), points ahead and hangs 100 % on that joint. Run it last, after everything else
that changes the body. The cars themselves are not touched: the output folder must be another one."""
import sys,json,struct,math,os
from pathlib import Path
import numpy as np
P=Path(__file__).resolve().parents[2]; F=P/"src/vehicle-forge"; sys.path[:0]=[str(F),str(F/"studio"),str(F/"compiler"),str(F/"research")]
JOINT={"laser_left":("deform_skinbone_002",46,"~zl"),"laser_right":("deform_skinbone_003",47,"~zr")}; LONG,WIDE,SIDES=.05,.06,12
SHELLS=(.10,.19,.29,.40,.52,.66,.82,1.); COVER,CORE,END=.62,.40,.16   # radii of the tubes; how much the middle hides of what is behind it; half width of the core; what is left of the light at the far end
def line(folder):
    f=Path(folder); f=f/"package.json"; f=f if f.is_file() else Path(folder)/"native/package.json"; d=json.loads(f.read_text(encoding="utf-8")); rows=d["materials"]; at=[]
    for name,joint,end in JOINT.values():
        k=[i for i,r in enumerate(rows) if r["name"].endswith(end)]
        if len(k)!=1: return ""                       # built without the tubes
        if rows[k[0]]["shader"]!="5a693bbe": raise SystemExit("the tube did not become a lamp material")
        at.append(k[0])
    return f"laser|{d['modelHash']}|{len(rows)}|{at[0]}|{at[1]}|{JOINT['laser_left'][1]}|{JOINT['laser_right'][1]}|{LONG:g}|{WIDE:g}"
def pictures():
    """two PNG files, one column for each tube, from the lamp (top) to the ground: how solid it is, and how much it shines. The game shows solid * shine, so each takes the root of the fade"""
    from PIL import Image
    from io import BytesIO
    n,h=len(SHELLS),64; light=lambda d:.93*math.exp(-(d/CORE)**2)+.07*max(0,1-d); edge=[0,*[(p+q)/2 for p,q in zip(SHELLS,SHELLS[1:])],1.]; part=[light(edge[i])-light(edge[i+1]) for i in range(n)]
    fade=np.array([math.sqrt(END+(1-END)*(1-i/(h-1))**1.5) for i in range(h)]); solid=np.clip(np.round(255*COVER*np.outer(fade,part)/sum(part)),1,255).astype("u1"); shine=np.round(255*np.where(fade<=.0031308,12.92*fade,1.055*fade**(1/2.4)-.055)).astype("u1")
    A=np.zeros((h,n*8,4),"u1"); A[...,3]=np.repeat(solid,8,1); E=np.repeat(np.repeat(shine[:,None,None],n*8,1),3,2); out=[]
    for x in (A,E): q=BytesIO(); Image.fromarray(x).save(q,"PNG"); out.append(q.getvalue())
    return out
def tube():
    """along +y of the finished car, from its start, open at both ends, the inner ones first; points, normals, uv (u: which tube, v: the way from the lamp), triangles"""
    X,N,U,T=[],[],[],[]; ring=[(math.cos(2*math.pi*i/SIDES),math.sin(2*math.pi*i/SIDES)) for i in range(SIDES+1)]; n=SIDES+1
    for k,part in enumerate(SHELLS):
        m=len(X)
        for y in (0,LONG):
            for c,s in ring: X.append((c*part*WIDE/2,y,s*part*WIDE/2)); N.append((c,0,s)); U.append(((k+.5)/len(SHELLS),y/LONG))
        for i in range(SIDES): T+=[(m+i,m+i+1,m+n+i),(m+i+1,m+n+i+1,m+n+i)]
    X,N,U,T=np.array(X,float),np.array(N,float),np.array(U,float),np.array(T)
    a,b,c=(X[T[:,k]] for k in range(3)); flip=(np.cross(b-a,c-a)*N[T[:,0]]).sum(1)<0; T[flip]=T[flip][:,[0,2,1]]; return X,N,U,T
def add(car,out):
    from complex_drawable import scene_instances
    from glb_geometry import read_geometry_source   # gives parts of the same name a number, as the builder does
    from reference_data import reference
    car,out=Path(car).resolve(),Path(out).resolve(); assert out!=car and out.parent.name!="cars"; out.mkdir(parents=True,exist_ok=True)
    doc=json.loads((car/"body.vehicle").read_text(encoding="utf-8-sig")); cfg=doc["config"]; b=(car/doc["source"]).read_bytes(); n=struct.unpack_from("<I",b,12)[0]; g=json.loads(b[20:20+n]); B=bytearray(b[28+n:28+n+struct.unpack_from("<I",b,20+n)[0]])
    if any(x.get("name")=="laser_left" for x in g["nodes"]): raise SystemExit("already in")
    ref=reference("phoenix_hi.zft")[1]; sk={x["name"]:x for x in ref["drawable"]["skeleton"]}; put=np.asarray(scene_instances(read_geometry_source(car/doc["source"])[0],cfg,ref,placement_only=True),float); back=np.linalg.inv(put)
    x,y,z,w=cfg["orientation"]; turn=np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]]).T
    def store(a,kind,target):
        while len(B)%4: B.append(0)
        a=np.asarray(a,"<u2" if kind=="SCALAR" else "<f4"); g["bufferViews"].append(dict(buffer=0,byteOffset=len(B),byteLength=a.nbytes,target=target)); B.extend(a.tobytes())
        q=dict(bufferView=len(g["bufferViews"])-1,componentType=5123 if kind=="SCALAR" else 5126,count=a.size if kind=="SCALAR" else len(a),type=kind)
        if kind=="VEC3": q.update(min=a.min(0).tolist(),max=a.max(0).tolist())
        g["accessors"].append(q); return len(g["accessors"])-1
    look=[]
    for png in pictures():
        while len(B)%4: B.append(0)
        g["bufferViews"].append(dict(buffer=0,byteOffset=len(B),byteLength=len(png))); B.extend(png); g.setdefault("images",[]).append(dict(bufferView=len(g["bufferViews"])-1,mimeType="image/png")); g.setdefault("textures",[]).append(dict(source=len(g["images"])-1)); look.append(dict(index=len(g["textures"])-1))
    X,N,U,T=tube(); moving=cfg.setdefault("moving_parts",{}); used={e["joint"] for e in moving.get("extra",{}).values()}
    for role,(joint,number,end) in JOINT.items():
        assert sk[joint]["index"]==number and joint not in used
        q=X+np.array(sk[joint]["pivot"]); q=np.c_[q[:,0],q[:,2],-q[:,1],np.ones(len(q))]@back.T; q=q[:,:3]@turn.T          # the game's axes -> the file's
        m=np.c_[N[:,0],N[:,2],-N[:,1]]@put[:3,:3]; m=m/np.linalg.norm(m,axis=1,keepdims=True)@turn.T; t=T if np.linalg.det(put[:3,:3])>0 else T[:,[0,2,1]]
        g["materials"].append(dict(name=f"laser decor {end}",pbrMetallicRoughness=dict(baseColorFactor=[1.,1.,1.,1.],baseColorTexture=look[0],metallicFactor=0.,roughnessFactor=1.),emissiveFactor=[1.,1.,1.],emissiveTexture=look[1],extensions=dict(KHR_materials_emissive_strength=dict(emissiveStrength=.001))))   # "decor": no lamp for the search of lamps; .001: dark until the plugin lights it
        prim=dict(attributes=dict(POSITION=store(q,"VEC3",34962),NORMAL=store(m,"VEC3",34962),TEXCOORD_0=store(U,"VEC2",34962)),indices=store(t.reshape(-1),"SCALAR",34963),material=len(g["materials"])-1,mode=4)
        g["meshes"].append(dict(name=role,primitives=[prim])); g["nodes"].append(dict(name=role,mesh=len(g["meshes"])-1)); g["scenes"][g.get("scene",0)]["nodes"].append(len(g["nodes"])-1)
        moving.setdefault("extra",{})[role]=dict(nodes=[role],joint=joint,hinge=[round(v,4) for v in sk[joint]["pivot"]],axis=[0.,0.,1.],angle=0.,slide=[0.,0.,0.])
    if "KHR_materials_emissive_strength" not in g.setdefault("extensionsUsed",[]): g["extensionsUsed"].append("KHR_materials_emissive_strength")
    while len(B)%4: B.append(0)
    g["buffers"][0]["byteLength"]=len(B); s=json.dumps(g,separators=(",",":")).encode(); s+=b" "*(-len(s)%4)
    (out/"body.glb").write_bytes(struct.pack("<4sII",b"glTF",2,28+len(s)+len(B))+struct.pack("<I4s",len(s),b"JSON")+s+struct.pack("<I4s",len(B),b"BIN\0")+B)
    r=doc["config"].get("rims"); r and (out/r["file"]).write_bytes((car/r["file"]).read_bytes())      # the model's own rims go along
    doc["source"]="body.glb"; doc["model"]=os.environ.get("LASER_MODEL",doc["model"]); (out/"body.vehicle").write_text(json.dumps(doc,indent=1),encoding="utf-8"); (car/"settings.json").is_file() and (out/"settings.json").write_bytes((car/"settings.json").read_bytes()); print("written:",out,len(g["materials"]),"materials")
if __name__=="__main__": print(line(sys.argv[2]) or "no tubes in this package") if sys.argv[1]=="line" else add(sys.argv[1],sys.argv[2])
