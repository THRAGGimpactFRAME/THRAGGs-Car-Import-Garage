"""report.py: what goes into a bug report, a crash report or a feedback text, and how private things are taken out of it. No window code (that is reportwin.py), nothing here goes online.
    launcher_crash(), game_crash()   did the launcher, or the game with our plugin in, end in a crash? Both only read
    facts(), text_of(), address()    the report as text, and the address of the page "new issue" with that text in it
    Cleaner().clean(text)            EVERYTHING that leaves this file as a report goes through it (test: tools/scratch-guide/cleantest.py)
The runner and the game folder are only read."""
import ctypes, datetime, hashlib, json, os, re, socket, struct, sys, time
from ctypes import wintypes
from pathlib import Path
from urllib.parse import quote
import steps
from version import VERSION
places = steps.places; ROOT, LOGS = steps.ROOT, steps.LOGS
PAGE = "https://github.com/THRAGGimpactFRAME/THRAGGs-Car-Import-Garage/issues/new"
LONG = 7800            # GitHub takes about 8000 letters of address; a longer report goes as a file
PROFILE = "7952987A"   # the folder of the game inside the data folder of LMB and Tequila
MINE = "modded_bodies"

# ---------- private things ----------
KEEP = r"(?:dll|exe|asi|rpf|zft|yft|ytd|py|log|ini|env|toml|glb|npz|cpp|hpp|rs|lang|tsv|pack|dmp)"      # file names that may stay, without their folder
SIMPLE = {"user", "users", "admin", "administrator", "owner", "public", "default", "guest", "home", "game", "games", "gamer", "player", "test", "pc", "desktop", "laptop", "windows", "car", "cars", "gta", "mod", "mods", "launcher", "plugin", "runner", "save", "data", "error", "true", "false", "none"}      # as a user name they say nothing, and taking them out of sentences makes those unreadable
SLASH = r"[\\/]+"
def _full_name():
    """the name that Windows shows for this user"""
    try:
        f = ctypes.WinDLL("secur32").GetUserNameExW; n = wintypes.DWORD(256); b = ctypes.create_unicode_buffer(256); return b.value if f(3, b, ctypes.byref(n)) else ""
    except (OSError, AttributeError): return ""
def _people():
    out = {os.environ.get("USERNAME", ""), Path.home().name, _full_name()}
    try: out.add(places._real("local").parents[1].name)
    except (OSError, IndexError, AttributeError): pass
    return {x.strip() for x in out if x and x.strip()}
def _machines():
    out = {os.environ.get("COMPUTERNAME", "")}
    try: out.add(socket.gethostname())
    except OSError: pass
    return {x.strip() for x in out if x and x.strip()}
def _save_names(root):
    """names of the player's saves and of the folders they are in: they can carry an account number"""
    out = set()
    try:
        d = places.data(root)
        for top in (d/"GameSave", d/PROFILE/"saves", d/PROFILE/"save-backups"):
            for base, dirs, files in os.walk(top):
                out |= set(dirs) | set(files)
                if len(out) > 400: break
    except (OSError, TypeError): pass
    return {x for x in out if len(x) >= 5}

class Cleaner:
    """takes names, folders, accounts, addresses and keys out of a text. people, machines, folders, saves: for the tests; missing = those of this PC"""
    def __init__(self, people=None, machines=None, folders=None, saves=None):
        lmb = places.lmb(); game = places.game(lmb) if lmb else None
        self.people = _people() if people is None else set(people); self.machines = _machines() if machines is None else set(machines); self.saves = (_save_names(lmb) if lmb else set()) if saves is None else set(saves)
        if folders is None:
            folders = [(lmb, "<runner>"), (game, "<game>"), (ROOT, "<launcher>")]
            if lmb: folders.append((self._data(lmb), "<data>"))
            try: folders += [(places._real("roaming"), "<appdata>"), (places._real("local"), "<appdata>"), (Path.home(), "<home>")]
            except (OSError, AttributeError): pass
        self.folders = sorted(((str(p), n) for p, n in folders if p and len(str(p)) > 3), key=lambda x: -len(x[0])); self.rules = self._rules()
    @staticmethod
    def _data(lmb):
        try: return places.data(lmb)
        except (OSError, TypeError): return None
    @staticmethod
    def _word(t): return r"(?<![A-Za-z0-9])"+re.escape(t)+r"(?![A-Za-z0-9])" if len(t) < 5 else re.escape(t)
    def _rules(self):
        R = []; add = lambda p, to, flags=re.I: R.append((re.compile(p, flags), to))
        # accounts and keys first: they may hold anything
        add(r"-----BEGIN [^-]*KEY-----.*?(?:-----END [^-]*KEY-----|\Z)", "<key>", re.I | re.S)
        add(r"\b(?:gh[pousr]_|github_pat_|sk-|pk-|xox[abprs]-|glpat-|hf_|AKIA|AIza|ya29\.)[A-Za-z0-9_\-./]{8,}", "<key>"); add(r"\beyJ[\w-]{6,}\.[\w-]{6,}(?:\.[\w-]*)?", "<key>"); add(r"\bXBL3\.0\s+x=\S+", "<key>")
        add(r"\b(authorization|proxy-authorization|set-cookie|cookie)\b([\"']?\s*[:=]\s*).*", r"\1\2<key>"); add(r"\b(Bearer|Basic)\s+[A-Za-z0-9._~+/=\-]{6,}", r"\1 <key>")
        add(r"(?<![A-Za-z])((?:[a-z]+[_\- ]?)?(?:token|password|passwd|passphrase|pwd|secret|api[_\- ]?key|client[_\- ]?id|session[_\- ]?id|access[_\- ]?key|license[_\- ]?key|ticket|credential)s?)([\"']?\s*(?:[:=]|\bis\b)\s*)(\"[^\"\r\n]*\"|'[^'\r\n]*'|[^\s,;]+)", r"\1\2<key>")
        add(r"(?<![A-Za-z])(gamer[_\- ]?tag|user[_\- ]?name|user[_\- ]?id|account(?:[_\- ]?(?:name|id))?|player[_\- ]?(?:name|id)|nick[_\- ]?name|display[_\- ]?name|login|log-?on|e-?mail|xuid|steam[_\- ]?id|discord(?:[_\- ]?(?:name|id|user))?|epic[_\- ]?id|host[_\- ]?name|computer[_\- ]?name|machine[_\- ]?name)([\"']?\s*[:=]\s*|\s+(?=[\"']))(\"[^\"\r\n]*\"|'[^'\r\n]*'|[^\r\n,;]+)", r"\1\2<name>")
        add(r"[A-Za-z0-9._%+\-]+(?:@|%40)[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)+", "<e-mail>")
        add(r"(\b[a-z][a-z0-9+.\-]*://)[^/\s@]+@", r"\1", re.I); add(r"(\bhttps?://[^\s?#\"'<>]+)[?#][^\s\"'<>]*", r"\1", re.I)
        # names of saves
        for s in sorted(self.saves, key=len, reverse=True): add(self._word(s), "<save>")
        add(r"((?:saves|GameSave|save-backups|savegames?)"+SLASH+r")[^\r\n\"'<>|:*?,;]+", r"\1<save>"); add(r"\b(save(?:d|game|[ _-]?(?:game|name|slot|file|title))?s?\b[^\"'\r\n]{0,24})(\"[^\"\r\n]*\"|'[^'\r\n]*')", r'\1"<save>"'); add(r"\b(save(?:d|game)?s?[ _-]?(?:name|title)\s*[:=]\s*)[^\r\n,;]+", r"\1<save>"); add(r"\bSGTA\w+|[^\s\\/:\"'<>|]+\.(?:sav|save)\b", "<save>")
        # folders: the known ones get a name, the others go
        before = r"(?:file:/+)?(?:\\\\\?\\|\\\?\?\\|\\\\\.\\|//\?/)?"
        for p, n in self.folders:
            parts = [x for x in re.split(r"[\\/]+", p) if x]; body = SLASH.join(re.escape(x).replace(r"\ ", r"(?:\ |%20)") for x in parts)
            if parts[0].endswith(":"): body = r"(?:"+re.escape(parts[0])+"|/"+re.escape(parts[0][0])+r")"+(SLASH+SLASH.join(re.escape(x).replace(r"\ ", r"(?:\ |%20)") for x in parts[1:]) if len(parts) > 1 else "")
            add(before+r"(?<![A-Za-z0-9])"+body+r"(?![A-Za-z0-9])", n)
        seg = r"[^\\/:*?\"<>|\r\n]"; own = r"(<home>|<appdata>)[\\/]+"; add(own+r"(?:"+seg+r"+[\\/]+)*("+seg+r"*?\."+KEEP+r")(?![A-Za-z0-9])", r"\1/…/\2"); add(own+r"(?!…)[^*?\"<>|\r\n,;)\]]+", r"\1/…")      # what else is in there is nobody's business
        top = before+r"(?:(?<![A-Za-z0-9])[A-Za-z]:[\\/]+|(?<!>)\\\\[A-Za-z0-9._$\-]+[\\/]+|\\Device\\[A-Za-z]+\d*\\|(?<![A-Za-z0-9.<>/:])/(?:[a-z]|mnt/[a-z]|home|Users|media|run/media)/)"
        add(top+r"(?:"+seg+r"+[\\/]+)*("+seg+r"*?\."+KEEP+r")(?![A-Za-z0-9])", r"<folder>/\1"); add(top+r"[^*?\"<>|\r\n,;)\]]*", "<folder>"); add(r"%5C|%2F(?=[^\s]*Users)", "/")
        add(r"(\bUsers"+SLASH+r")[^\\/\s\"'<>|:]+", r"\1<user>"); add(r"(%3A)?%5CUsers%5C[^%\s]+", "<folder>")
        # people, machines, numbers that belong to somebody
        for group, to in ((self.machines, "<pc>"), (self.people, "<user>")):
            for x in sorted(group, key=len, reverse=True):
                if x.lower() in SIMPLE or len(x) < 2: continue
                add(self._word(x), to)
                for y in re.split(r"[\s.]+", x) if re.search(r"[\s.]", x) else (): add(r"(?<![A-Za-z0-9])"+re.escape(y)+r"(?![A-Za-z0-9])", to) if len(y) > 3 and y.lower() not in SIMPLE else None
                if group is self.people and len(x) > 6: add(re.escape(re.sub(r"[\s.]", "", x)[:6])+r"~\d", to)          # the short name of the folder, MARIAL~1
        add(r"\b(?:DESKTOP|LAPTOP|WIN)-[A-Z0-9]{5,}\b", "<pc>"); add(r"\b[0-9A-F]{2}(?:[:-][0-9A-F]{2}){5}\b", "<address>"); add(r"\bS-1-5-21(?:-\d+)+", "<id>"); add(r"\b[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\b", "<id>")
        R.append((re.compile(r"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?::\d+)?(?![\d.])"), self._ip)); add(r"(?<![0-9a-f:])(?:[0-9a-f]{1,4}:){4,7}[0-9a-f]{0,4}(?![0-9a-f:])", "<address>")
        add(r"(?<![0-9A-Za-z.])\d{15,20}(?![0-9A-Za-z.])", "<id>"); R.append((re.compile(r"(?<![A-Za-z0-9_+=\-])[A-Za-z0-9_+=\-]{32,}"), self._token)); add(r"(?<![A-Za-z0-9+/])[A-Za-z0-9+/]{30,}={1,2}(?![A-Za-z0-9=])", "<key>"); return R
    @staticmethod
    def _ip(m):
        t = m[0].split(":")[0]; return m[0] if t in ("1.0.2.1", "127.0.0.1", "0.0.0.0") or any(int(x) > 255 for x in t.split(".")) else "<address>"
    @staticmethod
    def _token(m):
        """long and mixed = a key or a checksum; a long word or a line of ---- stays"""
        t = m[0]; return "<key>" if re.search(r"\d", t) and re.search(r"[A-Za-z]", t) or len(re.findall(r"[a-z][A-Z]|[A-Z][a-z]", t)) > 8 else t
    def clean(self, text):
        t = str(text).replace("\0", "")
        for rule, to in self.rules: t = rule.sub(to, t)
        return re.sub(r"(?:<folder>[\\/]*){2,}", "<folder>/", t)

# ---------- small readers ----------
def tail(f, lines=60, size=200_000):
    """the last lines of a file, each at most 300 letters; "" when it is not there"""
    try:
        with open(f, "rb") as h: h.seek(0, 2); n = h.tell(); h.seek(max(0, n-size)); d = h.read()
    except OSError: return ""
    t = d.decode("utf-16" if d[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8", "replace").splitlines(); t = t[1:] if n > size and len(t) > 1 else t
    return "\n".join(x[:300] for x in t[-lines:]).strip("\n")
def head(f, size=4000):
    try:
        with open(f, "rb") as h: return h.read(size).decode("utf-8", "replace")
    except OSError: return ""
def _when(t): return f"{datetime.datetime.fromtimestamp(t):%Y-%m-%d %H:%M}"
def spoken(when):
    """2027-01-01 21:05 -> 1 January, 21:05"""
    try: t = datetime.datetime.strptime(when[:16], "%Y-%m-%d %H:%M"); return f"{t.day} {t:%B}, {t:%H:%M}"
    except ValueError: return when
def _mtime(f):
    try: return os.stat(f).st_mtime
    except OSError: return 0
def _sum(f):
    try:
        with open(f, "rb") as h: return hashlib.file_digest(h, "sha256").hexdigest()[:12]
    except OSError: return ""

# ---------- the launcher's own crash ----------
MARK, END = "--- marks its end, version ", "--- closed"      # lines in launcher-crash.log, between the lines "--- started" that app.keep_errors writes
DEAD = re.compile(r"Windows fatal exception: (?!code 0x(?:8001010[0-9a-f]|406d1388|e06d7363))|Fatal Python error|Fatal error", re.I)
def crash_log(): return LOGS/"launcher-crash.log"
def _note(line):
    try:
        with open(crash_log(), "a", encoding="utf-8", errors="replace") as f: f.write(line+"\n")
    except OSError: pass
def begin(): _note(MARK+VERSION)
def closed(): _note(END)
def _boot():
    """when Windows was started"""
    try: f = ctypes.windll.kernel32.GetTickCount64; f.restype = ctypes.c_ulonglong; return time.time()-f()/1000
    except (OSError, AttributeError): return 0
def launcher_crash(running=True):
    """the start before this one: {"id", "when", "what", "trace"} when it ended in a crash, else None. running: the last "started" in the file is this launcher itself"""
    parts = re.split(r"^--- started ", tail(crash_log(), 4000, 300_000), flags=re.M)[1:]; parts = parts[:-1] if running else parts
    if not parts: return None
    p = parts[-1]; when = p[:19]; body = p[19:].strip()
    if END in body: return None
    dead = DEAD.search(body)
    if dead: return dict(id="launcher "+when, when=when[:16], what=body[dead.start():].splitlines()[0][:160], trace="\n".join(body[dead.start():].splitlines()[:80]))
    if MARK not in body: return None                 # a launcher from before this file: it never wrote how it ended
    try: began = datetime.datetime.strptime(when, "%Y-%m-%d %H:%M:%S").timestamp()
    except ValueError: return None
    return None if began < _boot() else dict(id="launcher "+when, when=when[:16], what="It ended without being closed, and left no trace.", trace=body[-4000:])      # not after a power cut or a restart of Windows

# ---------- the game's crash ----------
def crash_files(root):
    """where this runner writes a crash: LMB and Tequila one text file, CNF a minidump for each crash"""
    k = places.kind(root)
    if k == "other": d = Path(root); return [d/"logs", d/"bin/logs", d/"data"/PROFILE/"crashes.log"]      # a runner that nobody knows: the usual places
    if k == "cnf": return [Path(root)/"logs", places._real("local")/"cnf/logs"]
    return [places.data(root)/PROFILE/"crashes.log"]
def _from_text(f):
    """the last entry of crashes.log"""
    t = tail(f, 400, 120_000); parts = re.split(r"^(?=unix time \d+)", t, flags=re.M); p = next((x for x in reversed(parts) if x.startswith("unix time ")), "")
    m = re.match(r"unix time (\d+)", p)
    if not m: return None
    lines = p.splitlines(); what = next((l.strip() for l in lines[1:] if re.search(r"exception|panic|fatal|abort", l, re.I)), lines[1].strip() if len(lines) > 1 else "")
    return dict(time=int(m[1]), what=what, stack=[l.strip() for l in lines if re.match(r"\s*#\d+\s", l)][:40])      # the registers and pieces of memory in it stay here: they can hold anything
def _from_dump(f):
    """a minidump (.dmp), read by hand: the address of the crash and what the stack points to"""
    with open(f, "rb") as h:
        def at(p, form): h.seek(p); return struct.unpack(form, h.read(struct.calcsize(form)))
        sig, _, n, rva = at(0, "<4sIII")
        if sig != b"MDMP" or n > 200: return None
        streams = {}
        for i in range(n): kind, size, p = at(rva+12*i, "<III"); streams.setdefault(kind, (size, p))
        mods = []
        if 4 in streams:
            p = streams[4][1]; count = min(at(p, "<I")[0], 2000)
            for i in range(count):
                base, size, _, _, name = at(p+4+108*i, "<QIIII"); k = min(at(name, "<I")[0], 1000); h.seek(name+4); mods.append((base, size, re.split(r"[\\/]", h.read(k).decode("utf-16-le", "replace"))[-1]))
        def place(a): return next((f"{x}+{a-b:#x}" for b, s, x in mods if b <= a < b+s), "")
        if 6 not in streams: return dict(time=int(_mtime(f)), what="It closed by itself, the reason is not in the file.", stack=[])
        p = streams[6][1]; thread, _, code, _, _, address, k, _ = at(p, "<IIIIQQII"); info = at(p+40, "<2Q"); csize, crva = at(p+160, "<II")
        what = f"unhandled exception {code:#x} at {place(address) or hex(address)}"+(f" ({'write' if info[0] == 1 else 'execute' if info[0] == 8 else 'read'} {info[1]:#x})" if code == 0xC0000005 and k >= 2 else ""); stack = []
        if 3 in streams and csize >= 0x100:
            rsp, = at(crva+0x98, "<Q"); p = streams[3][1]
            for i in range(min(at(p, "<I")[0], 4000)):
                tid, _, _, _, _, start, size, mem = at(p+4+48*i, "<IIIIQQII")
                if tid != thread or not start <= rsp < start+size: continue
                h.seek(mem+rsp-start); d = h.read(min(size-(rsp-start), 32768)); stack = [x for (v,) in struct.iter_unpack("<Q", d[:len(d)//8*8]) for x in (place(v),) if x][:24]; break
        return dict(time=int(_mtime(f)), what=what, stack=[f"~{i}  {x}" for i, x in enumerate(stack)], loose=True)
def game_crash(root=None):
    """the newest crash of the chosen runner: {"id", "time", "when", "kind", "what", "stack", "ours", "log"}, or None. ours = our plugin stands in the list of calls"""
    root = root or places.lmb(); best = None
    if not root or not places.kind(root): return None
    for f in crash_files(root):
        try:
            if f.is_dir(): new = max(f.glob("*.dmp"), key=_mtime, default=None); c = _from_dump(new) if new else None
            else: c = _from_text(f)
        except (OSError, struct.error, UnicodeDecodeError): c = None
        if c and (not best or c["time"] > best["time"]): best = c
    if not best or not (places.plugins(root)/(MINE+".asi")).is_file(): return None      # without our plugin it is not ours to ask about
    k = places.kind(root); return dict(best, id=f"{k} {best['time']}", when=_when(best["time"]), kind=k, ours=any(x in " ".join(best["stack"])+best["what"] for x in (MINE, "car_host", "DWrite.dll")))
def worth(c, since): return bool(c) and c["time"] > since and time.time()-c["time"] < 3*86400      # older ones are not asked about: nobody knows any more what they did
def fresh(seen, since, running=True):
    """for the start of the window: (launcher crash or None, game crash or None) that nobody was asked about yet. seen: ids, since: when the launcher looked last"""
    a = launcher_crash(running); b = game_crash(); return a if a and a["id"] not in seen else None, b if worth(b, since) and b["id"] not in seen else None

# ---------- facts ----------
def _windows():
    v = sys.getwindowsversion(); more = ""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion") as k: more = f" {winreg.QueryValueEx(k, 'DisplayVersion')[0]}, build {v.build}.{winreg.QueryValueEx(k, 'UBR')[0]}"
    except OSError: more = f", build {v.build}"
    return f"Windows {11 if v.build >= 22000 else v.major}{more}"
def _cards():
    out = []
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}") as top:
            for i in range(20):
                try:
                    with winreg.OpenKey(top, f"{i:04d}") as k: name = winreg.QueryValueEx(k, "DriverDesc")[0]; ver = winreg.QueryValueEx(k, "DriverVersion")[0]
                except OSError: continue
                nv = re.sub(r"\D", "", ver)[-5:] if "NVIDIA" in name else ""; t = f"{name} (driver {nv[:3]+'.'+nv[3:] if nv else ver})"
                if t not in out: out.append(t)
    except OSError: pass
    return ", ".join(out) or "not known"
def _memory():
    class M(ctypes.Structure): _fields_ = [("n", wintypes.DWORD), ("load", wintypes.DWORD)]+[(x, ctypes.c_ulonglong) for x in ("all", "free", "page", "pagefree", "virt", "virtfree", "ext")]
    m = M(); m.n = ctypes.sizeof(M)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)): return "not known"
    return f"{m.all/(1 << 30):.0f} GB, {m.free/(1 << 30):.0f} GB free now"
def runner_of(root):
    """(name, version) of the chosen runner, out of its own files"""
    if not root: return "none chosen", ""
    root = Path(root); k = places.kind(root)
    try:
        import runnercheck
        v = runnercheck.version(root)
        if v or k == "other": return places.NAMES.get(k, root.name+" (added by hand)"), v
    except Exception: pass                           # then the short way
    if k == "lmb": s = _sum(root/"larp_runtime.dll"); return "LMB", next((v for h, v in places.GOOD.items() if s and h.startswith(s)), "") or f"not known ({s})"
    if k == "tequila": m = re.search(r"^##\s*\[?v?(\d[\w.\-]*)", head(root/"CHANGELOG.md"), re.M); return "Tequila", m[1] if m else "not known"
    if k == "cnf":
        new = max((root/"logs").glob("cnf-*.log"), key=_mtime, default=None); m = re.search(r"\bbuild ([0-9a-f]{6,})", head(new) if new else ""); return "CNF", f"build {m[1]}" if m else "not known"
    return "another program", ""
def _ours(root):
    """our plugin: which one, and is it the one of this launcher"""
    a = places.plugins(root)/(MINE+".asi") if root and places.kind(root) else None
    if not a or not a.is_file(): return "not in the runner"
    x, y = _sum(a), _sum(ROOT/"build/plugin-final/Release"/(MINE+".asi")); return f"{x}, {_when(_mtime(a))}"+("" if not y else ", the one of this launcher" if x == y else ", another one than this launcher has")
def facts(root=None):
    """[(name, value)]; a fifth of a second, because it reads the plugin and the runner"""
    root = root or places.lmb(); name, v = runner_of(root); return [("Launcher", VERSION), ("Runner", f"{name} {v}".strip()), ("Plugin", _ours(root)), ("System", _windows()), ("Graphics card", _cards()), ("Memory", _memory())]
def cars():
    """the names of our cars in the game"""
    import gamecars
    here = set(steps.installed()); out = []
    for d in sorted(steps.CARS.iterdir()) if steps.CARS.is_dir() else ():
        try: own = steps.load(d/"launcher.json") or {}; s = steps.load(d/"settings.json") or {}
        except (ValueError, OSError): continue
        model = (own or s).get("model")
        if model not in here: continue
        name = " ".join(x for x in (own.get("maker") or s.get("manufacturer", ""), own.get("name") or s.get("name") or d.name) if x and x != "Car"); h = gamecars.car((own.get("host") or {}).get("hash")) if own.get("host") else None
        out.append(name+(f" ({h['name']})" if h else ""))
    return out

# ---------- logs ----------
LOGNAMES = [("game", "The game and the plugin"), ("launcher", "The launcher"), ("build", "The last build of this car")]
def logs(which, car=None, root=None):
    """[(title, text)], not yet cleaned"""
    root = root or places.lmb(); out = []
    if "game" in which and root and places.kind(root):
        f = places.plugins(root)/(MINE+".log"); out.append((f"The plugin, last lines ({_when(_mtime(f))})" if f.is_file() else "The plugin", tail(f, 50)))
        for h in (root/"bin/car_host.log", root/"native/mods/car_host.log"):
            if h.is_file(): out.append((f"The start with the cars ({_when(_mtime(h))})", tail(h, 30)))
    if "launcher" in which:
        for n, t in (("launcher-error.log", "The launcher's last errors"), ("launcher-crash.log", "The launcher's crash file")):
            x = tail(LOGS/n, 40); x = "\n".join(l for l in x.splitlines() if l.strip() and not l.startswith("---")) if n == "launcher-crash.log" else x
            if x: out.append((f"{t} ({_when(_mtime(LOGS/n))})", x))
    if "build" in which and car:
        fs = [f for f in (LOGS/f"{p}-{Path(car).name}.log" for p in "cin") if f.is_file()]
        if fs: f = max(fs, key=_mtime); out.append((f"The last build of this car ({_when(_mtime(f))})", tail(f, 50)))
        t = LOGS/"tolmb.log"
        if t.is_file(): out.append((f"Copying into the game ({_when(_mtime(t))})", tail(t, 15)))
    return [(a, b) for a, b in out if b]

# ---------- the text ----------
def _code(t): return "```text\n"+t.replace("```", "'''")+"\n```"
def text_of(kind, answers, facts=(), crash=None, logs=(), cars=(), cleaner=None):
    """the whole report, cleaned. kind: "bug" | "crash" | "idea". answers: [(heading, what the user wrote)]. crash: from launcher_crash() or game_crash()"""
    out = [f"### {h}\n{t.strip() or '(not filled in)'}" for h, t in answers if t.strip() or kind != "idea"]
    if crash:
        s = crash.get("stack"); lines = [f"{crash['when']}"]+([] if (crash.get("trace") or "").startswith(crash["what"]) else [crash["what"]])+(["", "Places on the stack (the order is not sure):" if crash.get("loose") else "Calls, the last one first:", *s] if s else [])+(["", crash["trace"]] if crash.get("trace") else [])
        out.append(f"### The crash {'of the game' if crash.get('kind') else 'of the launcher'}\n{_code(chr(10).join(lines))}"+(f"\nOur plugin is {'' if crash['ours'] else 'not '}in this list." if crash.get("kind") else ""))
    if facts: out.append("### Versions\n"+"\n".join(f"- {a}: {b}" for a, b in facts))
    if cars: out.append(f"### My cars in the game ({len(cars)})\n"+", ".join(cars))
    for t, x in logs: out.append(f"<details><summary>{t}</summary>\n\n{_code(x)}\n</details>")
    return (cleaner or Cleaner()).clean("\n\n".join(out)).strip()+"\n"

def address(title, text):
    """(address, everything is in it?). When the text is too long for an address, its logs stay out and a line says that a file comes with it"""
    link = lambda b: f"{PAGE}?title={quote(title, safe='')}&body={quote(b, safe='')}"; u = link(text)
    if len(u) <= LONG: return u, True
    note = "\n\n**The whole report is in the file that I drop here:**\n\n"; short = re.sub(r"\n*<details>.*?</details>", "", text, flags=re.S).strip()
    if len(link(short+note)) > LONG:
        lo, hi = 0, len(short)
        while lo < hi: m = (lo+hi+1)//2; lo, hi = (m, hi) if len(link(short[:m]+"…"+note)) <= LONG else (lo, m-1)
        short = short[:lo]+"…"; short += "\n```" if short.count("```") % 2 and len(link(short+"\n```"+note)) <= LONG+20 else ""
    return link(short+note), False
def save(title, text, folder=None):
    """the report as a file; -> its path"""
    d = Path(folder) if folder else LOGS/"reports"; d.mkdir(parents=True, exist_ok=True); f = d/f"report-{datetime.datetime.now():%Y-%m-%d-%H%M%S}.txt"; f.write_text(f"{title}\n\n{text}", encoding="utf-8"); return f
