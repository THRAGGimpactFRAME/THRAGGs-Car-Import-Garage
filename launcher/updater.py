"""updater.py: gets a new version from the release page on GitHub. It goes online only after a click on "Check for updates", asks GitHub alone, and sends nothing about this PC or the cars.
The setup program of the release is loaded, compared with its SHA-256 and started with /UPDATE: it waits until the window is closed, changes the program (cars and settings stay) and opens the launcher again."""
import hashlib, json, os, re, shutil, subprocess, sys, tempfile, urllib.error, urllib.parse, urllib.request
from pathlib import Path
import steps
from steps import ROOT, Problem
from version import VERSION
PAGE = "https://github.com/THRAGGimpactFRAME/THRAGGs-Car-Import-Garage/releases"
API = "https://api.github.com/repos/THRAGGimpactFRAME/THRAGGs-Car-Import-Garage/releases?per_page=20"
SETUP, SUMS = "THRAGGs-Car-Import-Garage-Setup.exe", "SHA256SUMS.txt"
LIST, KEY = "tools/installed-files.txt", r"Software\Microsoft\Windows\CurrentVersion\Uninstall\THRAGGsCarImportGarage"
BIGGEST = 400 << 20
NO_NET = "GitHub can't be reached. Check your internet connection, then try again."
WRONG = "The download is damaged or was changed, so it was not used. Try again later."

def number(text):
    """v0.1.0-alpha -> (0, 1, 0); None = not a version"""
    m = re.match(r"v?(\d+)\.(\d+)(?:\.(\d+))?(?![\d.])", str(text or "").strip()); return tuple(int(x or 0) for x in m.groups()) if m else None
def trusted(url):
    u = urllib.parse.urlsplit(url); h = (u.hostname or "").lower(); return u.scheme == "https" and (h in ("github.com", "api.github.com") or h.endswith(".githubusercontent.com"))
class _Stay(urllib.request.HTTPRedirectHandler):
    """GitHub passes a download on to its own file servers: only those are followed"""
    def redirect_request(self, req, fp, code, msg, headers, new):
        if not trusted(new): raise Problem(WRONG)
        return super().redirect_request(req, fp, code, msg, headers, new)
def _open(url):
    if not trusted(url): raise Problem(WRONG)
    try: return urllib.request.build_opener(_Stay).open(urllib.request.Request(url, headers={"User-Agent": "THRAGGs-Car-Import-Garage", "Accept": "application/vnd.github+json" if url == API else "*/*"}), timeout=20)
    except urllib.error.HTTPError as e: raise Problem("GitHub allows no more questions right now. Try again in an hour." if e.code in (403, 429) else f"GitHub has no answer right now (error {e.code}). Try again later.")
    except OSError: raise Problem(NO_NET)
def _small(url, most):
    with _open(url) as r:
        try: d = r.read(most+1)
        except OSError: raise Problem(NO_NET)
    if len(d) > most: raise Problem(WRONG)
    return d

def newest(say=lambda t: None):
    """the newest release that has a setup program and checksums and is newer than this one; None = this is the newest"""
    say("Asking GitHub for a new version")
    try: rows = json.loads(_small(API, 8 << 20))
    except ValueError: raise Problem("GitHub's answer can't be read. Try again later.")
    best = None
    for r in rows if isinstance(rows, list) else []:
        v = number(r.get("tag_name")); files = {a.get("name"): a for a in r.get("assets") or []}
        if r.get("draft") or not v or v <= number(VERSION) or SETUP not in files or SUMS not in files or best and v <= best["number"]: continue
        a = files[SETUP]; best = dict(number=v, version=".".join(map(str, v)), url=a["browser_download_url"], size=int(a["size"]), digest=str(a.get("digest") or ""), sums=files[SUMS]["browser_download_url"], page=r.get("html_url") or PAGE)
    return best
def folder(): return Path(tempfile.gettempdir())/"THRAGGs Car Import Garage update"
def tidy(): shutil.rmtree(folder(), ignore_errors=True)
def download(new, say=lambda t: None):
    """-> the setup program, compared with the release's SHA-256"""
    say(f"Downloading version {new['version']}"); text = _small(new["sums"], 1 << 16).decode("utf-8", "replace"); want = next((m[1].lower() for m in re.finditer(r"^([0-9a-fA-F]{64}) [ *](.+?)\s*$", text, re.M) if m[2] == SETUP), "")
    if not want or new["digest"].startswith("sha256:") and new["digest"][7:].lower() != want or not 0 < new["size"] <= BIGGEST: raise Problem(WRONG)
    tidy(); to = folder(); to.mkdir(parents=True)
    if shutil.disk_usage(to).free < new["size"]+(64 << 20): raise Problem(f"There is not enough room for the download on the disk {to.drive}.")
    h, n, part = hashlib.sha256(), 0, to/"download.part"
    try:
        with _open(new["url"]) as r, open(part, "wb") as f:
            while True:
                try: d = r.read(1 << 18)
                except OSError: raise Problem("The download stopped. "+NO_NET)
                if not d: break
                n += len(d); h.update(d); f.write(d)
                if n > new["size"]: raise Problem(WRONG)
                steps.PROGRESS = n/new["size"], f"Downloading version {new['version']}"; say(f"Downloading version {new['version']}")
        if n != new["size"] or h.hexdigest() != want: raise Problem(WRONG)
        part.rename(to/SETUP); return to/SETUP
    except BaseException: tidy(); raise

def can(): return sys.platform == "win32" and (ROOT/LIST).is_file()      # the setup program and the portable zip bring this list; a copy built from the source has none
def installed():
    """True = this folder is the one in Windows' list of apps (the portable version is not)"""
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, KEY) as k: return os.path.normcase(os.path.normpath(winreg.QueryValueEx(k, "InstallLocation")[0])) == os.path.normcase(str(ROOT))
    except OSError: return False
def begin(exe):
    """starts the setup program; it waits until this window is closed"""
    try: subprocess.Popen([str(exe), "/UPDATE", *([] if installed() else ["/NOREGISTRY"]), f"/D={ROOT}"], cwd=str(Path(exe).parent), close_fds=True, creationflags=0x200)      # a group of its own: it goes on when the launcher ends
    except OSError: raise Problem("The new version can't be started. Maybe a virus scanner holds it. Download it from the release page instead.")
