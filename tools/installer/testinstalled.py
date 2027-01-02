"""testinstalled.py <setup.exe> <work folder> [steps]: installs into <work>/Ö installed copy/3D Launcher and uses it as a PC without Python, .NET, Git and the project would: empty environment, other current folder.
steps: install,python,imports,shot,setup,car,lmb,tests,update,remove (default: all up to lmb). tests: the project's quiet window tests, puts copies of test cars in; RCB_INSTALLED_TESTS = which. RCB_NEXT: see update. RCB_FAKE = a folder with larp.exe, larp_runtime.dll and larp-game-dir.txt of LMB 0.9.1 (copied, never changed); RCB_HOST = hash|name of the game's car"""
import os, re, shutil, subprocess, sys, time
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8", errors="replace"); HERE = Path(__file__).resolve().parent; ROOT = HERE.parents[1]; EXE, W = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(); STEPS = (sys.argv[3] if len(sys.argv) > 3 else "install,python,imports,shot,setup,car,lmb").split(","); D = W/"Ö installed copy/3D Launcher"; TMP = W/"temp"; TMP.mkdir(parents=True, exist_ok=True); bad = []
S = r"C:\Windows\System32"; ENV = dict(SystemRoot=r"C:\Windows", windir=r"C:\Windows", SystemDrive="C:", PATH=S+r";C:\Windows;"+S+r"\WindowsPowerShell\v1.0",      # as the start program makes it, even when the PC lost them
     TEMP=str(TMP), TMP=str(TMP), COMSPEC=S+r"\cmd.exe", PATHEXT=".COM;.EXE;.BAT;.CMD", ProgramData=r"C:\ProgramData", ProgramFiles=r"C:\Program Files", USERNAME="someone", USERPROFILE=str(TMP/"home"), LOCALAPPDATA=str(TMP/"home/AppData/Local"), APPDATA=str(TMP/"home/AppData/Roaming"), QT_QPA_FONTDIR=r"C:\Windows\Fonts", NUMBER_OF_PROCESSORS=str(os.cpu_count()), PROCESSOR_ARCHITECTURE="AMD64", OS="Windows_NT")
[Path(ENV[k]).mkdir(parents=True, exist_ok=True) for k in ("LOCALAPPDATA", "APPDATA")]
def ok(name, good, more=""): (None if good else bad.append(name)); print(f"{time.time()-T0:5.0f} s ", "ok  " if good else "BAD ", name, "" if good else "\n"+str(more)[-3500:], flush=True)
HOST = os.environ.get("RCB_HOST", "|").split("|"); T0 = time.time(); PY = D/"tools/python/python.exe"
def py(*a, cwd=r"C:\Windows", t=300, **e):
    r = subprocess.run([str(PY), "-B", *map(str, a)], cwd=cwd, env={**ENV, **e}, capture_output=True, timeout=t, stdin=subprocess.DEVNULL, creationflags=0x08004000); return r.returncode, (r.stdout+r.stderr).decode("utf-8", "replace")
if "install" in STEPS:
    if D.exists() and not os.environ.get("RCB_KEEP"): shutil.rmtree(D)      # RCB_KEEP=1: over what is there
    t = time.time(); r = subprocess.run([str(EXE), "/S", "/NOREGISTRY", "/NOSHORTCUTS", f"/D={D}"], env=ENV, capture_output=True, creationflags=0x08000000); ok(f"installed in {time.time()-t:.0f} s", r.returncode == 0 and PY.is_file(), r.stdout.decode("utf-8", "replace"))
if "python" in STEPS:
    code = "import sys,os,site; own=os.path.normcase(sys.prefix); print([p for p in sys.path if not os.path.normcase(p).startswith(own)], site.ENABLE_USER_SITE, sys.version); print(sys.path)"
    c, t = py("-c", code); ok("Python: only its own folder", c == 0 and t.lstrip().startswith("[] False") or "[''] False" in t, t); print("       ", t.splitlines()[-1][:300])
    (TMP/"foreign").mkdir(exist_ok=True); (TMP/"foreign/numpy.py").write_text("raise SystemExit('foreign numpy')"); c, t = py("-c", "import numpy, PIL, PySide6.QtWidgets; print(numpy.__file__)", PYTHONPATH=str(TMP/"foreign")); ok("a PYTHONPATH of the PC changes nothing", c == 0 and "Lib" in t, t)
    c, t = py("-X", "importtime", "-c", "import sys, ctypes, ssl, lzma, bz2, hashlib, tomllib, decimal, multiprocessing, asyncio, xml.etree.ElementTree, zoneinfo, uuid, unittest"); ok("the standard library", c == 0, t)
if "imports" in STEPS:
    # every import line of every file, also those inside functions, really done; one Python for each file
    f = W/"imports.py"; f.write_text('''import ast, sys, os
from pathlib import Path
R = Path(sys.argv[1]); skip = set(sys.stdlib_module_names); bad = {}
V = R/("src/vehicle-forge-rims" if "rims" in sys.argv[2] else "src/vehicle-forge"); f = R/sys.argv[2]
sys.path[:0] = [str(p) for p in (f.parent, R/"launcher", R/"tools/scripts", R/"tools/scratch-rims/build", V, *(V/k for k in ("studio", "compiler", "research")))]; os.environ.update(LOCALAPPDATA=str(R/"appdata/Local"), APPDATA=str(R/"appdata/Roaming"), QT_QPA_PLATFORM="offscreen")
sys.argv = [str(f)]; pack = f.parent.name if (f.parent/"__init__.py").is_file() else None
if pack == "theme": import ui      # the launcher always loads its controls first
for n in ast.walk(ast.parse(f.read_text(encoding="utf-8-sig"))):
    if not isinstance(n, (ast.Import, ast.ImportFrom)) or isinstance(n, ast.ImportFrom) and any(a.name == "*" for a in n.names): continue
    try: exec(compile(ast.Module([n], []), str(f), "exec"), {"__name__": "x", "__package__": pack})
    except BaseException as e: print("IMPORT", sys.argv[0][len(str(R))+1:], ast.unparse(n)[:120], "|", repr(e)[:160])
out = sorted({m.__file__ for k, m in list(sys.modules.items()) if k != "__main__" and os.path.isabs(getattr(m, "__file__", None) or "") and not os.path.normcase(os.path.abspath(m.__file__)).startswith(os.path.normcase(str(R)))}); print("FOREIGN", out) if out else None
''', encoding="utf-8"); from concurrent.futures import ThreadPoolExecutor
    files = [x.relative_to(D).as_posix() for k in ("launcher", "tools/scripts", "tools/scratch-rims/build", "src") for x in sorted((D/k).rglob("*.py"))]
    with ThreadPoolExecutor(2) as pool: res = [l for t in pool.map(lambda r: py(f, D, r)[1], files) for l in t.splitlines() if l.strip()]
    seen = sorted({l for l in res if l.startswith(("IMPORT", "FOREIGN")) and not ("palette_fixtures.py" in l and "trimesh" in l or "check_studio_env.py" in l and "zstandard" in l or "no known parent package" in l and "setup_sources.py" in l or "fcntl" in l)});      # files of Vehicle Forge that nothing here starts, and its branch for Linux
    (W/"imports.txt").write_text("\n".join(res), encoding="utf-8"); ok(f"imports of {len(files)} files", not seen, "\n".join(seen[:40]))
FAKE = W/"LMB for tests"; RAR = next((ROOT/"downloads/volkswagen-jetta-gli-2025-ad").glob("*.rar"))
def run(code, t=600): f = W/"step.py"; f.write_text("import sys, time, json, shutil, subprocess\nfrom pathlib import Path\nsys.path.insert(0, sys.argv[1]); import steps\nt = time.time(); say = lambda m, *a: print(f'{time.time()-t:6.1f}', m, flush=True)\n"+code, encoding="utf-8"); return py(f, D/"launcher", W, t=t)      # not offscreen: the scripts draw with the graphics card, without a window
def fake():
    """an LMB 0.9.1 that is no real one: only its program files, a settings file and an empty data folder. The game folder it names is read only"""
    src = Path(os.environ["RCB_FAKE"]); shutil.rmtree(FAKE, ignore_errors=True); (FAKE/"data").mkdir(parents=True); (FAKE/"bin/plugins").mkdir(parents=True)
    for n in ("larp.exe", "larp_runtime.dll", "larp-game-dir.txt"): shutil.copy2(src/n, FAKE/n)
    (FAKE/"lmb.toml").write_text('[meta]\nsetup_done = true\n\n[overrides]\nLARP_FRAME_CAP = "off"\n', encoding="utf-8"); (FAKE/"data/save.bin").write_bytes(b"a save"); (FAKE/"bin/plugins/other.asi").write_bytes(b"another mod")
def files(p): import hashlib; return {x.relative_to(p).as_posix(): hashlib.md5(x.read_bytes()).hexdigest() for x in p.rglob("*") if x.is_file()}
def shot(car, name):
    p = W/f"{name}.png"; p.unlink(missing_ok=True); c, t = py(D/"launcher/app.py", "--shot", D/"cars"/car, p, "0")      # app.py --shot never shows its window; ok(f"the launcher opens: {p}", c == 0 and p.is_file() and "Traceback" not in t, t); print("       ", t.strip()[-300:])
if "shot" in STEPS: shot("none", "shot-empty")
if "setup" in STEPS:
    fake(); print("        ", FAKE); was = files(FAKE)
    c, t = run(f"import firstrun\nprint('NEEDED', firstrun.needed()); steps.places.save(lmb=r'{FAKE}', agreed=True); print('LOOK', steps.places.look(r'{FAKE}')); print('CHECK', firstrun.check())"); ok("before: not ready, LMB accepted, nothing in the way", c == 0 and "NEEDED ['" in t and "'ok': True" in t and "CHECK []" in t, t)
    c, t = py(D/"launcher/firstrun.py", t=300); ok("the first setup runs", c == 0 and "Everything is ready" in t, t); print("       ", t.strip().splitlines()[-1])
    c, t = run("import firstrun; print('NEEDED', firstrun.needed()); print('ON', steps.installed())"); ok("afterwards: ready", c == 0 and "NEEDED []" in t, t); ok("LMB untouched so far", files(FAKE) == was)
    n = sum(x.stat().st_size for x in (D/"appdata").rglob("*") if x.is_file()); print(f"         appdata: {n/1e6:.0f} MB (names of files; the start archive is mostly empty)"); shot("none", "shot-empty")
if "car" in STEPS:
    c, t = run(f"""into, good = steps.take_in(Path(r'{RAR}'), say); print('taken in', into.name, good); m = steps.models(into); print('models', m[:3]); car = steps.convert(into, m[0][0], 'Jetta Test', 'VW', '2025', 'x', say); d = steps.load(car/'launcher.json'); print('car', car.name, d.get('notes'), d.get('color'), 'own rims', d.get('own_rims'))
d['host'] = dict(hash='{HOST[0]}', name='{HOST[1]}'); steps.save(car/'launcher.json', d); print('opens', [k for k in steps.lids(car, d) if k != 'notes']); print('BUILD', steps.build(car, d, say)); print('PACKAGE', d['package']); say('READY')"""); ok("a raw GTA 5 .rar goes in and becomes a finished car", "READY" in t and c == 0, t); print("       ", "\n        ".join(t.strip().splitlines()[-34:]))
    shot("jetta-test", "shot-car")
if "lmb" in STEPS:
    was = files(FAKE); c, t = run("car = steps.CARS/'jetta-test'; d = steps.load(car/'launcher.json'); steps.install(car, d, say); print('ON', steps.installed()); say('IN')"); ok("the car goes into the LMB", c == 0 and "IN" in t.split() and (FAKE/"bin/car-bodies/installed.json").is_file(), t); print("       ", "\n        ".join(t.strip().splitlines()[-9:])); now = files(FAKE)
    ok("only its own files are new there", not [k for k in was if now.get(k) != was[k] and k != "lmb.toml"], [k for k in was if now.get(k) != was[k]]); print("         new:", [k for k in now if k not in was]); g = Path((FAKE/"larp-game-dir.txt").read_text().strip()); ok("the start archive is whole", (FAKE/"bin/car-bodies/packs.rpf").stat().st_size == (g/"packs.rpf").stat().st_size)
    logs = [f for f in (D/"tools/logs").glob("*.log") if re.search("Traceback|No such file|Error:", f.read_text(encoding="utf-8", errors="replace"))]; ok("no error in the logs of the steps", not logs, "\n".join(f"{f.name}: "+f.read_text(encoding="utf-8", errors="replace")[-700:] for f in logs))
    own = [str(x) for x in (D/"appdata", D/"cars", D/"plugin", D/"tools/logs") for x in x.rglob("*") if x.is_file() and x.suffix in (".json", ".txt", ".log", ".env", ".vehicle") and re.search(rb"RealCarBodies|Programs.{1,3}Python|Program Files.{1,3}dotnet", x.read_bytes())]; ok("nothing in it points to the project, Python or .NET of this PC", not own, "\n".join(own[:12]))
if "tests" in STEPS:
    # the project's quiet tests, copied beside the installed program; the one car they need comes along. The installed launcher and its Python run them
    for n in ("QtTest.pyd", "Qt6Test.dll"): shutil.copy2(ROOT/"tools/venv/Lib/site-packages/PySide6"/n, D/"tools/python/Lib/site-packages/PySide6"/n)      # only the tests press buttons with it; not in the package
    for f in (ROOT/"tools/scratch-view").glob("*.py"): (D/"tools/scratch-view").mkdir(exist_ok=True); (D/"tools/scratch-view"/f.name).write_text(f.read_text(encoding="utf-8").replace(str(ROOT), str(D)).replace(ROOT.as_posix(), D.as_posix()).replace('str(ROOT/"build/main/rehearsal")', repr(str(FAKE))), encoding="utf-8")
    [(D/"tools/scratch-view"/n).mkdir(exist_ok=True) for n in ("ui", "logs")]
    for car in ("jetta-gli", "m240i-test", "m4-g82", "rsq8-urus", "trackhawk"):      # beside the cars, as spare copies: testcars.py looks there too
        src = next((d for d in (ROOT/"cars"/car, ROOT/"backups/test-cars"/car) if d.is_dir()), None)
        if src and not (D/"backups/test-cars"/car).exists(): shutil.copytree(src, D/"backups/test-cars"/car, ignore=shutil.ignore_patterns("before-build", "*.bak"))
    for n, a in [x.partition(":")[::2] for x in os.environ.get("RCB_INSTALLED_TESTS", "emptytest,setuptest,uinew:jetta-gli,uipick:jetta-gli,uilaser:jetta-gli,uilogo:jetta-gli,uitest,maintest,selecttest,edittest,undotest,centertest:jetta-gli,questions,sharetest,sharewindow,uiadd").split(",")]:
        if not (D/f"tools/scratch-view/{n}.py").is_file(): print("no test", n); continue
        try: c, t = py(f"tools/scratch-view/{n}.py", *a.split(), cwd=D, t=280, PYTHONUTF8="1", RCB_SET="77", PYTHONUNBUFFERED="1", RCB_LMB=str(FAKE), **({"QT_QPA_PLATFORM": "offscreen"} if n == "uiadd" else {}))
        except subprocess.TimeoutExpired as e: c, t = 124, (e.stdout or b"").decode("utf-8", "replace")
        (W/f"test-{n}.txt").write_text(t, encoding="utf-8"); wrong = [l for l in t.splitlines() if l.lstrip().startswith("BAD") or "] BAD" in l or " BAD " in l or "Traceback" in l or "Error" in l]; ok(f"{n} (exit {c}): {t.strip().splitlines()[-1][:110] if t.strip() else ''}", c == 0 and not wrong, "\n".join(wrong[:12]))
MINE = ("cars", "appdata", "downloads", "backups", "plugin", "setup.json", "runner-state.json", "tools/runner-key.txt", "tools/logs", ".setup", "build/laser")
def tree(p):
    """the program as it is on the disk: {file: size and content}, without the user's things and what the steps make"""
    import hashlib; return {r: hashlib.md5(x.read_bytes()).hexdigest() for x in p.rglob("*") if x.is_file() for r in [x.relative_to(p).as_posix()] if not any(r == m or r.startswith(m+"/") for m in MINE) and not r.endswith((".pyc", "gamelivery.npz", "vcruntime140.dll", "installed-files.txt"))}
def users(): return {str(x.relative_to(D)): (x.stat().st_size, x.stat().st_mtime_ns) for m in MINE if m not in (".setup", "tools/logs") for x in ((D/m).rglob("*") if (D/m).is_dir() else [D/m]) if x.is_file()}
if "update" in STEPS:      # RCB_NEXT = "<setup of a later version>|<its app folder>|<app folder of the installed version>"
    import random; nxt, app2, app1 = os.environ["RCB_NEXT"].split("|"); one, two = tree(Path(app1)), tree(Path(app2)); mine = users(); found = {}; cmd = [nxt, "/S", "/NOREGISTRY", "/NOSHORTCUTS", f"/D={D}"]; START = D/"THRAGGs Car Import Garage.exe"
    exe = START.name; one = {k: v for k, v in one.items() if k != exe}; two = {k: v for k, v in two.items() if k != exe}; now = lambda: {k: v for k, v in tree(D).items() if k != exe}; ok("the installed program is exactly the package", now() == one, sorted(set(now().items()) ^ set(one.items()))[:12])
    t = time.time(); full = None
    for k in range(int(os.environ.get("RCB_KILLS", "14"))):
        q = subprocess.Popen(cmd, env=ENV, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000); wait = random.uniform(.3, 15); t = time.time()
        while q.poll() is None and time.time()-t < wait: time.sleep(.01)
        done = q.poll() is not None; q.kill(); q.wait(); time.sleep(.3); r = subprocess.run([str(START), "/recover", "/S"], env=ENV, capture_output=True, creationflags=0x08000000); x = now(); s = "old" if x == one else "new" if x == two else "MIXED"; found.setdefault(s, []).append(round(wait, 1) if not done else "finished")
        if s == "new":      # back to the old version for the next try
            subprocess.run([str(EXE), "/S", "/NOREGISTRY", "/NOSHORTCUTS", f"/D={D}"], env=ENV, capture_output=True, creationflags=0x08000000)
    ok(f"the update killed at random moments: always one whole version {found}", "MIXED" not in found); ok("cars, settings and downloads untouched", users() == mine, sorted(set(users().items()) ^ set(mine.items()))[:9])
    t = time.time(); r = subprocess.run(cmd, env=ENV, capture_output=True, creationflags=0x08000000); ok(f"the update in {time.time()-t:.0f} s: exactly the new version, nothing old left", r.returncode == 0 and now() == two, r.stdout.decode("utf-8", "replace")); ok("cars, settings and downloads untouched", users() == mine); subprocess.run([str(START), "/recover", "/S"], env=ENV); ok("no rest of the exchange", not (D/".setup").exists())
    c, t = run("import firstrun; print('NEEDED', firstrun.needed()); car = steps.CARS/'jetta-test'; d = steps.load(car/'launcher.json'); steps.build(car, d, say); print('ON', steps.installed())"); ok("the updated launcher still knows its cars", c == 0 and "NEEDED []" in t and "Nothing changed" in t and "rcb_jetta_test" in t, t)
if "remove" in STEPS:
    START = D/"THRAGGs Car Import Garage.exe"; (D/"cars/my note.txt").write_text("mine"); mine = {k: v for k, v in users().items() if k.split("\\")[0] in ("cars", "appdata", "downloads", "setup.json", "plugin")}; was = files(FAKE) if os.environ.get("RCB_LMBWAS") else None
    t = time.time(); r = subprocess.run([str(START), "/uninstall", "/S", "/NOREGISTRY", "/NOSHORTCUTS", "/TAKEOUT"], env=ENV, capture_output=True, creationflags=0x08000000)
    while time.time()-t < 60 and (START.exists() or (D/"tools/python").exists()): time.sleep(.3)
    ok(f"removed in {time.time()-t:.0f} s", not START.exists() and not (D/"launcher").exists() and not (D/"src").exists(), r.stdout.decode("utf-8", "replace")); left = users(); ok("cars, settings, downloads stay", all(left.get(k) == v for k, v in mine.items()), [k for k, v in mine.items() if left.get(k) != v][:9]); print("         left:", sorted(x.name for x in D.iterdir()))
    lmb = files(FAKE); print("         LMB:", sorted(lmb)); ok("the cars are out of LMB, the rest of it is as before", sorted(lmb) == ["bin/plugins/other.asi", "data/save.bin", "larp-game-dir.txt", "larp.exe", "larp_runtime.dll", "lmb.toml"] and "LARP_RUNTIME_DLL" not in (FAKE/"lmb.toml").read_text(encoding="utf-8"))
print("ALL OK" if not bad else f"BAD: {bad}"); sys.exit(bool(bad))
