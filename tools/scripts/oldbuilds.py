"""oldbuilds.py [out.txt]: which build folders of Vehicle Forge are not needed any more. Kept: the newest build of every model, every package named in cars/*/launcher.json,
in the compile logs or in the installed lists of both game folders, and builds younger than 30 minutes. Only lists, deletes nothing."""
import json,re,sys,time
from pathlib import Path
P=Path(__file__).resolve().parents[2]; B=P/"appdata/Local/VehicleForge/Builds"; keep={}
def why(n,t): keep.setdefault(n,[]).append(t)
by={}
for d in B.iterdir():
    if d.is_dir(): by.setdefault(re.sub(r"-[^-]{8}$","",d.name) if re.search(r"-.{8}$",d.name) else d.name[:-9],[]).append(d)
for m,ds in by.items():
    ds.sort(key=lambda d:d.stat().st_mtime); why(ds[-1].name,"newest of "+m)
    for d in ds:
        if time.time()-d.stat().st_mtime<1800: why(d.name,"young")
names={d.name for ds in by.values() for d in ds}
texts=[*P.glob("cars/*/launcher.json"),*P.glob("cars/*/*.vehicle"),*P.glob("tools/logs/c-*.log"),*P.glob("launcher/*.json"),*P.glob("plugin/*.txt"),*P.glob("build/main/rehearsal/bin/**/*.txt"),*P.glob("build/main/rehearsal/bin/**/*.json"),*(__import__("places").lmb() or P)/"bin".glob("plugins/**/*.txt"),*(P/"appdata/Local/VehicleForge").glob("*.json"),*(P/"appdata/Local/VehicleForge").glob("Installed/**/*.json")]
for f in texts:
    try: t=f.read_text(encoding="utf-8",errors="ignore") if f.stat().st_size<20e6 else ""
    except OSError: continue
    for n in names:
        if n in t: why(n,f.name)
old=[d for ds in by.values() for d in ds if d.name not in keep]
size=sum(f.stat().st_size for d in old for f in d.rglob("*") if f.is_file())
print(len(names),"builds;",len(by),"models; keep",len(keep),"; not needed",len(old),f"= {size/1e9:.1f} GB")
for m,ds in sorted(by.items()): print(f"{m:34} {len(ds):4} builds, keep",[d.name[-8:] for d in ds if d.name in keep])
if len(sys.argv)>1: Path(sys.argv[1]).write_text("\n".join(d.name for d in old)+"\n",encoding="utf-8")
