"""runnercheck.py: does the car mod work with this version of LMB, Tequila, CNF or an added runner? No window code. It only reads files of the runner and of the game, and never starts anything.

assess(folder) -> {"state", "head", "why", "rows", "name", "again"}
  tested   green   the checksum of the runner's main file stands in runner-tested.json (really played), and nothing on this PC is missing
  worked   blue    not in that table, but a game start on this PC with exactly these files brought all cars in (read from our start-up part's log)
  checked  blue    unknown version, and every check of the files went well
  unsure   yellow  something could not be checked, looks different, or the last start went wrong: "why" says what
  no       red     something the cars need is surely missing
What a runner changes only while the game runs cannot be seen in its files: that is why "checked" never says "fully compatible".
runner-state.json (beside setup.json) keeps the checksums from the last look, so that an update is noticed and an old log never counts for a new version."""
import datetime, functools, hashlib, json, os, re, struct, time
from pathlib import Path
import runners, places      # runners first: it knows where places.py is
import tolmb

HERE = Path(__file__).resolve().parent
TITLE = "game_scarlett_master.exe"
VFS, CORE, PLUGIN = "plugins/vise-vfs.asi", "vise_core.dll", "plugins/modded_bodies.asi"
MOUNT, NOTIFY = "vise_vfs_private_mount_1021", "vise_core_notify_phase2_v1"      # what our start-up part / our own engines call in VISE
COLORS = {"tested": "#8fce98", "worked": "#9cc4e4", "checked": "#9cc4e4", "unsure": "#ffa15c", "no": "#ff8a7c"}


# ---------- reading programs ----------
class Exe:
    """the few things we need from a Windows program file, read at their places; the file is never loaded or run"""
    def __init__(self, path):
        with open(path, "rb") as f: h = f.read(0x1000)
        try:
            if h[:2] != b"MZ": raise ValueError
            e = struct.unpack_from("<I", h, 0x3c)[0]
            if h[e:e+4] != b"PE\0\0" or struct.unpack_from("<H", h, e+24)[0] != 0x20b: raise ValueError
            n, o = struct.unpack_from("<H", h, e+6)[0], struct.unpack_from("<H", h, e+20)[0]; self.stamp = struct.unpack_from("<I", h, e+8)[0]
            self.parts = [struct.unpack_from("<IIII", h, e+24+o+40*i+8) for i in range(n)]      # size, address, bytes in the file, place in the file
            self.dirs = [struct.unpack_from("<I", h, e+24+112+8*i)[0] for i in range(2)]      # exports, imports
        except (ValueError, struct.error): raise ValueError(f"{Path(path).name} is not a 64-bit Windows program") from None
        self.path = path
    def read(self, at, n):
        for _, va, size, raw in self.parts:
            if va <= at < va+size:
                with open(self.path, "rb") as f: f.seek(raw+at-va); return f.read(min(n, va+size-at))
        return b""
    def _name(self, at): return self.read(at, 200).split(b"\0")[0].decode("latin1")
    def exports(self):
        d = self.dirs[0]; x = self.read(d, 40) if d else b""
        if len(x) < 40: return set()
        n, a = struct.unpack_from("<I", x, 24)[0], struct.unpack_from("<I", x, 32)[0]; t = self.read(a, 4*min(n, 20000))
        return {self._name(struct.unpack_from("<I", t, 4*i)[0]) for i in range(len(t)//4)}
    def imports(self):
        """{dll in small letters: [names, "#number"]}"""
        d, out = self.dirs[1], {}
        for _ in range(400):
            x = self.read(d, 20) if d else b""
            if len(x) < 20 or not struct.unpack_from("<I", x, 12)[0]: break
            t = struct.unpack_from("<I", x, 0)[0] or struct.unpack_from("<I", x, 16)[0]; names = out.setdefault(self._name(struct.unpack_from("<I", x, 12)[0]).lower(), [])
            for k in range(5000):
                v = self.read(t+8*k, 8)
                if len(v) < 8 or v == bytes(8): break
                v = struct.unpack("<Q", v)[0]; names.append(f"#{v & 0xffff}" if v >> 63 else self._name(v+2))
            d += 20
        return out

@functools.lru_cache(64)
def _sum(path, size, when, made):
    with open(path, "rb") as s: return hashlib.file_digest(s, "sha256").hexdigest()
def checksum(f):
    try: s = os.stat(f); return _sum(str(f), s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    except OSError: return ""
def _json(f):
    try: d = json.loads(Path(f).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError): return {}
    return d if isinstance(d, dict) else {}
def sites(): return _json(HERE/"runner-sites.json")
def tested(): return _json(HERE/"runner-tested.json")


# ---------- what this runner is ----------
def main_files(root):
    """the files that change with every version of the runner"""
    root, k = Path(root), places.kind(root)
    return [root/r for r in {"lmb": ["larp_runtime.dll"], "tequila": ["native/tequila_native.dll"], "cnf": ["bin/cnf.exe"]}.get(k) or (places.other(root) or {}).get("main") or []]
def image(root):
    """the runner's own copy of the game program; None: it reads the one in the game folder"""
    root, k = Path(root), places.kind(root); r = {"lmb": "larp.exe", "tequila": "native/tequila.exe"}.get(k) or (places.other(root) or {}).get("image") if k != "cnf" else None
    return root/r if r else None
def inside(root): return places.bodies(root).parent
def version(root):
    """the version as the runner's files say it, "" = they don't"""
    root, k = Path(root), places.kind(root)
    try:
        if k == "lmb": return str(_json(root/"release-manifest.json").get("version") or places.GOOD.get(checksum(root/"larp_runtime.dll"), ""))
        if k == "tequila": m = re.search(rb"TEQUILA v(\d[\w.\-]{2,24}) \xc2\xb7", (root/"native/tequila_native.dll").read_bytes()); return m[1].decode() if m else ""
        if k == "cnf": m = set(re.findall(rb"\0([0-9a-f]{10})\0", (root/"bin/cnf.exe").read_bytes())); return "build "+m.pop().decode() if len(m) == 1 else ""
    except OSError: pass
    return ""
def called(root):
    k, v = places.kind(root), version(root)
    return Path(root).name if k == "other" else f"{places.NAMES[k]} {v}".strip() if v else f"this {places.NAMES[k]}"


# ---------- the checks ----------
def _vise(root, add, host):
    """VISE is there, and has what our parts ask it for. True = its car part is one that was seen working"""
    d = inside(root)
    if not (d/CORE).is_file() or not (d/VFS).is_file(): add("no", "VISE is missing. The cars need it: install it for this runner first."); return False
    note = _json(d/"vise-bundle.json"); name = f"VISE {note['version']}" if note.get("version") else "VISE"; good = True
    try:
        if MOUNT not in Exe(d/VFS).exports() if host else NOTIFY not in Exe(d/CORE).exports(): add("no", f"This {name} can't bring cars in at the start. Install VISE 1.2.2 or newer."); good = False
    except (OSError, ValueError): add("unsure", "The files of VISE can't be read."); good = False
    if not any((d/"profiles").glob("*.json")): add("no", "VISE has no list of games here (folder \"profiles\"). Install VISE again."); good = False
    if note.get("target_build") not in (None, "1.0.2.1"): add("no", f"This {name} is made for another version of GTA 6 ({note['target_build']})."); good = False
    m = re.fullmatch(r"(\d+)\.(\d+)", str(note.get("abi") or ""))
    if m and (int(m[1]) != 1 or int(m[2]) < 1): add("no", f"This {name} can't load our plugin: it speaks another plugin version ({m[0]})."); good = False
    known = checksum(d/VFS) in (tested().get("vise") or {}).get("parts", [])
    if good: add("ok", f"{name} has what the cars need"+(", and we have seen its car part work." if known else "."))
    return known

def _same_game(game, S):
    try: return (game/TITLE).stat().st_size == S["size"] and Exe(game/TITLE).stamp == S["stamp"]
    except (OSError, ValueError): return False
def _jump(b): return b[:1] == b"\xe9" or b[:2] == b"\xff\x25" or (b[:1] in (b"\x48", b"\x49") and len(b) > 1 and b[1] & 0xf8 == 0xb8)

def _places(root, add, host):
    """the places in the game that the cars and the plugin use: in the runner's own copy of the game program when it has one"""
    S, game, own = sites(), places.game(root), image(root)
    if not S.get("need"): return add("unsure", "A file of the launcher is missing (runner-sites.json). Get the launcher again.")
    if not game or not (game/TITLE).is_file(): return add("unsure", "GTA 6 was not found, so its version could not be checked.")
    if not _same_game(game, S): return add("no", "It plays another version of GTA 6. The cars are made for 1.0.2.1.")
    add("ok", "It plays GTA 6 1.0.2.1.")
    try:
        mine = Exe(own) if own and own.is_file() else None; now, stock = mine or Exe(game/TITLE), Exe(game/TITLE); same = lambda p, want: now.read(int(p, 16), len(want)//2).hex() == want
        if mine and mine.stamp != S["stamp"]: return add("unsure", "Its copy of the game program looks different from the ones we know.")
        bad = [p for p, b in S["need"].items() if not same(p, b)]; lock = [p for p, b in S["lock"].items() if not same(p, b) and not _jump(now.read(int(p, 16), 8))]; odd = [p for p, b in S["mount"].items() if not same(p, b)]+lock
        if bad and host: add("no", f"This version changed the game where the cars start ({len(bad)} of {len(S['need'])} places).")
        elif bad or odd: add("unsure", f"This version changed the game in {len(bad+odd)} places that the cars use.")
        else: add("ok", f"All {len(S['need'])+len(S['mount'])+len(S['lock'])} places in the game that the cars need are as they should be.")
        if mine:
            off = [p for p in S["plugin"] if (a := now.read(int(p, 16), 8)) != stock.read(int(p, 16), 8) and not (p in S["hooked"] and _jump(a))]
            add("unsure", f"This version changed the game in {len(off)} of {len(S['plugin'])} places that our mod shop pages use: some of them may stay off.") if off else add("ok", f"All {len(S['plugin'])} places that our mod shop pages use are as they should be.")
        elif own: add("info", "It makes its own copy of the game program at the first start. Then there is more to check.")
    except (OSError, ValueError, KeyError): add("unsure", "The game program can't be read.")

def _loader(root, add):
    """will the runner load car_host.dll at all, and does it leave our places alone?"""
    k, root, S = places.kind(root), Path(root), sites(); name = called(root); host = runners.host_file(root)
    try:
        if host.name.lower() == "dwrite.dll":
            exe = root/"bin/cnf.exe" if k == "cnf" else root/places.other(root)["program"]; asks = next((v for n, v in Exe(exe).imports().items() if n == "dwrite.dll"), None)
            if asks is None: return add("no", f"{name} no longer loads our start-up part (DWrite.dll).")
            if set(asks) != {"DWriteCreateFactory"}: return add("no", f"{name} needs more from DWrite.dll than our start-up part has: it would not start with it.")
            add("ok", "It loads our start-up part (DWrite.dll) before the game.")
            if k == "other": add("unsure", "Nobody has tried the cars in this program yet. Its files look right, but only the game can show it.")
        elif k == "tequila":
            data = main_files(root)[0].read_bytes()
            add("ok", "It loads mods from the folder that our start-up part goes into.") if b"mods: folders read" in data else add("unsure", f"{name} may load mods in another way than the versions we know.")
            for d in (root/"mods", root/"native/mods"):
                if (d/"all-off.txt").is_file(): add("here", "Mods are switched off in Tequila. Switch them on there, or the cars stay out.")
        else: add("unsure", "Nobody has tried the cars in this LMB yet. They go in through its mods folder here, not as in LMB 0.9.1." if k == "lmb" else "Nobody has tried the cars in this program yet. Its mods folder is our best guess.")
        want = [int(p, 16) for p in S.get("need", {})]; named = 0
        for f in main_files(root): b = f.read_bytes(); named += sum(struct.pack("<I", p) in b for p in want if p not in (0x56a1ecc,))
        if named: add("unsure", f"{name} seems to change the game in {named} of the places that the cars use.")
        elif main_files(root): add("ok", "Its program names none of our places in the game.")
    except (OSError, ValueError, KeyError, TypeError): add("unsure", "The files of this runner can't be read.")

def check(root):
    """(rows, VISE seen working): rows = [(kind, sentence)]: ok, info, unsure, no = about the version; here = about the settings on this PC (counts for a tested version too)"""
    rows = []; add = lambda k, t: rows.append((k, t)); host = bool(runners.host_file(root)); known = _vise(root, add, host); _places(root, add, host)
    if host:
        _loader(root, add)
        if not runners.HOSTDLL.is_file(): add("no", "A file of the launcher is missing (car_host.dll). Get the launcher again.")
    elif places.kind(root) == "tequila": add("info", "This Tequila has an engine made for the cars: it brings them in itself.")
    return rows, known


# ---------- the last game start ----------
def _began(text):
    """when the log of a runner begins (it writes world time)"""
    m = re.search(r"^(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)\.?\d*Z", text, re.M)
    return datetime.datetime.fromisoformat(m[1]+"+00:00").timestamp() if m else None
def last_run(root):
    """{"at": seconds, "ok": True or False, "why"} out of the log of the last start, None = no log, or the game was closed too early to say"""
    host = runners.host_file(root)
    try:
        if host:
            t = (host.with_name("car_host.log")).read_text(encoding="utf-8", errors="replace"); m = re.search(r"car_host built .*?; (\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)", t)
            if not m: return None
            at = datetime.datetime.fromisoformat(m[1]).timestamp(); steps = re.findall(r"\] ([1-6]) [\w. ]+?\s{2,}(.+)$", t.rpartition("---- the six steps")[2], re.M) if "---- the six steps" in t else []
            if len(steps) == 6: bad = [x.strip() for _, x in steps if not x.startswith("OK")]; return dict(at=at, ok=not bad, why=re.sub(r"^NOT (DONE|SEEN)[:.]? *", "", bad[0]) if bad else "")
            m = re.search(r"\] (.+): nothing is done", t); return dict(at=at, ok=False, why=m[1]) if m else None
        if places.kind(root) == "lmb":
            f = Path(root)/"logs/play.log.err"; t = f.read_text(encoding="utf-8", errors="replace"); at, m = _began(t), re.findall(r"VISE_EARLY_FRAGMENTS complete=(\d)", t)
            return dict(at=at, ok=m[-1] == "1", why="" if m[-1] == "1" else "VISE did not take all car files") if at and m else None
    except (OSError, ValueError): pass
    return None
def shop_ran(root, since):
    """our plugin's own words after the last start: its shop pages are in"""
    f = places.plugins(root)/"modded_bodies.log"
    try: return f.stat().st_mtime >= since and "shop pages: ready" in f.read_text(encoding="utf-8", errors="replace").rpartition(" cars in the list")[2]
    except OSError: return False


# ---------- what we remember ----------
def _file(): return places.FILE.with_name("runner-state.json")
def _keep(root, **kw):
    if os.environ.get("RCB_LMB") and places.FILE == places.ROOT/"setup.json": return      # a test with another runner: the user's own notes stay as they are
    d = _json(_file()); k = places._mark(root); d[k] = {**(d.get(k) or {}), **kw}; f = _file(); t = f.with_name(f"runner-state.{os.getpid()}.new")
    try: t.write_text(json.dumps(d, indent=1), encoding="utf-8"); os.replace(t, f)
    except OSError: pass      # only a memory: the check itself works without it
def fingerprint(root):
    root = Path(root); d = inside(root); host = runners.host_file(root)
    return {"runner": [checksum(f) for f in main_files(root)], "vise": [checksum(d/CORE), checksum(d/VFS)], "ours": [checksum(host) if host else "", checksum(d/PLUGIN)]}
def installed(root):
    """called after our files went in: from now on an update of the runner can be noticed"""
    now = fingerprint(root); _keep(root, print=now, since=time.time(), installed=now)
def taken_out(root): _keep(root, installed=None)
def _gone(root):
    """our files that should be there and are not"""
    d = inside(root); host = runners.host_file(root); want = [d/PLUGIN, d/"car-bodies/startup.env", *([host] if host else [])]
    if places.kind(root) == "lmb" and not host: want.append(d/"car-bodies/larp_runtime.dll")
    return [f.name for f in want if not f.is_file()]
def day(at): d = datetime.datetime.fromtimestamp(at); return f"{d.day} {d:%B %Y}"


# ---------- the answer ----------
def assess(root):
    root = Path(root); k = places.kind(root)
    if not k: return dict(state="no", head="Nothing to play with in this folder", why="There is no LMB, Tequila or CNF in it.", rows=[], name="", again="")
    now = fingerprint(root); was = _json(_file()).get(places._mark(root)) or {}; rows, vise = check(root); name = called(root); entry = next((r for r in tested().get("runners", []) if r.get("kind") == k and now["runner"] and [*(r.get("main") or {}).values()] == now["runner"]), None)
    if entry: name = entry["name"]
    updated = bool(was.get("installed")) and was["installed"]["runner"] != now["runner"]
    if was.get("print") != now: _keep(root, print=now, since=time.time(), worked=None, failed=None); was = {**was, "since": time.time(), "worked": None, "failed": None}
    run = last_run(root); worked, failed = was.get("worked"), was.get("failed")
    if run and run["at"] > was["since"]:      # a start with exactly these files
        worked, failed = (run["at"], None) if run["ok"] else (worked, run["why"])
        if (worked, failed) != (was.get("worked"), was.get("failed")): _keep(root, worked=worked, failed=failed)
    first = lambda *kinds: next((t for x, t in rows if x in kinds), ""); seen = f"It also worked on this PC on {day(worked)}." if worked else ""
    if first("no"): state, head, why = "no", f"Will not work with {name}", first("no")
    elif failed: state, head, why = "unsure", f"Not sure about {name}", f"The last start did not bring the cars in: {failed[0].lower()+failed[1:] if failed[:4] != 'VISE' else failed}".rstrip(".")+"."
    elif first("here"): state, head, why = "unsure", f"Not sure about {name}", first("here")
    elif entry and vise: state, head, why = "tested", f"Fully compatible, tested with {name}", seen
    elif worked: state, head, why = "worked", f"Worked on this PC on {day(worked)} with {name}", ("The cars and our mod shop pages were in the game." if shop_ran(root, worked) else "The cars were in the game.")+" Not tested by us yet."
    elif first("unsure"): state, head, why = "unsure", f"Not sure about {name}", first("unsure")
    else: state, head, why = "checked", f"Should work with {name}: checked just now, not tested by us yet", "The runner is tested, but your VISE is another version." if entry else "Its files have everything the cars need. What it changes while the game runs shows only in the game."
    gone = _gone(root) if was.get("installed") or (places.bodies(root)/"installed.json").is_file() else []
    again = "The car mod is not complete in it any more"+(", the update took something out" if updated else "")+". Put your cars in again." if gone else f"{places.NAMES[k] if k != 'other' else name} was updated after your cars went in. This check is for the new version." if updated else ""
    return dict(state=state, head=head, why=why, rows=rows, name=name, again=again, put=bool(gone))

def stop(root):
    """"" = an install may go on, else the sentence that stops it: our start-up part must never keep a runner from starting"""
    return next((t for k, t in check(root)[0] if k == "no"), "")

if __name__ == "__main__":
    import sys
    r = assess(sys.argv[1]); print(r["state"].upper(), "|", r["head"], "|", r["why"], "|", r["again"]); [print("  ", *x) for x in r["rows"]]
