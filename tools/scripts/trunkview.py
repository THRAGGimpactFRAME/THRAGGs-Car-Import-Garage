"""trunkview.py <out.png> [hood] <car>...: looks into the open trunk (or under the open hood) from close up, as the game draws it (one side only). Pink = one sees through the car. Prints the pink share of the opening. Reads only."""
import sys,json,numpy as np; sys.path.insert(0,"tools/scripts"); import holes as H
from pathlib import Path
card=H.Card(); tiles=[]
which="hood" if "hood" in sys.argv else "trunk"; other={"hood":"trunk","trunk":"hood"}[which]
for c in [x for x in sys.argv[2:] if x!="hood"]:
    f=Path(c) if "/" in c else Path("cars")/c; b=H.Body(f/"body.glb"); cfg=json.loads((f/"body.vehicle").read_text(encoding="utf-8-sig"))["config"]; P=cfg.get("panels",{})
    part=lambda r: np.isin(b.N,[i for i,p in enumerate(b.parts) if p in {x["node"] for x in P.get(r,[])}]); lid=part(which); C=H.colors(b)
    big=np.bincount(b.N[lid&~b.glass]).argmax(); Q=b.P[b.F[lid&~b.glass&(b.N==big)]].reshape(-1,3); lo,hi=np.percentile(Q,1,0),np.percentile(Q,99,0); hood=b.P[b.F[part(other)&~b.glass]].reshape(-1,3); way=np.sign((lo+hi)[2]/2-(hood[:,2].mean() if len(hood) else b.middle[:,2].mean())); at=np.array([0,(lo[1]+hi[1])/2,(lo+hi)[2]/2]); at[1]=hi[1]-.35*(hi[1]-lo[1])-.1
    shown=b.glass.astype(int); shown[lid]=-1; cache=dict(of=b,m=card.mesh(b.P,b.F,shown),w=None); s=[]
    for x,up,back in ((-.45,.55,1.),(.45,.55,1.),(0,.9,.6)):
        eye=at+[x,up,way*back]; im=H.picture(card,b,C,H.turned(eye,at-[0,.15,way*.25],.75),{},size=900,cache=cache,drum=False); n=im.astype(int); pink=(abs(n-np.array(H.SKY)).sum(-1)<12); inside=pink[250:650,200:700].mean(); s.append(inside*100); tiles.append((f"{c} {inside*100:.1f} %",im))
    card.free(cache["m"]); print(f"{c:20}"," ".join(f"{v:5.1f}" for v in s),flush=True)
H.sheet(tiles,sys.argv[1],cols=6,w=330)
