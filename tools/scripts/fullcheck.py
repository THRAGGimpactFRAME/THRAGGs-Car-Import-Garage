"""fullcheck.py name=hash..: a car fresh out of the build, everything a build can break: laser (tube found, beam on), own rims, 16 and 30 m/s into the wall, repair. Pictures tools/logs/check/full-<name>-<laser|16|30>.png, lines tools/logs/fullcheck.txt. About 40 s a car, no focus. Laser choice is set back to off."""
import sys; LIST_=sys.argv[1:]; sys.argv=["x"]
from pathlib import Path; exec(Path(__file__).with_name("crashfast.py").read_text().split("bad=0")[0])
wrong=0      # one window less at 16 m/s is the edge: the heavy Jeeps lose the windscreen in one hit of three (29 Dec)
for a in LIST_:
    n,h=a.split("="); t0=time.time(); pr("leave",quiet=2.0); pr("clear all",quiet=1.0); say("spawn "+h,quiet=2.5); say("enter",quiet=1.6); pr("clear",quiet=.3)
    say("laser both",quiet=.3); say("laser force on",quiet=1.0); m=say("laser",want=r"laser: .*?(\d+) cars with a tube, (\d+) beams now, hits (\S+) (\S+), errors (\d+)"); laser=m.groups() if m else ("no answer",)
    r=say("rims",want=r"(?i)rims?\b(.*)"); rims=r[0][:110] if r else "no answer"; pr("cam 2.4 4.6 1.5 0 1.2 .35 50",quiet=.8); shot(f"full-{n}-laser"); pr("cam",quiet=.2); say("laser force auto",quiet=.2); say("laser off",quiet=.2)
    row=[]
    for v in (16,30):
        if not start(v): start(v)
        b=glass(); pr(f"push {v}"); time.sleep(1.8); g=glass(); hp=health(); pr("hop 6 0 .3",quiet=.3); pr("drop",quiet=.6); pr("cam 2.4 4.6 1.5 0 1.2 .35 38",quiet=.6); shot(f"full-{n}-{v}"); pr("cam",quiet=.2); pr("mend",quiet=.6); row.append((v,hp[0],len(b),len(g),"".join(g),len(glass())))
    ok=laser[1:2]==("2",) and laser[-1]=="0" and row[0][2]-row[0][3]<=1 and row[1][3]<row[1][2] and all(x[5]==x[2] for x in row); wrong+=not ok
    line=f"{time.strftime('%H:%M:%S')} {n} {'ok' if ok else 'LOOK'} | laser {' '.join(laser)} | {rims} | "+" | ".join(f"{v} m/s body {b:.2f} windows {c}->{d} ({w}) repaired {e}" for v,b,c,d,w,e in row); print(line,f"{time.time()-t0:.0f} s",flush=True); open("tools/logs/fullcheck.txt","a").write(line+"\n")
sys.exit(bool(wrong))
