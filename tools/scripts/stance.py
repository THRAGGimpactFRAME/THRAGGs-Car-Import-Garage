"""stance.py <car>...: where the game's wheel sits against the body's arch edge, compared with the model's own wheel (mm). Fit (radius, width) is read from the comments of kFits in the plugin."""
import re,json,glob,sys
d=json.load(open(glob.glob("appdata/Local/VehicleForge/GameData/reference-*.json")[0])); d=d["records"]["phoenix.zft"]; m={x["bone"][6:]:x["centre"] for x in d["wheel_mounts"]}
half={k:abs(m[k][0]) for k in m}; print("game axles", {k:[round(v,3) for v in m[k]] for k in m})
W=dict(l.split(":") for l in open("tools/fits.txt").read().split())
for c in sys.argv[1:]:
    Rf,Rr,w=map(float,W[c].split(",")); c0=json.load(open(f"cars/{c}/body.vehicle"))["config"]; P={k:(v.get("center") or v["point"]) for k,v in c0["wheel_measurements"].items()}
    s=abs(m["lf"][1]+m["rf"][1]-m["lr"][1]-m["rr"][1])/abs(P["lf"][2]+P["rf"][2]-P["lr"][2]-P["rr"][2]); t=open(f"tools/logs/ws-{c}.log").read()
    for ax,l,R in (("front","lf",Rf),("rear","lr",Rr)):
        ln=re.search(rf"^{l} centre .*",t,re.M) or (re.search(r"^.f centre .*",t,re.M)); own=re.search(r"wheel radius ([\d.]+) width ([\d.]+) outer face x ([\d.]+)",ln.group(0)) if ln else None
        body=float(re.search(rf"^{l} arch.*?widest at arch x ([\d.]+)",t,re.M).group(1))*s; near=float(re.search(rf"^{l} arch.*?nearest any side ([\d.]+)",t,re.M).group(1))*s
        o=[float(x)*s for x in own.groups()] if own else None; g=half[l]+w/2
        print(f"{c:15}{ax:6} scale {s:.3f} | body edge {body:.3f} | game wheel {g:.3f}: {1000*(body-g):4.0f} mm inside"+(f" | model wheel {o[2]:.3f}: {1000*(body-o[2]):4.0f} mm inside, r {o[0]:.3f} w {o[1]:.3f}" if o else "")+f" | r {R:.3f} arch room {1000*(near-R):.0f} mm")
