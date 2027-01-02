"""firstrun.py: the first setup. Makes everything the build needs out of the user's own game. No window code: setupwin.py asks needed() and check() and starts this file as a program of its own.
    needed()  what is still missing, in sentences; empty = ready. Reads a few small files, changes nothing
    check()   what is in the way, in sentences that say what to do
    run()     does it; lines "@@ 0.35 Text". Can be stopped or cut off at any point: every step writes beside its place and moves the finished thing in, and tools/runner-key.txt comes last
What it makes in appdata/Local/VehicleForge: References and GameData (21 MB, the parts of the game a car is built on), Runners/<key> (where the cars gather) and GameEnvironments/<key>-overlay (the start archive, only its changing part: carhost.py).
The game folder is only read."""
import contextlib, ctypes, hashlib, json, os, shutil, sys, tempfile, time, traceback
from pathlib import Path
import steps
places = steps.places; ROOT = steps.ROOT
V, KEY = ROOT/"appdata/Local/VehicleForge", ROOT/"tools/runner-key.txt"
NAME, BUILD, TITLE_SIZE = "GTA VI 1.0.2.1", "1.0.2.1", 120181760          # name of the profile, version, length of the game's program in that version (the exact check is in run())
TITLE, ARCHIVES = "game_scarlett_master.exe", ("common.rpf", "levels.rpf", "packs.rpf", "data.rpf")
HANDLING = "4d7adac9aba0ed0e68e7f182caefe062a41176b8456ab84312cb376aaef8becd.handling"
EMPTY = "# cars and bodies, written by the car launcher (format: load_bodies in plugin/modded_bodies.cpp)\nenginesound|on\n"

class Stop(Exception): pass          # its text is a sentence for the user

# ---------- what is there ----------
_kept = {}
def _json(f):
    """a small file's content, {} when it is missing or broken; read again only when the file changed"""
    try: s = os.stat(f); mark = (s.st_mtime_ns, s.st_size)
    except OSError: return {}
    if _kept.get(str(f), (0,))[0] != mark:
        try: d = json.loads(Path(f).read_text(encoding="utf-8"))
        except (OSError, ValueError): return {}
        _kept[str(f)] = (mark, d if isinstance(d, dict) else {})
    return _kept[str(f)][1]
def _same(a, b): return os.path.normcase(os.path.normpath(str(a))) == os.path.normcase(os.path.normpath(str(b)))
def _fits(old, new):
    """is the game folder that LMB plays (new) the one the setup was made from (old), or a view or copy of it: the game's program and start archive with the same size and time (to the second, as tolmb.py writes it into startup.env)"""
    if not new or _same(old, new): return True
    try: return all((a.st_size, int(a.st_mtime)) == (b.st_size, int(b.st_mtime)) for a, b in ((os.stat(Path(old)/n), os.stat(Path(new)/n)) for n in (TITLE, "packs.rpf")))
    except OSError: return False
def _stamp(f): s = os.lstat(f); return [s.st_size, s.st_mtime_ns, s.st_ctime_ns, s.st_dev, s.st_ino]       # as file_stamp in local_game_resources.py

def _index():
    """the file that says what was read from the game (cache_path in game_resources.py)"""
    p = _json(V/"GameData/profiles-v1.json"); row = (p.get("profiles") or {}).get(p.get("active")) or {}
    if not row: return {}
    return _json(V/"GameData"/("reference-"+hashlib.sha256(json.dumps([BUILD, *(row.get(k, "") for k in ("title", "catalog", "changeset"))]).encode()).hexdigest()+".json"))
def _read_ok(game):
    """"" = the parts of the game are there and fit to its files as they are now"""
    d = _index()
    if not d: return "The launcher has not read your GTA 6 yet."
    try:
        src = Path(d["source"]); title = Path(d["title"]); was = d["sourceInputs"]
        if not _fits(title.parent, game): return "Your game program plays another GTA 6 folder now, and the launcher has not read that one yet."
        if not _same(src.parent, V/"References") or not d["handlingReady"] or not d["startupInputsComplete"] or not (V/"GameData/VerifiedInputs"/HANDLING).is_file() or not all((src/n).is_file() for n in d["preparedFiles"]): return "Some of the parts read from your GTA 6 are missing."
    except (KeyError, TypeError): return "The launcher has not read your GTA 6 yet."
    try:
        if _stamp(title) != was["title"] or any(_stamp(title.with_name(n)) != was[n] for n in ARCHIVES): return "The files of your GTA 6 changed, so the launcher has to read them again."
    except (OSError, KeyError): return "The files of your GTA 6 are not where they were."
    return ""
def _key():
    try: k = KEY.read_text(encoding="utf-8").strip()
    except (OSError, ValueError): return ""
    return k if len(k) == 24 and set(k) <= set("0123456789abcdef") else ""
def _place_ok(key, game):
    base = V/"Runners"/key/"VehicleForge"; cfg = _json(base/"multi-host.json") if key else {}
    try:
        ok = cfg and _json(base/"runner.json") and _same(cfg["root"], base.parent/"session") and _same(Path(cfg["privateArchive"]).parent.parent, V/"GameEnvironments") and Path(cfg["privateArchive"]).is_file() and cfg["lastBody"]
        if ok and not (_same(Path(cfg["arguments"][1]).parent, cfg["sharedGameSource"]) and _fits(cfg["sharedGameSource"], game)): return "Your game program plays another GTA 6 folder now, and the place for your cars still belongs to the old one."
    except (KeyError, TypeError, IndexError): ok = False
    return "" if ok else "The place where your cars are put together is not made yet."
def needed():
    game = places.game(); return [t for t in (_read_ok(game), _place_ok(_key(), game)) if t]

# ---------- what is in the way ----------
def _gb(n): return f"{max(1, -(-n//(1 << 30)))} GB"
def _reparse(p):
    """the first folder on the way to p that is a link or belongs to a cloud drive: Vehicle Forge refuses those"""
    for x in (p, *p.parents):
        try:
            if getattr(os.lstat(x), "st_file_attributes", 0) & 0x400: return x
        except OSError: pass
def check():
    out = []; lmb = places.lmb(); game = places.game()
    if not lmb or not lmb.is_dir(): out.append("Choose where you play first (LMB, Tequila or CNF).")
    elif not game: out.append("The program you play with does not know your game yet. Start it once, let it find GTA 6, then come back.")
    elif not (game/TITLE).is_file(): out.append(f"GTA 6 is not in the folder that the program you play with uses ({game}). Connect that disk, or start that program once and choose the game folder there.")
    else:
        gone = [n for n in ARCHIVES if not (game/n).is_file()]
        if gone: out.append(f"Your GTA 6 folder is not complete: {', '.join(gone)} is missing in {game}. Put the missing files back, then try again.")
        elif (game/TITLE).stat().st_size != TITLE_SIZE: out.append("This is another version of GTA 6. The launcher works only with version 1.0.2.1. Choose a program that plays that version.")
        if str(game).startswith("\\\\"): out.append("Your GTA 6 is on another computer. Copy it to a disk of this PC first.")
    if steps.game_running(): out.append("GTA 6 is running. Close the game first.")
    link = _reparse(ROOT)
    if link: out.append(f"The launcher is in a folder that is only a link or belongs to a cloud drive ({link}). Move it to a normal folder, for example C:\\Games.")
    if not ctypes.windll.kernel32.IsProcessorFeaturePresent(40): out.append("The processor of this PC is too old: it can't do AVX2, which reading the game files needs. The launcher can't work on this PC.")
    try:      # 2 GB for the setup and the first cars; the start archive in LMB is a full copy, made with the first car
        want = {ROOT: 2 << 30}; pack = game/"packs.rpf" if game else None
        if lmb and lmb.is_dir() and pack and pack.is_file():
            there = places.bodies(lmb)/"packs.rpf"; more = (0 if there.is_file() else pack.stat().st_size)+(3 << 30)
            if os.stat(lmb).st_dev == os.stat(ROOT).st_dev: want[ROOT] += more
            else: want[lmb] = more
        for p, n in want.items():
            free = shutil.disk_usage(p).free
            if free < n: out.append(f"The disk {p.drive} is too full: {_gb(n)} must be free, and only {free/(1 << 30):.1f} GB are. Make room there, then try again.")
    except OSError: out.append("The free space on your disk can't be read. Restart the PC, then try again.")
    return out

# ---------- the steps ----------
def say(share, text): print(f"@@ {share:.2f} {text}", flush=True)

@contextlib.contextmanager
def _alone():
    """one setup at a time; Windows gives the lock back when the program ends, however it ends"""
    import msvcrt
    V.mkdir(parents=True, exist_ok=True)
    with open(V/"first-setup.lock", "a+b") as f:
        f.seek(0)
        try: msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError: raise Stop("The first setup is running already. Wait until it is done.")
        try: yield
        finally: f.seek(0); msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)

def _forge():
    """Vehicle Forge's own modules, from the copy the builds use"""
    f = steps.FORGE; sys.path[:0] = [str(steps.TOOLS), str(f), str(f/"studio"), str(f/"compiler"), str(f/"research")]
    import carhost; carhost.use(); return carhost
def _runtime():
    """vcruntime140.dll for the small program that reads the game: Windows has it when any Visual C++ runtime is installed, else Python's own goes next to it"""
    if (Path(os.environ.get("SystemRoot", r"C:\Windows"))/"System32/vcruntime140.dll").is_file(): return
    src = next((p for p in (Path(sys.base_prefix)/"vcruntime140.dll", Path(sys.executable).with_name("vcruntime140.dll")) if p.is_file()), None)
    for d in (ROOT/"src/vehicle-forge/tools", ROOT/"src/vehicle-forge-rims/tools"):
        if not d.is_dir() or (d/"vcruntime140.dll").is_file(): continue
        if not src: raise Stop("Windows is missing the \"Microsoft Visual C++ Redistributable\" (x64). Install it from microsoft.com, then try again.")
        shutil.copyfile(src, d/"vcruntime140.new"); os.replace(d/"vcruntime140.new", d/"vcruntime140.dll")

def _sweep():
    """what a stopped setup left behind: only things of this setup that nothing points to"""
    data = V/"GameData"; used = {os.path.normcase(str(_json(f).get("source", ""))) for f in data.glob("reference-*.json")} if data.is_dir() else set()
    for d in (V/"References").glob("tmp*"):
        if d.is_dir() and os.path.normcase(str(d)) not in used: shutil.rmtree(d, ignore_errors=True)
    for d in (data, data/"VerifiedInputs"):
        for f in d.glob("tmp*"):
            if f.is_file(): f.unlink(missing_ok=True)
    for d in (V/"GameEnvironments").glob(".first-*"): shutil.rmtree(d, ignore_errors=True)
    f = data/"profiles-v1.json"
    if f.is_file() and not _json(f): f.unlink()      # cut off while it was written; made anew below

def _read_game(game):
    """References and GameData, with the same functions as "forge.py resources", but without its search through the whole game folder"""
    import game_resources, reference_data
    from local_game_resources import LocalGameResources
    title = game/TITLE; reader = LocalGameResources(title); say(.05, "Checking the version of your GTA 6")
    try: reader.verify_title()
    except ValueError: raise Stop("This is another version of GTA 6. The launcher works only with version 1.0.2.1. Choose a program that plays that version.")
    say(.15, "Reading the list of cars"); changeset, note = reader.changeset(authorized_protected_read=True); print(note)
    say(.25, "Reading the car parts"); catalog, note = reader.catalog(); print(note)
    row = dict(directory=str(game), title=str(title), catalog=str(catalog), changeset=str(changeset)); say(.35, "Reading the car the new ones are built on")
    reference_data.prepare(row["title"], row["catalog"], row["changeset"], profile=row, reuse=True, progress=lambda t: say(.6 if "andling" in t else .7, "Reading how the cars drive" if "andling" in t else "Checking what was read"))
    game_resources.save(NAME, row)

def _make_place(game, H):
    """where the cars gather. An older place (with a larp.exe of its own) and the cars in it stay; only the game folder in it is set anew"""
    from metadata_append import BASE_SHA
    from vehicle_runtime import runners as R
    say(.75, "Making the place for your cars"); key = _key()
    if not key or not _json(V/"Runners"/key/"VehicleForge/runner.json"): key = hashlib.sha256(("cars only "+os.path.normcase(str(ROOT))).encode()).hexdigest()[:24]
    base = V/"Runners"/key/"VehicleForge"; base.mkdir(parents=True, exist_ok=True); whole = game/"packs.rpf"; cfg = dict(_json(base/"multi-host.json"))
    if not _json(base/"runner.json"): R.save(base/"runner.json", dict(version=1, executable="", label="Cars only", carsOnly=True))
    session = base.parent/"session"
    for d in (session/"logs", session/"cache", (session/R.PROVIDER).parent): d.mkdir(parents=True, exist_ok=True)
    folder = V/"GameEnvironments"/(key+"-overlay"); pack = folder/"packs.rpf"; say(.8, "Making the start files for your cars"); made = False
    if not (pack.is_file() and pack.stat().st_size == whole.stat().st_size and H.part(pack)[0] in {BASE_SHA, cfg.get("lastBody")}):
        if pack.is_file() and not H.ours(base): raise Stop("The start files of your cars are damaged. Move the folder \"appdata\" next to the launcher to another place, then try again.")      # a place made the old way: not ours to replace
        folder.parent.mkdir(exist_ok=True); new = Path(tempfile.mkdtemp(prefix=".first-", dir=folder.parent)); H.make(whole, new/"packs.rpf")
        folder.mkdir(exist_ok=True); (new/"packs.rpf").replace(pack); shutil.rmtree(new, ignore_errors=True); made = True
    last = BASE_SHA if made or not cfg else H.part(pack)[0]; title = str(game/TITLE)
    cfg.update(root=str(session), process=cfg.get("process", "larp.exe"), privateArchive=str(pack), arguments=["run", title, "--execute", "--", "-skipToIIS"], provider=R.PROVIDER, lastBody=last, archiveOverlay="startup-v1", sharedGameSource=str(game),
               environment={"VISE_NOTIFY_ONLY": "1", "VISE_PRIVATE_EARLY_FRAGMENTS": "1", "LARP_CACHE_DIR": str(session/"cache"), "LARP_DATA_DIR": str(session/"data")})
    if H.ours(base): cfg["archiveHolds"] = H.HOLDS
    R.save(base/"multi-host.json", cfg); return key

def _finish(key):
    """everything once more through the builder's own checks; only then the key"""
    from reference_data import environment, handling_ready, reference, stock_ids
    from vehicle_runtime import runners as R
    say(.9, "Checking everything"); environment(R.HOME); handling_ready(R.HOME); [reference(n) for n in ("phoenix.zft", "phoenix_hi.zft", "phoenix_mid.zft")]
    if len(set(stock_ids(R.HOME))) != 327: raise ValueError("Invalid stock index")
    R.require(key)
    for d in (ROOT/"tools/logs", ROOT/"cars", ROOT/"downloads"): d.mkdir(parents=True, exist_ok=True)
    if not steps.LIST.is_file(): steps.LIST.parent.mkdir(parents=True, exist_ok=True); _put(steps.LIST, EMPTY)
    base = R.directory(key)
    for f in (*Path(_index()["source"]).iterdir(), *(V/"GameData").rglob("*"), base/"runner.json", base/"multi-host.json"):      # all of it really on the disk before the key says "ready" (power cut)
        if f.is_file(): _flush(f)
    if _key() != key: _put(KEY, key)
def _flush(f):
    with open(f, "r+b") as s: os.fsync(s.fileno())
def _put(f, text): t = f.with_name(f.name+".new"); t.write_text(text, encoding="utf-8"); _flush(t); os.replace(t, f)

def run():
    if not places.read().get("agreed"): raise Stop("Tick the box that says this is your own copy of GTA 6 first. Without it the launcher does not read the game files.")
    if not needed(): say(1, "Everything is ready"); return
    bad = check()
    if bad: raise Stop(" ".join(bad))
    with _alone():
        say(.01, "Getting ready"); game = places.game(); _sweep(); _runtime(); H = _forge()
        _read_game(game); _finish(_make_place(game, H)); left = needed()
        if left: raise ValueError("still needed: "+" ".join(left))
        say(1, "Everything is ready")

def main():
    os.environ.update({k: v for k, v in steps.env().items() if k in ("LOCALAPPDATA", "APPDATA", "PYTHONNOUSERSITE", "PYTHONUTF8")}); sys.stdout.reconfigure(encoding="utf-8", errors="replace"); t = time.time()
    try: run(); print(f"done in {time.time()-t:.1f} s"); return 0
    except Stop as e: print(e, flush=True); return 1
    except Exception as e:
        traceback.print_exc(file=sys.stdout)
        if isinstance(e, OSError) and (e.errno == 28 or getattr(e, "winerror", 0) in (39, 112)): last = "The disk is full. Make room on it, then try again."
        elif isinstance(e, PermissionError): last = "A file could not be opened. Close GTA 6 and LMB, look whether a virus scanner blocks the launcher, then try again."
        elif isinstance(e, OSError): last = "A file could not be read or written. Check that the disks with GTA 6 and the launcher are connected, then try again."
        else: last = "Your GTA 6 files could not be read as expected. Check the game files, then try again."
        print(last, flush=True); return 1
if __name__ == "__main__": sys.exit(main())
