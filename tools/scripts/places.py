"""places.py: where LMB and the game are on this PC. One place for it: the launcher, tolmb.py and forge.py all ask here. Kept in setup.json next to the folder "launcher".
Everything said to the user is a full sentence. Nothing here writes outside setup.json."""
import hashlib, json, os, string, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
FILE = ROOT/"setup.json"
GOOD = {"329160e345c2b8d025b65918f0e7fd07be59e6e6be2550b690f10d418cc59810": "0.9.1"}   # larp_runtime.dll of the LMB versions our own one was made for
SKIP = {"windows", "$recycle.bin", "system volume information", "programdata", "perflogs", "recovery", "node_modules", "winsxs", "appdata", ".git", "backups", "windowsapps", "packs", "cache"}

def read():
    try: d = json.loads(FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError): return {}
    return d if isinstance(d, dict) else {}
def save(**kw):
    d = {**read(), **kw}; t = FILE.with_name(f"setup.{os.getpid()}.new"); t.write_text(json.dumps(d, indent=1), encoding="utf-8"); os.replace(t, FILE); return d

def lmb():
    """the chosen LMB folder, None = not chosen yet. RCB_LMB: another one, for tests"""
    p = os.environ.get("RCB_LMB") or read().get("lmb"); return Path(p) if p else None
def game(root=None):
    """the game folder this LMB plays"""
    root = root or lmb()
    try: p = Path((root/"larp-game-dir.txt").read_text(encoding="utf-8-sig").strip()) if root else None
    except (OSError, ValueError): p = None
    return p if p and str(p) != "." else None

def data(root):
    """where this LMB keeps its data and saves: the folder "data", or another one set as LARP_DATA_DIR in lmb.toml"""
    import tomllib
    try: p = tomllib.loads((root/"lmb.toml").read_text(encoding="utf-8-sig")).get("overrides", {}).get("LARP_DATA_DIR")
    except (OSError, ValueError, AttributeError): p = None
    return Path(root)/p if isinstance(p, str) and p.strip() else Path(root)/"data"      # a relative one counts from LMB's folder

def _sha(f):
    with open(f, "rb") as s: return hashlib.file_digest(s, "sha256").hexdigest()
def base(path):
    """the LMB folder itself, also when its bin folder or a file in it was picked"""
    p = Path(path)
    for x in (p, *p.parents[:2]):
        if (x/"larp_runtime.dll").is_file() and (x/"larp.exe").is_file(): return x
    return p
def look(path, deep=True):
    """what is in this folder: {"ok", "path", "version", "why"}; why = what is wrong and what to do. deep: also which version (reads 33 MB)"""
    p = base(path); no = lambda why, v="": dict(ok=False, path=str(p), version=v, why=why)
    if not p.is_dir(): return no("This folder does not exist.")
    if not ((p/"larp.exe").is_file() and (p/"larp_runtime.dll").is_file()):
        if (p/"bin/larp.exe").is_file(): return no("This is an old LMB. Update LMB to 0.9.1 first, start it once, then choose it again.", "old")
        return no("There is no LMB in this folder. Choose the folder that has larp-launcher.exe in it.")
    version = "?"
    if deep:
        try: version = GOOD.get(_sha(p/"larp_runtime.dll"), "")
        except OSError: return no("The files of this LMB can't be read. Close LMB and the game, then try again.")
        if not version and (p/"bin/car-bodies/installed.json").is_file(): return dict(no("This LMB was updated to a version that this launcher doesn't know yet. The game may not start with the cars in it. Take them out until there is a new launcher: they stay here.", "other"), out=True)
        if not version: return no("This LMB is another version. The launcher works with LMB 0.9.1.", "other")
    g = game(p)
    if not g: return no("This LMB does not know your game yet. Start LMB once, let it find GTA 6, then choose it again.", version)
    if not (g/"packs.rpf").is_file(): return no(f"The game is not where this LMB looks for it ({g}). Start LMB once and choose the game folder there.", version)
    if not data(p).is_dir(): return no("This LMB was never played. Start the game with it once, then choose it again.", version)
    try: t = data(p)/".car-launcher-test"; t.write_bytes(b""); t.unlink()
    except OSError: return no("The launcher may not write into this folder. Move LMB out of a protected folder like Program Files.", version)
    return dict(ok=True, path=str(p), version=version, game=str(g), why="")
def find(seconds=12, depth=5, stop=lambda: False, each=lambda p: None):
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
            for r in rows:
                try:
                    if r.is_dir(follow_symlinks=False) and r.name.lower() not in SKIP and not r.is_junction(): after.append(Path(r.path))
                except OSError: pass
        now = after
    return _order(seen)
def _order(rows):
    def last(p):
        try: return (p/"larp-startup.log").stat().st_mtime
        except OSError: return 0
    return sorted(rows, key=last, reverse=True)
if __name__ == "__main__":
    t = time.time(); r = find(); print(round(time.time()-t, 1), "s"); [print(look(p)) for p in r]
