"""platecrash.py <name=hash> [speed] [--rear]: the plate step by step: new car, repaired, right after the hit (behind the car and from the side), moved 5 m, repaired. Pictures tools/logs/check/pl-<name>-<step>.png and one sheet pl-<name>.jpg"""
import sys,time; sys.argv,A=[sys.argv[0]],sys.argv[1:]
from pathlib import Path; R=Path(__file__).resolve().parents[2]; sys.path.insert(0,str(R/"tools/scripts"))
src=(R/"tools/scripts/crashfast.py").read_text(encoding="utf-8").split("bad=0\nfor n,h in CARS")[0]
sys.argv=["x"]+A; exec(src.replace("Path(__file__)",f"Path(r'{R}/tools/scripts/crashfast.py')"))
n,h=CARS[0]; v=next((float(a) for a in A if a.replace('.','').isdigit()),16.); steps=[]
def back(tag,cam="1.3 -4.1 1.3 0 -1.2 .45 34"): pr("cam "+cam,quiet=.45); shot(f"pl-{n}-{tag}"); steps.append(tag)
def home():
    for _ in range(12):
        a=where()
        if not a: continue
        d=X-a[0],Y-a[1]; l=(d[0]**2+d[1]**2)**.5
        print("   at",a[:3],round(l),flush=True)
        if l<3: return True
        k=min(1,110/l); pr(f"hop {d[0]*k:.1f} {d[1]*k:.1f} {(Z+.5-a[2]) if k==1 else max(0,30-a[2]):.1f}",quiet=.5)
pr("cam"); a=where()
if "in a car" not in a[3]: say("spawn "+h,quiet=3); say("enter",quiet=2)
home(); pr("drop",quiet=.6); pr("leave",quiet=1.8); pr("clear all",quiet=1); say("spawn "+h,quiet=2.5); say("enter",quiet=1.6); pr("clear",quiet=.5); back("1new"); print("start",start(v),where()); back("2start")
pr(f"push {-v if REAR else v}"); 
time.sleep(1.2)
time.sleep(1); back("4still"); back("4wide","3 -7 3 0 0 .3 60"); back("4other","-5 -5 2.2 0 -1 .3 60"); pr("hop 5 0 .3",quiet=.3); pr("drop",quiet=.5); back("5moved"); pr("mend",quiet=.8); back("6mended"); pr("cam")
from PIL import Image,ImageDraw; w,h2=640,400; o=Image.new("RGB",(w*3,h2*((len(steps)+2)//3)))
for i,s in enumerate(steps):
    im=Image.open(R/f"tools/logs/check/pl-{n}-{s}.png").convert("RGB"); W,H2=im.size; t=im.crop((int(W*.1),int(H2*.08),int(W*.94),int(H2*.98))).resize((w,h2)); ImageDraw.Draw(t).text((8,380),s,fill="yellow"); o.paste(t,(i%3*w,i//3*h2))
o.save(R/f"tools/logs/check/pl-{n}.jpg",quality=90); print(health(),glass())
