"""intotequila.py check | install <backup name> | update <backup name> | undo <backup name> | restore <backup name>
Puts the cars that are installed in LMB (tolmb.py) into Tequila as well, with the engine built by tools/tequila/build.sh.
install: engine, starter, cars, plugin. update: only engine and starter, after an update of Tequila itself put its own back while the cars are still there.
undo: engine and starter from before. restore: everything from before; the cars are moved into the backup.
Never while a game runs. The data folder with the saves is copied into the backup first and never changed. Folders: "tequila" in setup.json, or RCB_TEQUILA."""
import sys,os,shutil,hashlib,subprocess,json
from pathlib import Path
R=Path(__file__).resolve().parents[2]; sys.path[:0]=[str(R/"tools/tequila"),str(R/"tools/scripts")]; from starter import blake3; import places
_t=os.environ.get("RCB_TEQUILA") or places.read().get("tequila"); L=places.lmb(); G=places.game() if L else None
if not _t or not L or not G: sys.exit("Write the folders of LMB and Tequila into setup.json first (see SETUP.md)")
T=Path(_t)
A=Path(os.environ["APPDATA"])/"app.tequila.launcher/data/7952987A"; S="storage/settings/vise_addons"; VER=b"1.1.0"; BUILD=b"156812b6f3e6"
OURS=R/"build/tequila-dll/v110/tequila_native.dll"; PLUG=R/"build/plugin-final/Release/modded_bodies.asi"
def sha(p):
    h=hashlib.sha256()
    with open(p,"rb") as f:
        while b:=f.read(1<<22): h.update(b)
    return h.hexdigest()
def running(): return any(n in subprocess.run(["tasklist"],capture_output=True,text=True).stdout.lower() for n in ("\ntequila.exe","\nlarp.exe"))
def stop(why): sys.exit("NOTHING DONE: "+why)
def check(cars=False):
    if running(): stop("a game is running")
    exe=(T/"tequila.exe").read_bytes(); own=T/"native/tequila_native.dll"
    if BUILD not in exe: stop(f"Tequila is not {VER.decode()} ({BUILD.decode()})")
    if exe.count(b"tequila_native.dll"+blake3(own.read_bytes()).encode())!=1: stop("tequila.exe and its engine file do not belong together (start it once after the update)")
    for p in (OURS,PLUG,L/"bin/car-bodies/packs.rpf",L/"data/7952987A"/S/"index.json",A/"storage/settings"): 
        if not p.exists(): stop(f"missing: {p}")
    s=(G/"packs.rpf").stat(); want=f"VEHICLE_FORGE_STARTUP_ORIGINAL={s.st_size}:{int(s.st_mtime)}"
    if want not in (L/"bin/car-bodies/startup.env").read_text(): stop("the game's packs.rpf is another one")
    here=[(A/S/"index.json").exists(),(T/"native/car-bodies/packs.rpf").exists(),(T/"native/car-bodies/startup.env").exists(),(T/"native/plugins/modded_bodies.asi").exists()]
    if cars and not all(here): stop(f"the cars are not complete in this Tequila: {here}")
    if cars and want not in (T/"native/car-bodies/startup.env").read_text(): stop("startup.env in Tequila belongs to another packs.rpf")
    if not cars and any(here): stop("there are cars in this Tequila already (use update)")
    print("check: all right"); return exe,own
def put(src,dst):   # new file beside, then swapped: never written into an old one (hard links)
    dst.parent.mkdir(parents=True,exist_ok=True); n=dst.with_name(dst.name+".rcbnew"); shutil.copy2(src,n); assert sha(n)==sha(src); os.replace(n,dst)
def install(name):
    exe,own=check(); B=R/"backups"/name
    if B.exists(): stop("that backup exists already")
    (B/"native").mkdir(parents=True); keep=[T/"tequila.exe",own]
    for p in keep: shutil.copy2(p,B/p.relative_to(T)); assert sha(p)==sha(B/p.relative_to(T))
    shutil.copytree(A,B/"data-7952987A",ignore=shutil.ignore_patterns("temp"))
    (B/"installed.json").write_text(json.dumps({"tequila":sha(T/"tequila.exe"),"engine":sha(own)})); print("backup:",B)
    new=T/"tequila.exe.rcbnew"; new.unlink(missing_ok=True); a=b"tequila_native.dll"+blake3(own.read_bytes()).encode(); new.write_bytes(exe.replace(a,b"tequila_native.dll"+blake3(OURS.read_bytes()).encode()))
    shutil.copytree(L/"data/7952987A"/S,A/S)
    for p in (L/"data/7952987A"/S).rglob("*"):
        if p.is_file(): assert sha(p)==sha(A/S/p.relative_to(L/"data/7952987A"/S)),p
    c=T/"native/car-bodies"; c.mkdir(); os.link(L/"bin/car-bodies/packs.rpf",c/"packs.rpf")
    env=[]
    for l in (L/"bin/car-bodies/startup.env").read_text(encoding="utf-8").splitlines():
        if l.startswith("VISE_VEHICLE_LABELS="): l=f"VISE_VEHICLE_LABELS={A/S/'vehicles.lang'}"
        if l.startswith("VISE_STARTUP_RESOURCES="): l=f"VISE_STARTUP_RESOURCES={A/S/'resources.tsv'}"
        env.append(l.replace("larp.exe","Tequila"))
    (c/"startup.env").write_text("\n".join(env)+"\n",encoding="utf-8")
    P=T/"native/plugins"; put(PLUG,P/"modded_bodies.asi")
    for f in ("modded_bodies.txt","modded_bodies_colors.txt","modded_bodies_looks.txt"): put(L/"bin/plugins"/f,P/f)   # not _owned and _pieces: those belong to LMB's registered cars
    put(OURS,own); os.replace(new,T/"tequila.exe"); print("engine:",sha(own)[:12],"starter:",sha(T/"tequila.exe")[:12]); print("INSTALLED")
def update(name):
    exe,own=check(True); B=R/"backups"/name
    if B.exists(): stop("that backup exists already")
    (B/"native/plugins").mkdir(parents=True)
    for p in [T/"tequila.exe",own,*(T/"native/plugins").glob("modded_bodies*")]: shutil.copy2(p,B/p.relative_to(T)); assert sha(p)==sha(B/p.relative_to(T))
    shutil.copytree(A,B/"data-7952987A",ignore=shutil.ignore_patterns("temp","vise_addons"))
    for p in (B/"data-7952987A/saves").rglob("*"):
        if p.is_file(): assert sha(p)==sha(A/"saves"/p.relative_to(B/"data-7952987A/saves")),p
    (B/"installed.json").write_text(json.dumps({"tequila":sha(T/"tequila.exe"),"engine":sha(own)})); print("backup:",B)
    new=T/"tequila.exe.rcbnew"; new.unlink(missing_ok=True); a=b"tequila_native.dll"+blake3(own.read_bytes()).encode(); new.write_bytes(exe.replace(a,b"tequila_native.dll"+blake3(OURS.read_bytes()).encode()))
    put(OURS,own); os.replace(new,T/"tequila.exe"); print("engine:",sha(own)[:12],"starter:",sha(T/"tequila.exe")[:12]); print("UPDATED")
def undo(name):   # only engine and starter back
    if running(): stop("a game is running")
    B=R/"backups"/name; j=json.loads((B/"installed.json").read_text()); assert sha(B/"tequila.exe")==j["tequila"] and sha(B/"native/tequila_native.dll")==j["engine"]
    for p in ("tequila.exe","native/tequila_native.dll"): put(B/p,T/p)
    print("engine and starter from before are back")
def restore(name):
    if running(): stop("a game is running")
    B=R/"backups"/name; j=json.loads((B/"installed.json").read_text()); assert sha(B/"tequila.exe")==j["tequila"] and sha(B/"native/tequila_native.dll")==j["engine"]
    for p in ("tequila.exe","native/tequila_native.dll"): put(B/p,T/p)
    M=B/"taken-out"; (M/"plugins").mkdir(parents=True)
    if (T/"native/car-bodies").exists(): shutil.move(T/"native/car-bodies",M/"car-bodies")
    if (A/S).exists(): shutil.move(A/S,M/"vise_addons")
    for p in (T/"native/plugins").glob("modded_bodies*"): shutil.move(p,M/"plugins"/p.name)
    print("the engine and starter from before are back; cars and plugin moved to",M,"| saves not touched: a save with OUR bodies on registered cars will not load without the cars; the saves from before are in",B/"data-7952987A")
if __name__=="__main__": {"check":check,"install":install,"update":update,"undo":undo,"restore":restore}[sys.argv[1]](*sys.argv[2:])
