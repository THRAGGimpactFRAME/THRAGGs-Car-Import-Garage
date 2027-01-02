"""crashfast.py <name=hash>... [--speeds 10,16,30] [--rear] [--pics] [--tail]: each car once, repaired between the hits; waits for the game's answers instead of fixed times. --tail: pictures of the back after the hit, for the plate. Lines also into tools/logs/crashglass.txt"""
import sys,time,os,re,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]; P=Path(os.environ.get("PLUG_WIN") or ROOT/"build/main/rehearsal/bin/plugins"); LOG,CMD=P/"modded_bodies.log",P/"modded_bodies.cmd"
A=sys.argv[1:]; V=[float(v) for v in (A[A.index("--speeds")+1] if "--speeds" in A else "10,16,30").split(",")]; REAR="--rear" in A; PICS="--pics" in A; CARS=[a.split("=") for a in A if "=" in a]
X,Y,Z,H=map(float,(ROOT/"tools/logs/crash-start.txt").read_text().split()[:4])
def say(*lines,want=None,limit=8.,quiet=0.):
    """sends the commands and waits for the line that matches want"""
    at=LOG.stat().st_size; t=CMD.with_name("x.tmp"); t.write_text("\n".join(lines)+"\n"); os.replace(t,CMD); end=time.time()+limit
    while time.time()<end:
        time.sleep(.06)
        with open(LOG,"rb") as f: f.seek(at); new=f.read().decode("utf-8","replace")
        m=re.search(want,new,re.M) if want else (not CMD.exists())
        if m: time.sleep(quiet); return m
    return None
def pr(c,**k): return say("probe probe.dll "+c,**k)
def where(): m=pr("where",want=r"^at (\S+) (\S+) (\S+) (.*)$"); return (*map(float,m.groups()[:3]),m[4]) if m else None
def glass(): m=pr("glass",want=r"whole windows:([ \d]*)\|"); return m[1].split() if m else ["no answer"]
def health(): m=pr("health",want=r"^body (\S+) engine (\S+)"); return (float(m[1]),float(m[2])) if m else (-1,-1)
def shot(n):   # RCB_SHOT set: the Tequila copy
    if str(ROOT/"tools/scripts") not in sys.path: sys.path.insert(0,str(ROOT/"tools/scripts"))
    import fastshot; fastshot.shot({"1":"tequila-copy\\native"}.get(os.environ["RCB_SHOT"],os.environ["RCB_SHOT"]) if os.environ.get("RCB_SHOT") else "RealCarBodies\\build\\main\\rehearsal",str(ROOT/f"tools/logs/check/{n}.png"))
def start(v):
    """whole car, at the mark, standing still"""
    pr("mend"); a=where(); 
    if not a or "in a car" not in a[3]: return False
    pr(f"hop {X-a[0]:.2f} {Y-a[1]:.2f} {Z+.3-a[2]:.2f}",quiet=.25); pr(f"turn {H+(3.14159265 if REAR else 0)}"); pr("drop",quiet=.7); pr("mend",quiet=.3); b=where(); return bool(b) and abs(b[0]-X)<1.5 and abs(b[1]-Y)<1.5
bad=0
for n,h in CARS:
    t0=time.time(); pr("leave",quiet=2.2); pr("clear all",quiet=1.2); say("spawn "+h,quiet=2.5); say("enter",quiet=1.6); pr("clear",quiet=.4); got=False
    for k in range(3):
        a=where()
        if a and "in a car" in a[3]: got=True; break
        say("enter",quiet=1.5)
    if not got: print(n,"NOT IN THE CAR"); bad=1; continue
    for v in V:
        ok=start(v) or start(v); full=glass(); hp=health()
        if not ok or hp[0]<.999: print(n,v,"start not right",ok,hp); bad=1; continue
        pr(f"push {-v if REAR else v}"); time.sleep(max(1.6,14/v)); b,e=health(); g=glass(); a=where(); hit=((a[0]-X)**2+(a[1]-Y)**2)**.5 if a else -1
        line=f"{time.strftime('%X')} fast {n}{' rear' if REAR else ''} {v:g} m/s | body {b:.3f} engine {e:.3f} | before {' '.join(full)} | whole {' '.join(g) or 'none'} | went {hit:.1f} m"; print(line,flush=True); open(ROOT/"tools/logs/crashglass.txt","a").write(line+"\n")
        if "--tail" in A:
            pr("hop 5 0 .3",quiet=.2); pr(f"turn {H}"); pr("drop",quiet=.5); pr("cam 1.3 -4.1 1.3 0 -1.2 .45 34",quiet=.4); shot(f"tail-{n}-{v:g}"); pr("cam",quiet=.1)
        if PICS: pr("hop 5 0 .3",quiet=.2); pr("drop",quiet=.4); pr("cam 2.4 4.6 1.5 0 1.2 .35 38",quiet=.4); shot(f"fast-{n}-{v:g}"); pr("cam",quiet=.1)
    print(f"   {n}: {time.time()-t0:.0f} s",flush=True)
sys.exit(bad)
