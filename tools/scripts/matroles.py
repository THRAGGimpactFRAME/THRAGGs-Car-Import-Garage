"""matroles.py <built package folder>... : prints one "look" line per car for the plugin's list: which material of the finished car is a lamp, a window, a seat.
From another script: matroles.line(folder). Reads only native/package.json, so it works right after forge.py compile and for cars built long ago.
  look|<model hash>|<number of materials>|<index>:<role>[:<average color>],...
Roles: see lightglass.py; lamps have a third letter: h headlight, d daytime light, i indicator, t tail light, b brake light, v reversing light, o other; windows have "n" when they are the
inner of two panes. After refit.py: rlb rrb rcb brake left, right, third; rlv rrv rcv reverse; rli rri fli fri turn signals (all of these dark until the plugin lights them); rlB rrB rcB a tail lamp that is the brake lamp too; pl over the plate.
Cars built without lightglass.py get their lamps (no left and right: flm.. = "fm", "rm"), so colors and tail tint already work there; windows and seats need the rebuild."""
import sys,json,re
from pathlib import Path
SUB=(("indicator","i"),("daytime","d"),("headlight","h"),("reverse","v"),("brakelight","b"),("taillight","t"))
def sub(name):
    m=re.findall(r" (headlight|daytime|taillight|indicator|brakelight|reverse) \d+",name); return dict(SUB)[m[-1]] if m else "o"
def roles(rows):
    for i,r in enumerate(rows):
        name=r["name"]; m=re.search(r" ~(is|id|it)([0-9a-f]{6})?$| ~(f[lrm]|r[lrm]|w[fr]|l[ft]|s\d\d|r[lrc][bBv]|[fr][lr]i|pl)$",name); lit=r["shader"]=="5a693bbe"
        if m and m[1]: yield i,m[1],m[2] or "808080"
        elif m:
            t=m[3]
            if t[0] in "frp":
                if lit: yield i,t if len(t)==3 or t=="pl" else t+sub(name),""
            elif t[0]=="s": yield i,t,""
            else: yield i,t+("n" if "inner" in name.lower() else ""),""
        elif lit and not any(" ~" in x["name"] for x in rows):
            s=sub(name)
            if s in "hd": yield i,"fm"+s,""
            elif s in "tb": yield i,"rm"+s,""
def line(folder):
    folder=Path(folder); f=folder/"package.json"; d=json.loads((f if f.is_file() else folder/"native/package.json").read_text(encoding="utf-8")); rows=d["materials"]
    return f"look|{d['modelHash']}|{len(rows)}|"+",".join(f"{i}:{t}"+(":"+c if c else "") for i,t,c in roles(rows))
def inside(folder):
    """inside|<model hash>|<part number>:<color of the model>,...: seats 182, their second color 183, dashboard 181, trim 188 (insideglass.py); "" for a car built without them"""
    folder=Path(folder); f=folder/"package.json"; d=json.loads((f if f.is_file() else folder/"native/package.json").read_text(encoding="utf-8")); p={r["inside"]["part"]:r["inside"]["color"] for r in d["materials"] if r.get("inside")}
    return f"inside|{d['modelHash']}|"+",".join(f"{k}:{c}" for k,c in sorted(p.items())) if p else ""
def pane(folder):
    """pane|<model hash>|<left x,z>|<right x,z>: a point 5 cm under the lowest edge of the front windows, from the joint that slides them (the Phoenix's place from the hinge).
    The plugin lets a lowered window sink towards it (lids.hpp). "" when the car has no front windows of its own"""
    import struct,numpy as np
    folder=Path(folder); d=folder if folder.name=="native" else folder/"native"; sys.path[:0]=[x for x in (str(Path(__file__).resolve().parent),str(Path(__file__).resolve().parents[2]/"src/vehicle-forge/compiler")) if x not in sys.path]
    import insideglass as G, vehicle_glass as W
    model=json.loads((d/"package.json").read_text(encoding="utf-8"))["modelHash"]; data=next(d.glob("*_hi.zft")).read_bytes(); b=data[16:16+(struct.unpack_from("<I",data,8)[0]&~15)]
    draw=G.ptr(b,24); sk=G.ptr(b,draw+24); inv=G.ptr(b,sk+48); m=G.ptr(b,G.ptr(b,G.ptr(b,draw+80))); bb=G.ptr(b,m+24); k,=struct.unpack_from("<H",b,m+16); w=W.read_windows(b); out=[]
    def place(j):
        x=np.eye(4); x[:,:3]=np.array([struct.unpack_from("<3f",b,inv+64*j+16*i) for i in range(4)]); return np.linalg.inv(x)[3,:3]
    for child,door,side in ((43,51,1),(46,61,-1)):
        if child not in w: return ""
        s=W.geometry_slot(w[child])
        if s>=k: return ""
        x=struct.unpack_from("<8f",b,bb+32*(s+1)); joint=place(door)+np.array([side*.1497,-.7813,.4055]); edge=min(x[0],x[4]) if joint[0]<0 else max(x[0],x[4]); out.append((edge-joint[0],x[2]-.05-joint[2]))
    return f"pane|{model}|"+"|".join(f"{a:.3f},{c:.3f}" for a,c in out)
def lines(folder,body=None):
    """all lines of a car for the plugin; body: its body.glb, for the choice of the front turn signals (turnlamps.py)"""
    folder=Path(folder); look=line(folder)
    sys.path[:0]=[str(Path(__file__).resolve().parent)]
    if body:
        import turnlamps; look=turnlamps.add(look,body)
    try: p=pane(folder)
    except Exception as e: p=""; print(f"no pane line: {type(e).__name__} {e}")
    if p and body:                                      # fifth field: how much higher a bought intake stands on this engine (airfit.py)
        try: import airfit; u=airfit.up(body); p+=f"|{u:.3f}" if u else ""
        except Exception as e: print(f"no intake height: {type(e).__name__} {e}")
    import laserbeam
    return [x for x in (look,inside(folder),p,laserbeam.line(folder)) if x]
if __name__=="__main__":
    a=sys.argv[1:]                                             # <package> [<its body.glb>] ...
    while a:
        p=a.pop(0); g=a.pop(0) if a and a[0].lower().endswith(".glb") else None; print("\n".join(lines(p,g))); inside(p) or print("inside: not built in")
