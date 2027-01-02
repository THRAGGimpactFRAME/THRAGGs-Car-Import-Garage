"""testupdate.py <setup.exe> <portable.zip> <newer setup.exe> <work folder>: a real update from the button in the launcher, for the setup version and for the portable one. A server on this PC stands in for GitHub; nothing is shown (offscreen), nothing outside the work folder is written"""
import hashlib, http.server, json, os, shutil, subprocess, sys, threading, time, zipfile
from pathlib import Path
OLD, ZIP, NEW, W = (Path(a).resolve() for a in sys.argv[1:5]); shutil.rmtree(W, ignore_errors=True); W.mkdir(parents=True); bad = 0; DATA = NEW.read_bytes(); NAME = "THRAGGs-Car-Import-Garage-Setup.exe"
NEWV = os.environ.get("RCB_NEWV", "0.1.2")      # the version of the newer setup
def ok(n, g, more=""):
    global bad; bad += not g; print("ok  " if g else "BAD ", n, "" if g else more, flush=True)
class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        d = {"/e": DATA, "/s": f"{hashlib.sha256(DATA).hexdigest()}  {NAME}\n".encode(), "/api": json.dumps([dict(tag_name=f"v{NEWV}-alpha", prerelease=True, html_url=B, assets=[dict(name=NAME, size=len(DATA), browser_download_url=B+"/e"), dict(name="SHA256SUMS.txt", size=99, browser_download_url=B+"/s")])]).encode()}[self.path]
        self.send_response(200); self.send_header("Content-Length", str(len(d))); self.end_headers(); self.wfile.write(d)
s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H); B = f"http://127.0.0.1:{s.server_port}"; threading.Thread(target=s.serve_forever, daemon=True).start(); (W/"tmp").mkdir()
ENV = {**{k: v for k, v in os.environ.items() if not k.upper().startswith(("PYTHON", "RCB_"))}, "QT_QPA_PLATFORM": "offscreen", "TEMP": str(W/"tmp"), "TMP": str(W/"tmp")}
DRIVE = """import sys,time; D=sys.argv[1]; sys.path.insert(0,D+'/launcher'); import updater; updater.API='%s/api'; updater.trusted=lambda u:u.startswith('%s')
from PySide6.QtWidgets import QApplication; import app as A
a=QApplication([]); w=A.Window(); w.show(); asked=[]; w.question=lambda t,y,n='': (asked.append(t),True)[1]; w.trouble=w.tell=lambda *x: (print('TOLD',x,flush=True),a.exit(5)); print('VERSION',updater.VERSION,'can',updater.can(),'installed',updater.installed(),flush=True); w.update_button.click(); c=a.exec(); print('CLOSED',c,asked[:1],flush=True)
""" % (B, B)
(W/"drive.py").write_text(DRIVE, encoding="utf-8")
def running(d):
    r = subprocess.run(["powershell", "-NoProfile", "-Command", f"Get-CimInstance Win32_Process | Where-Object {{ $_.ExecutablePath -like '{d}\\*' }} | ForEach-Object {{ \"$($_.ProcessId)|$($_.CommandLine)\" }}"], capture_output=True, text=True); return [l.split("|", 1) for l in r.stdout.splitlines() if "|" in l]
def one(name, d):
    (d/"cars/mine").mkdir(parents=True); (d/"cars/mine/note.txt").write_text("my car"); (d/"plugin/modded_bodies.txt").write_text("body|my car"); (d/"tools/logs/keep.txt").write_text("x"); t0 = time.time()
    r = subprocess.run([str(d/"tools/python/python.exe"), "-B", str(W/"drive.py"), str(d)], env=ENV, cwd=d, capture_output=True, text=True, errors="replace", timeout=100); ok(f"{name}: button pressed, download, launcher closes", r.returncode == 0 and "VERSION " in r.stdout and " can True" in r.stdout and f"VERSION {NEWV} " not in r.stdout and "CLOSED 0" in r.stdout, r.stdout[-600:]+r.stderr[-900:])
    now = []; v = ""
    while time.time()-t0 < 100 and not (v == NEWV and now):
        time.sleep(1); f = d/"launcher/version.py"; v = f.read_text().split('"')[1] if f.is_file() else ""; now = [p for p in running(d) if "app.py" in p[1]] if v == NEWV and not (d/".setup").exists() else []
    ok(f"{name}: version {NEWV} is in place and the launcher is open again ({time.time()-t0:.0f} s)", v == NEWV and len(now) == 1, (v, now)); time.sleep(6); still = [p for p in running(d) if "app.py" in p[1]]; ok(f"{name}: it stays open", len(still) == 1, still)
    for p in still: subprocess.run(["taskkill", "/PID", p[0], "/T", "/F"], capture_output=True)
    time.sleep(1); log = d/"tools/logs/launcher-crash.log"; ok(f"{name}: no error in its log", "Traceback" not in (log.read_text(errors="replace") if log.is_file() else ""), "")
    ok(f"{name}: cars, settings and logs are still there", (d/"cars/mine/note.txt").read_text() == "my car" and (d/"plugin/modded_bodies.txt").read_text() == "body|my car" and (d/"tools/logs/keep.txt").is_file()); ok(f"{name}: the download is cleared away", not (W/"tmp/THRAGGs Car Import Garage update").exists(), list((W/"tmp").iterdir()))
    want = {l.split("\t")[1].replace("\\", "/") for l in (d/"tools/installed-files.txt").read_text(encoding="utf-8").splitlines() if l.startswith("file")}; ok(f"{name}: every file of the list is there ({len(want)})", len(want) > 1000 and all((d/n).is_file() for n in want), [n for n in want if not (d/n).is_file()][:5])
d = W/"setup version"; r = subprocess.run([str(OLD), "/S", "/NOREGISTRY", "/NOSHORTCUTS", f"/D={d}"], env=ENV, capture_output=True, text=True); ok("setup version installed", (d/"launcher/app.py").is_file(), r.stdout); one("setup", d)
with zipfile.ZipFile(ZIP) as z: z.extractall(W/"portable")
one("portable", next((W/"portable").iterdir())); print("ALL OK" if not bad else f"BAD {bad}"); sys.exit(bool(bad))
