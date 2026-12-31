"""airfit.py <car>...: how far the game's intake (part of slot ba5dedee, on joint mod_intake_attach) has to be raised to stand on this car's own engine instead of inside it.
up(<body.glb>) gives metres, 0 when there is nothing to stand on (rear engine, no engine modelled). Goes into the "pane" line of the plugin's list as its fifth field (matroles.py); lids.hpp raises
the part while the hood is open. Seen in the game 31 Dec 2026 on the Phoenix (all intakes visible) and on the M240i (inside the engine, visible once raised)."""
import json,sys
from pathlib import Path
import numpy as np
sys.path[:0]=[str(Path(__file__).resolve().parent)]
SIDE,BACK,AHEAD=.16,.20,.20; SINK=.015             # the foot of the part around its joint; how deep it may stand in the engine
def heights(f,only=False,step=.02):
    """only: just what is called an engine; the hood of some models has other names (Trackhawk: "top", "extra_5")"""
    import seatfit,refit
    f=Path(f); cfg=next(json.loads(c.read_text(encoding="utf-8-sig"))["config"] for c in (f.with_suffix(".vehicle"),f.parent/"body.vehicle",f.parent/"import.vehicle") if c.is_file())
    B=refit.Body(f); P=refit.Place(B,cfg,f); at=P.D["mod_intake_attach"]; T=[]
    for x,t in seatfit.scene(B,P):
        n=x["node"].lower()
        w=n+" "+B.mat(x).get("name","").lower()
        if only and "engine" not in w: continue
        if "carpaint body" in w or n.startswith("bonnet") or n.endswith("_hood") or "glass" in n or refit.kind(B.mat(x)) in ("lamp","glass"): continue
        lo,hi=t.min(1),t.max(1); m=(lo[:,0]<at[0]+SIDE)&(hi[:,0]>at[0]-SIDE)&(lo[:,1]<at[1]+AHEAD)&(hi[:,1]>at[1]-BACK)&(hi[:,2]>at[2]-.3)
        if m.any(): T.append(t[m])
    gx=np.arange(-SIDE,SIDE+1e-6,step)+at[0]; gy=np.arange(-BACK,AHEAD+1e-6,step)+at[1]; Z=np.full((len(gy),len(gx)),np.nan)
    if not T: return Z,at
    for a,b,c in np.concatenate(T):                  # the highest point over every spot of the foot
        d=(b[1]-c[1])*(a[0]-c[0])+(c[0]-b[0])*(a[1]-c[1])
        if abs(d)<1e-12: continue
        i=np.flatnonzero((gx>=min(a[0],b[0],c[0]))&(gx<=max(a[0],b[0],c[0]))); j=np.flatnonzero((gy>=min(a[1],b[1],c[1]))&(gy<=max(a[1],b[1],c[1])))
        if not len(i) or not len(j): continue
        X,Y=np.meshgrid(gx[i],gy[j]); u=((b[1]-c[1])*(X-c[0])+(c[0]-b[0])*(Y-c[1]))/d; v=((c[1]-a[1])*(X-c[0])+(a[0]-c[0])*(Y-c[1]))/d; w=1-u-v; q=np.where((u>=-1e-6)&(v>=-1e-6)&(w>=-1e-6),u*a[2]+v*b[2]+w*c[2],np.nan); Z[np.ix_(j,i)]=np.fmax(Z[np.ix_(j,i)],q)
    return Z,at
def up(f):
    for only in (True,False):
        Z,at=heights(f,only); z=Z[~np.isnan(Z)]
        if len(z)>=(.3 if only else .4)*Z.size: break
    else: return 0.
    h=float(np.percentile(z,80)-at[2]-SINK); return round(h,3) if .02<h<.60 else 0.
if __name__=="__main__":
    for c in sys.argv[1:]:
        f=Path(c) if c.endswith(".glb") else Path("cars")/c/"body.glb"; Z,at=heights(f); z=Z[~np.isnan(Z)]
        print(f"{f.parent.name:22s} up {up(f):.3f}  filled {len(z)/Z.size:.0%}",*(["surface over the joint: 20% {:.2f} half {:.2f} 80% {:.2f} top {:.2f}".format(*[np.percentile(z,p)-at[2] for p in (20,50,80,100)])] if len(z) else []),flush=True)
