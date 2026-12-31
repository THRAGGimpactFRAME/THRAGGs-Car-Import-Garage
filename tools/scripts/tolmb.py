"""tolmb.py install|remove|status [LMB folder]: put the built car set into an LMB 0.9.1 or 0.8.1 (default: the main one), or take it out again.

What goes in: bin/larp.exe (same LMB version, plus the car start), bin/car-bodies/ (settings, a changed copy of the game's
start archive, the original larp.exe), bin/plugins/modded_bodies.asi, and the cars in data/7952987A/storage/settings/vise_addons.
LMB 0.9.1 (converted larp.exe in the main folder): no LMB file is changed. Our larp_runtime.dll goes into bin/car-bodies and
lmb.toml ([overrides] LARP_RUNTIME_DLL) points to it. The game's own files are never changed. The car set is the one last installed in the test copy (forge.py play prepares it)."""
import datetime, glob, hashlib, json, os, shutil, subprocess, sys
from pathlib import Path
P = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(P/"src/vehicle-forge/research"), str(P/"src/vehicle-forge")]
sys.path.insert(0, str(P/"tools/scripts")); import places
MAIN = places.lmb()      # the folder chosen in the launcher (setup.json); None = none yet
KEY = P/"tools/runner-key.txt"; RUN = P/"appdata/Local/VehicleForge/Runners"/(KEY.read_text().strip() if KEY.is_file() else "not set up")
SET = "7952987A/storage/settings/vise_addons"      # in the data folder of LMB: places.data()
STOCK = {"b5c223483973cadf346830588501bda7d236e008aa8fbc70b55db7ea39efda3d"}   # LMB 0.8.1 larp.exe
STOCK9 = {"329160e345c2b8d025b65918f0e7fd07be59e6e6be2550b690f10d418cc59810"}   # LMB 0.9.1 larp_runtime.dll
HOST9 = P/"build/main091/larp_runtime.dll"
HOST, PLUGIN = P/"build/main/larp.exe", P/"build/plugin-final/Release/modded_bodies.asi"

def sha(f):
    with open(f, "rb") as s: return hashlib.file_digest(s, "sha256").hexdigest()

def new_layout(root): return (root/"larp.exe").is_file() and (root/"larp_runtime.dll").is_file()

def override(root, value):
    """[overrides] LARP_RUNTIME_DLL in lmb.toml: set it, or take it out (None). Everything else in the file stays as it is."""
    f = root/"lmb.toml"; raw = f.read_bytes().decode("utf-8") if f.is_file() else ""; nl = "\r\n" if "\r\n" in raw else "\n"
    lines = [l for l in raw.splitlines() if not l.strip().startswith("LARP_RUNTIME_DLL")]
    if value:
        if "[overrides]" not in [l.strip() for l in lines]: lines += ["", "[overrides]"]
        at = [l.strip() for l in lines].index("[overrides]"); lines.insert(at+1, "LARP_RUNTIME_DLL = '"+str(value)+"'")
    tmp = f.with_name("lmb.toml.new"); tmp.write_bytes((nl.join(lines)+nl).encode("utf-8")); os.replace(tmp, f)

def running(root):
    out = subprocess.run([str(Path(os.environ.get("SystemRoot", r"C:\Windows"))/"System32/WindowsPowerShell/v1.0/powershell.exe"), "-NoProfile", "-Command", "Get-Process larp,larp-znver5 -EA SilentlyContinue | % Path"], capture_output=True, text=True).stdout
    return any(Path(l.strip()).is_relative_to(root) for l in out.splitlines() if l.strip())

def put(src, dst):
    """copy through a second file, so a stop half way never leaves a broken one"""
    dst.parent.mkdir(parents=True, exist_ok=True); tmp = dst.with_name(dst.name+".new"); shutil.copy2(src, tmp)
    if tmp.stat().st_size != Path(src).stat().st_size: raise SystemExit(f"copy of {dst.name} is not complete")
    os.replace(tmp, dst)

def same(a, b): return b.is_file() and a.stat().st_size == b.stat().st_size and int(a.stat().st_mtime) == int(b.stat().st_mtime)

def backup(root):
    """once a day: every file of LMB that install() or remove() changes, and the saves. The other plugins are never touched, so they are not copied"""
    tag = f"_{root.name}-{hashlib.sha256(os.path.normcase(str(root)).encode()).hexdigest()[:4]}"; to = P/"backups"/f"{datetime.date.today()}{tag}"      # each LMB its own
    if to.exists(): return to
    done, to = to, to.with_name(to.name+".new"); shutil.rmtree(to, ignore_errors=True); to.mkdir(parents=True)      # .new: a stop half way never counts as a backup
    for f in ("larp.exe", "larp_runtime.dll", "larp_hal.dll", "bin/larp.exe", "bin/larp-znver5.exe", "bin/SHA256SUMS.txt", "bin/version.json", "bin/vise.ini", "lmb.toml", "mods.ini"):
        if (root/f).is_file(): put(root/f, to/f)
    if places.data(root).is_dir(): shutil.copytree(places.data(root), to/"data", ignore=shutil.ignore_patterns("vise_addons"))
    for f in (root/"bin/plugins").glob("modded_bodies*"):
        if f.is_file(): put(f, to/"bin/plugins"/f.name)
    os.replace(to, done)
    for old in sorted(d for d in done.parent.glob("20??-??-??"+glob.escape(tag)) if d.is_dir())[:-5]: shutil.rmtree(old, ignore_errors=True)      # the five newest days stay; only folders made here, with this name
    return done

def install(root):
    from metadata_control import ENTRY, STORED
    cfg = json.loads((RUN/"VehicleForge/multi-host.json").read_text(encoding="utf-8"))
    source, private, original = RUN/"session"/cfg["provider"], Path(cfg["privateArchive"]), Path(cfg["sharedGameSource"])/"packs.rpf"
    index = json.loads((source/"index.json").read_text(encoding="utf-8"))
    if index["body"] != cfg["lastBody"]: raise SystemExit("the car set is not prepared: start the test copy once first")
    new = new_layout(root); exe, cars = root/"bin/larp.exe", root/"bin/car-bodies"; host = HOST
    if new:
        exe, host = cars/"larp_runtime.dll", HOST9
        if sha(root/"larp_runtime.dll") not in STOCK9: raise SystemExit("this LMB is not 0.9.1: nothing done")
    cars.mkdir(parents=True, exist_ok=True); keep = cars/"larp.original.exe"
    note = cars/"installed.json"
    if not new: now = sha(exe)   # our own larp.exe, this build or the one put in last time; anything else is a newer LMB and stays
    ours = ({sha(HOST)} if HOST.is_file() else set()) | ({json.loads(note.read_text(encoding="utf-8")).get("larp")} if note.is_file() else set())
    if new: pass
    elif now in STOCK: put(exe, keep)
    elif now not in ours or not keep.is_file(): raise SystemExit("bin/larp.exe is not the one of LMB 0.8.1: nothing done")
    # the start archive: whole copy once, afterwards only the changed part
    arch = cars/"packs.rpf"
    if not arch.is_file() or arch.stat().st_size != private.stat().st_size:
        whole = original if cfg.get("archiveHolds") else private      # set up by firstrun.py: the private archive holds only the part that is copied below (carhost.py), the rest comes from the game itself
        if whole.stat().st_size != private.stat().st_size: raise SystemExit("The game files changed since the first setup. Start the launcher again, it sets itself up once more.")
        if shutil.disk_usage(root).free < whole.stat().st_size+(3 << 30): raise SystemExit("The disk with your LMB folder is too full. Make 8 GB free there, then try again.")
        put(whole, arch); os.chmod(arch, 0o666)
    with open(private, "rb") as a, open(arch, "r+b") as b:
        a.seek(ENTRY); b.seek(ENTRY); part = a.read(STORED)
        if b.read(STORED) != part: b.seek(ENTRY); b.write(part)
    want = {f.relative_to(source) for f in source.rglob("*") if f.is_file()}
    dest = places.data(root)/SET
    for rel in sorted(want):
        if not same(source/rel, dest/rel): put(source/rel, dest/rel)
    for f in [f for f in dest.rglob("*") if f.is_file() and f.relative_to(dest) not in want]: f.unlink()
    if not exe.is_file() or sha(exe) != sha(host): put(host, exe)
    put(PLUGIN, root/"bin/plugins/modded_bodies.asi")
    put(P/"plugin/modded_bodies.txt", root/"bin/plugins/modded_bodies.txt")
    st = original.stat()
    (cars/"startup.env").write_text("\n".join([
        "# Car bodies: read by larp.exe at the start. Delete this file and the game starts without the cars.",
        r"VEHICLE_FORGE_STARTUP_ARCHIVE=%BIN%\car-bodies\packs.rpf", f"VEHICLE_FORGE_STARTUP_ORIGINAL={st.st_size}:{int(st.st_mtime)}",
        "VISE_NOTIFY_ONLY=1", "VISE_PRIVATE_EARLY_FRAGMENTS=1", "VISE_PRIVATE_EARLY_INFO=1", "VISE_PRIVATE_STARTUP_ADDONS=1",
        "VISE_VEHICLE_LABELS="+str(dest/"vehicles.lang"), "VISE_STARTUP_RESOURCES="+str(dest/"resources.tsv"),
        "LARP_TTAS_SPINFIX=0", "LARP_RECOMP_SYNC=0", ""]), encoding="utf-8")
    if new: override(root, exe)
    (cars/"installed.json").write_text(json.dumps({"date": str(datetime.datetime.now())[:19], "models": index["models"], "larp": sha(exe)}, indent=1), encoding="utf-8")
    print(f"{len(index['models'])} cars are in {root}")

def remove(root):
    cars, dest = root/"bin/car-bodies", places.data(root)/SET
    if new_layout(root):
        override(root, None)
        if (cars/"larp_runtime.dll").is_file(): (cars/"larp_runtime.dll").unlink()
    note = cars/"installed.json"; ours = ({sha(HOST)} if HOST.is_file() else set()) | ({json.loads(note.read_text(encoding="utf-8")).get("larp")} if note.is_file() else set())
    if (cars/"larp.original.exe").is_file() and (root/"bin/larp.exe").is_file() and sha(cars/"larp.original.exe") in STOCK and sha(root/"bin/larp.exe") in ours: put(cars/"larp.original.exe", root/"bin/larp.exe")
    for f in [cars/"startup.env", cars/"packs.rpf", cars/"installed.json", root/"bin/plugins/modded_bodies.asi", root/"bin/plugins/modded_bodies.txt", *(f for f in dest.rglob("*") if f.is_file())]:
        if f.is_file(): f.unlink()
    print("the cars are out, LMB is as it was")

if __name__ == "__main__":
    root = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else MAIN
    if root is None: raise SystemExit("Choose your LMB folder first.")
    if not (root/"bin/larp.exe").is_file() and not new_layout(root): raise SystemExit("no LMB in "+str(root))
    if sys.argv[1] == "status":
        f = root/"bin/car-bodies/installed.json"; print(f.read_text(encoding="utf-8") if f.is_file() else "no cars in "+str(root)); raise SystemExit
    if running(root): raise SystemExit("the game is running: close it first")
    if sys.argv[1] == "install": print("backup:", backup(root)); install(root)
    elif sys.argv[1] == "remove": remove(root)
