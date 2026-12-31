"""glasstop.py <name=hash>...: how high windscreen, rear window and door windows can be hit (rays level with the ground): whole car, after 16 m/s into the wall, after a repair"""
import sys; CARS_=sys.argv[1:]; sys.argv=["x"]
from pathlib import Path; exec(Path(__file__).with_name("crashfast.py").read_text().split("bad=0")[0])
def rays():
    r={}
    for n,s in (("screen","front 0.3"),("rear","back 0.3"),("left","left -0.1"),("right","right -0.1")):
        m=pr("rays "+s,want=r"^rays [a-z]+ \S+:(.*)$"); t=[tuple(map(float,x.split(":"))) for x in (m[1].split() if m else []) if ":" in x]; r[n]=t
    return r
for a in CARS_:
    n,h=a.split("="); pr("leave",quiet=2.2); pr("clear all",quiet=1.2); say("spawn "+h,quiet=2.5); say("enter",quiet=1.8); pr("clear",quiet=.4)
    if not start(16): start(16)
    R=[rays()]; pr("push 16"); time.sleep(1.8); pr("hop 6 0 .3",quiet=.3); pr("drop",quiet=.8); R.append(rays()); g=glass(); pr("mend",quiet=.8); R.append(rays())
    for k in ("screen","rear","left","right"): print(n,k,"| top whole %s, dented %s, repaired %s"%tuple(x[k][0][0] if x[k] else None for x in R)); print("    depth at the first six heights:",*(" ".join(f"{z:.2f}:{d:.2f}" for z,d in x[k][:6])+" |" for x in R))
    print(n,"windows after the dent",g,flush=True)
