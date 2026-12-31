"""testsetup.py <work folder>: the setup program with a tiny package: install, update, power cuts at every step, held files, an open launcher, bad folders, damaged file, uninstall. Always /S /NOREGISTRY /NOSHORTCUTS, nothing outside the work folder is written"""
import ctypes, os, shutil, stat, subprocess, sys, time
from pathlib import Path
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); import pack
W = Path(sys.argv[1]).resolve()/"setup tests"; shutil.rmtree(W, ignore_errors=True); W.mkdir(parents=True); TMP = W/"tmp"; TMP.mkdir(); bad = 0
def ok(name, good, more=""):
    global bad; bad += not good; print("ok  " if good else "BAD ", name, "" if good else more, flush=True)
def package(ver, files):
    out = W/ver; app = out/"app"
    for n, t in files.items(): (app/n).parent.mkdir(parents=True, exist_ok=True); (app/n).write_bytes(t.encode())
    return pack.setup(app, out, ver, lambda *a: None, testing=True), {f.relative_to(app).as_posix(): f.read_bytes() for f in app.rglob("*") if f.is_file()}
ping = Path(r"C:\Windows\System32\PING.EXE").read_bytes().hex()
V1 = {"launcher/app.py": "one", "launcher/old/gone.txt": "x", "src/b.txt": "b1", "tools/scripts/s.py": "s1", "licenses/l.txt": "l", "plugin/modded_bodies.txt": "# start\n", "ABOUT-THE-SOURCE.txt": "about1", "build/main091/a.dll": "A"*5000, "tools/logs/paint-items.txt": "p"}
V2 = {**{k: v+" two" for k, v in V1.items() if k not in ("launcher/old/gone.txt", "licenses/l.txt")}, "launcher/new/n.txt": "n", "tools/scratch-rims/r.txt": "new unit"}
e1, f1 = package("1.0.0", V1); e2, f2 = package("2.0.0", V2); SW = ["/S", "/NOREGISTRY", "/NOSHORTCUTS"]; ENV = {**os.environ, "TEMP": str(TMP), "TMP": str(TMP)}
def run(exe, to, *more, sw=SW): r = subprocess.run([str(exe), *sw, *more, f"/D={to}"], capture_output=True, env=ENV, timeout=60); return r.returncode, r.stdout.decode("utf-8", "replace")
def there(d): return {f.relative_to(d).as_posix(): f.read_bytes() for f in Path(d).rglob("*") if f.is_file() and f.name != "installed-files.txt"}
USER = {"cars/my-car/vehicle.glb": b"car", "appdata/Local/VehicleForge/x.bin": b"big", "setup.json": b"{}", "plugin/modded_bodies.txt": b"body|my car", "tools/runner-key.txt": b"key", "downloads/d.zip": b"zip", "tools/logs/launcher-window.json": b"{}", "backups/b/save.dat": b"save"}
def user(d):
    for n, t in USER.items(): (d/n).parent.mkdir(parents=True, exist_ok=True); (d/n).write_bytes(t)
def which(d):
    """is the program in d wholly version 1 or wholly version 2? the user's files must be there"""
    t = there(d); lost = [n for n, v in USER.items() if t.get(n) != v]; prog = {k: v for k, v in t.items() if k not in USER}
    if lost: return f"user files lost: {lost}"
    return "1" if prog == {k: v for k, v in f1.items() if k not in USER} else "2" if prog == {k: v for k, v in f2.items() if k not in USER} else f"MIXED {sorted(set(prog) ^ set(f1))} / {sorted(set(prog) ^ set(f2))} differ: {[k for k in prog if prog[k] not in (f1.get(k), f2.get(k))]}"

D = W/"Autos für GTA (neu)"; c, t = run(e1, D); ok("install into a folder with spaces and an umlaut", c == 0 and there(D) == f1 and (D/"cars").is_dir() and not (D/".setup").exists(), f"{c} {t}")
user(D); (D/"launcher/__pycache__").mkdir(); (D/"launcher/__pycache__/app.pyc").write_bytes(b"c"); c, t = run(e2, D); ok("update keeps the user's files, old program files are gone", c == 0 and which(D) == "2", f"{c} {t} {which(D)}")
c, t = run(e2, D); ok("the same version again", c == 0 and which(D) == "2", t)
# the update button of the launcher
UP = ["/UPDATE", "/NOREGISTRY", "/NOSTART"]; d = W/"up date"; run(e1, d); user(d); c, t = run(e2, d, sw=UP); ok("/UPDATE brings the new version", c == 0 and which(d) == "2", f"{c} {t} {which(d)}")
d = W/"up2"; run(e1, d); user(d); (d/"tools/run.exe").write_bytes(bytes.fromhex(ping)); USED = subprocess.Popen([str(d/"tools/run.exe"), "-n", "5", "127.0.0.1"], stdout=subprocess.DEVNULL); t0 = time.time(); c, t = run(e2, d, sw=UP); took = time.time()-t0; USED.wait(); (d/"tools/run.exe").unlink(); ok(f"/UPDATE waits until the launcher is closed ({took:.0f} s)", c == 0 and took > 2 and which(d) == "2", f"{c} {t} {which(d)}")
d = W/"up3"; d.mkdir(); (d/"mine.txt").write_text("x"); c, t = run(e2, d, sw=UP); ok("/UPDATE touches no other folder", c == 3 and [x.name for x in d.iterdir()] == ["mine.txt"], t)
# power cuts
def fresh1(d): shutil.rmtree(d, ignore_errors=True); run(e1, d); user(d)
for place, steps in (("unpack", range(0, 9)), ("swap", [*range(0, 26), 900, 901])):
    res = {}
    for n in steps:
        d = W/"cut"; fresh1(d); c, _ = run(e2, d, f"/TESTSTOP={place}:{n}")
        if c != 99: res[n] = f"no stop ({which(d)})"; continue
        started = subprocess.run([str(d/pack.EXE), "/recover", "/S"], capture_output=True, env=ENV, timeout=60) if (d/pack.EXE).is_file() else None
        a = which(d) if started else "no start program"; again = ""
        if started and (d/".setup").exists(): a = "2" if "MIXED" in a and (d/"launcher/app.py").read_bytes() == b"one two" else a; subprocess.run([str(d/pack.EXE), "/recover", "/S"], env=ENV); a = a if which(d) == a else which(d)      # the running start program itself can only go at the next start
        if not started: again = "setup"; run(e2, d); a = which(d)
        res[n] = a+(" by "+again if again else "")+("" if not (d/".setup").exists() else " .setup LEFT")
    stops = {n: r for n, r in res.items() if not r.startswith("no stop")}; ok(f"power cut at {place}, {len(stops)} places, then the launcher is started", len(stops) > 5 and all(r.split(" by")[0] == ("1" if place == "unpack" else "2") for r in stops.values()), res); print("     ", res)
for n in (1, 5, 8, 900):
    d = W/"cut2"; fresh1(d); run(e2, d, f"/TESTSTOP=swap:{n}"); c, t = run(e1, d); ok(f"power cut at swap {n}, then the OLD setup again", c == 0 and which(d) == "1", f"{c} {t} {which(d)}")
d = W/"cut3"; run(e1, d, "/TESTSTOP=unpack:3"); c, t = run(e1, d); ok("first install cut, then again", c == 0 and there(d) == f1, t)
# held file, open launcher
k = ctypes.WinDLL("kernel32"); k.CreateFileW.restype = ctypes.c_void_p; k.CloseHandle.argtypes = [ctypes.c_void_p]
d = W/"held"; fresh1(d); h = k.CreateFileW(str(d/"src/b.txt"), 0x80000000, 1, None, 3, 0, None); t0 = time.time(); c, t = run(e2, d); ok(f"a file is held by another program: nothing changes ({time.time()-t0:.0f} s)", c == 3 and which(d) == "1" and not (d/".setup").exists(), f"{c} {t} {which(d)}"); print("     ", t.strip().splitlines()[-1]); k.CloseHandle(h); c, t = run(e2, d); ok("and works afterwards", c == 0 and which(d) == "2", t)
d = W/"open"; fresh1(d); (d/"tools/python").mkdir(); (d/"tools/python/pythonw.exe").write_bytes(bytes.fromhex(ping)); p = subprocess.Popen([str(d/"tools/python/pythonw.exe"), "-n", "60", "127.0.0.1"], stdout=subprocess.DEVNULL, creationflags=0x08000000)
c, t = run(e2, d); ok("the launcher is open: refused", c == 3 and "launcher is open" in t and (d/"launcher/app.py").read_bytes() == b"one", t); r = subprocess.run([str(d/pack.EXE), "/uninstall", *SW], capture_output=True, env=ENV); time.sleep(9); ok("uninstall refused too", (d/"launcher/app.py").is_file()); p.kill(); p.wait()
# folders
for name, to, say in (("Program Files", r"C:\Program Files\Cars", "protects"), ("Windows", r"C:\Windows\Cars", "protects"), ("network", r"\\server\share\x", "network"), ("no drive", "Cars", "drive"), ("LMB folder", W/"lmb/mods", "LMB"), ("too long", "C:\\"+"a"*170, "too long"), ("odd letter", W/"a%b", "characters")):
    if name == "LMB folder": (W/"lmb").mkdir(); (W/"lmb/larp.exe").write_bytes(b"")
    c, t = run(e1, to); ok(f"folder refused: {name}", c == 3 and say in t, f"{c} {t}")
d = W/"full"; d.mkdir(); (d/"mine.txt").write_text("x"); c, t = run(e1, d); ok("a folder with other things gets a new one inside", c == 0 and (d/pack.FOLDER/"launcher/app.py").is_file() and [x.name for x in d.iterdir()].__len__() == 2, t)
r = subprocess.run(f'"{e1}" /S /NOREGISTRY /NOSHORTCUTS /D={W/"no quotes here"}', capture_output=True, env=ENV); ok("/D= without quotation marks", (W/"no quotes here/launcher/app.py").is_file())
# damaged
b = bytearray(e1.read_bytes()); (W/"short.exe").write_bytes(b[:-5000]); c, t = run(W/"short.exe", W/"x1"); ok("cut-off download", c == 3 and "download it again" in t, t); b[len(b)-4000] ^= 1; (W/"flip.exe").write_bytes(b); c, t = run(W/"flip.exe", W/"x2"); ok("one wrong bit", c == 3 and "download it again" in t and not (W/"x2").exists(), f"{c} {t}")
# uninstall
def gone(d, *more, wait=15):
    subprocess.run([str(d/pack.EXE), "/uninstall", *SW, *more], capture_output=True, env=ENV); t0 = time.time()
    while time.time()-t0 < wait and (d/pack.EXE).exists(): time.sleep(.1)
    time.sleep(.5)
d = W/"un1"; fresh1(d); (d/"launcher/mine.txt").write_text("the user's own"); (d/"launcher/__pycache__").mkdir(); (d/"launcher/__pycache__/a.pyc").write_bytes(b""); gone(d); t = there(d); ok("uninstall keeps cars and settings and a foreign file", t == {**USER, "launcher/mine.txt": b"the user's own"}, sorted(t)); print("     ", sorted(x.name for x in d.iterdir()))
c, t = run(e1, d); ok("installed again: the cars are back", c == 0 and (d/pack.EXE).is_file() and (d/"launcher/app.py").is_file() and all((d/n).read_bytes() == v for n, v in USER.items()), t)
d = W/"un2"; fresh1(d); out = W/"outside"; out.mkdir(); (out/"game.bin").write_bytes(b"game"); subprocess.run(["cmd", "/c", "mklink", "/J", str(d/"appdata/link"), str(out)], capture_output=True); os.link(out/"game.bin", d/"appdata/hard.bin"); os.chmod(out/"game.bin", stat.S_IREAD); gone(d, "/DELETECARS")
ok("uninstall with everything: only the copies of LMB saves stay", there(d) == {"backups/b/save.dat": b"save"}, sorted(there(d))); ok("a linked folder and a hard link outside are untouched", (out/"game.bin").read_bytes() == b"game" and not os.access(out/"game.bin", os.W_OK)); os.chmod(out/"game.bin", stat.S_IWRITE)
d = W/"un3"; run(e1, d); gone(d); ok("nothing of the user's: the folder goes as well", not d.exists(), sorted(str(x) for x in d.rglob("*")) if d.exists() else "")
d = W/"un4"; fresh1(d); subprocess.run([str(d/pack.EXE), "/uninstall", *SW, "/TESTSTOP=remove:4"], env=ENV); time.sleep(2); was = (d/pack.EXE).is_file(); gone(d); ok("uninstall cut in the middle, then again", was and there(d) == USER, sorted(there(d)))
r = subprocess.run([str(e1), "/S", "/DRYRUN", f"/D={W/'dry'}"], capture_output=True, env=ENV); print(r.stdout.decode()); ok("dry run writes nothing", not (W/"dry").exists())
(W/"pics").mkdir(); subprocess.run([str(e1), f"/PICTURES={W/'pics'}"], env=ENV, timeout=30); d = W/"pic"; run(e1, d); shutil.copy(d/pack.EXE, W/"remove.exe"); subprocess.run([str(W/"remove.exe"), "/uninstall", f"/PICTURES={W/'pics'}", f"/D={d}"], env=ENV, timeout=30); ok("pictures of the 8 pages: "+str(W/"pics"), len(list((W/"pics").glob("*.png"))) == 8)
print(f"{bad} BAD" if bad else "all ok"); sys.exit(bool(bad))
