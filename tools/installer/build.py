"""build.py [out folder] [--version 1.0.0] [--reader old|new|none] [--without-gta5-reader] [--with-rim-pictures] [--with-engines] [--no-setup]
Collects a clean copy of the launcher (out/app, same layout as the project), checks it (scan.py) and packs it into one setup program (pack.py).
Run it with tools/venv/Scripts/python.exe -B (Python 3.12: the ready-made code must fit). Nothing of the project is changed and nothing is downloaded: private paths are taken out of the COPIES only.
What a build needs is found by following the imports and file names in the code (reached()); needed-files.txt (first setup helper) is compared at the end.
--reader: who reads GTA 5 files. old = CodeWalker (no license text) with its own .NET 8 in the folder gta5-reader, new = the project's own gta5_reader.py, none = nobody. Without the switch: what gta5_convert.py says (READER). --without-gta5-reader leaves CodeWalker and .NET out: new when the project has it, else none.
Every file comes from the project as it is now; the launcher from launcher/. (firstrun-patch/ was put into the project on 29 Dec and is not read.)"""
import argparse, ast, io, os, py_compile, re, shutil, sys, tempfile, time, zipfile
from pathlib import Path
HERE = Path(__file__).resolve().parent; ROOT = HERE.parents[1]; sys.path.insert(0, str(HERE))
BASE = Path(sys.base_prefix); SITE = ROOT/"tools/venv/Lib/site-packages"; DOTNET = Path(r"C:\Program Files\dotnet"); NET = "8.0.19"
FORGES = ("src/vehicle-forge", "src/vehicle-forge-rims"); READER = "gta5-reader"; WHICH = "old"
DROP = re.compile(r"(^|/)(__pycache__|test_[^/]*|[^/]*_test\.(py|cpp)|tests|historical|obj|\.git[^/]*|\.portwatch|DESIGN\.md|AGENTS\.md)(/|$)|\.(pdb|pyc|log|new|bak)$", re.I)

# ---------- 1. which files ----------
def project(rel):
    """a file of the project"""
    p = ROOT/("launcher"+rel[8:] if rel.startswith("launcher/") else rel); return p if p.is_file() else None
def tree(rel, keep=lambda r: True):
    out = set()
    for top in (ROOT/("launcher"+rel[8:] if rel.split("/")[0] == "launcher" else rel),):
        for f in top.rglob("*") if top.is_dir() else ():
            r = f"{rel}/{f.relative_to(top).as_posix()}"
            if f.is_file() and not DROP.search(r) and keep(r): out.add(r)
    return out
WORD = re.compile(r"[\w./-]+\.(?:py|json|npz|txt|dll|toml)")
def reached(start):
    """every project file that these Python files import, start or name in a text"""
    where = ["launcher", "tools/scripts", "tools/scratch-rims/build", *(f"{v}/{k}" for v in FORGES for k in ("compiler", "studio", "research")), *FORGES, ""]; seen, todo = set(), list(start)
    while todo:
        r = todo.pop(); f = project(r)
        if r in seen or not f: continue
        seen.add(r)
        if not r.endswith(".py"): continue
        here = r.rpartition("/")[0]; look = [here, *where]; mods, texts = [], []
        for n in ast.walk(ast.parse(f.read_text(encoding="utf-8-sig"))):
            if isinstance(n, ast.Import): mods += [a.name for a in n.names]
            elif isinstance(n, ast.ImportFrom): m = n.module or ""; mods += ([m] if m else [])+[f"{m}.{a.name}".strip(".") for a in n.names]
            elif isinstance(n, ast.Constant) and isinstance(n.value, str) and len(n.value) < 400: texts += WORD.findall(n.value)
        for m in mods:
            p = m.replace(".", "/")
            for d in look:
                hit = [x for x in (f"{d}/{p}.py".strip("/"), f"{d}/{p}/__init__.py".strip("/")) if project(x)]
                if hit: todo += hit; break
        for t in texts:
            for d in look:
                x = os.path.normpath(f"{d}/{t}").replace("\\", "/").strip("/")
                if not x.startswith("..") and project(x): todo.append(x); break
    return seen

def wanted(o):
    """{path in the package: file or bytes}"""
    want = tree("launcher", lambda r: not r.startswith(("launcher/thumbs/", "launcher/rims/", "launcher/engines/")))
    if o.with_rim_pictures: want |= tree("launcher/rims")
    if o.with_engines: want |= tree("launcher/engines")
    for v in FORGES:
        for d in ("compiler", "studio", "research", "vehicle_runtime"): want |= tree(f"{v}/{d}", lambda r: not re.search(r"/research/.*\.(cpp|js|md)$|/CMakeLists", r))
        want |= {r for r in tree(f"{v}/tools") if r.count("/") == 3 and r.endswith(".py")} | {f"{v}/tools/vehicle-texture-dictionary.exe"} | {f"{v}/{n}" for n in ("LICENSE", "AUTHORS.md", "CREDITS.md", "THIRD_PARTY_NOTICES.md", "compatibility.json")}
    more = reached(sorted({r for r in want if r.endswith(".py") and r.startswith("launcher/")} | {f"tools/scripts/{n}.py" for n in ("carhost", "forge", "tolmb", "gamelivery", "newcar", "places")} | {f"tools/scratch-rims/build/{n}" for n in ("forge.py", "usecopy.py", "addrims.py", "rimfit.py", "rimhub.py")}))
    want |= {r for r in more if re.match(r"tools/(scripts|scratch-rims/build)/", r)} | {"tools/logs/paint-items.txt", "build/main091/larp_runtime.dll", "build/plugin-final/Release/modded_bodies.asi", "build/cnf-host/Release/car_host.dll"} | {f"tools/scratch-rims/{f.name}" for f in (ROOT/"tools/scratch-rims").glob("rimsizes*.txt")}
    want -= {"tools/scripts/roundel_letters.json"}      # letter shapes of a car maker's logo: not ours to pass on; only the author's own cars ask for them
    want -= {"tools/scripts/gamelivery.npz"}            # measured on a car of the game: every PC makes its own from its own game
    files = {r: project(r) for r in sorted(want)}; gone = [r for r, f in files.items() if not f]
    if gone: raise SystemExit("missing in the project: "+", ".join(gone))
    if not o.with_rim_pictures: files.update(drawn_rims())
    files["plugin/modded_bodies.txt"] = b"# cars and bodies, written by the car launcher (format: load_bodies in plugin/modded_bodies.cpp)\nenginesound|on\n"
    return files

def drawn_rims():
    """plain drawn tiles instead of the 127 pictures taken in the game: the page Wheels needs one picture for each rim, its name is the rim's number in the game"""
    from PIL import Image, ImageDraw, ImageFont
    import math
    out = {}; font = ImageFont.truetype(r"C:\Windows\Fonts\segoeuib.ttf", 60); k = 4; w, h = 111*k, 128*k; x, y = w/2, 54*k
    for i, f in enumerate(sorted((ROOT/"launcher/rims").glob("*.jpg"))):
        p = Image.new("RGB", (w, h), "#1d1f23"); d = ImageDraw.Draw(p); n = 5+i % 6
        def ring(r, c): d.ellipse([x-r*k, y-r*k, x+r*k, y+r*k], fill=c)
        ring(50, "#0f1012"); ring(41, "#8b8e96"); ring(37, "#24262b")
        for s in range(n): a = 2*math.pi*s/n-math.pi/2; d.line([x, y, x+38*k*math.cos(a), y+38*k*math.sin(a)], fill="#8b8e96", width=6*k)
        ring(9, "#8b8e96"); ring(5, "#24262b"); d.text((x, 116*k), str(i+1), font=font, fill="#e8e6e1", anchor="mm")
        b = io.BytesIO(); p.resize((111, 128), Image.LANCZOS).save(b, "JPEG", quality=88); out[f"launcher/rims/{f.name}"] = b.getvalue()
    return out

# ---------- 2. what the copies need: other folders, no private paths ----------
MINE = str(ROOT)
def need(rel, t, old, new):
    if old in t: return t.replace(old, new)
    if new in t: return t
    raise SystemExit(f"{rel} was changed: build.py no longer finds {old!r}. Look at clean_text().")
def clean_text(rel, t):
    up = len(rel.split("/"))-1; t = t.replace(f'Path(r"{MINE}")', f"Path(__file__).resolve().parents[{up}]")
    if rel.endswith("/forge.py"):                      # steps that only the test copy of the developer uses
        pass
    net = 'tools/gta5/bin/Release/net8.0/Read.dll"'    # the reader and its own .NET stand in a folder of their own; dotnet.exe is called by its full path, so an installed .NET never comes in
    if rel.endswith("studio/gta5_convert.py"):
        t = need(rel, t, 'parents[1]/"'+net, f'parents[3]/"{READER}/Read.dll"'); t = need(rel, t, '["dotnet",str(reader)', '[str(reader.parent/"dotnet/dotnet.exe"),str(reader)')
        t = t.replace('"Build the optional GTA V reader first. See docs/GTA-V.md."', '"The reader for GTA 5 files is not part of this version of the launcher."')
    if rel.endswith("studio/gta5_convert.py"):
        t, n = re.subn(r'^READER = "(?:old|new)"(?=\r?$)', f'READER = "{"new" if WHICH == "new" else "old"}"', t, flags=re.M)
        if WHICH == "new" and n != 1: raise SystemExit(rel+": the line READER = ... is not there")
    if rel.endswith("studio/gta5_import.py"): t = need(rel, t, 'parents[1]/"'+net, f'parents[3]/"{READER}/Read.dll"'); t = need(rel, t, 'not shutil.which("dotnet")', "False")
    if rel.endswith("scripts/gta5paint.py"): t = need(rel, t, 'R/"src/vehicle-forge/'+net, f'R/"{READER}/Read.dll"'); t = need(rel, t, '["dotnet", str(F)', '[str(F.parent/"dotnet/dotnet.exe"), str(F)')
    if rel == "launcher/steps.py":                     # before the first setup there is no key yet: the window could not open
        a = """(ROOT/"tools/runner-key.txt").read_text().strip()/"VehicleForge/Installed"\n    return sorted("""; t = t.replace(a, a.replace('(ROOT/"tools/runner-key.txt").read_text().strip()', '((ROOT/"tools/runner-key.txt").read_text().strip() if (ROOT/"tools/runner-key.txt").is_file() else "none")'))
        if '"tools/runner-key.txt").read_text().strip()/' in t: raise SystemExit("launcher/steps.py: installed() stops without tools/runner-key.txt")
    if rel.endswith("scripts/gamelivery.py") and "tmpdj4qd32p" in t:      # that folder has another name on every PC: ask Vehicle Forge for it
        t = need(rel, t, 'DONOR=R/"appdata/Local/VehicleForge/References/tmpdj4qd32p/phoenix_hi.zft"', "DONOR=None"); t = need(rel, t, "Car(DONOR.read_bytes())", 'Car(__import__("reference_data").reference("phoenix_hi.zft")[0].read_bytes())')
    return t
def pattern(two):
    """MINE + backslash in any spelling (large or small, / or \\), as bytes; two: UTF-16"""
    one = lambda c: b"[\\\\/]" if c == "\\" else b"["+c.upper().encode()+c.lower().encode()+b"]" if c.isalpha() else re.escape(c.encode())
    return re.compile(b"".join(one(c)+(b"\0" if two else b"") for c in MINE+"\\"))
PATHS = (pattern(False), "ascii"), (pattern(True), "utf-16-le"); CLEANED = {}
def clean_program(rel, d):
    """private folder names in our own exe and dll files (texts for error messages, and the place of the .pdb): overwritten with a neutral folder of the same length, nothing moves"""
    neutral = ("C:\\src\\"+"_"*len(MINE))[:len(MINE)]+"\\"; n = 0
    for p, code in PATHS: d, k = p.subn(lambda m: neutral.encode(code), d); n += k
    if n: CLEANED[rel] = n
    return d

# ---------- 3. Python, Qt, .NET ----------
STDLIB_OUT = {"test", "idlelib", "tkinter", "turtledemo", "ensurepip", "lib2to3", "site-packages", "__pycache__", "pydoc_data", "venv", "turtle.py", "sqlite3", "curses", "dbm", "msilib"}
DLLS_OUT = re.compile(r"^(_test.*|_tkinter|tcl.*|tk.*|_ctypes_test|_sqlite3|sqlite3|_msi|xx.*|zlib1)\.", re.I)
QT = ("QtCore", "QtGui", "QtWidgets", "QtOpenGL", "QtOpenGLWidgets")
QT_PLUGINS = ("platforms/qwindows.dll", "platforms/qoffscreen.dll", "styles/qmodernwindowsstyle.dll", "styles/qwindowsvistastyle.dll", "imageformats/qjpeg.dll", "imageformats/qico.dll", "imageformats/qgif.dll", "imageformats/qwebp.dll")
SITE_OUT = {"numpy": r"(^|/)tests(/|$)|^(f2py|_pyinstaller|distutils|doc|_core/include|_core/lib|random/lib|random/_examples)(/|$)|\.(pyi|lib|pxd|pyx|h|c|a|ini)$", "numpy.libs": "^$", "PIL": r"\.pyi$|^_imagingtk|^_tkinter_finder", "OpenGL": r"^(DLLS|Tk|GLUT|GLE|EGL|GLES[123]?|GLX|WGL|osmesa|raw/(EGL|GLES[123]?|GLX|GLUT|GLE|osmesa))(/|$)",
            "zopfli": r"\.pyi$", "zopfli.libs": "^$", "mmh3": r"\.pyi$", "shiboken6": r"\.(pyi|lib)$|^(include|lib)/"}
def put(a, b): b.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(a, b)
def python(to):
    """a Python of its own: the standard library in python312.zip (as in the small Python for Windows of python.org), the packages beside it. Python 3.12 puts the folders of an installed 3.12 (registry) into its list and starts with a site.py that is frozen in the DLL, so sitecustomize.py in the zip takes everything out of the list that is not in this folder.
    No python312._pth: with it Python would ignore PYTHONUTF8 and the folder of the started script, and the build scripts need both"""
    for n in ("python.exe", "pythonw.exe", "python3.dll", "python312.dll", "vcruntime140.dll", "vcruntime140_1.dll"): put(BASE/n, to/n)
    for f in (BASE/"DLLs").iterdir():
        if f.suffix.lower() in (".pyd", ".dll") and not DLLS_OUT.match(f.name): put(f, to/"DLLs"/f.name)
    with tempfile.TemporaryDirectory() as tmp, zipfile.ZipFile(to/"python312.zip", "w", zipfile.ZIP_STORED) as z:
        for f in sorted((BASE/"Lib").rglob("*.py")):
            r = f.relative_to(BASE/"Lib").as_posix(); src = f
            if r.split("/")[0] in STDLIB_OUT or re.search("(^|/)(__pycache__|tests?)/", r): continue
            c = Path(tmp)/"x.pyc"; py_compile.compile(str(src), str(c), dfile=r, doraise=True, invalidation_mode=py_compile.PycInvalidationMode.UNCHECKED_HASH); i = zipfile.ZipInfo(r+"c", (2026, 1, 1, 0, 0, 0)); z.writestr(i, c.read_bytes())
        own = "# THRAGG's Car Import Garage: nothing from another Python on this PC\nimport os, site, sys\nown = os.path.normcase(os.path.abspath(sys.prefix))+os.sep\nsys.path[:] = [p for p in sys.path if (os.path.normcase(os.path.abspath(p))+os.sep).startswith(own)]\nsite.ENABLE_USER_SITE = False\n"
        src = Path(tmp)/"sitecustomize.py"; src.write_text(own, encoding="utf-8"); c = Path(tmp)/"x.pyc"; py_compile.compile(str(src), str(c), dfile="sitecustomize.py", doraise=True, invalidation_mode=py_compile.PycInvalidationMode.UNCHECKED_HASH); z.writestr(zipfile.ZipInfo("sitecustomize.pyc", (2026, 1, 1, 0, 0, 0)), c.read_bytes())
    lib = to/"Lib/site-packages"
    for pack, out in SITE_OUT.items():
        for f in (SITE/pack).rglob("*"):
            r = f.relative_to(SITE/pack).as_posix()
            if f.is_file() and "__pycache__" not in r and not re.search(out, r): put(f, lib/pack/r)
    for f in SITE.glob("*mmh3*.p*"): put(f, lib/f.name)
    q = SITE/"PySide6"
    for n in ["__init__.py", "_config.py", "_git_pyside_version.py", "pyside6.abi3.dll", *(f"{m}.pyd" for m in QT), *(f"Qt6{m[2:]}.dll" for m in QT), *(f.name for p in ("msvcp140*", "vcruntime140*", "concrt140*") for f in q.glob(p+".dll")), *(f"plugins/{n}" for n in QT_PLUGINS)]:
        if (q/n).is_file(): put(q/n, lib/"PySide6"/n)
        elif not n.startswith(("_", "plugins/styles")): raise SystemExit("PySide6 has no "+n)
def reader(to):
    """the reader for GTA 5 files (CodeWalker) with its own .NET 8, one folder that can be left out or deleted as a whole"""
    for f in project(FORGES[0]+"/tools/gta5/bin/Release/net8.0/Read.dll").parent.iterdir():
        if f.suffix.lower() == ".pdb" or f.name == "Read.exe": continue
        put(f, to/f.name)
        if f.suffix == ".dll": (to/f.name).write_bytes(clean_program(f"{READER}/{f.name}", f.read_bytes()))
    for r in ("dotnet.exe", "LICENSE.txt", "ThirdPartyNotices.txt"): put(DOTNET/r, to/"dotnet"/r)
    for d in (f"host/fxr/{NET}", f"shared/Microsoft.NETCore.App/{NET}"):
        if not (DOTNET/d).is_dir(): raise SystemExit(f".NET {NET} is not on this PC")
        for f in (DOTNET/d).rglob("*"):
            if f.is_file() and f.suffix.lower() not in (".pdb", ".xml"): put(f, to/"dotnet"/d/f.relative_to(DOTNET/d))
    put(BASE/"vcruntime140.dll", to/"dotnet/vcruntime140.dll")

# ---------- 4. licenses ----------
def licenses(app, o):
    to = app/"licenses"; to.mkdir(); lmb = ROOT/"src/lmb-0.9.1"; forge = ROOT/FORGES[0]
    def one(name, *files): (to/name).write_text("\n\n".join(Path(f).read_text(encoding="utf-8", errors="replace") for f in files), encoding="utf-8")
    one("Vehicle Forge (GPL-3.0).txt", forge/"LICENSE"); one("Vehicle Forge - notices of others.txt", *(forge/n for n in ("AUTHORS.md", "CREDITS.md", "THIRD_PARTY_NOTICES.md"))); one("LarpMoreBetter (GPL-3.0).txt", lmb/"LICENSE"); one("LarpMoreBetter - credits.txt", lmb/"CREDITS.md"); one("VISE (MIT).txt", ROOT/"src/vise/LICENSE"); one("Vise Forge (MIT).txt", ROOT/"src/vise-forge/LICENSE"); one("OpenRage (MIT).txt", forge/"compiler/OpenRage-LICENSE.txt"); one("Python.txt", BASE/"LICENSE.txt")
    for f in sorted((lmb/"third-party").rglob("*")):
        if f.is_file() and re.match(r"(licen[sc]e|copying|notice)", f.name, re.I): one("LarpMoreBetter - part - "+"-".join(f.relative_to(lmb/"third-party").with_suffix("").parts)+".txt", f)
    for pack in ("numpy", "pillow", "pyopengl", "mmh3", "zopfli"):
        files = [f for d in SITE.glob(pack+"-*.dist-info") for f in sorted(d.rglob("*")) if f.is_file() and re.search("licen|copying|notice", f.name, re.I)]
        if not files: raise SystemExit("no license text of "+pack)
        one(f"Python package {pack}.txt", *files)
    for f in sorted((HERE/"licenses-extra").glob("*.txt")): "SharpDX" in f.name and WHICH != "old" or put(f, to/f.name)      # texts that no package on this PC brings along
    for title, lock in (("LarpMoreBetter", lmb/"Cargo.lock"), ("vehicle-texture-dictionary", forge/"compiler/texture_dictionary/Cargo.lock")): crates(to/f"Rust parts in {title}.txt", lock)
    if WHICH == "old": one("NET 8 runtime (MIT).txt", DOTNET/"LICENSE.txt")
    (app/"ABOUT-THE-SOURCE.txt").write_text(ABOUT.replace("@READER@\n", ABOUT_READER if WHICH == "old" else ""), encoding="utf-8")
def crates(to, lock):
    import tomllib
    texts, none = {}, set()
    for p in tomllib.loads(lock.read_text(encoding="utf-8")).get("package", []):
        d = next(iter((ROOT/"tools/cargo-home/registry/src").glob(f"*/{p['name']}-{p['version']}")), None); files = [f for f in sorted(d.iterdir()) if f.is_file() and re.match(r"(licen[sc]e|copying|notice|unlicense)", f.name, re.I)] if d else []
        if not files and p.get("source"): none.add(p["name"])
        for f in files: texts.setdefault(re.sub(r"\s+\n", "\n", f.read_text(encoding="utf-8", errors="replace").strip()), set()).add(f"{p['name']} {p['version']}")
    to.write_text("\n\n".join("="*78+"\n"+", ".join(sorted(v))+"\n"+"="*78+"\n"+k for k, v in texts.items())+("\n\nWithout a text of their own, see crates.io: "+", ".join(sorted(none)) if none else ""), encoding="utf-8")
ABOUT = """THRAGG's Car Import Garage (early alpha): about the source

This program is a collection of several programs. Their licenses are in the folder "licenses".

GPL-3.0: you may get, change and pass on the source.
- Vehicle Forge by zexrox (folders src/vehicle-forge and src/vehicle-forge-rims). The Python source is here as it runs,
  with our changes. The source of vehicle-texture-dictionary.exe is in compiler/texture_dictionary, the source of
  fastmesh.dll in compiler/native. Vehicle Forge uses code of SixNG (GPL-3.0).
- The launcher (folder launcher) and its scripts (folder tools) work together with Vehicle Forge and are here as source.
- build/main091/larp_runtime.dll: LarpMoreBetter 0.9.1 with our changes. Its source is the
  version 0.9.1 at https://github.com/larp-more-better/larp-more-better with patches/lmb-0.9.1.patch of our source page.
- build/cnf-host/Release/car_host.dll: our start-up part for Tequila and CNF. Its source is in the
  project on GitHub (src/cnf-host).
- build/plugin-final/Release/modded_bodies.asi: our plugin for LarpMoreBetter. Its source is in the
  folder "plugin" of our source page. A few tables of colors in it are short stand-ins there.

Our source page: https://github.com/THRAGGimpactFRAME/THRAGGs-Car-Import-Garage

MIT: VISE, Vise Forge, OpenRage (meshlets).
LGPL-3.0: Qt 6 and PySide6 (folder tools/python/Lib/site-packages/PySide6), unchanged files of the Qt Company.
  You may replace these files with your own build of the same version. Source: https://download.qt.io and https://code.qt.io
Others: Python (PSF license; a file sitecustomize was added so that it only uses its own folder), NumPy, Pillow, PyOpenGL, mmh3,
  zopfli, and the Rust parts named in "licenses".
@READER@
Not in here: files of GTA 6. Some short lists of names and numbers (cars, paint colors) are. The launcher reads what it needs from your own game on your own PC.
In our own program files the name of the folder on the developer's PC was overwritten with a neutral one of the same
length. Nothing else was changed after they were built.
"""
ABOUT_READER = """
Folder gta5-reader: the reader for GTA 5 files. It uses CodeWalker by dexyfex, SharpDX (MIT) and .NET 8 by Microsoft (MIT).
  CodeWalker comes without a license text. You can delete this folder: the launcher then only takes shared cars (.gta6car).
"""

# ---------- 5. checks ----------
KNOWN = re.compile(r"^(api-ms-win-.*|ext-ms-.*|kernel32|user32|gdi32|shell32|advapi32|ole32|oleaut32|ntdll|combase|ws2_32|bcrypt|bcryptprimitives|crypt32|secur32|version|winmm|shlwapi|setupapi|hid|psapi|wintrust|dwmapi|uxtheme|imm32|d3d9|d3d11|d3d12|dxgi|d3dcompiler_47|dwrite|d2d1|dcomp|rpcrt4|iphlpapi|dnsapi|netapi32|userenv|authz|mpr|opengl32|glu32|comdlg32|comctl32|winspool|wtsapi32|shcore|mscoree|ucrtbase|cfgmgr32|powrprof|propsys|icu|icuuc|winhttp|cabinet|ncrypt|normaliz|gdiplus|msvcrt|dbghelp|pdh|mswsock|sspicli|mscms|uiautomationcore|xinput1_4)(\.dll|\.drv)?$", re.I)
LMB_HAS = {"msvcp140.dll", "vcruntime140.dll", "vcruntime140_1.dll"}      # stand in the folder of LMB 0.9.1, next to its larp.exe
def lost_dlls(app):
    """program files that need a file which neither Windows nor the package brings"""
    import pefile
    out = set(); py = app/"tools/python"; lib = py/"Lib/site-packages"
    for f in app.rglob("*"):
        if f.suffix.lower() not in (".exe", ".dll", ".pyd", ".asi") or not f.is_file(): continue
        p = pefile.PE(str(f), fast_load=True); p.parse_data_directories([1, 13])
        dirs = {f.parent, *([py, py/"DLLs", *lib.glob("*.libs"), lib/"PySide6", lib/"shiboken6"] if f.is_relative_to(py) else [app/READER/"dotnet"] if f.is_relative_to(app/READER) else [])}; near = {x.name.lower() for d in dirs if d.is_dir() for x in d.iterdir()}
        out |= {f"{f.relative_to(app).as_posix()} needs {n}" for e in [*getattr(p, "DIRECTORY_ENTRY_IMPORT", []), *getattr(p, "DIRECTORY_ENTRY_DELAY_IMPORT", [])] for n in [e.dll.decode().lower()] if n not in near and not KNOWN.match(n) and not (f.name == "larp_runtime.dll" and n in LMB_HAS)}; p.close()
    return sorted(out)
def ready_made(app):
    """ready-made code for all Python files, without the name of a folder. Ours is checked against the file, so a changed file still counts"""
    for f in app.rglob("*.py"):
        r = f.relative_to(app).as_posix(); own = not r.startswith("tools/python/")
        try: py_compile.compile(str(f), dfile=r, doraise=True, invalidation_mode=py_compile.PycInvalidationMode.CHECKED_HASH if own else py_compile.PycInvalidationMode.UNCHECKED_HASH)
        except py_compile.PyCompileError as e:
            if own: raise SystemExit(f"{r} can't be compiled: {e}")
            print("not compiled:", r)
def needed(app, o):
    """what needed-files.txt of the first setup's helper asks for and the package doesn't have"""
    f = HERE/"needed-files.txt"; have = {x.relative_to(app).as_posix() for x in app.rglob("*") if x.is_file()}; bad = set()
    for l in f.read_text(encoding="utf-8").splitlines() if f.is_file() else ():
        l = re.split(r"\s{2,}|\t", l.strip())[0].split(" or ")[0].strip()
        if not l or l.startswith("#"): continue
        r = re.compile("^"+re.escape(l).replace(r"\*\*", ".*").replace(r"\*", "[^/]*")+"$"); gta5 = lambda t: "/gta5/" in t or t.startswith(READER)
        if not any(r.match(x) for x in have) and not gta5(l): bad.add(l)
        if l.endswith("/**") and l.startswith("src/"): bad |= {t for t in tree(l[:-3]) if t.endswith((".py", ".json", ".dll", ".exe")) and t not in have and not gta5(t)}      # every program part of the folder
    return sorted(bad)

PORTABLE = """THRAGG's Car Import Garage (early alpha), portable version

1. Unpack the whole zip into a normal folder you can write to. Not into a cloud folder, not into the game's folder.
2. Start "THRAGGs Car Import Garage.exe" in it.
3. Choose your LMB 0.9.1 folder when it asks. Make a backup of that folder first, saves included.

Everything stays in this folder: cars, settings, builds. It needs about 2 GB of free space for a build.
The mod itself (modded_bodies.asi) comes along and is put into LMB when you build a car.
To remove it: first take your cars out of the game in the launcher, then delete the folder.
New version: press "Check for updates" at the bottom left in the launcher. Your cars and settings stay.

Guides, source, bug reports: https://github.com/THRAGGimpactFRAME/THRAGGs-Car-Import-Garage
"""
def portable(app, out, version):
    """the same files as in the setup program, as a zip: unpack and start"""
    import pack
    to = out/f"THRAGGs-Car-Import-Garage-Portable-{version}.zip"; top = pack.FOLDER; to.unlink(missing_ok=True)
    names = [f.relative_to(app).as_posix() for f in app.rglob("*") if f.is_file() and f.relative_to(app).as_posix() not in pack.ONCE]; mine = "tools\\installed-files.txt"      # the list that a setup leaves: with it the update button works here too
    with zipfile.ZipFile(to, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        z.writestr(f"{top}/tools/installed-files.txt", f"version\t{version}\n"+"".join(f"file\t{n}\n" for n in sorted(names))+f"file\t{mine}\n")
        z.writestr(f"{top}/READ ME FIRST.txt", PORTABLE.replace("\n", "\r\n"))
        for d in pack.DIRS: z.writestr(zipfile.ZipInfo(f"{top}/{d}/", (2026, 12, 31, 0, 0, 0)), b"")
        for f in sorted(app.rglob("*")):
            if f.is_file(): z.write(f, f"{top}/{f.relative_to(app).as_posix()}")
    return f"{to.stat().st_size/1e6:.1f} MB: {to}"

def main():
    a = argparse.ArgumentParser(); a.add_argument("out", nargs="?", default=str(HERE/"out")); a.add_argument("--version", default=re.search(r'"([\d.]+)"', project("launcher/version.py").read_text(encoding="utf-8"))[1]); a.add_argument("--reader", choices=("old", "new", "none")); a.add_argument("--without-gta5-reader", dest="without", action="store_true"); a.add_argument("--with-rim-pictures", action="store_true"); a.add_argument("--with-engines", action="store_true"); a.add_argument("--no-setup", action="store_true")
    global WHICH
    o = a.parse_args(); m = re.search(r'^READER = "(old|new)"$', project(FORGES[1]+"/studio/gta5_convert.py").read_text(encoding="utf-8"), re.M); WHICH = o.reader or ("new" if m and (o.without or m[1] == "new") else "none" if o.without else "old")
    if WHICH == "new" and not (m and project(FORGES[1]+"/studio/gta5_reader.py")): raise SystemExit("the project has no reader of its own (gta5_reader.py)")
    t0 = time.time(); say = lambda *x: print(f"{time.time()-t0:5.0f} s ", *x, flush=True); out = Path(o.out).resolve(); app = out/"app"
    if app.exists():
        if any(app.iterdir()) and not (app/"ABOUT-THE-SOURCE.txt").is_file() and not (app/"launcher/app.py").is_file(): raise SystemExit(f"{app} is something else: choose another folder")
        shutil.rmtree(app)
    app.mkdir(parents=True); files = wanted(o); say(len(files), "files of the project; reader for GTA 5 files:", WHICH)
    files["launcher/version.py"] = f'VERSION = "{o.version}"\n'.encode()
    for r, f in files.items():
        to = app/r; to.parent.mkdir(parents=True, exist_ok=True); d = f if isinstance(f, bytes) else f.read_bytes()
        if r.endswith(".py"): d = clean_text(r, d.decode("utf-8-sig")).encode("utf-8")
        elif r.endswith((".exe", ".dll", ".asi")): d = clean_program(r, d)
        to.write_bytes(d)
        if not isinstance(f, bytes): os.utime(to, ns=(f.stat().st_mtime_ns,)*2)
    for v in FORGES: put(BASE/"vcruntime140.dll", app/v/"tools/vcruntime140.dll")      # the picture packer needs it, a new PC may not have it
    python(app/"tools/python"); say("Python")
    if WHICH == "old": reader(app/READER); say("reader for GTA 5 files")
    licenses(app, o); ready_made(app); say("licenses, ready-made code"); say("private folder names overwritten in:", CLEANED)
    say("program files that miss something:", lost_dlls(app) or "none"); say("in needed-files.txt but not here:", needed(app, o) or "nothing")
    import scan
    bad = scan.folder(app); [print("  REFUSED", *b) for b in bad[:80]]; say("scan:", f"{len(bad)} problems" if bad else "clean")
    all_ = [f for f in app.rglob("*") if f.is_file()]; say(f"{sum(f.stat().st_size for f in all_)/1e6:.0f} MB in {len(all_)} files: {app}")
    if bad: raise SystemExit("No setup program: the package holds things that must not go out.")
    if not o.no_setup:
        import pack
        exe = pack.setup(app, out, o.version, say); bad = scan.program(exe); [print("  REFUSED", *b) for b in bad]
        if bad: exe.unlink(); raise SystemExit("The setup program was refused.")
        say(f"{exe.stat().st_size/1e6:.1f} MB: {exe}")
        say("portable:", portable(app, out, o.version))
if __name__ == "__main__": main()
