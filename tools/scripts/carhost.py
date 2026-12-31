"""carhost.py: the place where Vehicle Forge gathers the cars, for a PC that never had the old test larp.exe.
Vehicle Forge ties that place to one exact larp.exe and to a whole copy of the game's start archive (4.5 GB). The launcher starts no game from there: the cars go into the user's LMB,
whose version tolmb.py checks. So a place made here ("carsOnly" in runner.json) has no larp.exe, and its start archive holds only the part the cars change (9 MB; the rest is a hole that takes no room).
Places made the old way are left as they are and work as before. Used by forge.py (use, mend), firstrun.py (make) and tolmb.py (HOLDS)."""
import ctypes, hashlib, json, os, shutil, zlib
from pathlib import Path
HOLDS = "start part"      # multi-host.json, "archiveHolds": the archive is not a whole copy

def _dict(f):
    d = json.loads(Path(f).read_text(encoding="utf-8")); return d if isinstance(d, dict) else {}
def ours(base):
    try: return bool(_dict(base/"runner.json").get("carsOnly"))
    except (OSError, ValueError): return False

def look(key, display=False):
    """instead of runners.inspect for a place made here: the same answers, without a larp.exe"""
    from vehicle_runtime import runners as R
    base = R.directory(key); error, game = "", "unconfigured"
    try:
        cfg = R.load(base/"multi-host.json"); whole = Path(R.environment(R.HOME)["archive"]).resolve(); root = Path(cfg["root"]).resolve(strict=True); title = Path(cfg["arguments"][1]).resolve(strict=True)
        game = R.BUILD if R.digest(title) == R.TITLE else "unknown"; R.isolated_archive(cfg["privateArchive"], whole)
        if game != R.BUILD: error = "Unknown game executable"
        elif title.parent != whole.parent or Path(cfg["sharedGameSource"]).resolve() != whole.parent: error = "The place for the cars belongs to another game folder"
        elif root != base.parent/"session" or cfg["provider"] != R.PROVIDER or (root/cfg["provider"]).resolve() != root/cfg["provider"]: error = "Unsafe provider directory"
        elif Path(cfg["privateArchive"]).resolve() != R.HOME/"GameEnvironments"/(key+"-overlay")/"packs.rpf" or R.archive_in_use(Path(cfg["privateArchive"]), key): error = "The start archive is in a wrong place"
    except (OSError, ValueError, KeyError, TypeError, IndexError) as e:
        if not display: raise
        error = str(e) or "The place for the cars is damaged"
    return dict(name="Cars only", abi=1, game=game, path="", missing=[], error=error, profile_id=None, startup_archive_overlay=True, recognized=True, pairing_status="verified", dependency_status="no-profile", runtime_missing=[], runtime_recovery="",
                sha256="", version="cars only", capabilities=["package-v1", "startup-v1"], packages=[1], limitations="No game can be started from here", runtime="", vise="")
def use():
    """from now on runners.inspect knows both kinds"""
    from vehicle_runtime import runners as R
    if getattr(R.inspect, "carhost", False): return
    old = R.inspect
    def inspect(key, *, display=False): return look(key, display) if key != R.REFERENCE and ours(R.directory(key)) else old(key, display=display)
    inspect.carhost = True; R.inspect = inspect

def part(f):
    """(what the start part of this archive holds as sha256 or None when it is damaged, its bytes)"""
    from metadata_control import ENTRY, STORED
    with open(f, "rb") as s: s.seek(ENTRY); raw = s.read(STORED)
    try: d = zlib.decompressobj(); body = d.decompress(raw); return (hashlib.sha256(body).hexdigest() if d.eof else None), raw
    except zlib.error: return None, raw
def put_part(f, raw):
    from metadata_control import ENTRY
    with open(f, "r+b") as s: s.seek(ENTRY); s.write(raw); s.flush(); os.fsync(s.fileno())

def make(source, target):
    """a file as long as source, with only its start part in it"""
    from metadata_append import BASE_SHA
    sha, raw = part(source)
    if sha != BASE_SHA: raise ValueError("The file packs.rpf of this game is not the one of version 1.0.2.1.")
    with open(target, "xb") as s:
        import msvcrt
        k = ctypes.WinDLL("kernel32", use_last_error=True); k.DeviceIoControl.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p, ctypes.c_void_p]; n = ctypes.c_uint32()
        if not k.DeviceIoControl(msvcrt.get_osfhandle(s.fileno()), 0x900C4, None, 0, None, 0, ctypes.byref(n), None) and shutil.disk_usage(Path(target).parent).free < source.stat().st_size+(1 << 30):      # FSCTL_SET_SPARSE; a disk that knows no holes (exFAT) needs the whole room
            raise OSError(28, "No space left on device")
        s.seek(source.stat().st_size-1); s.write(b"\0")       # not truncate(): Python fills the whole file with zeros then
    put_part(target, raw)

def mend(key):
    """after a power cut in the middle of "stage" the start part and the note about it differ, and Vehicle Forge refuses for ever. Then: the game's own part again; stage puts all cars in anew"""
    from vehicle_runtime import runners as R
    from metadata_append import BASE_SHA
    f = R.directory(key)/"multi-host.json"; cfg = R.load(f); private = Path(cfg["privateArchive"])
    if part(private)[0] == cfg["lastBody"]: return False
    whole = Path(R.environment(R.HOME)["archive"]); R.isolated_archive(private, whole); sha, raw = part(whole)
    if sha != BASE_SHA: raise ValueError("The file packs.rpf of this game is not the one of version 1.0.2.1.")
    put_part(private, raw); R.save(f, dict(cfg, lastBody=BASE_SHA)); return True
