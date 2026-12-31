"""arrivals.py: notices a car file that the user has just downloaded in the browser. It only looks at the names in the download folder of this PC, only after a click on
"Get cars from LibertyCity" and until "Stop waiting". It never goes online: LibertyCity's rules (5.6) don't allow programs that open pages or download files there without a person doing it"""
import os, time
from pathlib import Path
from urllib.parse import urlsplit
KINDS = {".zip", ".rar", ".7z", ".rpf", ".yft"}
HALF = (".crdownload", ".part", ".partial", ".opdownload", ".download")
SITE = "libertycity.net"
HOURS = 1            # so long without a new file, then the waiting ends by itself

def from_site(path):
    """True = Windows' own note at the file says that it came from LibertyCity. Private windows leave the note empty"""
    try:
        with open(f"{path}:Zone.Identifier", encoding="utf-8", errors="replace") as f: lines = f.read(8000).splitlines()
    except OSError: return False
    for l in lines:
        k, _, v = l.partition("=")
        if k.strip().lower() in ("hosturl", "referrerurl"):
            try: h = (urlsplit(v.strip()).hostname or "").lower()
            except ValueError: continue
            if h == SITE or h.endswith("."+SITE): return True
    return False

class Arrivals:
    def __init__(self, folder):
        self.folder = Path(folder); self.old = self.names(); self.seen = {}; self.till = time.monotonic()+HOURS*3600
    def names(self):
        out = {}
        try:
            with os.scandir(self.folder) as d:
                for e in d:
                    try:
                        if e.is_file(): s = e.stat(); out[e.name] = (s.st_size, s.st_mtime_ns)
                    except OSError: pass
        except OSError: pass
        return out
    def over(self): return time.monotonic() > self.till
    def look(self):
        """the files that are complete since the last look: [(path, "car" | "maybe" | "installer")]. car = from LibertyCity, maybe = from anywhere else"""
        now = self.names(); out = []; low = {n.lower() for n in now}
        for n, s in now.items():
            kind = Path(n).suffix.lower()
            if self.old.get(n) == s or kind not in KINDS and kind != ".exe": continue
            if s[0] == 0 or any(n.lower()+h in low for h in HALF): self.seen.pop(n, None); continue
            if self.seen.get(n) != s: self.seen[n] = s; continue          # the size has to stand still for one look
            p = self.folder/n
            try: open(p, "rb").close()
            except OSError: continue
            self.old[n] = s; self.seen.pop(n, None); ours = from_site(p)
            if kind == ".exe": out += [(p, "installer")] if ours else []
            else: out.append((p, "car" if ours else "maybe"))
        if out: self.till = time.monotonic()+HOURS*3600
        return out
