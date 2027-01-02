"""places.py: where LMB and the game are on this PC. One place for it: the launcher, tolmb.py and forge.py all ask here. Kept in setup.json next to the folder "launcher".
Everything said to the user is a full sentence. Nothing here writes outside setup.json."""
import hashlib, json, os, string, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
FILE = ROOT/"setup.json"
GOOD = {"329160e345c2b8d025b65918f0e7fd07be59e6e6be2550b690f10d418cc59810": "0.9.1"}   # larp_runtime.dll of the LMB versions our own one was made for
GAMES = {"larp.exe", "larp-znver5.exe", "tequila.exe", "tequila-native.exe", "cnf.exe"}      # every game program: a car set may be shared
NAMES = {"lmb": "LMB", "tequila": "Tequila", "cnf": "CNF", "other": "your runner"}
SKIP = {"windows", "$recycle.bin", "system volume information", "programdata", "perflogs", "recovery", "node_modules", "winsxs", "appdata", ".git", "backups", "windowsapps", "packs", "cache"}

def read():
    try: d = json.loads(FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError): return {}
    return d if isinstance(d, dict) else {}
def save(**kw):
    d = {**read(), **kw}; t = FILE.with_name(f"setup.{os.getpid()}.new"); t.write_text(json.dumps(d, indent=1), encoding="utf-8"); os.replace(t, FILE); return d

def kind(root):
    """which runner this folder is: "lmb", "tequila" (the native version), "cnf", or None"""
    if not root: return None
    p = Path(root)
    if (p/"larp.exe").is_file() and (p/"larp_runtime.dll").is_file(): return "lmb"
    if (p/"tequila.exe").is_file() and (p/"native/tequila_native.dll").is_file(): return "tequila"
    if (p/"bin/cnf.exe").is_file(): return "cnf"
    return "other" if other(p) else None
def _mark(p): return os.path.normcase(os.path.normpath(str(p)))
def other(root):
    """a runner the launcher does not know by name, as the user added it (otherrunner.py): {"bin", "host", "exe", "game", "data"}; None = not one of those"""
    d = read().get("others"); d = d.get(_mark(root)) if isinstance(d, dict) else None
    return d if isinstance(d, dict) and isinstance(d.get("bin"), str) and isinstance(d.get("host"), str) else None
def add_other(root, recipe):
    """None = forget it"""
    d = read().get("others"); d = dict(d) if isinstance(d, dict) else {}; d.pop(_mark(root), None); d.update({_mark(root): recipe} if recipe else {}); save(others=d)
def games():
    """every game program, those of the added runners too"""
    d = read().get("others"); return GAMES | {str(n).lower() for r in (d.values() if isinstance(d, dict) else ()) if isinstance(r, dict) for n in r.get("exe") or ()}

def _real(which):
    """Windows' own AppData folders ("roaming" or "local"): the launcher's tools point the variables APPDATA and LOCALAPPDATA somewhere else"""
    own = os.environ.get("RCB_APPDATA" if which == "roaming" else "RCB_LOCALAPPDATA")
    if own: return Path(own)
    import ctypes, uuid
    guid = (ctypes.c_byte*16).from_buffer_copy(uuid.UUID("3EB685DB-65F9-4CF6-A03A-E3EF65729F3D" if which == "roaming" else "F1B32785-6FBA-4FCF-9D55-7B8E7F157091").bytes_le); out = ctypes.c_wchar_p()
    if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(guid), 0, None, ctypes.byref(out)): return Path.home()/"AppData"/which.title()
    p = Path(out.value); ctypes.windll.ole32.CoTaskMemFree(out); return p

def tequila_paths():
    """what Tequila's own launcher noted: {"gameDir", "dataDir", ...}; empty when it never ran"""
    try: d = json.loads((_real("roaming")/"app.tequila.launcher/launcher-config.json").read_text(encoding="utf-8-sig"))["paths"]
    except (OSError, ValueError, KeyError, TypeError): return {}
    return d if isinstance(d, dict) else {}

def lmb():
    """the chosen runner folder (LMB, Tequila or CNF; the name stayed), None = not chosen yet. RCB_LMB: another one, for tests"""
    p = os.environ.get("RCB_LMB") or read().get("lmb"); return Path(p) if p else None
def game(root=None):
    """the game folder this LMB plays"""
    root = root or lmb(); root = Path(root) if root else None; k = kind(root)
    if k == "tequila": d = tequila_paths().get("gameDir"); return Path(d) if d else None
    if k == "cnf":
        try: return Path((_real("local")/"cnf/game.txt").read_text(encoding="utf-8-sig").strip()).parent
        except (OSError, ValueError): return None
    if k == "other": d = other(root).get("game"); return Path(d) if d else None
    try: p = Path((root/"larp-game-dir.txt").read_text(encoding="utf-8-sig").strip()) if root else None
    except (OSError, ValueError): p = None
    return p if p and str(p) != "." else None

def data(root):
    """where this LMB keeps its data and saves: the folder "data", or another one set as LARP_DATA_DIR in lmb.toml"""
    root = Path(root); k = kind(root)
    if k == "tequila": d = tequila_paths().get("dataDir"); return Path(d) if d else _real("roaming")/"app.tequila.launcher/data"
    if k == "cnf": return _real("local")/"cnf"
    if k == "other": d = other(root).get("data"); return Path(d) if d else root      # not known: then no saves are copied
    import tomllib
    try: p = tomllib.loads((root/"lmb.toml").read_text(encoding="utf-8-sig")).get("overrides", {}).get("LARP_DATA_DIR")
    except (OSError, ValueError, AttributeError): p = None
    return Path(root)/p if isinstance(p, str) and p.strip() else Path(root)/"data"      # a relative one counts from LMB's folder

def plugins(root=None):
    """where this runner loads the plugins (.asi) from"""
    root = root or lmb()
    if root and kind(root) == "other": return Path(root)/other(root)["bin"]/"plugins"
    return None if not root else Path(root)/("native/plugins" if kind(root) == "tequila" else "bin/plugins")
def bodies(root=None):
    """the folder "car-bodies" of this runner: startup.env, and (unless the cars are shared) packs.rpf and the cars"""
    root = root or lmb()
    if root and kind(root) == "other": return Path(root)/other(root)["bin"]/"car-bodies"
    return None if not root else Path(root)/("native/car-bodies" if kind(root) == "tequila" else "bin/car-bodies")

def _sha(f):
    with open(f, "rb") as s: return hashlib.file_digest(s, "sha256").hexdigest()
def base(path):
    """the LMB folder itself, also when its bin folder or a file in it was picked"""
    p = Path(path)
    for x in (p, *p.parents[:2]):
        if kind(x): return x
    return p
def _look_other(p, k):
    no = lambda why: dict(ok=False, path=str(p), version=NAMES[k], why=why, kind=k); name = NAMES[k]
    g = game(p)
    if k == "other": return _look_added(p, g, no)
    if not g: return no(f"{name} does not know your game yet. Start {name} once and choose the game there, then choose it again.")
    if not (g/"packs.rpf").is_file(): return no(f"The game is not where {name} looks for it ({g}). Start {name} once and choose the game folder there.")
    inside = p/("native" if k == "tequila" else "bin")
    if not ((inside/"vise_core.dll").is_file() and (inside/"plugins/vise-vfs.asi").is_file()):
        return no("The cars need VISE. In Tequila, open Mods, then Installed, switch VISE on, then choose this folder again." if k == "tequila" else "The cars need VISE, and this CNF does not have it yet.")
    if not data(p).is_dir(): return no(f"This {name} was never played. Start the game with it once, then choose it again.")
    try: t = inside/".car-launcher-test"; t.write_bytes(b""); t.unlink()
    except OSError: return no(f"The launcher may not write into this folder. Move {name} out of a protected folder like Program Files.")
    return dict(ok=True, path=str(p), version=name, game=str(g), why="", kind=k)

def _look_added(p, g, no):
    inside = p/other(p)["bin"]
    if not g or not (g/"packs.rpf").is_file(): return no("The launcher does not know which GTA 6 this program plays. Add it again and show the game folder.")
    if not inside.is_dir(): return no("This program was moved or changed. Add it again.")
    if not ((inside/"vise_core.dll").is_file() and (inside/"plugins/vise-vfs.asi").is_file()): return no("The cars need VISE, and this program does not have it. Install VISE for it first.")
    try: t = inside/".car-launcher-test"; t.write_bytes(b""); t.unlink()
    except OSError: return no("The launcher may not write into this folder. Move it out of a protected folder like Program Files.")
    return dict(ok=True, path=str(p), version=p.name, game=str(g), why="", kind="other")

def look(path, deep=True, every=False, newer=False):
    """every: Tequila, CNF and added runners count too (their answers have "kind"). newer: an LMB version that nobody tested is no reason to refuse"""
    """what is in this folder: {"ok", "path", "version", "why"}; why = what is wrong and what to do. deep: also which version (reads 33 MB)"""
    p = base(path); no = lambda why, v="": dict(ok=False, path=str(p), version=v, why=why)
    if not p.is_dir(): return no("This folder does not exist.")
    if every and kind(p) in ("tequila", "cnf", "other"): return _look_other(p, kind(p))
    if not ((p/"larp.exe").is_file() and (p/"larp_runtime.dll").is_file()):
        if (p/"bin/larp.exe").is_file(): return no("This is an old LMB. Update LMB to 0.9.1 first, start it once, then choose it again.", "old")
        return no("There is no LMB in this folder. Choose the folder that has larp-launcher.exe in it.")
    version = "?"
    if deep:
        try: version = GOOD.get(_sha(p/"larp_runtime.dll"), "")
        except OSError: return no("The files of this LMB can't be read. Close LMB and the game, then try again.")
        if not version and newer: version = "new version"
        if not version and (p/"bin/car-bodies/installed.json").is_file(): return dict(no("This LMB was updated to a version that this launcher doesn't know yet. The game may not start with the cars in it. Take them out until there is a new launcher: they stay here.", "other"), out=True)
        if not version: return no("This LMB is another version. The launcher works with LMB 0.9.1.", "other")
    g = game(p)
    if not g: return no("This LMB does not know your game yet. Start LMB once, let it find GTA 6, then choose it again.", version)
    if not (g/"packs.rpf").is_file(): return no(f"The game is not where this LMB looks for it ({g}). Start LMB once and choose the game folder there.", version)
    if not data(p).is_dir(): return no("This LMB was never played. Start the game with it once, then choose it again.", version)
    try: t = data(p)/".car-launcher-test"; t.write_bytes(b""); t.unlink()
    except OSError: return no("The launcher may not write into this folder. Move LMB out of a protected folder like Program Files.", version)
    return dict(ok=True, path=str(p), version=version, game=str(g), why="")
def find(seconds=12, depth=5, stop=lambda: False, each=lambda p: None, every=False):
    """all LMB folders on the fixed drives, the one played last first; each(p) as soon as one is found. Looks at folder names only, never into files"""
    import ctypes
    end, seen = time.monotonic()+seconds, []; now = [Path(f"{c}:\\") for c in string.ascii_uppercase if ctypes.windll.kernel32.GetDriveTypeW(f"{c}:\\") == 3]
    for _ in range(depth+1):
        after = []
        for d in now:
            if stop() or time.monotonic() > end: return _order(seen)
            try: rows = list(os.scandir(d))
            except OSError: continue
            names = {r.name.lower() for r in rows}
            if "larp_runtime.dll" in names and "larp.exe" in names: seen.append(d); each(d); continue
            if every and (("tequila.exe" in names and "native" in names) or ("bin" in names and "launch.cmd" in names)) and kind(d): seen.append(d); each(d); continue
            for r in rows:
                try:
                    if r.is_dir(follow_symlinks=False) and r.name.lower() not in SKIP and not r.is_junction(): after.append(Path(r.path))
                except OSError: pass
        now = after
    return _order(seen)
def _order(rows):
    def last(p):
        k = kind(p)
        try: return max((f.stat().st_mtime for f in ([p/"native/vise.log"] if k == "tequila" else p.glob("logs/*.log") if k == "cnf" else [p/"larp-startup.log"])), default=0)
        except OSError: return 0
    return sorted(rows, key=last, reverse=True)
if __name__ == "__main__":
    t = time.time(); r = find(); print(round(time.time()-t, 1), "s"); [print(look(p)) for p in r]
