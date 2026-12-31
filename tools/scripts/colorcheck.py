"""colorcheck.py name=hash..: each car on the roof at noon, no focus: bumper mesh and exhaust as they come and in silver / chrome, Twin Stripe front and rear (it shows the livery color, here camouflage), right side, and whether all four wheels roll forward with the right ones on a half turn.
Pictures tools/logs/check/cc-<name>-<f0|f1|r0|r1|sf|sr|side>.png, one sheet cc-<name>.jpg; lines tools/logs/colorcheck.txt. About 25 s a car"""
import sys; LIST_=sys.argv[1:]; sys.argv=["x"]
from pathlib import Path; exec(Path(__file__).with_name("crashfast.py").read_text().split("bad=0")[0])
from PIL import Image
F,R,SF,SR,SIDE="cam .7 4.3 .35 0 1.8 -.05 44","cam .6 -3.8 .5 0 -1.8 .28 46","cam 1.7 4.6 2.0 0 .8 .5 46","cam 1.7 -4.8 2.0 0 -.8 .6 46","cam 2.6 .2 .1 .8 .2 -.2 60"; bad=0
def spin():
    at=LOG.stat().st_size; say("probe probe.dll roll 4","wheelspin 8",quiet=1.6); q={}
    for m in re.finditer(r"(\w\w) #\d+ \S+ step (\S+) q (\S+) (\S+) (\S+) (\S+) size (\S+)",LOG.read_bytes()[at:].decode("utf-8","replace")): q.setdefault(m[1],[]).append([float(m[i]) for i in range(2,8)])
    return {k:(round(sum(x[0] for x in v[2:])*(1 if k[0]=="l" else -1)),(v[0][2]**2+v[0][3]**2)**.5>.7) for k,v in q.items()}   # degrees forward, from the steps: a wheel can start at any angle (31 Dec)
for a in LIST_:
    n,h=a.split("="); t0=time.time(); w=where()
    if not w or abs(w[0]+1393)>60 or abs(w[1]-1082)>60 or not 15<w[2]<30: sys.exit(f"{n}: Jason is not on the roof: {w}")
    pr("noon 36a83d84",quiet=.3); pr("leave",quiet=1.6); pr("clear all",quiet=1.0); say("spawn "+h,quiet=2.6); say("enter",quiet=1.5); pr("clear",quiet=.3); b=where()
    if not b or "in a car" not in b[3]: say("enter",quiet=2); b=where()
    home=lambda c: (pr(f"hop {-1393.4-c[0]:.2f} {1082.1-c[1]:.2f} {22.7-c[2]:.2f}",quiet=.3),pr("turn 0",quiet=.2),pr("drop",quiet=.9)); home(b) if b else None
    pr(F,quiet=.8); shot(f"cc-{n}-f0"); pr(R,quiet=.8); shot(f"cc-{n}-r0"); say("zone 40000000 2",quiet=.2); say("zone 80000000 3",quiet=.9); shot(f"cc-{n}-r1"); pr(F,quiet=.8); shot(f"cc-{n}-f1")
    pr("standin 5da70d2a",quiet=1.6); pr("standin cf603d1c",quiet=1.4); pr(SF,quiet=.8); shot(f"cc-{n}-sf"); pr(SR,quiet=.8); shot(f"cc-{n}-sr"); pr(SIDE,quiet=.8); shot(f"cc-{n}-side"); pr("cam",quiet=.2); say("zone c0000000 0",quiet=.2)
    s=spin(); c=where(); c and home(c)
    ok=bool(s) and len(s)==4 and all(v[0]>5 for v in s.values()) and s["rf"][1] and s["rr"][1] and not s["lf"][1] and not s["lr"][1]
    p=[Image.open(ROOT/f"tools/logs/check/cc-{n}-{k}.png").convert("RGB").resize((800,450)) for k in ("f0","f1","r0","r1","sf","sr","side")]; o=Image.new("RGB",(1600,1800))
    for i,x in enumerate(p): o.paste(x,(i%2*800,i//2*450))
    o.save(ROOT/f"tools/logs/check/cc-{n}.jpg",quality=85); os.environ.get("KEEP") or [(ROOT/f"tools/logs/check/cc-{n}-{k}.png").unlink() for k in ("f0","f1","r0","r1","sf","sr","side")]
    line=f"{time.strftime('%H:%M:%S')} {n} wheels {'ok' if ok else 'LOOK'} {s}"; bad+=not ok; print(line,f"{time.time()-t0:.0f} s",flush=True); open(ROOT/"tools/logs/colorcheck.txt","a").write(line+"\n")
sys.exit(bool(bad))
