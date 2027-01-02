"""steps.py: what the launcher does with a car: take the file in, turn it, build it, put it into the game. No window code here.
Runs the project's own scripts (tools/scripts). Everything raised as Problem is a sentence for the user."""
import ctypes, datetime, hashlib, json, os, re, shutil, struct, subprocess, sys, threading, time, traceback, zipfile
from ctypes import wintypes
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(Path(__file__).parent))
import areas, buildhooks, carparts, edits, extras, fit, partnames, rooftop, unmerge, zones
CARS, DOWN, LOGS, TOOLS = Path(os.environ.get("RCB_CARS") or ROOT/"cars"), ROOT/"downloads", Path(os.environ.get("RCB_LOGS") or ROOT/"tools/logs"), ROOT/"tools/scripts"   # RCB_CARS, RCB_LOGS: other folders, for tests
sys.path.append(str(TOOLS)); import places
PY, LIST = next((p for p in (ROOT/"tools/python/python.exe", ROOT/"tools/venv/Scripts/python.exe") if p.is_file()), Path(sys.executable)), ROOT/"plugin/modded_bodies.txt"
SCRIPTS = ("forge.py", "bodyonly.py", "livery.py", "livery_c.py", "lampfix.py", "lampauto.py", "lampbright.py", "holes.py", "closeholes.py", "lightglass.py", "insideglass.py", "refit.py", "lampskin.py", "platefit.py", "seatfit.py", "gta5paint.py", "gta5gloss.py", "outside.py", "kitparts.py", "laserbeam.py")   # what a build runs
OWN_RIMS = True                      # the one switch for the model's own rims. True: builds use the copy of Vehicle Forge that knows rims; False: everything as before, no car gets its own rims and the window doesn't offer them
FORGE, RIM_TOOLS = ROOT/("src/vehicle-forge-rims" if OWN_RIMS else "src/vehicle-forge"), ROOT/"tools/scratch-rims/build"       # RIM_TOOLS: forge.py for that copy, addrims.py, rimfit.py, rimhub.py
FORGE_RUN = RIM_TOOLS/"forge.py" if OWN_RIMS else "forge.py"      # compile, install, remove, stage: the checks of the original refuse a car with rims, also when only another car is put in
for _d in (CARS, DOWN, LOGS): _d.mkdir(parents=True, exist_ok=True)      # a new PC has none of them
MAX = 100                            # how many models fit into the game. Our larp.exe gives it 500 places (more_models.hpp), 327 are its own; 123 were tried in the game, but mostly copies of one car. The only place with this number: every check and every sentence of the window reads it from here
PROGRAMS = {".exe", ".dll", ".asi", ".bat", ".cmd", ".ps1", ".vbs", ".js", ".lnk", ".msi", ".scr", ".com", ".hta", ".jar"}
NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)

class Problem(Exception): pass

def env():
    e = dict(os.environ); w = str(ROOT)
    e.update(LOCALAPPDATA=w+r"\appdata\Local", APPDATA=w+r"\appdata\Roaming", PYTHONNOUSERSITE="1", PYTHONUTF8="1", PIP_CONFIG_FILE="nul", FAST="1")
    return e

PROGRESS = None                      # (share 0..1, text) of the big button; progress.py reads it
_start = 0.                          # where the next part of the same job begins: build() first, then install()
PREPARE = [("Cutting out the body", 4.6), ("Making the lamps glow", 1.2), ("Closing see-through places", 9.4), ("Cutting the liveries", 11), ("Sorting lamps", 1), ("Sorting doors", 10.6), ("Fitting seats", 5.6), ("Putting on the model's rims", 4)]   # steps and seconds, measured 2026-12-26
COMPILE = [("Building the game files", 1.7), ("Native build", .1), ("Project validation", .6), ("Source geometry", 3.3), ("High LOD · Materials", 3.3), ("High LOD · Geometry", 14), ("Medium LOD · Materials", 1.4), ("Medium LOD · Geometry", 3.3), ("Base LOD · Materials", .7), ("Base LOD · Geometry", 1.9), ("Metadata", .7), ("Package", .1), ("Native Compatibility", .5)]
INGAME = [("Putting the car in", 7), ("Preparing the game", 3), ("Start files:", 8), ("Copying into", 2)]
def track(say, rows, a, b):
    """say() that also moves PROGRESS from a to b, by the seconds in rows; a text that is not in rows leaves the share as it is"""
    total = sum(t for _, t in rows) or 1; now = [-1, 0]; last = [a]
    def tell(text):
        global PROGRESS
        i = next((i for i in range(max(now[0], 0), len(rows)) if str(text).startswith(rows[i][0])), None)
        if i is not None: now[:] = (i, now[1]+1) if i == now[0] else (i, 0)      # the same step again (one car after the other): a bit further inside it
        if i is not None: last[0] = a+(b-a)*(sum(t for _, t in rows[:i])+rows[i][1]*(1-.8**now[1]))/total
        PROGRESS = (round(last[0], 4), str(text)); say(text)
    return tell

def run(name, *args, log=None, need=True, say=None, safe=False):
    """one of the project's scripts; its text comes back"""
    out = []
    p = subprocess.Popen([str(PY), "-I" if safe else "-B", str(TOOLS/name), *map(str, args)], cwd=ROOT, env=env(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", creationflags=NOWIN)
    for line in p.stdout:
        out.append(line)
        if say and line.startswith("@@ "): say(line[3:].strip())
    p.wait(); text = "".join(out)
    if log: (LOGS/log).write_text(text, encoding="utf-8")
    if need and p.returncode: raise Problem(reason(text))
    return text

def reason(text):
    """the last line that says something, without Python's own words"""
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    last = next((l for l in reversed(lines) if not l.startswith(("File ", "^", "~"))), "It stopped without a message.")
    last = re.sub(r"^\w*(Error|Exception|Exit)\w*: ", "", last)
    if "Protected entry" in last or "RSC7" in last or "readable OPEN" in last: return "This car file is locked (encrypted) by its maker. Only unlocked car files work."
    if "MemoryError" in text: return "There was not enough free memory. Close the game and big programs, then try again."
    if any(x in text for x in ("resource allocation exhausted", "no room for pool", "color lists don't fit", "Invalid startup resource size", "pool overflow")): return "The game's start files are full, so one more car does not fit. Take a car out first."
    if "collision" in last or "colliding" in last: return "The game already uses the name of this car for something else. Add the car once more with another name."
    return last[:400]

def load(f, default=None):
    try: return json.loads(Path(f).read_text(encoding="utf-8-sig"))
    except FileNotFoundError: return default
SAVING = threading.Lock()
def save(f, data):
    f = Path(f); t = f.with_name(f"{f.name}.{os.getpid()}.new"); text = json.dumps(data, indent=1, ensure_ascii=False)
    with SAVING:      # two searches may save the same file at once; and Windows refuses the swap while somebody reads it
        t.write_text(text, encoding="utf-8")
        for again in range(20):
            try: os.replace(t, f); return
            except PermissionError:
                if again == 19: t.unlink(missing_ok=True); raise
                time.sleep(.02)
def slug(text): return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:28] or "car"
def of(car): return os.path.relpath(car, ROOT/"cars").replace("\\", "/")      # what the scripts that take a car's name need: its folder seen from cars/
def free_name(folder, name):
    n, k = name, 2
    while (folder/n).exists(): n = f"{name}-{k}"; k += 1
    return n

# ---------- 1. the file ----------
TAR = os.environ.get("SystemRoot", r"C:\Windows")+r"\System32\tar.exe"
UNRAR = os.environ.get("ProgramFiles", r"C:\Program Files")+r"\WinRAR\UnRAR.exe"           # Windows' own tar can't open every .rar; used only when WinRAR is there
def names_in(path):
    ext = path.suffix.lower()
    if ext in (".zip", ".oiv"):
        try:
            with zipfile.ZipFile(path) as z: return z.namelist()
        except zipfile.BadZipFile: raise Problem("This archive can't be opened: the file is damaged or not complete.")
    if ext in (".rar", ".7z"):
        r = subprocess.run([TAR, "-tf", str(path)], capture_output=True, creationflags=NOWIN)
        if r.returncode and ext == ".rar" and Path(UNRAR).is_file(): r = subprocess.run([UNRAR, "lb", "-inul", "-p-", "--", str(path)], capture_output=True, creationflags=NOWIN)
        if r.returncode: raise Problem("This archive can't be opened. It may have a password. Unpack it yourself, then drag the unpacked folder into this window.")
        return r.stdout.decode("utf-8", "replace").splitlines()
    return [path.name]

def scan(folder):
    """Windows Defender over the copy; no Defender = no scan (then this says so)"""
    base = Path(os.environ.get("ProgramData", r"C:\ProgramData"))/"Microsoft/Windows Defender/Platform"
    exe = sorted(base.glob("*/MpCmdRun.exe")) if base.is_dir() else []
    exe = exe[-1] if exe else Path(r"C:\Program Files\Windows Defender\MpCmdRun.exe")
    if not exe.is_file(): return None
    r = subprocess.run([str(exe), "-Scan", "-ScanType", "3", "-File", str(folder), "-DisableRemediation"], capture_output=True, text=True, errors="replace", creationflags=NOWIN)
    if r.returncode == 0: return True
    if "found" in r.stdout.lower() and "no threats" not in r.stdout.lower(): return False
    return None

def take_in(path, say=print):
    """copies a file or folder into a new folder of its own under downloads/, looks for programs, checks it for viruses"""
    path = Path(path)
    if not path.exists(): raise Problem("This file is not there any more.")
    files = [path] if path.is_file() else [f for f in path.rglob("*") if f.is_file()]
    if not files or sum(f.stat().st_size for f in files) > 3 << 30: raise Problem("Choose one car: a .zip, .rar, .7z, .rpf or .yft file, or its folder.")
    for f in files:
        for n in names_in(f):
            if Path(n).suffix.lower() in PROGRAMS: raise Problem(f"There is a program in this download ({Path(n).name}). A car file never needs one, so the launcher won't use it.")
    into = DOWN/free_name(DOWN, slug(path.stem)); into.mkdir(parents=True); say("Copying the file")
    for f in files:
        if path.is_dir(): t = into/f.relative_to(path); t.parent.mkdir(parents=True, exist_ok=True)
        else: t = into/f.name
        if f.suffix.lower() == ".7z" or f.suffix.lower() == ".rar" and f.stat().st_size < 1 << 30: seven(f, t.parent)      # unpacked once, not again at every step
        else: shutil.copyfile(f, t)
    say("Checking for viruses"); ok = scan(into)
    if ok is False: raise Problem("Windows Defender found something bad in this file. The launcher won't use it. Delete the download.")
    return into, ok

def seven(f, into):
    for n in names_in(f):
        n = n.replace("\\", "/")
        if n.startswith("/") or ":" in n or ".." in n.split("/"): raise Problem("This archive has unsafe file names in it.")
    r = subprocess.run([TAR, "-xf", str(f), "-C", str(into)], capture_output=True, creationflags=NOWIN)
    if r.returncode and f.suffix.lower() == ".rar" and Path(UNRAR).is_file(): r = subprocess.run([UNRAR, "x", "-inul", "-p-", "-o+", "--", str(f), str(into)+os.sep], capture_output=True, creationflags=NOWIN)
    if r.returncode: raise Problem("This archive can't be opened. Unpack it yourself, then drag the unpacked folder into this window.")

OTHER_GAME = {".dff": "GTA San Andreas or Vice City", ".txd": "GTA San Andreas or Vice City", ".wft": "GTA 4", ".wtd": "GTA 4", ".kn5": "Assetto Corsa", ".pmx": "a dance program", ".scs": "Euro Truck Simulator", ".jbeam": "BeamNG", ".carbin": "Forza", ".modelbin": "Forza", ".vehicle": "another car tool"}
def no_car(download):
    """what a download without a GTA 5 car is instead, in one sentence"""
    names = []
    for f in Path(download).rglob("*"):
        if f.is_file():
            try: names += names_in(f)
            except (Problem, zipfile.BadZipFile): pass
    ext = [Path(n).suffix.lower() for n in names]; has = lambda *e: any(x in ext for x in e); game = next((OTHER_GAME[x] for x in ext if x in OTHER_GAME), None)
    if game: return f"This model is made for {game}. The launcher needs a car for GTA 5 (a .yft file)."
    if has(".fbx", ".obj", ".blend", ".3ds", ".glb", ".gltf", ".max", ".stl"): return "This is a plain 3D model, not a game car. The launcher needs a car for GTA 5 (a .yft file)."
    if has(".ydr", ".ydd", ".ymap", ".ytyp"): return "There is no car in this file. It holds other things for GTA 5, such as clothes, objects or a map."
    if has(".lua", ".cs", ".luau", ".fxap") and not has(".rpf"): return "This download holds only scripts, no car. The launcher needs the car's model (a .yft file)."
    if has(".ytd"): return "This download holds only pictures (a livery or textures), no car. Add the car itself. You can add the pictures as a livery later."
    if has(".meta", ".xml", ".ini"): return "This download holds only settings, no car. The launcher needs the car's model (a .yft file)."
    return "There is no GTA 5 car in this file. It needs a .yft car model."
KIND = (("bike", re.compile(r"^(handlebars?|forks?(_[ul])?|swingarm|bikechain|chain|pedal_[lr]|crank)$", re.I), "a motorbike or bicycle"), ("boat", re.compile(r"^(rudder\d?|transom|propeller|static_prop\d?|moving_prop\d?|boat_.*)$", re.I), "a boat"),
        ("aircraft", re.compile(r"^(rotor_(main|rear).*|airscrew.*|aileron_.*|elevator(_[lr])?|prop_\d|wing_[lr]f?|tail_?plane|static_?rotor.*|gear_door_.*)$", re.I), "a plane or helicopter"), ("trailer", re.compile(r"^(attach_male|trailer_legs?)$", re.I), "a trailer"))
def what_is(names, kind=""):
    """None for a car, else what the model is"""
    n = set(names); t = kind.upper().removeprefix("VEHICLE_TYPE_"); wheels = {x for x in n if re.fullmatch(r"wheel_[lr][fr]", x, re.I)}
    said = {"BIKE": "a motorbike or bicycle", "BICYCLE": "a motorbike or bicycle", "BOAT": "a boat", "SUBMARINE": "a boat", "PLANE": "a plane or helicopter", "HELI": "a plane or helicopter", "BLIMP": "a plane or helicopter", "TRAILER": "a trailer", "TRAIN": "a train", "QUADBIKE": "a quad bike"}.get(t)
    if said and (len(wheels) < 4 or t not in ("TRAILER",)): return said
    return next((w for _, r, w in KIND if any(r.match(x) for x in n)), None) if len(wheels) < 4 else None

def models(download):
    """[(model name, bytes)], the biggest car first"""
    text = run("forge.py", "gta5-list", download, log=f"l-{download.name}.log"); size = {}
    for m in re.finditer(r"^\s*(\d+) (.+?)(_hi)?\.yft\s*$", text, re.M):
        if "vehiclemods" in m[2] or "_mods.rpf" in m[2]: continue
        k = m[2].rsplit("/", 1)[-1]; size[k] = max(size.get(k, 0), int(m[1]))
    if not size: raise Problem(no_car(download))
    return sorted(size.items(), key=lambda k: -k[1])

def optional_parts(car, doc):
    """the parts of this model that GTA 5 can switch on and off, see extras.py"""
    return extras.facts(car, doc, lambda model: json.loads(run(Path(extras.__file__), DOWN/doc["download"], model, need=False, safe=True).strip().splitlines()[-1]))

def convert(download, model, name, maker="", year="", author="", say=print):
    """makes cars/<name>/ with vehicle.glb and launcher.json"""
    import numpy as np
    car = CARS/free_name(CARS, slug(name)); say("Reading the car")
    text = run("newcar.py", download, car, maker or "Car", name, year or "2020", author or "unknown", "own file", model+".yft", log=f"n-{car.name}.log", need=False)
    if (car/"vehicle.glb").is_file():                       # say what it is when it is no car, whatever went wrong on the way
        g = edits.Glb(car/"vehicle.glb").g; bones = {(x.get("name") or "").lower() for x in g["nodes"]}; no = what_is(bones, ((g.get("extras") or {}).get("vehicle") or {}).get("type") or "")
        if no: raise Problem(f"This model is {no}. Only cars work.")
    if not (car/"vehicle.glb").is_file() or not (car/"settings.json").is_file() or not (car/"import.vehicle").is_file(): raise Problem(reason(text))
    said = [l[6:].strip() for l in text.splitlines() if l.startswith("@note ") and not extras.NOTE.search(l)]; s = load(car/"settings.json"); s["exclude"] = [n for n in s["exclude"] if not extras.is_one(n) and not re.fullmatch(r"((head|tail|brake|reversing|extra)light|indicator)_l[1-4]", n, re.I)]; c = load(car/"import.vehicle")["config"]
    if len(c.get("wheel_measurements", {})) < 4: raise Problem("The places of the four wheels are missing in this car file, so it can't be used.")
    wheels = {k: list(v.get("center") or v["point"]) for k, v in c["wheel_measurements"].items()}; notes = []
    try: wheels, notes = fit.centres(car/"vehicle.glb", wheels, s["exclude"])
    except (ValueError, KeyError, IndexError, np.linalg.LinAlgError): pass      # an arch that can't be read: the file's own places stay
    if any(np.abs(np.subtract(wheels[k], v.get("center") or v["point"])).max() > 1e-4 for k, v in c["wheel_measurements"].items()):
        p = load(car/"import.vehicle")                      # the build reads the places here
        for t in ("wheels", "wheel_measurements"):
            for k, v in wheels.items():
                if k in p["config"].get(t, {}): p["config"][t][k].update({w: v for w in ("point", "center") if w in p["config"][t][k]})
        save(car/"import.vehicle", p)
    doc = dict(version=1, name=name, maker=maker, year=year, author=author, download=download.name, model=s["model"], paint=s["paint"], exclude=s["exclude"], edits=[],
               wheels=wheels, host=None, rims="", state="new")
    say("Looking at the optional parts")
    try: extras.start(doc, optional_parts(car, doc))
    except Exception: (LOGS/f"optional-{car.name}.log").write_text(traceback.format_exc(), encoding="utf-8")      # the car still works, with all of them on
    notes += said
    if any(re.fullmatch(r"wheel_[lr]m\d?", b) for b in bones): notes.append("This car has more than four wheels. The game puts wheels only on the front and rear axle.")
    seat = next((x["extras"]["pivot"] for x in g["nodes"] if x.get("name", "").lower() == "steeringwheel" and (x.get("extras") or {}).get("pivot")), None) or next((x["extras"]["pivot"] for x in g["nodes"] if x.get("name", "").lower() == "seat_dside_f" and (x.get("extras") or {}).get("pivot")), None)
    if seat and seat[0] > .15: notes.append("The steering wheel is on the right side in this car file. In the game the driver still sits on the left.")
    try: doc["paint"] = s["paint"] = body_paint(car, doc["exclude"], s["paint"])
    except Exception: (LOGS/f"paint-{car.name}.log").write_text(traceback.format_exc(), encoding="utf-8")
    if not s["paint"]: notes.append("No body color was found. Click the body on the page Colors and choose \"Body color\".")
    if notes: doc["notes"] = list(dict.fromkeys(notes))
    if odd_size(doc): raise Problem("This car file is not the size of a car: "+odd_size(doc).split("(")[1].split(")")[0]+". It was probably saved in the wrong unit, like centimeters. Please use another file of this car.")
    say("Measuring the wheels"); m = fit.measure(car/"vehicle.glb", doc["wheels"], doc["exclude"]); doc["measured"] = m; doc["fit"] = fit.propose(m)
    doc["color"] = own_color(download, model)
    if OWN_RIMS:
        say("Taking out the model's rims"); got = cut_rims(car, doc); doc["own_rims"] = got["ok"]
        if not got["ok"]: doc.setdefault("notes", []).append(RIM_SAY[got["why"]])
    save(car/"launcher.json", doc); return car

# ---------- the model's own rims (never its tires, brakes or calipers) ----------
RIM_CODE = ("rimcut.py", "rimthin.py", "rimcut.json"); RIM_FILES = {"rimcut.py", "rimthin.py", "rimjoin.py"}
RIM_LIMIT = 180                       # seconds. Most cars take 1 to 10, one with 350,000 triangles in a rim 70
RIM_SAY = {"none": "This car file has no rims of its own, so the car gets the game's rims.", "slow": "Taking the rims out of this car file took too long, so the car gets the game's rims.",
           **{k: "The rims of this car file could not be taken out cleanly, so the car gets the game's rims." for k in ("check", "broken")}, "fit": "The rims of this car file don't fit the game's tires, so the car gets the game's rims."}
_rim_locks, _rim_read, _rim_code, _rimfit = {}, {}, [], []
def rim_ask(car, doc):
    """(what rimcut.py has to know, mark of the car file and of the program): the same mark = the finished cut still counts"""
    if not _rim_code: _rim_code.append(hashlib.sha256(b"".join((HERE/n).read_bytes() for n in RIM_CODE)).hexdigest())
    v = (car/"vehicle.glb").stat(); ask = dict(wheels=doc["wheels"], exclude=sorted(n for n in doc.get("exclude") or () if not extras.is_one(n)))
    return ask, hashlib.sha256(json.dumps([v.st_size, v.st_mtime_ns, ask, _rim_code[0]], sort_keys=True).encode()).hexdigest()[:24]
def rim_folder(car):
    """where the cut rims of this car's model are (rims.npz, rims.json)"""
    car = Path(car)
    if (car/"launcher.json").is_file() or not (car/"body.vehicle").is_file(): return car/"ownrims"
    import handcar
    return handcar.cut_folder(car) or car/"ownrims"
def rims_of(car, doc):
    """the finished cut of this car file: rims.json with "ok" and "why", or None when nobody has looked yet. Quick, for the window"""
    if doc.get("hand"):                                       # a ready-made car: its rims were cut when it was made
        d = rim_folder(car); js = load(d/"rims.json") if (d/"rims.npz").is_file() else None
        return dict(js, ok=True, why="", of=f"made:{d.name}") if js else None
    f = Path(car)/"ownrims/rims.json"
    try:
        s = f.stat(); k = (s.st_mtime_ns, s.st_size)
        if _rim_read.get(str(f), [None])[0] != k: _rim_read[str(f)] = k, load(f)
        js = _rim_read[str(f)][1]; return js if js.get("of") == rim_ask(Path(car), doc)[1] and (not js["ok"] or (f.parent/"rims.npz").is_file()) else None
    except (OSError, ValueError, KeyError, AttributeError): return None
def cut_rims(car, doc, again=False):
    """takes the rims out of the car file unless that is done; -> rims.json. Never raises for an odd model. again = also when it took too long last time"""
    car = Path(car)
    with _rim_locks.setdefault(str(car), threading.Lock()):     # the window and a build may ask at the same time
        old = rims_of(car, doc)
        if old and not (again and old["why"] == "slow"): return old
        ask, of_ = rim_ask(car, doc); to = car/"ownrims"; to.mkdir(exist_ok=True); (to/"rims.json").unlink(missing_ok=True); text = ""
        p = subprocess.Popen([str(PY), "-B", str(HERE/"rimcut.py"), str(car/"vehicle.glb"), str(to), str(ROOT/"src/vehicle-forge/compiler")], cwd=ROOT, env=env(), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", creationflags=NOWIN | 0x4000)      # below normal priority
        try: text = p.communicate(json.dumps(ask), RIM_LIMIT)[0]; js = load(to/"rims.json") or dict(ok=False, why="broken", check=[f"exit code {p.returncode}"], again=True)      # stopped from outside: that says nothing about the car
        except subprocess.TimeoutExpired: p.kill(); text = p.communicate()[0]; js = dict(ok=False, why="slow", check=[f"more than {RIM_LIMIT} s"])
        except ValueError: js = dict(ok=False, why="broken", check=["rims.json can't be read"])
        (LOGS/f"rc-{car.name}.log").write_text(text or "", encoding="utf-8"); js["of"] = of_
        if js["ok"]:
            try: rim_sizes(car, doc, js)
            except Exception as e: js.update(ok=False, why="fit", check=[repr(e)])
        if js.pop("again", False) or "MemoryError" in str(js.get("check")): (to/"rims.json").unlink(missing_ok=True)      # not kept: the next time it is tried again
        else: save(to/"rims.json", js)
        return js
def rim_sizes(car, doc, js=None):
    """how large the rims become on the game's tires of this car (rimfit.py): {"item": size item(s), "front": {radial, axial, shift, share...}, "rear": ...}"""
    if not _rimfit:
        import importlib.util
        spec = importlib.util.spec_from_file_location("rimfit", RIM_TOOLS/"rimfit.py"); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); _rimfit.append(m)
    js, f = js or rims_of(car, doc), doc["fit"]; f = fit.built_fit(car, doc); return _rimfit[0].fit(js["corners"], {"front": (f["radius_front"], f["width"]), "rear": (f["radius_rear"], f["width"])})
def own_rims(car, doc):
    """True: this car is built with the rims of its model: they are chosen, and they could be taken out"""
    return bool(OWN_RIMS and doc.get("own_rims") and (rims_of(car, doc) or {}).get("ok"))
def join_rims(car, doc):
    """the last step of prepare(). -> a sentence when the car keeps the game's rims after all"""
    if not own_rims(car, doc): return ""
    run(HERE/"rimjoin.py", car, car/"ownrims", RIM_TOOLS, ",".join(fit.items(fit.built_fit(car, doc))), log=f"rj-{car.name}.log", need=False)
    return "" if (load(car/"settings.json") or {}).get("rim_item") else RIM_SAY["broken"]

def body_paint(car, exclude=(), have=()):
    """numbers of the materials that are the body color, for a car whose paint newcar.py did not take: it passes over every paint with a picture, but some authors put a plain blank picture on it (Ferrari Purosangue: "x3_null"). [] when the file has no paint.
    have: what newcar.py took. Then only what it passed over is added: paint with a blank picture, and the painted shuts of doors and lids ("vehicle_shuts", with or without a picture), if the file gives them the car's own color"""
    import io, numpy as np; from PIL import Image
    f = edits.Glb(Path(car)/"vehicle.glb"); g = f.g; use = {}; M = g["materials"]; out = set(exclude or ())
    for x, _, wheel in f.walk():
        n = x.get("name") or ""
        if "mesh" not in x or wheel or n in out or re.match(r"(wheel|hub|suspension|brake_?(disc|cal)|rims?|tyre|tire)", n, re.I) and not n.lower().startswith("brakelight"): continue
        for p in g["meshes"][x["mesh"]]["primitives"]: k = p.get("material", -1); use[k] = use.get(k, 0)+g["accessors"][p["indices"] if "indices" in p else p["attributes"]["POSITION"]]["count"]//3
    def plain(m):
        """no picture, or one with a single color"""
        t = (m.get("pbrMetallicRoughness") or {}).get("baseColorTexture")
        if not t: return True
        try: v = g["bufferViews"][g["images"][g["textures"][t["index"]]["source"]]["bufferView"]]; o = v.get("byteOffset", 0); return max(np.asarray(Image.open(io.BytesIO(bytes(f.b[o:o+v["byteLength"]]))).convert("RGB").resize((64, 64)), float).std((0, 1))) < 6
        except (KeyError, IndexError, OSError, ValueError): return False
    slot = lambda m: (lambda c: int(c[1]) if c and len(c) > 1 and int(c[0]) == 2 else 0)(((m.get("extras") or {}).get("gta5") or {}).get("color")); all_ = [(n, i) for i, n in use.items() if i >= 0 and M[i].get("name", "").startswith(("vehicle_paint", "carpaint"))]
    if have: return sorted({*have, *(i for i, n in use.items() if i >= 0 and n > 20 and slot(M[i]) == 1 and (M[i].get("name", "").startswith("vehicle_shuts") or M[i].get("name", "").startswith(("vehicle_paint", "carpaint")) and plain(M[i])))} if any(slot(M[i]) == 1 for i in have) else have)
    for test in (lambda m: plain(m) and slot(m) == 1, plain, lambda m: slot(m) == 1):      # the car's own color, any plain paint, a paint with a drawing
        r = [(n, i) for n, i in all_ if test(M[i])]
        if r: top = max(r)[0]; return sorted(i for n, i in r if n > .15*top)
    return []

def own_color(download, model):
    """the paint of the game that comes nearest to the color the car's maker gave it; none when the file does not say"""
    try: r = json.loads(run("gta5color.py", download, model, need=False, safe=True).strip().splitlines()[-1])
    except (ValueError, IndexError): return None
    item = r.get("gta6_item") if (r.get("delta_e") or 0) <= 7.5 else r.get("exact_item"); return dict(item=item[2:].zfill(8), rgb=r["rgb"]) if item and r.get("rgb") else None

# ---------- 2. build ----------
def with_engine(car, doc):
    """doc["select"], with the car's own engine named when it has to go and was not picked by hand: the same parts that the 3D view shows"""
    s = dict(doc.get("select") or {})
    if (doc.get("engine") or {}).get("mode") in ("hide", "other") and not edits.by_hand(s, "engine"):
        import detect
        hood = lids(car, dict(doc, select={}, body={})).get("hood", {}).get("parts") or []; s["engine"] = {"auto": False, "parts": detect.engine(car, [(p["node"], p["mat"], p.get("tris")) for p in hood] or None)}
    return s

SHARED = {"livery_main": "grille1", "livery_edge": "grille2", "livery_alt1": "grille3", "livery_alt2": "grille4", "livery_alt3": "grille5", "alt2_f": "grille6", "alt2_r": "grille7"}      # these color areas have the same number in the game (forge.py ZONES)
def corners(f, parts):
    """the triangles of these parts, (n, 3, 3), counted as in edits.py"""
    import numpy as np
    want = {}; out = [np.zeros((0, 3, 3))]; at = {}
    for p in parts: want.setdefault((p["node"], p["mat"]), []).append(p.get("tris"))
    for x, m, _ in f.walk():
        for q in f.g["meshes"][x["mesh"]]["primitives"] if "mesh" in x else ():
            k = x.get("name"), q.get("material", -1)
            if k not in want or "indices" not in q: continue
            t = f.points(q, m)[f.acc(q["indices"]).reshape(-1, 3)]; a = at.get(k, 0); at[k] = a+len(t); on = np.zeros(len(t), bool)
            for r in want[k]:
                for i, j in [[0, 1 << 40]] if r is None else r: on[max(i-a, 0):max(j+1-a, 0)] = True
            out.append(t[on])
    return np.concatenate(out)
def joints(f, select, found):
    """{joint: place or None}: where the driver sits, a hand opens the door and the exhaust ends, for parts picked by hand and for files without that joint. Only the place counts, the parts stay as they are"""
    import numpy as np
    have = {(x.get("name") or "").lower(): x["extras"]["pivot"] for x in f.g["nodes"] if (x.get("extras") or {}).get("pivot")}; out = {}
    for r, n in edits.JOINTS.items():
        hand = edits.by_hand(select, r); s = -1 if r.endswith("left") else 1; pipes = [k for k, p in have.items() if re.fullmatch(r"exhaust(_\d+)?", k) and p[0]*s > -.02] if r.startswith("exhaust") else []
        if not hand and (n in have or pipes or any(re.fullmatch(r"exhaust(_\d+)?", k) for k in have) and r.startswith("exhaust")): continue
        if hand and pipes: out.update({k: None for k in pipes if abs(have[k][0]) > .02 or not edits.by_hand(select, r.replace("left", "right"))})
        x = select.get(r) if hand else found.get(r) or {}; t = corners(f, x.get("parts") or []) if hand or x.get("sure", 0) >= .6 else []
        if len(t) < 4: continue
        q = t.mean(1); a, b = np.percentile(q, 2, 0), np.percentile(q, 98, 0)
        if (a[0]+b[0])/2*s < -.02: continue                 # wrong side of the car
        if r.startswith("seat"):                            # as in nine files that have the joint: 23 cm above the bottom of the seat, 33 cm before its back
            if b[1]-a[1] < .5: continue
            out[n] = [(a[0]+b[0])/2, a[1]+.235, float(np.percentile(q[q[:, 1] > a[1]+.6*(b[1]-a[1])][:, 2], 5))-.33]
        elif r.startswith("exhaust"): out[n] = [(a[0]+b[0])/2, (a[1]+b[1])/2, float(t[..., 2].max())-.06]
        else: out[n] = [(a[0]+b[0])/2, (a[1]+b[1])/2, (a[2]+b[2])/2]
    return out
def in_use(car, doc, picks):
    """what the player picked for a use (colors, windows, lamps, seats...) -> (more edits, what edits.change() has to know). Nothing picked, nothing missing in the file: nothing changes"""
    hand = [r for r in {**edits.USE, **edits.MORE, **edits.JOINTS} if edits.by_hand(picks, r)]; f = edits.Glb(car/"vehicle.glb"); names = {(x.get("name") or "").lower() for x in f.g["nodes"] if (x.get("extras") or {}).get("pivot")}
    lost = [r for r, n in edits.JOINTS.items() if n not in names and not (r.startswith("exhaust") and any(n.startswith("exhaust") for n in names))]
    if not hand and not lost: return [], {}
    try: auto = find_parts(car, dict(doc, select={}, body={}))
    except Exception:                                       # an odd model still gets built, only without what is missing in its file
        if hand: raise
        return [], {}
    layers = load(car/"liveries.json", []); taken = {SHARED.get(n, n) for n in areas.own_colors(car, layers)} | {n for e in doc["edits"] if e.get("area") == "alt2" for n in ("grille6", "grille7")}
    j = joints(f, picks, auto); return edits.uses(picks, auto, taken), {**({"hand": hand} if hand else {}), **({"joints": j} if j else {})}

# ---------- color areas every car gets without being asked: the mesh in the front bumper and the exhaust tips ----------
MESH_START = "2a13d29a"                                    # black
PIPES = {"black": "2a13d29a", "silver": "a95fc669", "chrome": "19d9aba6"}
PIPE_PICTURE = "The exhaust of this car is a picture, so it can't be colored."
def color_areas(car, doc):
    """-> (edits "zone mesh" and "zone pipe", sentences). The mesh the player picks by hand comes with edits.uses() instead; a mesh that is a picture stays as it is.
    under: what the player said about single triangles (own color, body color, removed) stays; an own color of an exhaust is the area's start color (pipe_start)"""
    s = doc.get("select") or {}; out, why = [], []
    try: found = find_parts(car, dict(doc, select={}, body={}))
    except Exception: (LOGS/f"areas-{car.name}.log").write_text(traceback.format_exc(), encoding="utf-8"); found = {}      # an odd model still gets built, without these two
    area = lambda parts, what, under: [dict(node=p["node"], mat=p["mat"], tris=p.get("tris"), do="use", use="zone "+what, soft=True, under=under) for p in parts]
    if not edits.by_hand(s, "color_mesh"):
        x = found.get("color_mesh") or {}; out += area(x.get("parts") or [], "mesh", ["normal"])
        if x.get("note") == carparts.PICTURE: why.append(carparts.PICTURE)
    pipes = []
    for r in ("exhaust_left", "exhaust_right"):
        x = found.get(r) or {}; p = (s[r].get("parts") or []) if edits.by_hand(s, r) else (x.get("parts") or []) if x.get("sure", 0) >= .5 else []
        if p and not edits.by_hand(s, r) and carparts.picture_parts(car, p): why.append(PIPE_PICTURE)
        else: pipes += p
    return out+area(pipes, "pipe", ["normal", "color"]), list(dict.fromkeys(why))
def pipe_start(car, said, areas_):
    """the paint the exhaust tips start with: the color the player gave them, else Black, Silver or Chrome, what is nearest to the model's own. said: doc["edits"]; areas_: from color_areas()"""
    mine = [a for a in areas_ if a["use"] == "zone pipe"]
    def meets(e, a):
        if e["mat"] != a["mat"] or e["node"] not in ("*", a["node"]): return False
        return e.get("tris") is None or a["tris"] is None or any(i <= l and k <= j for i, j in e["tris"] for k, l in a["tris"])
    hit = [e for e in said if e["do"] == "color" and any(meets(e, a) for a in mine)]
    if hit:
        e = ([e for e in hit if str(e.get("part", "")).startswith("exhaust")] or hit)[-1]
        return e["kind"] if e.get("kind") in PIPES.values() else PIPES["black"] if max(e["rgb"]) <= 20 else zones.nearest(e["rgb"])[0]
    f = edits.Glb(car/"vehicle.glb"); M = f.g["materials"]
    if any(re.search("chrom|cromo|cromad", M[a["mat"]].get("name", ""), re.I) for a in mine if a["mat"] >= 0): return PIPES["chrome"]
    rgb = edits.own_colors(car/"vehicle.glb", mine).get("pipe")
    return PIPES["black"] if rgb is None or sum(rgb)/3 < 90 else PIPES["silver"]

def prepare(car, doc, say=print):
    """launcher.json -> edit.glb -> body.glb"""
    say("Cutting out the body"); extras.sync(doc); picks = chosen(car, doc); gone, more = in_use(car, doc, picks)
    if more: picks["_body"] = {**picks.get("_body", {}), **more}
    if body_of(doc)["roof"] == "off" and picks.get("roof"): gone += [dict(p, do="hide") for p in lids(car, doc).get("roof", {}).get("parts", [])]; picks.pop("roof")      # with the small pieces lying on it
    added, why = color_areas(car, doc); said = doc["edits"]
    added += buildhooks.run("more_edits", doc, car, doc, say)
    doc = dict(doc, select=picks, edits=[*said, *added, *gone]); extra = edits.apply(car/"vehicle.glb", car/"edit.glb", doc["edits"], with_engine(car, doc), doc.get("engine"), doc["exclude"]); f = doc["fit"]
    mine = edits.new_names(doc.get("select"))      # parts picked by hand take these names; edits.py has left out the old ones
    s = load(car/"settings.json", {}); s.update({"from": "edit.glb", "model": doc["model"], "name": doc["name"], "manufacturer": doc["maker"] or "Car", "year": doc["year"] or "2020",
        "author": (doc["author"] or "unknown")+" (GTA V mod)", "license": doc.get("license") or "not stated; private use only", "paint": sorted(set(doc["paint"]) | set(extra)), "exclude": [n for n in doc["exclude"] if n not in mine], "glow": 20})
    s["area_kinds"] = {n: zones.nearest(c)[0] for n, c in {**edits.own_colors(car/"vehicle.glb", doc["edits"]), **areas.own_colors(car, load(car/"liveries.json", []))}.items()}
    if "mesh" in s["area_kinds"]: s["area_kinds"]["mesh"] = MESH_START
    if "pipe" in s["area_kinds"] and any(a["use"] == "zone pipe" for a in added): s["area_kinds"]["pipe"] = pipe_start(car, said, added)
    s.pop("rim_item", None); (car/"rims-game.npz").unlink(missing_ok=True)      # the rims come back at the very end
    built = fit.built_fit(car, doc); set_size(s.setdefault("config", {}), doc); s["config"]["axle_out"] = [built["out_front"], built["out_rear"]]; save(car/"settings.json", s)
    if not (car/"gloss.json").is_file() and "gloss" not in (edits.Glb(car/"vehicle.glb").g["asset"].get("extras") or {}) and doc.get("download") and (DOWN/doc["download"]).is_dir():      # converted before the gloss was read
        run("gta5gloss.py", car, DOWN/doc["download"], log=f"gg-{car.name}.log", need=False)
    if not s["paint"]: raise Problem("No part has the body color yet. Click the body in the 3D view and choose \"Body color\".")
    run("bodyonly.py", car, car/"settings.json", log=f"z-{car.name}.log", safe=True)
    if s.get("zones") or s.get("livery"): run("livery.py", car, log=f"zl-{car.name}.log")
    say("Making the lamps glow"); run("lampfix.py", of(car), log=f"lf-{car.name}.log"); run("lampauto.py", of(car), log=f"la-{car.name}.log"); run("lampbright.py", of(car), log=f"lb-{car.name}.log")
    say("Closing see-through places"); run("closeholes.py", of(car), log=f"ch-{car.name}.log", need=False)   # an odd model still gets built, with its holes
    done = None
    if load(car/"liveries.json"): say("Cutting the liveries"); import liveries; done = liveries.apply(car)
    import pieces; pieces.split_up(car, load(car/"liveries.json", []))   # each livery and logo can be switched in the mod shop
    say("Sorting lamps, windows and seats"); run("lightglass.py", car/"body.glb", log=f"lg-{car.name}.log")
    say("Sorting doors, hood and trunk"); run("../../src/vehicle-forge/compiler/moving_parts.py", car, "write", log=f"mp-{car.name}.log")
    run("closeholes.py", "--panels", car, log=f"cp-{car.name}.log", need=False)   # the inner sides of the parts found just now
    run("closeholes.py", "--bays", car, log=f"cb-{car.name}.log", need=False)     # always last: engine room and trunk under the opened lids
    say("Fitting seats, steering wheel and lamps"); run("refit.py", car, "--no-backup", log=f"rf-{car.name}.log", need=False)   # last; it writes only when all of it worked
    run("lampskin.py", "fix", car, log=f"ls-{car.name}.log", need=False)   # dark inner sides that ended up outside a lamp would dim it
    say("Making room for the license plate"); run("platefit.py", car, "--write", log=f"pf-{car.name}.log", need=False)   # the model's own plate goes, the game hangs its own there
    run("seatfit.py", car, "--write", log=f"sf-{car.name}.log", need=False)   # last on the body: driver and passenger sit in the model's seats, heads below its roof
    body = load(car/"body.vehicle"); set_doors(body["config"], doc); save(car/"body.vehicle", body)
    if own_rims(car, doc):
        say("Putting on the model's rims"); no = join_rims(car, doc)
        if no: done = {**done, "notes": [*done.get("notes", []), no]} if isinstance(done, dict) else [*(done or []), no]
    if why: done = {**done, "notes": [*done.get("notes", []), *why]} if isinstance(done, dict) else [*(done or []), *why]
    return done

# ---------- what the build will find, for the 3D view ----------
WORD = {"door_left": "left door", "door_right": "right door", "hood": "hood", "trunk": "trunk", "sunroof": "sunroof", "door_left_rear": "left rear door", "door_right_rear": "right rear door", "roof": "roof"}
OPEN = {"door_left": ([0., 1., 0.], -65.), "door_right": ([0., 1., 0.], 65.), "door_left_rear": ([0., 1., 0.], -65.), "door_right_rear": ([0., 1., 0.], 65.), "hood": ([1., 0., 0.], 50.), "trunk": ([1., 0., 0.], -70.), "sunroof": ([1., 0., 0.], 0.), "roof": ([1., 0., 0.], 35.)}   # axis and degrees, right-handed, in the axes of vehicle.glb
def beamed(car, name=None):   # a copy of the body with the two short tubes of the "Laser Eye" headlights: that copy is compiled, the car itself stays without them
    out = ROOT/"build/laser"/(name or car.name); run("laserbeam.py", car, out, log=f"lb-{name or car.name}.log"); rims = car/"rims-game.npz"; (out/rims.name).unlink(missing_ok=True)
    if rims.is_file(): shutil.copyfile(rims, out/rims.name)     # body.vehicle names it
    return out/"body.vehicle"

def compiler():
    p = [str(ROOT/"src/vehicle-forge"/k) for k in ("compiler", "studio", "research", "")]; sys.path += [x for x in p if x not in sys.path]
    if str(TOOLS) not in sys.path: sys.path.append(str(TOOLS))

_donor = []
def donor():
    """the build's own search for doors, and what it needs of the game's car; read with the project's folders, as a build does"""
    if not _donor:
        compiler(); keep = {k: os.environ.get(k) for k in ("LOCALAPPDATA", "APPDATA")}; os.environ.update({k: env()[k] for k in keep})
        try:
            import moving_parts as M; from complex_drawable import scene_instances; from vehicle_scene import affine, compose; from reference_data import reference
            _donor.append((M, scene_instances, affine, compose, reference("phoenix_hi.zft")[1]))
        finally:
            for k, v in keep.items():
                if v is None: os.environ.pop(k, None)
                else: os.environ[k] = v
    return _donor[0]

def seen(car, doc, name, work, roles):
    """work(), or what it said last time when nothing that matters has changed: cars/<car>/view-<name>.json (lids.json is the plugin's)"""
    f, v = car/f"view-{name}.json", car/"vehicle.glb"; s = doc.get("select") or {}; code = [*(HERE/n for n in ("edits.py", "steps.py", "carparts.py", "bodykit.py", "bumpercut.py", "rooftop.py")), TOOLS/"lightglass.py", TOOLS/"roofslide.py", HERE/"partnames.py", HERE/"unmerge.py", ROOT/"src/vehicle-forge/compiler/moving_parts.py", ROOT/"src/vehicle-forge/compiler/loose_parts.py"]
    now = hashlib.sha256(json.dumps([v.stat().st_size, v.stat().st_mtime_ns, doc.get("edits"), doc.get("exclude"), doc.get("paint"), {r: s[r] for r in roles if edits.by_hand(s, r)}, body_of(doc), [x.stat().st_mtime_ns for x in code]], sort_keys=True).encode()).hexdigest()
    try: old = load(f)
    except ValueError: old = None
    for x in (old or {}).get("all", []):                       # the last few answers: the automatic one and those with the player's choices take turns
        if x["of"] == now: return x["is"]
    r = work()
    try: old = load(f)                                         # work() may have asked for another one of the same name
    except ValueError: old = None
    save(f, {"all": [{"of": now, "is": r}, *[x for x in (old or {}).get("all", []) if x["of"] != now][:3]]}); return r

def opened(car, doc, roles):
    """vehicle.glb with the edits and the parts picked by hand, only in memory; where its triangles were before; how many each piece had"""
    f = edits.Glb(own_body(car) if doc.get("hand") and (car/"body.glb").is_file() else car/"vehicle.glb"); total = {}; s = doc.get("select") or {}; picks = {r: s[r].get("parts") or [] for r in roles if edits.by_hand(s, r)}
    for x, _, _ in f.walk():
        for p in f.g["meshes"][x["mesh"]]["primitives"] if "mesh" in x else (): k = x.get("name"), p.get("material", -1); total[k] = total.get(k, 0)+f.g["accessors"][p["indices"] if "indices" in p else p["attributes"]["POSITION"]]["count"]//3
    paint, was = edits.change(f, doc.get("edits") or [], picks, doc.get("exclude") or [], track=True, body=s.get("_body")); skip = edits.new_names({r: s[r] for r in picks})
    for x in f.g["nodes"]:
        if x.get("name") in (doc.get("exclude") or []) and x["name"] not in skip: x.pop("mesh", None)
    for m in f.g["materials"]:                              # as bodyonly.py: every lamp of the file glows
        if "lightsemissive" in m.get("name", "") and "script_rt" not in m["name"]: e = m.setdefault("extensions", {}).setdefault("KHR_materials_emissive_strength", {}); e["emissiveStrength"] = max(e.get("emissiveStrength", 1), 20)
    for i in {*doc.get("paint", []), *paint}: f.g["materials"][i]["name"] = "carpaint body"
    partnames.apply(f, names_kept(car, doc))      # from here on every search reads the same words, and only as far as the place agrees
    unmerge.apply(f, doc.get("wheels"), names_kept(car, doc), was)      # a file with one mesh per material: doors and trunk are put together from its pieces
    return f, was, total

def names_kept(car, doc):
    """parts that partnames.py leaves as they are: those left out, and those that import.vehicle names (the wheels)"""
    W = (load(Path(car)/"import.vehicle", {}) or {}).get("config", {})
    return {*(doc.get("exclude") or []), *(q.get("node") for k in ("wheels", "wheel_measurements") for q in W.get(k, {}).values())}

def listed(rows, total):
    """[(node name, material, numbers)] -> parts for launcher.json; total: triangles of each piece in vehicle.glb"""
    import numpy as np
    by = {}
    for n, m, k in rows: by.setdefault((n, m), []).append(k)
    return [dict(node=n, mat=m, tris=None if len(np.unique(np.concatenate(k))) == total[n, m] else edits.ranges(np.concatenate(k))) for (n, m), k in by.items() if sum(map(len, k))]

def lids(car, doc):
    """what opens and how: {role: dict(parts, hinge, axis, angle, slide)} in the axes of vehicle.glb, and "notes": [plain sentences]. Auto = what the build finds itself, with the small pieces lying on it"""
    if doc.get("hand"): import handcar; return handcar.lids(car, doc)
    return seen(car, doc, "lids", lambda: find_lids(car, doc), edits.NAME)

NAMED = {"door_left": "door_dside_f", "door_right": "door_pside_f", "door_left_rear": "door_dside_r", "door_right_rear": "door_pside_r", "hood": "bonnet", "trunk": "boot", "sunroof": "sun_?roof|roof_?glass|pano", "roof": "roof"}      # the old game's own names: such a part is surely the right one
_plan = {}                                                # the last car that planned() looked at
def planned(car, doc):
    """the car as the build takes it apart: what opens, what is loose, what moves with a lid; None of it is saved. The last answer is kept until
    another car is asked for: find_lids() and bumpercut.find() need the same, and it takes seconds"""
    import numpy as np, types
    M, scene_instances, affine, compose, ref = donor(); v = car/"vehicle.glb"; s = doc.get("select") or {}
    key = json.dumps([str(car), v.stat().st_size, v.stat().st_mtime_ns, doc.get("edits"), doc.get("exclude"), doc.get("paint"), {r: s[r] for r in edits.NAME if edits.by_hand(s, r)}, s.get("_body"), body_of(doc)], sort_keys=True)
    if key in _plan: return _plan[key]
    _plan.clear()
    f, was, total = opened(car, doc, edits.NAME); g = f.g; config = {**load(car/"import.vehicle")["config"]}; names = set(); home = [x.get("name", "") for x in g["nodes"]]
    for i, x in enumerate(g["nodes"]):                      # as read_geometry_source() does it: every name once
        n = x.get("name", "")
        if not n.strip() or n in names: n = x["name"] = f"{n or 'node'}__vf_{i}"
        names.add(n)
    where = {i: np.asarray(m, float) for i, m, corner in scene_instances(g, config, ref, with_nodes=True) if not corner}; have = {}
    def tris(i, q):
        if (i, id(q)) not in have: have[i, id(q)] = M.place((lambda p: np.c_[p[:, 0], -p[:, 2], p[:, 1]])(f.acc(q["attributes"]["POSITION"]).astype(float)), where[i]), f.acc(q["indices"]).astype(int).reshape(-1, 3)
        return have[i, id(q)]
    prims = lambda i: g["meshes"][g["nodes"][i]["mesh"]]["primitives"]; shown = {}; above = {c: i for i, x in enumerate(g["nodes"]) for c in x.get("children", [])}
    for i in where:
        rows = [P[np.unique(F)] for P, F in (tris(i, q) for q in prims(i)) if len(F)]
        if rows: shown[i] = g["nodes"][i]["name"], np.concatenate(rows)
    panels, moving, told, boxes = M.plan(g, None, config, ref, (shown, above, lambda: (where, tris))); done, whole = M.along(g, panels, moving, where, tris)
    _plan[key] = types.SimpleNamespace(f=f, was=was, total=total, g=g, config=config, home=home, where=where, tris=tris, prims=prims, panels=panels, moving=moving, told=told, done=done, whole=whole)
    return _plan[key]

def find_lids(car, doc):
    import numpy as np, copy
    M, scene_instances, affine, compose, ref = donor(); doc = dict(doc, select=chosen(car, doc)); kind = body_of(doc)
    p = planned(car, doc); f, was, total, g, config, home, where, tris, prims, panels, told, done, whole = p.f, p.was, p.total, p.g, p.config, p.home, p.where, p.tris, p.prims, p.panels, p.told, p.done, p.whole; moving = copy.deepcopy(p.moving)      # open_roof() below writes into it
    number = {x["name"]: i for i, x in enumerate(g["nodes"])}; turn = np.linalg.inv(np.asarray(compose(scene_instances(g, config, ref, placement_only=True), affine({"rotation": config["orientation"]})), float))
    back = lambda h: [round(float(v), 4) for v in (turn@[h[0], h[2], -h[1], 1.])[:3]]
    find = {r: [k["node"] for k in rows] for r, rows in panels.items()}; find.update({r: x["nodes"] for r, x in moving.get("extra", {}).items()}); hinge = {**moving["hinges"], **{r: x["hinge"] for r, x in moving.get("extra", {}).items()}}
    for d, p in (("door_left", "pane_left"), ("door_right", "pane_right")):
        if d in find: find[d] = [*find[d], *moving["panes"].get(p, [])]     # the window goes with its door
    if moving.get("pane_on_trunk"): find["trunk"] = [*find["trunk"], *moving["panes"]["pane_rear"]]      # and an SUV's rear window with the trunk
    if moving.get("extra", {}).get("sunroof"): M.open_roof(moving, g, where, tris)      # as the build does it: straight back along the roof
    if whole and "hood" not in find: find["hood"] = []; hinge["hood"] = M.edge("hood", tris(whole[0], whole[1])[0][tris(whole[0], whole[1])[1][whole[2]]].reshape(-1, 3))
    out, notes, s = {}, [], doc.get("select") or {}
    for r in edits.NAME:
        hand = edits.by_hand(s, r)
        if r not in find:
            why = next((t.split("stays fixed: ")[1] for t in told if t.startswith(r+" stays fixed: ")), ""); w = WORD[r]; size = re.match(r"([\d.]+) m is", why)
            if hand and not s[r].get("parts"): pass         # closed on purpose
            elif size and float(size[1]) < .3:                # a handle or a bone alone: the file has no such part at all
                if r in M.MAIN: notes.append(f"This car file has no separate {w}, so it stays closed. You can pick it by hand.")
            elif size: notes.append(f"The {w} is too {'small' if float(size[1]) < .9 else 'big'} to be a {w.split()[-1]}, so it stays closed.")
            elif why == "wrong side": notes.append(f"The {w} is not on the {w.split()[0]} side of the car, so it stays closed.")
            elif why == "wrong end": notes.append(f"The {w} is not at the {'front' if r == 'hood' else 'back'} of the car, so it stays closed.")
            elif why == "no partner": notes.append(f"There is no {WORD[r.replace('left', 'x').replace('right', 'left').replace('x', 'right')]}, so the {w} stays closed too.")
            elif hand: notes.append(f"The parts picked for the {w} are not on this car any more.")
            elif r in M.MAIN: notes.append(f"This car file has no separate {w}, so it stays closed. You can pick it by hand.")
            continue
        off = {(i, k): on for (i, role), L in done.items() if role == "off_"+r for k, _, on in L}      # a lamp half in a part of the lid that stays on the body
        rows = [(*was[id(q)][:2], was[id(q)][2][~off[number[n], k]]) if (number[n], k) in off else was[id(q)] for n in find[r] for k, q in enumerate(prims(number[n])) if id(q) in was]
        for (i, role), L in done.items():
            if role == r: rows += [(*was[id(q)][:2], was[id(q)][2][on]) for k, _, on in L for q in [prims(i)[k]] if id(q) in was]
        axis, angle = OPEN[r]; slide = None
        if r in ("door_left_rear", "door_right_rear") and rear_back(car, doc): angle = -angle
        if r in ("sunroof", "roof"): angle = moving["extra"][r]["angle"]; d = moving["extra"][r]["slide"]; slide = [round(float(v), 4) for v in turn[:3, :3]@[d[0], d[2], -d[1]]]
        out[r] = dict(parts=listed(rows, total), hinge=back(hinge[r]), axis=axis, angle=angle, slide=slide)
        out[r]["sure"] = s[r].get("sure", 1.) if hand else .55 if any(n in f.doubted for n in find[r]) else .95 if any(re.match(NAMED[r], home[number[n]], re.I) for n in find[r]) else .7
        if r == "roof" and kind["roof"] == "off": out[r]["gone"] = True      # these parts are left out
    if f.swapped: notes.append("This car file has left and right the wrong way round in its names. Its parts were taken by where they are.")
    if f.unmerged is not None:
        if any(r.startswith("door") for r in out): notes.append(unmerge.NOTE_CUT)
        else: notes[:] = [n for n in notes if "door, so it stays closed" not in n]; notes.append(unmerge.NOTE_NONE)
    return {**out, "notes": notes}

def lamps(car, doc):
    """what the build takes for lamps: {"glass_front", "glass_rear", "light_front", "light_rear": parts} in the addressing of vehicle.glb, and "notes": [plain sentences]"""
    if doc.get("hand"): import handcar; return handcar.lamps(car, doc)
    return seen(car, doc, "lamps", lambda: find_lamps(car, doc), (*edits.LENS, *edits.LIGHT))

def find_lamps(car, doc):
    compiler(); import lightglass as L
    f, was, total = opened(car, doc, (*edits.LENS, *edits.LIGHT)); s = doc.get("select") or {}; c = L.Car((f.g, f.b)); by = {r: [] for r in (*edits.LENS, *edits.LIGHT)}; notes = []
    for q in (q for M in c.j["meshes"] for q in M["primitives"]):      # lamps that only the light number tells: the name that the car tools look for
        r = carparts._CH.get((q.get("extras") or {}).get("gta5LightChannel")); m = c.M[q["material"]] if r and "material" in q else None
        if m and not carparts._ROLE.search(m.get("name", "")) and not L.CHOSEN.search(m.get("name", "")): c.M.append(dict(m, name=f"{m.get('name', '')} {'brakelight' if r == 'middle' else r} 900")); q["material"] = len(c.M)-1
    for mi, pi, mat, t, rows in L.apply(c, look="rows"):
        r = {"lf": "glass_front", "lt": "glass_rear"}.get(t) or {"f": "light_front", "r": "light_rear"}.get(t[0]); name = c.M[mat].get("name", ""); q = c.j["meshes"][mi]["primitives"][pi]
        if r is None or id(q) not in was or r in edits.LIGHT and L.OUT.search(name) or r in edits.LIGHT and edits.by_hand(s, r) and not L.CHOSEN.search(name): continue      # turn signals and brake lights stay dark in the game, see lampfix.py
        n, m, k = was[id(q)]
        if t[0] == "r" and (re.search(r" headlight \d+$", name) or re.search("plate_?li|placa|licen", n or "", re.I)): continue      # the light over the plate, as refit.py has it
        by[r].append((n, m, k[rows]))
    out = {r: listed(rows, total) for r, rows in by.items()}
    for r, end in (("light_front", "front"), ("light_rear", "rear")):
        if not out[r] and not edits.by_hand(s, r): notes.append(f"This car file has no light source in the {end} lamps, so they stay dark. You can pick one by hand.")
    return {**out, "notes": notes}

PART_KINDS = carparts.KINDS          # [{id, name, group, side, used, pick}]: all kinds of parts that find_parts() looks for
class _Partial(Exception): pass
def odd_size(doc):
    """"" for a car of a car's size, else why nearly nothing can be looked for: every search measures in metres, and a car file in centimetres makes some of them ask for many GB of memory"""
    try: w = doc["wheels"]; d = sum(((w["lf"][i]+w["rf"][i])/2-(w["lr"][i]+w["rr"][i])/2)**2 for i in range(3))**.5
    except (KeyError, IndexError, TypeError): return ""
    return "" if .8 < d < 9 else f"This car file is not the size of a car (front and rear wheels are {d:.{0 if d >= 10 else 1}f} m apart), so most parts can't be found by themselves."
_partial = {}                        # the last answer that lacked the doors or the lamps: not saved, and not worked out twice
def find_parts(car, doc, partial=False):
    """partial: when the doors or the lamps can't be looked for, the other parts still come (for the window; a build stops as before).
    {id of PART_KINDS: {"parts": as in lids() and lamps(), "sure": 0..1, "note": short sentence or ""}}: every part of the car that one can use, see through or color. Only the kinds that were found"""
    if doc.get("hand"): import handcar; return handcar.find_parts(car, doc)
    if partial and odd_size(doc): return {}
    roles = (*edits.NAME, *edits.LENS, *edits.LIGHT)
    if not partial: return seen(car, doc, "parts", lambda: carparts.find(car, doc, lids(car, doc), lamps(car, doc)), roles)
    v = (car/"vehicle.glb").stat(); key = json.dumps([str(car), v.st_size, v.st_mtime_ns, doc.get("edits"), doc.get("exclude"), doc.get("paint"), doc.get("select") or {}, body_of(doc)], sort_keys=True)
    if key in _partial: return _partial[key]
    lost = []
    def got(find, empty):
        try: return find(car, doc)
        except Exception as e: traceback.print_exc(); lost.append(e); return empty
    def work():
        r = carparts.find(car, doc, got(lids, {"notes": []}), got(lamps, {**{r: [] for r in (*edits.LENS, *edits.LIGHT)}, "notes": []}))
        if lost: raise _Partial(r)
        return r
    try: return seen(car, doc, "parts", work, roles)
    except _Partial as p:
        _partial.clear()
        if not any(isinstance(e, (MemoryError, OSError)) for e in lost): _partial[key] = p.args[0]
        return p.args[0]

# ---------- which kind of body: doc["body"] = {id: value}; what is missing is the first choice ----------
BODY_OPTIONS = [
    dict(id="doors", name="Doors", help="How many doors open. With 2, the rear doors stay closed and belong to the body.", choices=[("auto", "As in the car file"), ("2", "2 doors"), ("4", "4 doors")]),
    dict(id="rear_doors", name="Rear doors open", help="Which edge of the rear doors has the hinge.", choices=[("auto", "As in the car file"), ("normal", "The normal way"), ("back", "Backwards (hinge at the rear edge)")]),
    dict(id="sunroof", name="Sunroof", help="A glass roof that slides open. A car has a sunroof or a roof that opens, not both.", choices=[("auto", "As in the car file"), ("yes", "Opens"), ("no", "Stays closed")]),
    dict(id="roof", name="Roof", help="Make it a convertible, or leave the roof off for good.", choices=[("auto", "As in the car file"), ("fixed", "Fixed roof"), ("opens", "Convertible: the roof opens"), ("off", "No roof")])]
def body_of(doc):
    """doc["body"] with nothing missing and nothing unknown"""
    b = doc.get("body") or {}; return {o["id"]: b[o["id"]] if b.get(o["id"]) in [v for v, _ in o["choices"]] else o["choices"][0][0] for o in BODY_OPTIONS}
def roof_of(car, doc, names_only=False):
    """rooftop.find(), or what it said last time"""
    plain = dict(doc, select={}, body={}); return seen(car, plain, "roof-named" if names_only else "roof", lambda: rooftop.find(car, plain, names_only), ())
_HINGED = {}
def file_opens_back(car):
    """does the car file itself hang both rear doors at their rear edge (Purosangue, Rolls-Royce)? Its own hinge point is there then"""
    p = car/"vehicle.glb"
    try: key = (str(p), p.stat().st_size, p.stat().st_mtime_ns)
    except OSError: return False
    if key not in _HINGED:
        import numpy as np; f = edits.Glb(p); say = {}
        for x, m, _ in f.walk():
            n = (x.get("name") or "").lower(); own = (x.get("extras") or {}).get("pivot")
            if n in ("door_dside_r", "door_pside_r") and own and "mesh" in x:
                m = np.asarray(m); z = np.concatenate([(f.acc(q["attributes"]["POSITION"]).astype(float)@m[:3, :3].T+m[:3, 3])[:, 2] for q in f.g["meshes"][x["mesh"]]["primitives"]]); lo, hi = z.min(), z.max()
                say[n] = own[2] > hi-.25*(hi-lo)             # z points to the back
        _HINGED[key] = len(say) == 2 and all(say.values())
    return _HINGED[key]
def rear_back(car, doc):
    """do the rear doors open backwards: the choice, or what the car file says"""
    b = body_of(doc)["rear_doors"]; return b == "back" or b == "auto" and file_opens_back(car)
def chosen(car, doc):
    """doc["select"] with what the kind of body (doc["body"]) asks for: parts that open although nobody picked them, and parts that must not open. "_body": what moving_parts.py has to know"""
    s = {k: v for k, v in (doc.get("select") or {}).items() if k != "roof"}; b = body_of(doc); hand = (doc.get("select") or {}).get("roof") or {}; shut = {"auto": False, "parts": []}; more = {}
    rear = ("door_left_rear", "door_right_rear")
    if b["doors"] == "2": s.update({r: shut for r in rear})
    elif b["doors"] == "4" and not any(edits.by_hand(s, r) for r in rear):
        auto = lids(car, dict(doc, select={}, body={}))
        if not all(r in auto for r in rear): s.update({r: {"auto": False, "parts": p, "sure": .5} for r, p in rooftop.rear_doors(car, doc).items()})
    if rear_back(car, doc): more["rear_back"] = True
    roof = None
    if b["roof"] in ("opens", "off"): roof = {"auto": False, "parts": hand["parts"], "sure": 1.} if hand.get("auto", True) is False and hand.get("parts") else roof_of(car, doc)
    elif b["roof"] == "auto" and b["sunroof"] != "yes": roof = roof_of(car, doc, True)
    if roof: s["roof"] = {"auto": False, "parts": roof["parts"], "sure": roof.get("sure", 1.)}
    if roof or b["sunroof"] == "no": s["sunroof"] = shut
    elif b["sunroof"] == "yes": more["sunroof"] = True
    if roof and b["roof"] == "off": more["open"] = True              # the inside is always in view: refit.py keeps its colors
    if more: s["_body"] = more
    return s
def body_found(car, doc):
    """{id of BODY_OPTIONS: (value, note)}: what "auto" takes for this car and why; the note also says when a choice needs parts that were not found"""
    if doc.get("hand"): import handcar; return handcar.body_found(car, doc)
    auto = lids(car, dict(doc, body={})); now = lids(car, doc); b = body_of(doc); rear = [r for r in ("door_left_rear", "door_right_rear") if r in auto]; out = {}
    lost = lambda *roles: not any(r in now for r in roles)
    note = "The car file has rear doors." if rear else "No rear doors were found in this car file."
    if b["doors"] == "4" and lost("door_left_rear", "door_right_rear"): note = "The rear doors were not found. Pick them on the car."
    out["doors"] = ("4" if rear else "2", note); out["rear_doors"] = ("back" if file_opens_back(car) else "normal", "" if not lost("door_left_rear", "door_right_rear") or b["rear_doors"] != "back" else "This car has no rear doors that open.")
    note = "A glass roof was found." if "sunroof" in auto else "No sunroof was found in this car file."
    if b["sunroof"] == "yes" and b["roof"] in ("opens", "off"): note = "The roof opens or is off, so there is no sunroof."
    elif b["sunroof"] == "yes" and lost("sunroof"): note = "The sunroof was not found. Pick its glass on the car."
    out["sunroof"] = ("yes" if "sunroof" in auto else "no", note)
    note = "The car file has a roof that opens." if "roof" in auto else "The roof belongs to the body."
    if b["roof"] in ("opens", "off"):
        if lost("roof"): note = "The roof was not found. Pick it on the car."
        elif now["roof"].get("sure", 1.) < .5: note = "The roof was found by its shape only. Please check the marked parts."
    out["roof"] = ("opens" if "roof" in auto else "fixed", note); return out

# ---------- cars made by hand: only pictures can be added ----------
def hand_doc(car, model):
    """what the window needs of a car made by hand; None when it can't take pictures"""
    s = load(car/"settings.json", {}); c = (load(car/"body.vehicle") or {}).get("config", {}); w = c.get("wheel_measurements", {})
    if len(w) < 4 or not (car/"body.glb").is_file(): return None
    P = {k: list(v.get("center") or v["point"]) for k, v in w.items()}; base = abs((P["lf"][2]+P["rf"][2]-P["lr"][2]-P["rr"][2])/2) or fit.BASE; scale = fit.BASE/base; h = model_hash(model); h = next((a for a, b in WINGS.items() if b == h), h)
    row = next((l.split("|") for l in [*lines(), *(load(car/"put-back.json") or {}).get("lines", [])] if l.startswith(f"body|{h}|")), None); r = [v.get("radius") or .35 for v in w.values()]; r = fit.near(fit.RADII, max(r)*scale); size = dict(radius_front=r, radius_rear=r, width=.285)      # not in the list: the file's own wheels
    if row: size = fit.from_items(row[3].split(","))
    out = (s.get("config") or {}).get("axle_out") or (0., 0.); size.update(out_front=float(out[0]), out_rear=float(out[1]))
    return dict(hand=True, fit=size, measured=dict(scale=scale), name=s["name"], maker=s.get("manufacturer", ""), year=str(s.get("year", "")), model=model, exclude=[], edits=[], paint=[], wheels=P)
def own_body(car):
    """the finished body without pictures"""
    f = car/"body-own.glb"; return f if f.is_file() else car/"body.glb"
def size_hand(car, work, doc):
    """a ready-made car in real size: the size into its work copy, and the wheels (also the model's rims) to match. -> sentences"""
    import handcar
    s = load(work/"settings.json"); p = load(work/"body.vehicle"); set_size(s.setdefault("config", {}), doc); set_size(p["config"], doc); set_doors(p["config"], doc)
    save(work/"settings.json", s); save(work/"body.vehicle", p)
    if "size" not in p["config"]: return []
    m = handcar.made(car, doc["model"]); base = {**m["fit"], **fit.made_fit(car, m["fit"])}; built = fit.built_fit(car, doc)
    mine = {"fit": built, **({"rims": doc.get("rims")} if fit.items(built) != fit.items(base) else {})}
    return handcar.change_wheels(car, work, doc, mine, dict(m, fit=base))
def build_hand(car, doc, say=print):
    """a ready-made car: a fresh copy of it with the player's choices, built. The finished files of the car stay as they are"""
    import handcar
    global _start
    car = Path(car); now, of = handcar.state_of(car, doc), handcar.choices_of(car, doc); mark = car/handcar.WORK/"of.txt"; _start = 0.
    if doc.get("built_from") == now and doc.get("package") and Path(doc["package"]).is_dir() and mark.is_file() and mark.read_text() == now: say("Nothing changed: using the finished files"); return []
    _start = .7; say = track(say, PREPARE+COMPILE, 0, _start); work, notes = handcar.prepare(car, doc, say); notes += size_hand(car, work, doc)
    say("Building the game files (about 1 minute)"); text = run(FORGE_RUN, "compile", beamed(work, car.name), log=f"c-{car.name}.log", say=say); m = re.search(r"^PACKAGE (.+)$", text, re.M)
    if not m: raise Problem(reason(text))
    notes += buildhooks.run("package", doc, Path(m[1].strip()), work, doc, say)
    if (work/"lids.json").is_file(): save(work/"lids.json", sized_lids(load(work/"lids.json", []), m[1].strip()))      # hinges for the plugin, in the size of the build
    before = doc.get("package"); doc.update(package=m[1].strip(), built_from=now, built_of=of, state="built", built=str(datetime.datetime.now())[:16]); mark.write_text(now); handcar.save(car, doc); clear_builds(doc["model"], doc["package"], before); return notes
def sized_lines(car, doc, rows):
    """the game's list with the tires of this ready-made car as its size asks; the ones it was made with are kept in fit-made.json"""
    import handcar
    h = model_hash(doc["model"]); base = next((a for a, b in WINGS.items() if b == h), h); m = handcar.made(car, doc["model"])
    if (doc.get("size") or fit.SIZE).get("mode") == "old" and not (car/"fit-made.json").is_file(): return rows      # as before
    built = fit.built_fit(car, doc)
    if not (car/"fit-made.json").is_file(): save(car/"fit-made.json", fit.made_fit(car, m["fit"]))
    items = ",".join([doc.get("rims") or m["rims"] or "1793424d", *fit.items(built)])
    return ["|".join([*l.split("|")[:3], items, *l.split("|")[4:]]) if l.startswith(f"body|{base}|") else l for l in rows]
def install_hand(car, doc, say=print):
    import handcar
    if game_running(): raise Problem("GTA 6 is running. Close the game first.")
    car = Path(car); h = model_hash(doc["model"]); base = next((a for a, b in WINGS.items() if b == h), h); rows = lines(); back = load(car/"put-back.json")
    if back and not any(l.startswith(f"body|{base}|") for l in rows):      # it was taken out: its own lines come back first
        mine = regroup(back["lines"], hosts()); rows = [l for l in mine if l.startswith("host|")]+rows+[l for l in mine if not l.startswith("host|") and l not in rows]
    told = say; say = track(say, INGAME, _start, 1); say("Putting the car in"); run(FORGE_RUN, "install", doc["package"], doc["model"], "later", log=f"i-{car.name}.log")
    new = sized_lines(car, doc, handcar.lines_of(car, doc, car/handcar.WORK, rows))
    if real_doors(car/handcar.WORK, doc["package"]): save(car/"doors-made.json", {"real": True})      # for the way of sitting (vehicle_runtime/heads.py)
    else: (car/"doors-made.json").unlink(missing_ok=True); new = [l for l in new if not l.startswith(f"doors|{h}|")]
    write(new); to_game(told, _start); (car/"put-back.json").unlink(missing_ok=True)
    if "look" in doc: start_look(doc)
    shutil.rmtree(car/handcar.WORK, ignore_errors=True)      # about 40 MB a car; the next build makes it again
    doc.update(state="installed"); handcar.save(car, doc)

def hand_open(car, model):
    """a ready-made car as the window edits it (the keys of launcher.json + "hand": True); None when its files are not all there"""
    import handcar
    return handcar.open_car(car, model)
def car_file(car, doc):
    """the 3D file the view shows"""
    return own_body(Path(car)) if doc.get("hand") else Path(car)/"vehicle.glb"
def save_doc(car, doc, liveries):
    car = Path(car)
    if doc.get("hand"):
        import handcar
        if liveries or (car/"liveries.json").is_file(): save(car/"liveries.json", liveries)
        handcar.save(car, doc)
    else: save(car/"launcher.json", doc); save(car/"liveries.json", liveries)
def hand_state(car, doc, inside):
    """the line of a ready-made car in the list. doc: the open car, what its handcar.json holds, or None"""
    if not inside: return "Not in the game"
    if not doc: return "In the game"
    import handcar
    if "fit" not in doc or "exclude" not in doc: doc = {**(handcar.made(car, doc.get("model")) or {}), **doc}
    return handcar.state(Path(car), doc)
def hand_look(car, doc):
    import handcar
    return handcar.look(car, doc)
def as_made(car, doc, what=None):
    import handcar
    return handcar.as_made(car, doc, what)
def hand_twins(car):
    import handcar
    return handcar.twins(car)
def hand_give(car, doc, others):
    import handcar
    return handcar.give(car, doc, others)

WINDOW = {"guide.py", "report.py", "reportwin.py", "app.py", "setupwin.py", "firstrun.py", "ui.py", "dialogs.py", "garage.py", "gamecars.py", "checks.py", "progress.py", "history.py", "colors.py", "kinds.py", "pick.py", "areaview.py", "view3d.py", "startlook.py", "beam.py", "optional.py", "share.py",
          "toolpages.py", "removecar.py", "handlingdata.py", "handcar.py", "buildhooks.py", "rigpages.py", "curated.py", "liverymaker.py", "materialspage.py", "sizedata.py", "originalpaint.py", "runners.py", "runnercheck.py", "otherrunner.py", "runnerbox.py", "runner-sites.json", "runner-tested.json", "sizepage.py", "partcolorpage.py", "viewextra.py", "hideparts.py", "lampview.py", "previewbar.py", "crashpreview.py", "insidefix.py"}      # files that change nothing in an added car's build: a new version of them is no reason to build again
def counts(name, doc):
    """does a new version of this file of the launcher mean that the car has to be built again?"""
    if name in WINDOW or name.endswith("page.py") or name.startswith("play"): return False
    key = {f+".py": k for f, k in buildhooks.HOOKS}.get(name)      # a tool page's file counts only for a car that uses the page
    return not key or bool(doc.get(key))
def state_of(car, doc, names=("name", "maker", "year")):
    """changes as soon as anything that goes into the build changes: the car's settings, its pictures, its file, our build scripts"""
    h = hashlib.sha256(json.dumps({**{k: doc.get(k) for k in ("model", *names, "paint", "exclude", "edits", "fit")}, **{k: doc[k] for k in ("select", "engine", "body", *buildhooks.KEYS) if doc.get(k)}, **({"own_rims": True} if own_rims(car, doc) else {}), "size": fit.size_key(doc), "doors": doc.get("doors") or "real"}, sort_keys=True).encode()); mine = own_rims(car, doc)
    files = [car/"liveries.json", car/"vehicle.glb", *sorted((car/"livery").rglob("*")), *(ROOT/"tools/scripts"/n for n in SCRIPTS), *(f for f in sorted(HERE.glob("*.py")) if counts(f.name, doc) and (mine or f.name not in RIM_FILES)), *([FORGE_RUN, RIM_TOOLS/"usecopy.py"] if OWN_RIMS else []), *([HERE/"rimcut.json", *(RIM_TOOLS/n for n in ("addrims.py", "rimfit.py", "rimhub.py")), *sorted(RIM_TOOLS.parent.glob("rimsizes*.txt"))] if mine else []), *sorted(f for k in ("compiler", "research", "studio") for f in (FORGE/k).glob("*") if f.suffix in (".py", ".dll"))]
    for f in files:
        if f.is_file(): h.update(f"{f.name} {f.stat().st_size} ".encode()); h.update(f.read_bytes() if f.stat().st_size < 9 << 20 else str(f.stat().st_mtime_ns).encode())
    return h.hexdigest()

def named_builds():
    """the build folders that a car still needs: every package in a launcher.json, and the last one in the log of a car made by hand (package_of). Also the user's own cars and logs when a test runs on copies"""
    out = {p.name for p in (Path(d["package"]).parent for f in {g for d_ in (CARS, ROOT/"cars") for n in ("launcher.json", "handcar.json") for g in d_.glob("*/"+n)} for d in [load(f)] if isinstance(d, dict) and d.get("package"))}
    for f in {*LOGS.glob("c-*.log"), *(ROOT/"tools/logs").glob("c-*.log")}:
        m = re.findall(r"^PACKAGE (.+)$", f.read_text(encoding="utf-8", errors="replace"), re.M); out |= {Path(m[-1].strip()).parent.name} if m else set()
    return out
def clear_builds(model, package, before=None):
    """after a good build only the newest one of this car stays (about 200 MB each). before = the package the car had until now. Another build of the same name that is younger than 10 minutes stays: a second launcher or a test may be making it"""
    try:
        new = Path(package).parent; base = ROOT/"appdata/Local/VehicleForge/Builds"
        if new.parent.resolve() != base.resolve() or not (new/"native/package.json").is_file(): return      # the new one is not whole or not ours: nothing goes
        keep = named_builds() | {new.name}; mine = Path(before).parent.name if before else ""; name = re.compile(re.escape(model)+r"-\w{8}")
        for d in list(base.iterdir()):
            if d.is_dir() and not d.is_junction() and name.fullmatch(d.name) and d.name not in keep and (d.name == mine or time.time()-d.stat().st_mtime > 600):
                try: d.rename(base/(".old-"+d.name))       # in use: it stays whole, the next build tries again
                except OSError: pass
        for d in base.glob(".old-*"): shutil.rmtree(d, ignore_errors=True)
    except (OSError, ValueError, TypeError) as e: print("old builds not cleared:", e)      # only tidying, the car is built

MADE = ("body.glb", "body.vehicle", "settings.json", "pieces.json", "liveries.json", "import.vehicle", "rims-game.npz")      # what prepare() leaves behind
def made(car): return {n: hashlib.sha256((car/n).read_bytes()).hexdigest() for n in MADE if (car/n).is_file()}
def rename(car, doc):
    """only the name, maker or year changed: they stand in two files of the car, everything else stays"""
    s = load(car/"settings.json"); s.update(name=doc["name"], manufacturer=doc["maker"] or "Car", year=doc["year"] or "2020", author=(doc["author"] or "unknown")+" (GTA V mod)"); save(car/"settings.json", s)
    f = car/"body.vehicle"; p = json.loads(f.read_text(encoding="utf-8-sig")); p.update(name=s["name"], modelName=s["name"], manufacturer=s["manufacturer"], modelYear=s["year"], author=s["author"]); save(f, p)

def build(car, doc, say=print):
    global _start
    if OWN_RIMS and doc.get("own_rims") and not rims_of(car, doc): say("Taking out the model's rims"); cut_rims(car, doc)      # a shared car, or a newer launcher
    now = state_of(car, doc); rest = state_of(car, doc, ()); _start = 0.; old = doc.get("made") or {}
    if doc.get("built_from") == now and doc.get("package") and Path(doc["package"]).is_dir(): say("Nothing changed: using the finished files"); return []
    if old.get("of") == rest and old.get("files") == made(car): _start = .25; say = track(say, [("Building the game files", 5)], 0, _start); rename(car, doc); notes = old.get("notes") or []; say("Building the game files (a few seconds)")
    else: _start = .8; say = track(say, PREPARE+COMPILE, 0, _start); notes = add_notes(prepare(car, doc, say), buildhooks.run("body", doc, car, doc, say)); say("Building the game files (about 1 minute)")
    after = made(car)
    text = run(FORGE_RUN, "compile", beamed(car), log=f"c-{car.name}.log", say=say); m = re.search(r"^PACKAGE (.+)$", text, re.M)
    if not m: raise Problem(reason(text))
    notes = add_notes(notes, buildhooks.run("package", doc, Path(m[1].strip()), car, doc, say))
    before = doc.get("package"); doc.update(package=m[1].strip(), built_from=now, made=dict(of=rest, files=after, notes=notes), state="built", built=str(datetime.datetime.now())[:16]); save(car/"launcher.json", doc); clear_builds(doc["model"], doc["package"], before); return notes

# ---------- 3. the game ----------
def lines(): return LIST.read_text(encoding="utf-8").splitlines() if LIST.is_file() else ["# cars and bodies, written by the car launcher (format: load_bodies in plugin/modded_bodies.cpp)", "enginesound|on"]
def bodies():
    """[(model hash, group, name)] in the game's list"""
    return [(c[1], c[2], c[5]) for c in (l.split("|") for l in lines()) if c[0] == "body" and len(c) > 6]
def hosts(): return {c[1]: (c[2], c[3]) for c in (l.split("|") for l in lines()) if c[0] == "host" and len(c) > 3}
def model_hash(name):
    """the game's 64 bit number of a model name (MurmurHash3 x64 128, seed 0, low half)"""
    M = (1 << 64)-1; d = name.lower().encode(); r = lambda x, n: (x << n | x >> 64-n) & M; c1, c2 = 0x87c37b91114253d5, 0x4cf5ad432745937f; a = b = 0
    def mix(k): k ^= k >> 33; k = k*0xff51afd7ed558ccd & M; k ^= k >> 33; k = k*0xc4ceb9fe1a85ec53 & M; return k ^ k >> 33
    for i in range(0, len(d)//16*16, 16):
        k, q = struct.unpack_from("<2Q", d, i)
        a ^= r(k*c1 & M, 31)*c2 & M; a = ((r(a, 27)+b)*5+0x52dce729) & M; b ^= r(q*c2 & M, 33)*c1 & M; b = ((r(b, 31)+a)*5+0x38495ab5) & M
    t = d[len(d)//16*16:]+bytes(16); k, q = struct.unpack_from("<2Q", t)
    b ^= r(q*c2 & M, 33)*c1 & M; a ^= r(k*c1 & M, 31)*c2 & M; a ^= len(d); b ^= len(d); a = (a+b) & M; b = (a+b) & M
    a, b = mix(a), mix(b); return f"{(a+b) & M:016x}"

def clean(t): return re.sub(r"[|\r\n]+", " ", t).strip()
PANES = dict(door_left_rear=49, door_right_rear=48)      # the joint of the window in a rear door (more_glass.py); the plugin turns it with the door
def set_size(config, doc):
    """the key "size" of a car into the config of its body file (compiler/real_size.py); mode "old" = as before: no key"""
    size = fit.size_key(doc)
    if size.get("mode") == "old": config.pop("size", None)
    else: config["size"] = size
REAR = ("door_left_rear", "door_right_rear")
def set_doors(config, doc):
    """a body with two rear doors gets the game's own (compiler/rear_doors.py): people get in at the back as in any car. doc["doors"] = "old": turned by the plugin, as before"""
    moving = config.get("moving_parts")
    if not moving: return
    if (doc.get("doors") or "real") != "old" and set(REAR) <= set(moving.get("extra", {})): moving["real_doors"] = True
    else: moving.pop("real_doors", None)
def real_doors(car, package=None):
    """has this build real rear doors? Asked of the package that is in the game, else of the body file it is built from"""
    built = load(Path(package).parent/"config.json") if package else None
    return bool(((built if built is not None else (load(Path(car)/"body.vehicle") or {}).get("config")) or {}).get("moving_parts", {}).get("real_doors"))
def size_map(package):
    """3 x 4: the car's metres before -> as built, of the package in the game; None for a car in its old size"""
    return ((load(Path(package).parent/"config.json") or {}).get("size_map")) if package else None
def sized_lids(rows, package):
    """the entries of lids.json, hinge and slide in the size of the build"""
    A = size_map(package)
    if not A: return rows
    turn = lambda v, move: [round(sum(A[i][j]*v[j] for j in range(3))+(A[i][3] if move else 0.), 4) for i in range(3)]
    return [dict(x, hinge=turn(x["hinge"], True), slide=turn(x["slide"], False)) for x in rows]
def lid_lines(car, model, package=None):
    """rear doors and sunroof of a car for the plugin, from cars/<car>/lids.json (made by moving_parts.py)"""
    t = lambda v: ",".join(f"{x:g}" for x in v)
    real = real_doors(car, package)      # "doors|<model>|4": four doors and four seats of the game's own, the plugin turns no rear door
    return [f"lid|{model_hash(model)}|{x['role']}|{x['bone']}|{t(x['hinge'])}|{t(x['axis'])}|{x['angle']:g}|{t(x['slide'])}"+(f"|{x.get('pane', PANES[x['role']])}" if x["role"] in PANES else "") for x in sized_lids(load(car/"lids.json", []), package)
            if not (real and x["role"] in REAR)] + ([f"doors|{model_hash(model)}|4"] if real else [])
def add_lids(car, model):
    """for a car that is in the list already (also one made by hand): only its rear doors and sunroof anew"""
    h = model_hash(model); write([l for l in lines() if not l.startswith((f"lid|{h}|", f"doors|{h}|"))]+lid_lines(car, model))

def rim_lines(car, model, package):
    """the model's own rims (rims.inc in the plugin): rim|<model>|<part number>|<materials, counted from the end, the last one = 0>|<rim size item>[:<rear one>]|<way>. None when the car has the game's rims"""
    item = (load(car/"settings.json") or {}).get("rim_item"); rows = load(Path(package)/"package.json", {}).get("materials", []) if item and package else []
    n = [len(rows)-1-i for i, x in enumerate(rows) if x["name"].startswith(("carpaint zone rim", "vehicle_mesh rim "))]; return [f"rim|{model_hash(model)}|163|{','.join(map(str, n))}|{item}|3"] if n else []

HOOK_WORDS = ("sound", "glow", "finish", "surface", "curated", "area", "tough", "stance", "zonename", "zonemat")     # the list lines of the tool pages
def with_hooked(rows, car, doc, h):
    """rows with this car's lines from the tool pages renewed (buildhooks "lines")"""
    words = {*HOOK_WORDS, *doc.get("hook_words", [])}; both = (h, WINGS.get(h)); extra = buildhooks.run("lines", doc, car, doc, h, Path(doc["package"]))
    words |= {l.split("|")[0] for l in extra}; doc["hook_words"] = sorted({l.split("|")[0] for l in extra})
    return [l for l in rows if not (l.split("|")[0] in words and len(l.split("|")) > 1 and l.split("|")[1] in both)]+extra
def add_notes(done, more):
    """what a build has to say, with more sentences added (done: a list, or what liveries.apply gave)"""
    if not more: return done
    if isinstance(done, dict): return {**done, "notes": [*done.get("notes", []), *more]}
    return [*(done or []), *more]
def register(car, doc):
    """writes the car's line; the game's car it belongs to gets one too"""
    h, host = model_hash(doc["model"]), doc["host"]; keep = [l for l in lines() if not l.startswith(f"body|{h}|")]; known = hosts()
    if host["hash"] not in known: g = "g"+host["hash"][-8:]; keep.append(f"host|{host['hash']}|{g}|{clean(host['name'])}")
    else: g = known[host["hash"]][0]
    items = ",".join([doc["rims"] or "1793424d", *fit.items(fit.built_fit(car, doc))])
    title = " ".join(x for x in (doc["maker"], doc["name"]) if x)
    keep = [l for l in keep if not l.startswith(f"look|{h}|") and not l.startswith((f"piece|{h}|", f"color|{h}|", f"inside|{h}|", f"pane|{h}|", f"laser|{h}|", f"rim|{h}|"))]+rim_lines(car, doc["model"], doc["package"]); keep.append(f"body|{h}|{g}|{items}|{zones.bits(car/"body.glb"):x}|{clean(title)}|{clean(title)} on the game's wheels.")
    keep = [l for l in keep if not l.startswith((f"lid|{h}|", f"doors|{h}|"))]+lid_lines(car, doc["model"], doc.get("package"))
    look = run("matroles.py", doc["package"], car/"body.glb", log=f"mr-{car.name}.log").splitlines(); keep += [l for l in look if l.startswith(("look|", "inside|", "pane|", "laser|"))]
    if (doc.get("color") or {}).get("item"): keep.append(f"color|{h}|{doc['color']['item']}")
    import pieces; ps = load(car/"pieces.json", []); keep += pieces.plugin_lines(h, pieces.numbers(Path(doc["package"]).parent, ps)) if ps else []; write(with_hooked(keep, car, doc, h))
WINGS = {"9c58d5a9ae89890b": "735e7bdb3063e234", "6cec66b9017fc0be": "f684b0784767e21e"}   # the Trackhawks with the winged logo have no body line of their own (kHawks in the plugin)
def write(keep):
    used = {c[2] for c in (l.split("|") for l in keep) if c[0] == "body"}   # a game car without bodies needs no line
    keep = [l for l in keep if not l.startswith("host|") or l.split("|")[2] in used]; there = {l.split("|")[1] for l in keep if l.startswith("body|")}; there |= {b for a, b in WINGS.items() if a in there}
    keep = [l for l in keep if not l.startswith(("look|", "piece|", "color|", "inside|", "lid|", "doors|", "pane|", "laser|", "rim|", *(w+"|" for w in HOOK_WORDS))) or l.split("|")[1] in there]   # and lamps and windows of a car that is out neither
    t = LIST.with_name("modded_bodies.new"); t.write_text("\n".join(keep)+"\n", encoding="utf-8"); os.replace(t, LIST)

def installed():
    key = ROOT/"tools/runner-key.txt"      # not there before the first setup
    base = ROOT/"appdata/Local/VehicleForge/Runners"/(key.read_text().strip() if key.is_file() else "none")/"VehicleForge/Installed"
    return sorted(p.name for p in base.iterdir() if p.is_dir()) if base.is_dir() else []

class _Program(ctypes.Structure): _fields_ = [("size", wintypes.DWORD), ("use", wintypes.DWORD), ("pid", wintypes.DWORD), ("heap", ctypes.c_size_t), ("module", wintypes.DWORD), ("threads", wintypes.DWORD), ("parent", wintypes.DWORD), ("base", wintypes.LONG), ("flags", wintypes.DWORD), ("name", ctypes.c_wchar*260)]
def programs():
    """the names of all running programs, in small letters; a few thousandths of a second, so the window may ask"""
    k = ctypes.WinDLL("kernel32", use_last_error=True); k.CreateToolhelp32Snapshot.restype = wintypes.HANDLE; k.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]; k.Process32FirstW.argtypes = k.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(_Program)]; k.CloseHandle.argtypes = [wintypes.HANDLE]
    snap = k.CreateToolhelp32Snapshot(2, 0); e = _Program(); e.size = ctypes.sizeof(e); out = set(); ok = k.Process32FirstW(snap, ctypes.byref(e))
    while ok: out.add(e.name.lower()); ok = k.Process32NextW(snap, ctypes.byref(e))
    k.CloseHandle(snap); return out
def game_running(): return bool(programs() & places.games())

def tidy(new):
    """Vehicle Forge keeps the state before each change in a folder "restore-..." (up to 1.6 GB) and never clears it. The two newest that this launcher made stay; others, made before or by hand, are never touched"""
    base = ROOT/"appdata/Local/VehicleForge"; names = [n for n in places.read().get("restores", []) if re.fullmatch(r"restore-\w+", str(n))]
    if new and new.parent == base and new.name.startswith("restore-") and new.name not in names: names.append(new.name)
    for n in names[:-2]: shutil.rmtree(base/n, ignore_errors=True)
    try: places.save(restores=[n for n in names[:-2] if (base/n).exists()]+names[-2:])
    except OSError: pass            # only tidying
def to_game(say=print, start=None, looks=False):
    """looks: also the start look of every car, for an LMB that never had them"""
    if game_running(): raise Problem("GTA 6 is running. Close the game first.")
    say = track(say, INGAME[1:], start+(1-start)*INGAME[0][1]/sum(t for _, t in INGAME) if start is not None else 0, 1)
    say("Preparing the game's start files"); m = re.search(r"^staged: (.+)$", run(FORGE_RUN, "stage", log="stage.log", say=say), re.M); say("Copying into the game"); t = run(Path(__file__).with_name("runners.py"), "install", log="tolmb.log"); tidy(m and Path(m[1].strip()))
    here = installed() if looks else ()
    for f in CARS.glob("*/launcher.json") if here else ():
        d = load(f, {})
        if d.get("model") in here: start_look(d); save(f, d)
    return t   # RCB_LMB: another LMB folder, for tests (places.py)

def plugins(): return places.plugins() or ROOT/"no LMB chosen"/"bin/plugins"
def start_look(doc):
    """page "Parts": the color of the front lamps, one lamp off, the tint of front and rear lamps and the laser the car starts with"""
    import startlook
    try: startlook.put(plugins(), model_hash(doc["model"]), doc)
    except OSError as e: print("start look not written:", e)      # the car itself is in: only its lamps start as in the file

def undo(model, was):
    """a new car that could not go in leaves nothing behind (the game's own files change only at the very end, in one go); was = the list before, None = the car was in already"""
    if was is None: return
    try: run(FORGE_RUN, "remove", model, log=f"r-{model}.log")
    except Problem: pass                    # it never came that far
    write(was)

def install(car, doc, say=print):
    if game_running(): raise Problem("GTA 6 is running. Close the game first.")
    if not doc.get("host"): raise Problem("Choose the GTA 6 car first.")
    here = installed()
    if doc["model"] not in here and len(here) >= MAX: raise Problem(f"All {MAX} places are taken. Take a car out first.")
    was = None if doc["model"] in here else lines()
    try: track(say, INGAME, _start, 1)("Putting the car in"); run(FORGE_RUN, "install", doc["package"], doc["model"], "later", log=f"i-{car.name}.log"); register(car, doc); to_game(say, _start)
    except Problem: undo(doc["model"], was); raise
    start_look(doc)
    doc.update(state="installed"); save(car/"launcher.json", doc)

def take_out(car, model, say=print):
    if game_running(): raise Problem("GTA 6 is running. Close the game first.")
    h = model_hash(model); mine = [l for l in lines() if l.startswith(f"body|{h}|")]; group = mine[0].split("|")[2] if mine else ""
    host = [l for l in lines() if l.startswith("host|") and l.split("|")[2] == group]
    if not (car/"launcher.json").is_file(): save(car/"put-back.json", dict(model=model, lines=host+mine+[l for l in lines() if l.split("|")[:2][-1] == h and l not in mine]))   # a car made by hand: remember its line
    say("Taking the car out"); run(FORGE_RUN, "remove", model, log=f"r-{model}.log"); write([l for l in lines() if l not in mine]); to_game(say)
    d = load(car/"launcher.json")
    if d: d["state"] = "built"; save(car/"launcher.json", d)

def package_of(car):
    d = load(car/"launcher.json")
    if d: return d.get("package")
    d = load(car/"handcar.json") or {}
    if d.get("package") and Path(d["package"]).is_dir(): return d["package"]
    log = LOGS/f"c-{car.name}.log"; m = re.findall(r"^PACKAGE (.+)$", log.read_text(encoding="utf-8", errors="replace"), re.M) if log.is_file() else []
    return m[-1].strip() if m and Path(m[-1].strip()).is_dir() else None

def regroup(rows, known):
    """the host and body lines in rows, so that a GTA 6 car that the list knows already (known = hosts()) keeps the group it has there"""
    new = {c[2]: known[c[1]][0] for c in (l.split("|") for l in rows) if c[0] == "host" and c[1] in known}; out = []
    for l in rows:
        c = l.split("|")
        if c[0] in ("host", "body") and c[2] in new: c[2] = new[c[2]]
        if c[0] != "host" or c[1] not in known: out.append("|".join(c))
    return out
def move_hand(car, model, host, say=print):
    """a car made by hand becomes a variant of another GTA 6 car. Its files stay as they are: only the game's list changes. The Trackhawks are one car for the plugin, so they move together"""
    h = model_hash(model); h = next((a for a, b in WINGS.items() if b == h), h); same = set(WINGS) if h in WINGS else {h}; back = car/"put-back.json"; d = load(back)
    rows = d["lines"] if d else lines(); known = {**hosts(), **{c[1]: (c[2], c[3]) for c in (l.split("|") for l in rows) if c[0] == "host"}}
    if not any(l.split("|")[0] == "body" and l.split("|")[1] in same for l in rows): raise Problem("This car is not in the game's list, so it can't be moved. Add its car file once more.")
    if not d and game_running(): raise Problem("GTA 6 is running. Close the game first.")
    g = known[host["hash"]][0] if host["hash"] in known else "g"+host["hash"][-8:]; line = f"host|{host['hash']}|{g}|{clean(host['name'])}"
    rows = ["|".join([*c[:2], g, *c[3:]]) if c[0] == "body" and c[1] in same else l for l in rows for c in [l.split("|")]]
    if d: save(back, dict(d, lines=[line]+[l for l in rows if not l.startswith("host|")])); return
    write(rows+([] if host["hash"] in known else [line])); to_game(say)

def put_back(car, say=print):
    """a car made by hand that was taken out"""
    if game_running(): raise Problem("GTA 6 is running. Close the game first.")
    d = load(car/"put-back.json"); import handcar
    doc = None if (car/"launcher.json").is_file() else handcar.open_car(car, d["model"])
    if doc and handcar.state(car, doc) == "Build it again": build_hand(car, doc, say); install_hand(car, doc, say); return
    p = package_of(car); here = installed()
    if not p: raise Problem("The built files of this car are gone, so it can't be put back.")
    if len(here) >= MAX: raise Problem(f"All {MAX} places are taken. Take a car out first.")
    now = lines(); mine = regroup(d["lines"], hosts())
    try:
        say("Putting the car in"); run(FORGE_RUN, "install", p, d["model"], "later", log=f"i-{car.name}.log")
        write([l for l in mine if l.startswith("host|")]+now+[l for l in mine if not l.startswith("host|") and l not in now]); to_game(say)
    except Problem: undo(d["model"], now); raise
    (car/"put-back.json").unlink()
