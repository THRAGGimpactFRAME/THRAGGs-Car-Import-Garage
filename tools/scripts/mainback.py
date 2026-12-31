"""mainback.py save <name> | restore <name> [LMB folder]: a complete copy of what tolmb.py install changes in an LMB folder (0.9.1: our larp_runtime.dll, the line in lmb.toml stays; 0.8.1: larp.exe; the cars, the start entry, plugin, list), in backups/<name>.
restore puts exactly that version back. Saved games and settings are never touched. The game must be closed for restore."""
import sys,json,hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
import tolmb as T
from metadata_control import ENTRY,STORED
def sha(f):
    with open(f,"rb") as s: return hashlib.file_digest(s,"sha256").hexdigest()
def files(root):
    yield from (Path(p) for p in ("bin/larp.exe","bin/car-bodies/larp.original.exe","bin/car-bodies/larp_runtime.dll","bin/car-bodies/startup.env","bin/car-bodies/installed.json","bin/plugins/modded_bodies.asi","bin/plugins/modded_bodies.txt") if (root/p).is_file())
    d=T.places.data(root); cars=sorted(Path("data")/f.relative_to(d) for f in (d/T.SET).rglob("*") if f.is_file())      # always under the name data/... in the backup
    if not any(f.suffix==".zft" for f in cars) and any(root.glob("bin/car-bodies/installed.json")) and json.loads((root/"bin/car-bodies/installed.json").read_text(encoding="utf-8")).get("models"): raise SystemExit("cars are installed, but their files were not found in "+str(d/T.SET)+": no backup made")      # 29 Dec: two backups were silently without cars
    yield from cars
def place(root,f):
    """where a file of the backup belongs in LMB"""
    f=Path(f); return T.places.data(root)/f.relative_to("data") if f.parts[0]=="data" else root/f
def save(root,to):
    if to.exists(): raise SystemExit("there already: "+str(to))
    row={}
    for f in list(files(root)): T.put(place(root,f),to/f); row[f.as_posix()]=sha(place(root,f))
    with open(root/"bin/car-bodies/packs.rpf","rb") as a: a.seek(ENTRY); b=a.read(STORED)
    (to/"start-entry.bin").write_bytes(b); (to/"files.json").write_text(json.dumps(row,indent=0),encoding="utf-8")
    bad=[f for f,h in row.items() if sha(to/f)!=h]; print(len(row),"files saved,",sum(f.endswith(".zft") for f in row),"of them car files (.zft), in",to,"| wrong copies:",len(bad))
def restore(root,src):
    row=json.loads((src/"files.json").read_text(encoding="utf-8")); b=(src/"start-entry.bin").read_bytes()
    if len(b)!=STORED or any(sha(src/f)!=h for f,h in row.items()): raise SystemExit("the backup is damaged: nothing done")
    if T.running(root): raise SystemExit("the game is running: close it first")
    cars=any(f.startswith("data/") for f in row)
    if not cars: print("NOTE: this backup holds no car files: the cars stay as they are")
    for f in row: T.put(src/f,place(root,f))
    with open(root/"bin/car-bodies/packs.rpf","r+b") as a: a.seek(ENTRY); a.write(b)
    d=T.places.data(root)
    for f in [f for f in (d/T.SET).rglob("*") if cars and f.is_file() and (Path("data")/f.relative_to(d)).as_posix() not in row]: f.unlink()
    print("back to the version of",src.name)
if __name__=="__main__":
    root=Path(sys.argv[3]).resolve() if len(sys.argv)>3 else T.MAIN; at=T.P/"backups"/sys.argv[2]
    {"save":save,"restore":restore}[sys.argv[1]](root,at)
