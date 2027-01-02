"""pack.py: makes the setup program out of the folder "app" (build.py calls it). Two small programs from setup.cpp (Visual C++, nothing else), the files packed with Windows' own LZMS behind the first one.
Stream: all files one after the other, cut into blocks. Behind the blocks the list of the files, then 96 bytes that say where the list is. read() is the way back, for scan.py and tests."""
import ctypes, hashlib, os, struct, subprocess, sys
from ctypes import wintypes
from pathlib import Path
HERE = Path(__file__).resolve().parent; NAME = "THRAGG's Car Import Garage"; FOLDER = "THRAGGs Car Import Garage"; EXE = FOLDER+".exe"; MAGIC = b"3DCILPK1"; BLOCK = 48 << 20
UNITS = ("launcher", "licenses", "gta5-reader", "src", "build/main091", "build/plugin-final", "build/cnf-host", "tools/python", "tools/scripts", "tools/scratch-rims", "tools/logs/paint-items.txt", "ABOUT-THE-SOURCE.txt", EXE)      # what an update changes as a whole; all else in the folder belongs to the user
ONCE = ("plugin/modded_bodies.txt",); DIRS = ("cars", "downloads", "appdata/Local", "appdata/Roaming", "tools/logs/launch", "build/laser", "backups")
_c = ctypes.WinDLL("cabinet", use_last_error=True); LZMS = 5
for n in ("CreateCompressor", "CreateDecompressor"): getattr(_c, n).argtypes = [wintypes.DWORD, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]
for n in ("Compress", "Decompress"): getattr(_c, n).argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
_c.SetCompressorInformation.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_size_t]
def squeeze(d):
    h = ctypes.c_void_p(); ok = _c.CreateCompressor(LZMS, None, ctypes.byref(h)); b = wintypes.DWORD(64 << 20); ok = ok and _c.SetCompressorInformation(h, 1, ctypes.byref(b), 4); out = ctypes.create_string_buffer(len(d)+(1 << 20)); n = ctypes.c_size_t()
    ok = ok and _c.Compress(h, bytes(d), len(d), out, len(out), ctypes.byref(n)); _c.CloseCompressor(h)
    if not ok: raise ctypes.WinError(ctypes.get_last_error())
    return out.raw[:n.value]
def widen(d, size):
    h = ctypes.c_void_p(); _c.CreateDecompressor(LZMS, None, ctypes.byref(h)); out = ctypes.create_string_buffer(size); n = ctypes.c_size_t(); ok = _c.Decompress(h, d, len(d), out, size, ctypes.byref(n)); _c.CloseDecompressor(h)
    if not ok or n.value != size: raise ValueError("damaged package")
    return out.raw
_c.CloseCompressor.argtypes = _c.CloseDecompressor.argtypes = [ctypes.c_void_p]

RC = """#include <winver.h>
1 ICON "{icon}"
1 24 "app.manifest"
1 VERSIONINFO FILEVERSION {v} PRODUCTVERSION {v} FILEOS 0x40004 FILETYPE 1
BEGIN BLOCK "StringFileInfo" BEGIN BLOCK "040904b0" BEGIN
VALUE "FileDescription", "{what}"
VALUE "ProductName", "{name}"
VALUE "FileVersion", "{version}"
VALUE "ProductVersion", "{version}"
VALUE "OriginalFilename", "{file}"
END END BLOCK "VarFileInfo" BEGIN VALUE "Translation", 0x409, 1200 END END
"""
MANIFEST = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?><assembly xmlns="urn:schemas-microsoft-com:asm.v1" manifestVersion="1.0"><trustInfo xmlns="urn:schemas-microsoft-com:asm.v3"><security><requestedPrivileges><requestedExecutionLevel level="asInvoker" uiAccess="false"/></requestedPrivileges></security></trustInfo>
<dependency><dependentAssembly><assemblyIdentity type="win32" name="Microsoft.Windows.Common-Controls" version="6.0.0.0" processorArchitecture="*" publicKeyToken="6595b64144ccf1df" language="*"/></dependentAssembly></dependency>
<compatibility xmlns="urn:schemas-microsoft-com:compatibility.v1"><application><supportedOS Id="{8e0f7a12-bfb3-4fe8-b9a5-48fd50a15a9a}"/></application></compatibility><application xmlns="urn:schemas-microsoft-com:asm.v3"><windowsSettings><longPathAware xmlns="http://schemas.microsoft.com/SMI/2016/WindowsSettings">true</longPathAware></windowsSettings></application></assembly>"""
def compile_exe(work, to, version, starter, testing=False):
    """setup.cpp -> a program that needs no other files (/MT) and names no folder of this PC (no .pdb)"""
    work.mkdir(parents=True, exist_ok=True); (work/"app.manifest").write_text(MANIFEST, encoding="utf-8"); (work/"icon.ico").write_bytes((HERE.parents[1]/("launcher-new/icon.ico" if (HERE.parents[1]/"launcher-new").is_dir() else "launcher/icon.ico")).read_bytes()); (work/"setup.cpp").write_bytes(b"\xef\xbb\xbf"+(HERE/"setup.cpp").read_bytes())
    v = ",".join((version.split(".")+["0"]*4)[:4]); (work/"app.rc").write_text(RC.format(icon="icon.ico", v=v, version=version, name=NAME, what=NAME if starter else NAME+" Setup", file=EXE if starter else to.name), encoding="utf-8")
    libs = "user32 gdi32 gdiplus shell32 ole32 advapi32 comctl32 cabinet bcrypt dwmapi uxtheme uuid propsys shlwapi".split(); vc = r"C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat"
    cmd = f'@call "{vc}" >nul\n@rc /nologo app.rc || exit 1\n@cl /nologo /std:c++20 /utf-8 /EHsc /O1 /MT /GS /guard:cf /W3 {"/DSTARTER" if starter else ""} {"/DTESTING" if testing else ""} setup.cpp app.res /Fe:out.exe /link /SUBSYSTEM:WINDOWS /DYNAMICBASE /HIGHENTROPYVA /NXCOMPAT /GUARD:CF /Brepro /DEPENDENTLOADFLAG:0x800 {" ".join(l+".lib" for l in libs)}\n'
    (work/"make.cmd").write_text(cmd, encoding="ascii"); (work/"out.exe").unlink(missing_ok=True); r = subprocess.run(["cmd", "/d", "/c", str(work/"make.cmd")], cwd=work, capture_output=True, text=True, errors="replace")
    if not (work/"out.exe").is_file(): raise SystemExit("setup.cpp can't be compiled:\n"+(r.stdout+r.stderr)[-4000:])
    if "warning" in r.stdout: print(r.stdout[-1500:])
    to.write_bytes((work/"out.exe").read_bytes())

def setup(app, out, version, say=print, testing=False, blocks=None):
    """-> the setup program. blocks: [] is filled, or used again (tests: the same files under another setup.cpp)"""
    exe = out/("THRAGGs-Car-Import-Garage-Setup.exe" if not testing else "test-setup.exe"); work = out/"work"; compile_exe(work/"starter", app/EXE, version, True, testing); compile_exe(work/"setup", exe, version, False, testing); say("the two programs:", (app/EXE).stat().st_size >> 10, "and", exe.stat().st_size >> 10, "KB")
    files = [f for f in app.rglob("*") if f.is_file()]; name = lambda f: f.relative_to(app).as_posix(); kind = {".py": 0, ".txt": 1, ".json": 1, ".md": 1, ".pyc": 2, ".zip": 3, ".pyd": 5, ".dll": 6, ".exe": 6}; files.sort(key=lambda f: (kind.get(f.suffix.lower(), 4), name(f)))
    alone = [name(f) for f in files if name(f) not in ONCE and not any(name(f) == u or name(f).startswith(u+"/") for u in UNITS)]
    if alone: raise SystemExit("belongs to no unit (UNITS in pack.py): "+", ".join(alone[:9]))
    units = [u for u in UNITS if (app/u).exists()]; rows = [f"V\t{version}"]+[f"U\t{u}" for u in units]+[f"D\t{d}" for d in DIRS]; at = exe.stat().st_size; buf = bytearray(); raw = 0
    with open(exe, "ab") as w:
        def flush(all_=False):
            nonlocal at, buf
            while len(buf) >= BLOCK or all_ and buf: part = bytes(buf[:BLOCK]); del buf[:BLOCK]; z = squeeze(part); w.write(z); rows.append(f"B\t{at}\t{len(z)}\t{len(part)}"); at += len(z); say(f"packed {raw-len(buf) >> 20} MB")
        for f in files:
            d = f.read_bytes(); raw += len(d); t = f.stat().st_mtime_ns//100+116444736000000000; rows.append(f"{'O' if name(f) in ONCE else 'F'}\t{len(d)}\t{t}\t{hashlib.sha256(d).hexdigest()}\t{name(f)}"); buf += d; flush()
        flush(True); text = "\n".join(rows).encode(); z = squeeze(text); w.write(z+struct.pack("<8sQQQ64s", MAGIC, at, len(z), len(text), hashlib.sha256(z).hexdigest().encode()))
    return exe
def read(exe):
    """(rows of the list, [(name, bytes)]) of a setup program, everything checked"""
    d = Path(exe).read_bytes(); m, at, small, big, sha = struct.unpack("<8sQQQ64s", d[-96:]); z = d[at:at+small]
    if m != MAGIC or hashlib.sha256(z).hexdigest() != sha.decode(): raise ValueError("no package in "+str(exe))
    rows = [l.split("\t") for l in widen(z, big).decode().split("\n")]; b = b"".join(widen(d[int(r[1]):int(r[1])+int(r[2])], int(r[3])) for r in rows if r[0] == "B"); out = []; p = 0
    for r in rows:
        if r[0] in "FO": part = b[p:p+int(r[1])]; p += len(part); out.append((r[4], part)); assert hashlib.sha256(part).hexdigest() == r[3], r[4]
    return rows, out, d[:min(int(r[1]) for r in rows if r[0] == "B")]
