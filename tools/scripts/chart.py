"""Paint test chart: the example car with a board of tiles; every tile uses another paint setting.
usage: chart.py   (source tools/env.sh first). Writes cars/chart, builds the package, prints the tile list."""
import json,struct,sys,os
from pathlib import Path
import numpy as np
R=Path(__file__).resolve().parents[2]; F=R/"src/vehicle-forge"
sys.path[:0]=[str(F),str(F/"studio"),str(F/"compiler"),str(F/"research")]
KEYS=[0x6fe585fc,0x2a13d29a,0x5015ed7c,0x42725904,0x2ddf822e,0xea45bdf1,0x54d80c3f,0x68631cb6,0xba1bc026,0x80335341,0xc274c82d,0xe5194973,0x258bce24,0xb3f3793e,0x73796693,0xde85c472,0x2addb2f6,0xa4a56fb8,0xfabf9bbe,0x8f58f18c,0xcafc226f,0x9dc48778,0xe8971e4b,0x97bc55e6,0x8e0e0420,0x9d1f8d25,0x9872324c,0xbbe2b9fd,0xe4df46d5,0xfdb508cb,0x96853611,0x5a3d8325,0x32a87bf6]
SPARE=[36,239,241,244,251,232]+list(range(200,232))          # rewritten in our own copy of the table
TILES=[(f"key {k:08x}",(237,0,0),SPARE[i],38,k) for i,k in enumerate(KEYS)]
TILES+=[(f"mask {m}",m,36,38,None) for m in ((0,0,0),(0,237,0),(0,0,237),(254,254,254),(75,0,0),(254,0,0),(120,0,0))]
TILES+=[(f"part {p} stock",(0,0,0),p,38,None) for p in (35,0,1,18,46,7,11)]
TILES+=[("white map",(237,0,0),36,255,None),("white map mask0",(0,0,0),36,255,None),("white map part0 mask0",(0,0,0),0,255,None),("white map part0",(237,0,0),0,255,None)]
if len(sys.argv)>1: TILES=[(f"part {p}",(237,0,0),p,38,None) for p in range(63)]   # 'parts': which entries follow which paint slot
if len(sys.argv)>1 and sys.argv[1]=="kinds": TILES=[(f"part {p}",(237,0,0),p,38,None) for p in (0,6,7,8,9,13,14,15,16,19,20,21,22,23,25,26,27,28,29,30,31,32,35,36,37,38,40,44,46,47,48,54,82,83,89,118,136,148,150,196,199,222)]   # one tile per kind
COLS=9; WIDE,TALL,TOP=2.0,.2,2.5
if len(sys.argv)>1 and sys.argv[1]=="rest": TILES=[(f"part {p}",(237,0,0),p,38,None) for p in range(63,256)]; COLS=16; WIDE,TALL,TOP=3.2,.16,3.0
if len(sys.argv)>1 and sys.argv[1]=="masks":
    M=[(r,q,b) for r in (0,120,237) for q in (0,120,237) for b in (0,120,237)]
    TILES=[(f"mask {m} part 0",m,0,38,None) for m in M]+[(f"mask {m} part {p}",m,p,38,None) for p in (1,2,3,4,5,59,60,61,62,46,54,174,178) for m in ((0,237,0),(0,0,237),(254,0,0),(0,0,0))]+[(f"mask {m} white part 0",m,0,255,None) for m in ((237,0,0),(0,237,0),(0,0,237),(0,0,0))]
    COLS=9; WIDE,TALL,TOP=2.6,.2,3.0
if len(sys.argv)>1 and sys.argv[1]=="zones":   # plain-color paints on the part numbers of the grille and logo zones; first with, then without the paint mask
    Z=[0xa97ae068,0x24bf31d,0xcb5edf63,0xec2d2d2d,0xb3b652ea,0x68f5ca7e,0xdf5e48c3,0x4ec91249,0xf7106c32]
    TILES=[(f"zone {207+i} {k:08x} mask {m} base {c}",m,207+i,c,k) for m,c in (((237,0,0),38),((0,0,0),38),((237,0,0),255),((0,0,0),255),((0,237,0),38),((0,0,237),38)) for i,k in enumerate(Z)]
    COLS=9; WIDE,TALL,TOP=2.0,.2,2.5
if len(sys.argv)>1 and sys.argv[1]=="white":   # the same white on every usable part number: metallic ones look gray
    TILES=[(f"part {p}",(237,0,0),p,38,0xa97ae068) for p in [*range(1,208),*range(213,237)]]; COLS=16; WIDE,TALL,TOP=3.2,.16,3.0
def main():
    raw=(R/"cars/example-kestrel/kestrel.glb").read_bytes(); n=struct.unpack_from("<I",raw,12)[0]
    g=json.loads(raw[20:20+n]); b=bytearray(raw[28+n:28+n+struct.unpack_from("<I",raw,20+n)[0]])
    def acc(a,t,target,ct):
        while len(b)%4: b.append(0)
        g["bufferViews"].append(dict(buffer=0,byteOffset=len(b),byteLength=a.nbytes,target=target)); b.extend(a.tobytes())
        x=dict(bufferView=len(g["bufferViews"])-1,componentType=ct,count=len(a) if t!="SCALAR" else a.size,type=t)
        if t=="VEC3": x.update(min=a.min(0).tolist(),max=a.max(0).tolist())
        g["accessors"].append(x); return len(g["accessors"])-1
    prims=[]; w=WIDE/COLS; h=TALL
    for i,(name,mask,part,c,key) in enumerate(TILES):
        v=((c/255+.055)/1.055)**2.4 if c>10 else 0
        g["materials"].append(dict(name="carpaint t%02d"%i,doubleSided=True,pbrMetallicRoughness=dict(baseColorFactor=[v,v,v,1],metallicFactor=0,roughnessFactor=.3)))
        x0=-WIDE/2+w*(i%COLS)+.01; y0=TOP-h*(i//COLS+1)+.01; k=5
        P=np.array([[x0+(w-.02)*a/k,y0+(h-.02)*c2/k,.8] for c2 in range(k+1) for a in range(k+1)],"<f4")
        N=np.tile(np.array([[0,0,1]],"<f4"),(len(P),1)); U=np.array([[a/k,c2/k] for c2 in range(k+1) for a in range(k+1)],"<f4")
        I=np.array([[r*(k+1)+a,r*(k+1)+a+1,(r+1)*(k+1)+a+1,r*(k+1)+a,(r+1)*(k+1)+a+1,(r+1)*(k+1)+a] for r in range(k) for a in range(k)],"<u2").ravel()
        prims.append(dict(attributes=dict(POSITION=acc(P,"VEC3",34962,5126),NORMAL=acc(N,"VEC3",34962,5126),TEXCOORD_0=acc(U,"VEC2",34962,5126)),indices=acc(I,"SCALAR",34963,5123),material=len(g["materials"])-1))
    g["meshes"].append(dict(name="chart",primitives=prims)); g["nodes"].append(dict(name="chart",mesh=len(g["meshes"])-1)); g["scenes"][g.get("scene",0)]["nodes"].append(len(g["nodes"])-1)
    while len(b)%4: b.append(0)
    g["buffers"][0]["byteLength"]=len(b); j=json.dumps(g).encode(); j+=b" "*(-len(j)%4); C=R/"cars/chart"
    (C/"body.glb").write_bytes(struct.pack("<4sIIII",b"glTF",2,28+len(j)+len(b),len(j),0x4E4F534A)+j+struct.pack("<II",len(b),0x4E4942)+b)
    p=json.loads((R/"cars/example-kestrel/kestrel.vehicle").read_text(encoding="utf-8-sig"))
    p.update(source="body.glb",model="rcb_chart",name="Paint chart"); p["config"].update(wheel_source="native")
    (C/"body.vehicle").write_text(json.dumps(p,indent=1),encoding="utf-8")
    (C/"tiles.txt").write_text("\n".join(f"row {i//COLS+1} col {i%COLS+1}: {t[0]}" for i,t in enumerate(TILES)))
    import automotive,vehicle_paint
    def chosen(rows):
        s=[i for i,r in enumerate(rows) if r["name"].startswith("carpaint t")]; assert len(s)==len(TILES),len(s)
        return dict(profile="graphite_1_0_2_1",material_count=len(rows),material_indices=s,linear_rgb=rows[s[0]]["linear"][:3])
    automotive.graphite_profile=chosen; automotive.relative_parts=lambda rows:{}
    orig=vehicle_paint.paint_attributes; real=bytes
    def attrs(sec,gfx,count,slots):   # write the tile's own mask next to its part
        order=sorted(slots); out=gfx
        for i,s in enumerate(order):
            _,mask,part,_,_=TILES[i]
            vehicle_paint.bytes=lambda v,m=mask: real((*m,v[3])) if isinstance(v,tuple) and len(v)==4 else real(v)
            out=orig(sec,out,count,{s:part})
        vehicle_paint.bytes=real; return out
    vehicle_paint.paint_attributes=attrs
    def info(data):
        from late_vehicle_package import directory,system
        o=bytearray(data); at=16+system(directory(data[16:])[7][2])
        for _,_,part,_,key in TILES:
            if key is not None: struct.pack_into("<I",o,at+12*part,key)
        return real(o)
    vehicle_paint.paint_info=info
    import project,build_events
    from vehicle_runtime import library
    build_events.on_stage=lambda n:print("@@",n,flush=True)
    os.chdir(C); q=project.load(C/"body.vehicle"); q["source"]=str(C/"body.glb"); project.validate_with_output(q)
    out=project.compile_project(q); library.check_build(out); print("PACKAGE",out)
main()
