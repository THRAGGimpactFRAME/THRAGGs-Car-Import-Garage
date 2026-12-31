"""patchglass.py <package>... [name=<ending>] [all=<point>,<picture>] [wf=..] [wr=..] [lf=..] [lt=..] [other=..]
Other coverage for the glass of a finished package, without a compile (seconds, about 300 MB). The package stays as it is: the result is a new folder beside it,
<folder>-<ending> (an existing one is not touched, a number is added). Last line: PACKAGE <new folder>\\native, ready for forge.py install.
<package> = Builds\\<x> or its native folder. point = alpha of the points, 0-255. picture = own (leave it) or a number like s20 s35 s50 s65 s75 s85 s90 s95 s98:
the plain dark picture of that shade layer (alpha 20 to 98 %), which is in every package that lightglass.py prepared.
point x picture must give .2 to .3: less lets light through, more turns opaque (black even without a tint). Default all=56,own (= LOOK in insideglass.py). Parts: wf windscreen and front doors, wr rear, lf head lamps, lt tail lamps, other = all other glass (mirrors, no tag).
Example, one value per part to compare in one start: patchglass.py <x> name=board wf=56,own wr=255,s20 lf=70,own lt=51,own"""
import sys,json,struct,hashlib,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(Path(__file__).resolve().parent),*(str(ROOT/"src/vehicle-forge"/x) for x in ("","studio","compiler","research"))]
import insideglass as G
PARTS=(*G.SLOTS,"other"); say=lambda m:print(m,flush=True)

def patch(data,names,look):
    """one .zft file with new glass"""
    if data[:4]!=b"RSC8": raise ValueError("not a model file")
    vs,=struct.unpack_from("<I",data,8); n=16+(vs&~15); head,sec,gfx=data[:16],bytearray(data[16:n]),data[n:]; part=lambda t:t if t in G.SLOTS else "other"
    gfx=G.glass_slots(bytes(sec),gfx,len(names),names,say,lambda t:look[part(t)][0]); base,S=G.shaders(sec,len(names)); K=0xc8e8c282
    shade={}
    for i,x in enumerate(names):
        t=G.tag(x)
        if t[:1]=="s" and t[1:].isdigit(): shade[t]=struct.unpack_from("<Q",sec,G.place(sec,S[base+i],K))[0]
    for i,x in enumerate(names):
        t=G.tag(x); q=S[base+i]
        if struct.unpack_from("<I",sec,q)[0]!=0xfa9cc069 or t[:1]=="s": continue
        pic=look[part(t)][1]
        if pic=="own": continue
        if pic not in shade: raise SystemExit(f"no picture {pic} in this package; there are: {sorted(shade)}")
        struct.pack_into("<Q",sec,G.place(sec,q,K),shade[pic])
    return head+bytes(sec)+gfx

def main(args):
    look=dict.fromkeys(PARTS,(G.LOOK["point"],"own")); end="g1"; packages=[]; opts={}
    for a in args:
        k,_,v=a.partition("=")
        if v and k=="name": end=v
        elif v and k in (*PARTS,"all"):
            p,_,pic=v.partition(","); p=int(p)
            if not 0<=p<=255: raise SystemExit("point alpha: 0 to 255")
            opts[k]=(p,pic or "own")
        else: packages.append(Path(a))
    if "all" in opts: look=dict.fromkeys(PARTS,opts.pop("all"))
    look.update(opts)
    if not packages or not end.replace("-","").replace("_","").isalnum(): raise SystemExit(__doc__)
    from native_preflight import check_package
    for p in packages:
        p=p.resolve(); p=p/"native" if (p/"native").is_dir() else p; info=json.loads((p/"package.json").read_text(encoding="utf-8")); names=[m["name"] for m in info["materials"]]; model=info["modelId"]
        if not any(G.tag(x) in G.SLOTS for x in names): say(f"{model}: no marked glass, left out"); continue
        new=p.parent.with_name(p.parent.name+"-"+end); k=1
        while new.exists(): k+=1; new=p.parent.with_name(f"{p.parent.name}-{end}-{k}")
        done={f"{model}{s}.zft":patch((p/f"{model}{s}.zft").read_bytes(),names,look) for s in ("","_mid","_hi")}     # all three first: an error leaves no folder behind
        (new/"native").mkdir(parents=True)
        for f in p.parent.iterdir():
            if f.is_file(): shutil.copy2(f,new/f.name)
        for f in p.iterdir():
            if f.is_file() and f.name not in done and f.name!="package.json": shutil.copy2(f,new/"native"/f.name)
        for f,d in done.items(): (new/"native"/f).write_bytes(d); info["files"][f]=hashlib.sha256(d).hexdigest()
        text=(p/"package.json").read_text(encoding="utf-8"); (new/"native/package.json").write_text(json.dumps(info,indent=2 if "\n" in text.strip() else None),encoding="utf-8")
        check_package(new/"native",model); say(f"{model}: {look}"); say(f"PACKAGE {new/'native'}")

if __name__=="__main__": main(sys.argv[1:])
