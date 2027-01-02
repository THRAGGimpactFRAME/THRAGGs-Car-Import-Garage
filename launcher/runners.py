"""runners.py install|remove|status [runner folder]: put the built car set into LMB, Tequila native, CNF or an added runner (default: the chosen folder).

LMB 0.9.1 goes through tools/scripts/tolmb.py, as before. A newer LMB can't take our larp_runtime.dll: it gets car_host.dll in its folder "mods" (nobody has tried that yet).
An added runner ("other", otherrunner.py) gets car_host.dll where its recipe says. Tequila and CNF are not changed: they get
  car-bodies/startup.env     where the cars are
  car_host.dll               Tequila: native/mods/car_host.dll      CNF: bin/DWrite.dll   (does the start-up work from outside)
  plugins/modded_bodies.asi  and its list of cars
  car-bodies/packs.rpf and car-bodies/vise_addons, unless this runner already names the cars somewhere else
    (or setup.json says "cars_home": one folder for all runners): then they are updated where they are, never twice.
A Tequila whose engine starts the cars itself (our own build) keeps them in its storage and needs no car_host.dll."""
import datetime, functools, glob, hashlib, json, os, shutil, subprocess, sys
from pathlib import Path

P = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(P/"tools/scripts"), str(P/"src/vehicle-forge/research"), str(P/"src/vehicle-forge")]
import places, tolmb

HOSTDLL = next((f for f in (P/"build/cnf-host/Release/car_host.dll", P/"tools/car_host.dll") if f.is_file()), P/"build/cnf-host/Release/car_host.dll")
MARK = b"car_host built "          # in every car_host.dll: a DWrite.dll without it is not ours
SET = "7952987A/storage/settings/vise_addons"      # the cars of an engine with its own drive Z, in its data folder


def running():
    """the game programs that run now, whichever runner: the cars of one runner may be the cars of another"""
    out = subprocess.run(["tasklist", "/fo", "csv", "/nh"], capture_output=True, text=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout.lower()
    return sorted({l.split('","')[0].strip('"') for l in out.splitlines() if l} & places.games())


def own_engine(root):
    """a Tequila engine that reads car-bodies/startup.env and opens drive Z itself"""
    if places.kind(root) != "tequila": return False
    f = Path(root)/"native/tequila_native.dll"; s = f.stat(); return _names_cars(str(f), s.st_size, s.st_mtime_ns, s.st_ctime_ns)
@functools.lru_cache(8)
def _names_cars(f, *_): return b"VISE_PRIVATE_STARTUP_ADDONS" in Path(f).read_bytes()
@functools.lru_cache(8)
def _known_lmb(f, *_): return tolmb.sha(f) in places.GOOD
def newer_lmb(root):
    """an LMB that our own larp_runtime.dll was not made for"""
    if places.kind(root) != "lmb": return False
    f = Path(root)/"larp_runtime.dll"; s = f.stat(); return not _known_lmb(str(f), s.st_size, s.st_mtime_ns, s.st_ctime_ns)


def startup(root):
    """car-bodies/startup.env as {name: value}, %BIN% filled in"""
    f = places.bodies(root)/"startup.env"
    if not f.is_file(): return {}
    rows = (l.split("=", 1) for l in f.read_text(encoding="utf-8-sig").splitlines() if "=" in l and not l.startswith("#"))
    return {k: v.strip().replace("%BIN%", str(places.bodies(root).parent)) for k, v in rows}


def where(root):
    """(packs.rpf, folder of the cars) for this runner. What it names already wins (shared files are updated, not copied)"""
    home = places.read().get("cars_home"); home = Path(home) if home else places.bodies(root)
    env, ini = startup(root), {}
    f = root/"bin/car_host.ini"
    if places.kind(root) == "cnf" and f.is_file():
        raw = f.read_bytes(); text = raw.decode("utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig", "replace")
        ini = dict(l.strip().split("=", 1) for l in text.splitlines() if "=" in l)
    def named(*values):
        for v in values:
            if v and Path(v).exists(): return Path(v)
    res = env.get("VISE_STARTUP_RESOURCES")
    packs = named(ini.get("packs"), env.get("VEHICLE_FORGE_STARTUP_ARCHIVE")) or home/"packs.rpf"
    cars = named(ini.get("cars"), str(Path(res).parent) if res else None) or home/"vise_addons"
    if own_engine(root) or places.kind(root) == "lmb": cars = places.data(root)/SET      # its drive Z leads into its storage
    return packs, cars


def source_set():
    cfg = json.loads((tolmb.RUN/"VehicleForge/multi-host.json").read_text(encoding="utf-8"))
    source, private, original = tolmb.RUN/"session"/cfg["provider"], Path(cfg["privateArchive"]), Path(cfg["sharedGameSource"])/"packs.rpf"
    index = json.loads((source/"index.json").read_text(encoding="utf-8"))
    if index["body"] != cfg["lastBody"]: raise SystemExit("the car set is not prepared: start the test copy once first")
    return cfg, source, private, original, index


def sync_packs(cfg, private, original, arch):
    """a whole copy once, afterwards only the changed part"""
    from metadata_control import ENTRY, STORED
    if not arch.is_file() or arch.stat().st_size != private.stat().st_size:
        whole = original if cfg.get("archiveHolds") else private
        if whole.stat().st_size != private.stat().st_size: raise SystemExit("The game files changed since the first setup. Start the launcher again, it sets itself up once more.")
        arch.parent.mkdir(parents=True, exist_ok=True)
        if shutil.disk_usage(arch.parent).free < whole.stat().st_size+(3 << 30): raise SystemExit("The disk for the cars is too full. Make 8 GB free there, then try again.")
        tolmb.put(whole, arch); os.chmod(arch, 0o666)
    with open(private, "rb") as a, open(arch, "r+b") as b:
        a.seek(ENTRY); b.seek(ENTRY); part = a.read(STORED)
        if b.read(STORED) != part: b.seek(ENTRY); b.write(part)


def sync_cars(source, dest):
    want = {f.relative_to(source) for f in source.rglob("*") if f.is_file()}
    for rel in sorted(want):
        if not tolmb.same(source/rel, dest/rel): tolmb.put(source/rel, dest/rel)
    for f in [f for f in dest.rglob("*") if f.is_file() and f.relative_to(dest) not in want]: f.unlink()


def host_file(root):
    """where car_host.dll goes; None: this runner brings the cars itself"""
    root, k = Path(root), places.kind(root)
    if k == "cnf": return root/"bin/DWrite.dll"
    if k == "other": return root/places.other(root)["host"]
    if k == "lmb": return root/"mods/car_host.dll" if newer_lmb(root) else None
    return None if own_engine(root) else root/"native/mods/car_host.dll"


def backup(root):
    """once a day: the saves, and what install() writes into the runner. The five newest days stay"""
    tag = f"_{root.name}-{hashlib.sha256(os.path.normcase(str(root)).encode()).hexdigest()[:4]}"; to = P/"backups"/f"{datetime.date.today()}{tag}"
    if to.exists(): return to
    done, to = to, to.with_name(to.name+".new"); shutil.rmtree(to, ignore_errors=True); to.mkdir(parents=True)
    d = places.data(root)
    saves = d/"GameSave" if places.kind(root) == "cnf" else d/"7952987A"
    if saves.is_dir(): shutil.copytree(saves, to/"saves", ignore=shutil.ignore_patterns("vise_addons", "temp"))
    for f in [h := host_file(root), places.bodies(root)/"startup.env", *([h.with_name("car_host.ini")] if h else []), *places.plugins(root).glob("modded_bodies*")]:
        if f and f.is_file(): tolmb.put(f, to/f.relative_to(root))
    os.replace(to, done)
    for old in sorted(d for d in done.parent.glob("20??-??-??"+glob.escape(tag)) if d.is_dir())[:-5]: shutil.rmtree(old, ignore_errors=True)
    return done


def install(root):
    cfg, source, private, original, index = source_set()
    k, host = places.kind(root), host_file(root)
    if host:
        if not HOSTDLL.is_file(): raise SystemExit("A file of the launcher is missing (car_host.dll). Get the launcher again.")
        if host.is_file() and MARK not in host.read_bytes(): raise SystemExit(f"There is a {host.name} in this folder that is not from this launcher: nothing done.")
    packs, cars = where(root); bodies = places.bodies(root); plugins = places.plugins(root)
    made = [str(d.relative_to(root)) for d in {bodies, plugins, *([host.parent] if host else [])} if not d.is_dir()]; note = bodies/"installed.json"
    if note.is_file(): made = json.loads(note.read_text(encoding="utf-8")).get("made", [])      # from the first time
    bodies.mkdir(parents=True, exist_ok=True)
    if k == "lmb": tolmb.override(root, None); (bodies/"larp_runtime.dll").unlink(missing_ok=True)      # was made for the LMB before the update
    sync_packs(cfg, private, original, packs); sync_cars(source, cars)
    tolmb.put(tolmb.PLUGIN, plugins/"modded_bodies.asi"); tolmb.put(P/"plugin/modded_bodies.txt", plugins/"modded_bodies.txt")
    st = original.stat(); inside = packs == bodies/"packs.rpf"
    lines = ["# Car bodies. Delete this file and the game starts without the cars.",
             "VEHICLE_FORGE_STARTUP_ARCHIVE="+(r"%BIN%\car-bodies\packs.rpf" if inside else str(packs)),
             f"VEHICLE_FORGE_STARTUP_ORIGINAL={st.st_size}:{int(st.st_mtime)}"]
    if own_engine(root): lines += ["VISE_NOTIFY_ONLY=1", "VISE_PRIVATE_EARLY_FRAGMENTS=1", "VISE_PRIVATE_EARLY_INFO=1", "VISE_PRIVATE_STARTUP_ADDONS=1", "LARP_TTAS_SPINFIX=0", "LARP_RECOMP_SYNC=0"]
    lines += ["VISE_VEHICLE_LABELS="+str(cars/"vehicles.lang"), "VISE_STARTUP_RESOURCES="+str(cars/"resources.tsv"), ""]
    (bodies/"startup.env").write_text("\n".join(lines), encoding="utf-8")
    if k == "cnf" and (root/"bin/car_host.ini").is_file(): (root/"bin/car_host.ini").unlink()      # startup.env says it all; an ini would win over it
    if host and bodies.parent not in (host.parent, host.parent.parent): host.parent.mkdir(exist_ok=True); host.with_name("car_host.ini").write_text(f"[car_host]\ncars={cars}\npacks={packs}\noriginal={st.st_size}:{int(st.st_mtime)}\n", encoding="utf-16")      # the folder car-bodies is not near its mods
    if host: tolmb.put(HOSTDLL, host)
    (bodies/"installed.json").write_text(json.dumps({"date": str(datetime.datetime.now())[:19], "runner": k, "models": index["models"], "packs": str(packs), "cars": str(cars), "made": made}, indent=1), encoding="utf-8")
    print(f"{len(index['models'])} cars are in {root}")


def remove(root):
    bodies, host = places.bodies(root), host_file(root)
    packs, cars = where(root); plugins = places.plugins(root); note = bodies/"installed.json"; made = json.loads(note.read_text(encoding="utf-8")).get("made", []) if note.is_file() else []
    if places.kind(root) == "lmb": tolmb.override(root, None); (bodies/"larp_runtime.dll").unlink(missing_ok=True)
    if host and host.is_file() and MARK in host.read_bytes(): host.unlink()
    gone = [plugins/"modded_bodies.asi", plugins/"modded_bodies.txt", bodies/"startup.env", bodies/"installed.json"]
    if host: gone += [host.with_name(n) for n in ("car_host.ini", "car_host.log", "car_host_vise.txt")]
    if packs == bodies/"packs.rpf": gone.append(packs)                                  # only files of this runner; shared ones stay
    if cars == bodies/"vise_addons" or own_engine(root) or places.kind(root) == "lmb": gone += [f for f in cars.rglob("*") if f.is_file()]
    for f in gone:
        if f.is_file(): f.unlink()
    for top in {bodies, *(root/d for d in made), *([cars] if places.kind(root) == "lmb" else [])}:      # empty folders of ours
        for d in sorted((x for x in (top, *top.rglob("*")) if x.is_dir()), key=lambda x: -len(x.parts)) if top.is_dir() else ():
            if not any(d.iterdir()): d.rmdir()
    print(f"the cars are out, {places.NAMES[places.kind(root)]} is as it was")


if __name__ == "__main__":
    root = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else places.lmb()
    if root is None: raise SystemExit("Choose your LMB, Tequila or CNF folder first.")
    k = places.kind(root)
    if not k: raise SystemExit("no LMB, Tequila or CNF in "+str(root))
    if sys.argv[1] == "status":
        f = places.bodies(root)/"installed.json"; print(f.read_text(encoding="utf-8") if f.is_file() else "no cars in "+str(root)); raise SystemExit
    if sys.argv[1] == "where":
        print(*(["lmb", "bin/car-bodies"] if k == "lmb" and not newer_lmb(root) else [*where(root), "host:", host_file(root)]), sep="\n"); raise SystemExit
    if running(): raise SystemExit("the game is running: close it first")
    import runnercheck; known = k == "lmb" and not newer_lmb(root)
    if sys.argv[1] == "install":
        no = "" if known else runnercheck.stop(root)
        if no: raise SystemExit(f"{no} Nothing was changed.")
        print("backup:", tolmb.backup(root) if k == "lmb" else backup(root))
        old = root/"mods/car_host.dll"
        if known and old.is_file() and MARK in old.read_bytes(): old.unlink(); old.with_name("car_host.ini").unlink(missing_ok=True)      # from the time when this LMB was not known yet
        (tolmb.install if known else install)(root); runnercheck.installed(root)
    elif sys.argv[1] == "remove": (tolmb.remove if known else remove)(root); runnercheck.taken_out(root)
