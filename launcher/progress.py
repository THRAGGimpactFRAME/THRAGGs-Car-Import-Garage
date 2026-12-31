"""progress.py: how far a long step is, how long it still takes, and stopping it before anything goes into the game.
steps.PROGRESS = (share 0..1, text) is used when a step tells it; else the times of the last run of the same kind."""
import ctypes, os, re, shutil, sys, time
from ctypes import wintypes
from pathlib import Path
import steps
FILE = steps.LOGS/"launcher-times.json"


class Stopped(Exception): pass


def spoken(seconds):
    """a time in words"""
    if seconds < 8: return "a few seconds"
    if seconds < 55: return f"about {round(seconds/10)*10 or 10} seconds"
    m = round(seconds/60); return "about 1 minute" if m <= 1 else f"about {m} minutes"
WORDS = (("Native build", "Building the game files"), ("Project validation", "Building the game files"), ("Source geometry", "Building the game files"), ("High LOD", "Building the car as you see it up close"), ("Medium LOD", "Building the car as you see it from further away"), ("Base LOD", "Building the car as you see it from far away"), ("Metadata", "Finishing the game files"), ("Package", "Finishing the game files"), ("Native Compatibility", "Checking the game files"), ("Start files", "Preparing the game's start files"), ("Copying into your LMB", "Copying the car into the game"))
def words(text): return next((w for k, w in WORDS if text.startswith(k)), text)      # what the build tools call their steps, in plain words
def plain(text): return re.sub(r"\s*\(about[^)]*\)", "", str(text)).strip().rstrip(".…")


class Meter:
    """tell(text) for each step; now() -> (share 0..1 or None, text, seconds left or None)"""
    def __init__(self, kind):
        self.kind, self.t0, self.rows, self.was = kind, time.monotonic(), [], getattr(steps, "PROGRESS", None); self.text, self.top = "", 0.
        try: self.old = (steps.load(FILE, {}) or {}).get(kind)
        except (ValueError, OSError): self.old = None
    def tell(self, text): self.text = plain(text); self.rows.append([self.text, round(time.monotonic()-self.t0, 1)])
    def now(self):
        t = time.monotonic()-self.t0; p = getattr(steps, "PROGRESS", None); left = share = None
        if isinstance(p, (tuple, list)) and len(p) == 2 and p != self.was and p[0] is not None:
            share = min(max(float(p[0]), 0.), 1.); self.text = plain(p[1]) or self.text; total = self.old["all"] if self.old else None
            left = max(t/share*(1-share) if share > .08 and t > 5 else (total or 0)*(1-share), 0) if share > .08 or total else None
        elif self.old and self.old["all"] > 0:
            total, rows = self.old["all"], self.old["steps"]; i = next((i for i in range(len(rows)-1, -1, -1) if rows[i][0] == self.text), None)
            if i is None: i = min(max(len(self.rows)-1, 0), len(rows)-1) if rows else None
            if i is not None:
                a, b = rows[i][1], rows[i+1][1] if i+1 < len(rows) else total; into = t-(self.rows[-1][1] if self.rows else 0); at = a+(b-a)*min(into/max(b-a, .1), .97); share = min(at/total, .99); left = max(total-a-into, (total-b)*.9, 1.)
        if share is not None: share = self.top = max(self.top, share)
        return share, words(self.text), left
    def done(self):
        """remember the times, unless this run had almost nothing to do"""
        total = round(time.monotonic()-self.t0, 1)
        if self.old and total < .3*self.old["all"]: return
        try: steps.save(FILE, {**(steps.load(FILE, {}) or {}), self.kind: dict(all=total, steps=self.rows[:60])})
        except (ValueError, OSError): pass


# ---- the programs that this window has started, and theirs ----
class _Entry(ctypes.Structure): _fields_ = [("size", wintypes.DWORD), ("use", wintypes.DWORD), ("pid", wintypes.DWORD), ("heap", ctypes.c_size_t), ("module", wintypes.DWORD), ("threads", wintypes.DWORD), ("parent", wintypes.DWORD), ("base", wintypes.LONG), ("flags", wintypes.DWORD), ("name", ctypes.c_wchar*260)]
def _k32():
    k = ctypes.WinDLL("kernel32", use_last_error=True); k.CreateToolhelp32Snapshot.restype = wintypes.HANDLE; k.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]; k.Process32FirstW.argtypes = k.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(_Entry)]
    k.OpenProcess.restype = wintypes.HANDLE; k.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]; k.CloseHandle.argtypes = [wintypes.HANDLE]; k.TerminateProcess.argtypes = [wintypes.HANDLE, wintypes.UINT]; k.GetProcessTimes.argtypes = [wintypes.HANDLE]+[ctypes.POINTER(wintypes.FILETIME)]*4; return k
def _born(k, h):
    t = [wintypes.FILETIME() for _ in range(4)]; return t[0].dwHighDateTime << 32 | t[0].dwLowDateTime if k.GetProcessTimes(h, *map(ctypes.byref, t)) else 0
def end_children(top=None):
    """top = the number of one own child: it and everything under it, nothing else. Ends only what this program started itself, by number; a number that Windows gave to somebody else is told by its age. -> how many"""
    if sys.platform != "win32": return 0
    k = _k32(); snap = k.CreateToolhelp32Snapshot(2, 0); e = _Entry(); e.size = ctypes.sizeof(e); of = {}; ok = k.Process32FirstW(snap, ctypes.byref(e))
    while ok: of.setdefault(e.parent, []).append(e.pid); ok = k.Process32NextW(snap, ctypes.byref(e))
    k.CloseHandle(snap); me = k.OpenProcess(0x1000, False, os.getpid()); todo = [(os.getpid(), _born(k, me))]; k.CloseHandle(me); ended = 0; only = top
    while todo:
        pid, age = todo.pop()
        for c in of.get(pid, ()):
            if c in (0, os.getpid()) or pid == os.getpid() and only not in (None, c): continue
            h = k.OpenProcess(0x1001, False, c)         # may be ended, may be asked
            if not h: continue
            b = _born(k, h)
            if b and b >= age > 0: todo.append((c, b)); ended += bool(k.TerminateProcess(h, 1))
            k.CloseHandle(h)
    return ended


class Aside:
    """a car's finished files, kept while a build runs: a build that is stopped must not leave a half-made car"""
    SKIP = {"vehicle.glb", "edit.glb", "thumb.png", "preview.png"}
    def __init__(self, car):
        self.car, self.to = Path(car), Path(car)/"before-build"; self.to.mkdir(exist_ok=True)
        for f in self.car.iterdir():
            if f.is_file() and f.name not in self.SKIP and not f.name.startswith("view-"): shutil.copy2(f, self.to/f.name)
    def back(self):
        for f in self.to.iterdir():
            t = self.car/f.name; a = f.stat()
            if not t.is_file() or (t.stat().st_size, t.stat().st_mtime_ns) != (a.st_size, a.st_mtime_ns): shutil.copy2(f, t)
        self.away()
    def away(self):
        for f in self.to.iterdir(): f.unlink()
        self.to.rmdir()
