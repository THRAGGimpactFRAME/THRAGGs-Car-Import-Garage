"""removecar.py: "Remove this car". No window code here.
A removed car goes into its own folder under "Removed cars" in the project (car folder, its downloaded file, for a ready-made car also its build) and can be
brought back for KEEP_DAYS days; after that the launcher clears it. Another car's files are never touched: a download or a build that any other car names stays where it is."""
import datetime, json, os, re, shutil, time
from pathlib import Path
import steps

KEEP_DAYS = 14
TRASH = Path(os.environ.get("RCB_REMOVED") or (steps.CARS.parent/"Removed cars" if os.environ.get("RCB_CARS") else steps.ROOT/"Removed cars"))
CARS, DOWN, LOGS = steps.CARS, steps.DOWN, steps.LOGS
BUILDS = steps.ROOT/"appdata/Local/VehicleForge/Builds"
ALSO = steps.ROOT/"cars"        # the saved cars too, when the launcher runs on copies: their files are never taken along
LABEL = "removed.json"


def _read(f):
    try: d = steps.load(f)
    except (ValueError, OSError): d = None
    return d if isinstance(d, dict) else {}

def _others(car):
    """all other car folders"""
    me = car.resolve(); out = {}
    for base in {CARS.resolve(), ALSO.resolve()}:
        if base.is_dir():
            for d in base.iterdir():
                if d.is_dir() and d.resolve() != me: out[d.resolve()] = d
    return list(out.values())

def _doc(car): return _read(car/"launcher.json")
def model_of(car): return _doc(car).get("model") or _read(car/"settings.json").get("model") or ""
def name_of(car):
    d, s = _doc(car) or _read(car/"handcar.json"), _read(car/"settings.json"); return " ".join(x for x in (d.get("maker") or s.get("manufacturer", ""), d.get("name") or s.get("name") or car.name) if x and x != "Car")

def _download(car, others):
    """(the download folder of this car or None, True = another car was made from it too). A ready-made car does not say which file it came from, so none is taken"""
    name = _doc(car).get("download")
    if not isinstance(name, str) or not name or Path(name).name != name or name in (".", ".."): return None, False
    f = DOWN/name
    if not f.is_dir(): return None, False
    shared = any(_doc(d).get("download") == name or d.name == name and d.name != car.name for d in others)
    return f, shared

def _named(others):
    """the builds that other cars still need"""
    out = set()
    for d in others:
        for n in ("launcher.json", "handcar.json"):
            p = _read(d/n).get("package")
            if p: out.add(Path(p).parent.name)
        for log in {LOGS/f"c-{d.name}.log", steps.ROOT/"tools/logs"/f"c-{d.name}.log"}:
            if log.is_file():
                m = re.findall(r"^PACKAGE (.+)$", log.read_text(encoding="utf-8", errors="replace"), re.M)
                if m: out.add(Path(m[-1].strip()).parent.name)
    return out

def _builds(car, model, others):
    if not model or not BUILDS.is_dir(): return []
    keep = _named(others); like = re.compile(re.escape(model)+r"-\w{8}")
    return [d for d in BUILDS.iterdir() if d.is_dir() and not d.is_junction() and like.fullmatch(d.name) and d.name not in keep]

def size_of(path):
    n = 0
    for f in Path(path).rglob("*"):
        try:
            if f.is_file(): n += f.stat().st_size
        except OSError: pass
    return n


def what_goes(car):
    """everything "Remove this car" would do, before it is asked"""
    car = Path(car); others = _others(car); model = model_of(car); dl, shared = _download(car, others); b = _builds(car, model, others); added = (car/"launcher.json").is_file()
    return dict(car=car, name=name_of(car), model=model, added=added, inside=model in steps.installed(), download=dl, shared=shared, builds=b,
                size=size_of(car)+(size_of(dl) if dl and not shared else 0)+sum(map(size_of, b)))

def sentence(info):
    """the question, in plain words"""
    t = f"Remove the {info['name']}? "
    if info["inside"]: t += "It is taken out of the game (GTA 6 has to be closed). "
    with_file = info["download"] and not info["shared"]
    t += "Its folder with all your choices and pictures"+(" and its downloaded file move" if with_file else " moves")+f" to \"Removed cars\", where you can bring it back for {KEEP_DAYS} days. "
    if info["download"] and info["shared"]: t += "The downloaded file stays: another car was made from it. "
    elif not info["added"]: t += "Its downloaded file stays. "
    t += "Its built game files are cleared; to drive it again after bringing it back, build it once more." if info["added"] and info["builds"] else ""
    return t.strip()


def _move(src, dst):
    dst.parent.mkdir(parents=True, exist_ok=True)
    try: os.rename(src, dst)
    except OSError:
        if dst.exists(): raise
        try: shutil.copytree(src, dst)          # another disk
        except OSError: shutil.rmtree(dst, ignore_errors=True); raise
        shutil.rmtree(src)

def remove(car, say=print):
    """takes the car out of the game (if it is in it) and moves it to "Removed cars". -> the folder of this entry"""
    car = Path(car)
    if not car.is_dir() or car.resolve().parent != CARS.resolve(): raise steps.Problem("This car is not there any more.")
    info = what_goes(car); model = info["model"]
    if info["inside"]:
        if steps.game_running(): raise steps.Problem("GTA 6 is running. Close the game first.")
        steps.take_out(car, model, say)
    say("Moving the car away")
    now = datetime.datetime.now(); stem = f"{car.name} {now:%Y-%m-%d %H%M%S}"; entry = TRASH/stem; k = 2
    while entry.exists(): entry = TRASH/f"{stem} {k}"; k += 1
    entry.mkdir(parents=True)
    others = _others(car); dl, shared = _download(car, others); builds = _builds(car, model, others)
    label = dict(name=info["name"], car=car.name, model=model, added=info["added"], was_in_game=info["inside"], when=now.isoformat(timespec="seconds"), download=None, builds=[])
    def note(): (entry/LABEL).write_text(json.dumps(label, indent=1), encoding="utf-8")
    note()
    try: _move(car, entry/"car")
    except OSError:
        shutil.rmtree(entry, ignore_errors=True)
        raise steps.Problem("A file of this car is being used by another program, so it stays where it is. Close that program and try again.")
    if dl and not shared:
        try: _move(dl, entry/"download"); label["download"] = dl.name; note()
        except OSError: pass            # it stays where it was: nothing is lost
    for b in builds:
        if info["added"]: shutil.rmtree(b, ignore_errors=True)         # can be built again from the car's own files
        else:
            try: _move(b, entry/"builds"/b.name); label["builds"].append(b.name); note()
            except OSError: pass
    return entry


def removed():
    """what is in "Removed cars", newest first: [dict(folder, name, when, days_left, was_in_game, added)]"""
    out = []
    if not TRASH.is_dir(): return out
    for d in TRASH.iterdir():
        j = _read(d/LABEL)
        if not j or not (d/"car").is_dir(): continue
        try: when = datetime.datetime.fromisoformat(j["when"])
        except (KeyError, TypeError, ValueError): when = datetime.datetime.fromtimestamp(d.stat().st_mtime)
        left = KEEP_DAYS-(datetime.datetime.now()-when).days
        out.append(dict(folder=d, name=j.get("name") or d.name, when=when, days_left=max(left, 0), was_in_game=bool(j.get("was_in_game")), added=j.get("added", True)))
    return sorted(out, key=lambda x: x["when"], reverse=True)

def _entry(folder):
    """the folder, when it really is an entry of "Removed cars" """
    d = Path(folder)
    if d.resolve().parent != TRASH.resolve() or d.is_junction() or not (d/LABEL).is_file(): raise steps.Problem("This removed car is not there any more.")
    return d

def restore(folder):
    """brings a removed car back. -> its folder in cars/"""
    d = _entry(folder); j = _read(d/LABEL); model = j.get("model") or ""; name = Path(str(j.get("car") or "")).name
    if not name or not (d/"car").is_dir(): raise steps.Problem("The files of this removed car are not there any more.")
    if model and CARS.is_dir() and any(model_of(c) == model for c in CARS.iterdir() if c.is_dir()):
        raise steps.Problem("A car with the same name was added again in the meantime, so this one can't come back beside it. Remove that one first.")
    to = CARS/steps.free_name(CARS, name); _move(d/"car", to)
    if to.name != name and (LOGS/f"c-{name}.log").is_file(): shutil.copyfile(LOGS/f"c-{name}.log", LOGS/f"c-{to.name}.log")
    dl = j.get("download")
    if dl and Path(dl).name == dl and (d/"download").is_dir():
        if not (DOWN/dl).exists(): _move(d/"download", DOWN/dl)
    for b in j.get("builds") or []:
        if Path(b).name == b and (d/"builds"/b).is_dir() and not (BUILDS/b).exists(): _move(d/"builds"/b, BUILDS/b)
    launcher = _doc(to)
    if launcher.get("package") and not Path(launcher["package"]).is_dir():
        launcher.pop("package", None); launcher.pop("built", None); launcher.pop("built_from", None); launcher["state"] = "new"; steps.save(to/"launcher.json", launcher)
    shutil.rmtree(d, ignore_errors=True)
    return to

def purge(folder):
    """removes one entry for good"""
    shutil.rmtree(_entry(folder))

def clear_old(now=None):
    """entries older than KEEP_DAYS go for good. -> how many"""
    now = now or datetime.datetime.now(); n = 0
    for x in removed():
        if (now-x["when"]).days >= KEEP_DAYS:
            try: purge(x["folder"]); n += 1
            except (OSError, steps.Problem): pass
    return n
