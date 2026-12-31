"""scan.py <folder or setup .exe>: refuses a package that holds something private or something that must not go out. Exit code 1 and one line for each find.
Words are looked for in every file, large and small letters, also as UTF-16, inside zip files (also zip in zip) and packed picture texts."""
import io, marshal, os, re, sys, zipfile, zlib
from pathlib import Path
WORDS = [re.escape(w) for w in (os.environ.get("USERNAME") or "no user name", *filter(None, os.environ.get("RCB_PRIVATE_WORDS", "").split(";")))]+[r"[\\/]\.cline[\\/]"]      # RCB_PRIVATE_WORDS: more words that must not go out, with ; between them
USERS = rb"[A-Za-z]:(?:\\\\|\\|/)Users(?:\\\\|\\|/)([A-Za-z0-9_.-]{2,30})"; PUBLIC = {b"public", b"default", b"username", b"user", b"name", b"you", b"yourname", b"runneradmin", b"runner", b"containeradministrator", b"vssadministrator", b"foo", b"me", b"xxx", b"someuser", b"qt", b"barney"}      # build machines and examples in the packages of others
def expr(words): return re.compile(b"|".join(w.encode() for w in words), re.I)
def expr16(words):
    lit = [w.replace("(?<!valida)", "").replace("(?!tate)", "").replace(r"\.", ".").replace(r"[\\/]+", "\\").replace(r"[\\/]", "\\") for w in words]; return re.compile(b"|".join(b"".join(b"["+c.lower().encode()+c.upper().encode()+b"]\0" if c.isalpha() else re.escape(c.encode())+b"\0" for c in w) for w in lit))
ONE, TWO = expr(WORDS), expr16(WORDS); USERS16 = re.compile(rb"[A-Za-z]\0:\0\\\0U\0s\0e\0r\0s\0\\\0((?:[A-Za-z0-9_.-]\0){2,30})")
BAD_PATH = re.compile(r"(^|/)(cars|downloads|appdata|backups|logs|notes|tests?|scratch-(?!rims/)[^/]*|thumbs|\.git[^/]*|statuspage|cargo-home|nuget|venv|obj)(/|$)|(^|/)(setup\.json|runner-key\.txt|HANDOFF[^/]*|CLAUDE[^/]*|history\.md|fits\.txt|cars\.tsv|launcher-window\.json|model-colors\.json|gamelivery\.npz|larp-game-dir\.txt|lmb[^/]*\.toml)$|\.(log|pdb|bak|tmp|new|orig|rej|lnk|url|env|pem|key|pfx)$", re.I)
GAME = re.compile(r"\.(rpf|yft|ytd|ydr|ydd|ymap|ytyp|ymt|zft|ztd|zdr|zdd|zymt|awc|rar|7z|oiv|gta6car|vehicle|glb|gltf|dds|blend|fbx)$", re.I)      # files of the games, of cars or of models
MAY = re.compile(r"^(tools/logs/paint-items\.txt|launcher/engines/[^/]+\.glb)$|^tools/python/Lib/site-packages/")      # paint-items.txt: a list of numbers the color search needs
def words(name, d, depth=0):
    out = []
    for r, code in ((ONE, "utf-8"), (TWO, "utf-16-le")):
        for m in list(r.finditer(d))[:3]: a = max(0, m.start()-30*(1+(code != "utf-8"))); out.append((name, "private word: "+re.sub(r"[^\x20-\x7e]+", "~", d[a:m.end()+60].decode(code, "replace"))[:150]))
    for r, wide in ((re.compile(USERS, re.I), False), (USERS16, True)):
        for m in r.finditer(d):
            u = m[1].replace(b"\0", b"") if wide else m[1]
            if u.lower() not in PUBLIC: out.append((name, "a user's folder: "+m[0].replace(b"\0", b"").decode("ascii", "replace")))
    if d[:4] == b"PK\x03\x04" and depth < 4:
        try:
            with zipfile.ZipFile(io.BytesIO(d)) as z:
                for i in z.infolist(): out += file(f"{name}!{i.filename}", z.read(i), depth+1)
        except (zipfile.BadZipFile, RuntimeError) as e: out.append((name, f"zip file that can't be read: {e}"))
    if d[:8] == b"\x89PNG\r\n\x1a\n":      # texts in pictures may be packed
        p = 8
        while p+8 <= len(d):
            n, t = int.from_bytes(d[p:p+4], "big"), d[p+4:p+8]; body = d[p+8:p+8+n]; p += 12+n
            if t in (b"zTXt", b"iTXt"):
                for i in (body.find(b"\x78"),):
                    try: out += [(name, f) for _, f in words(name, zlib.decompress(body[i:]), depth+1)] if i >= 0 else []
                    except zlib.error: pass
    return out
def file(name, d, depth=0):
    out = []; path = name.split("!")[-1]; lib = "tools/python/" in name
    if not MAY.search(path) and not lib and (BAD_PATH.search(path) or GAME.search(path)): out.append((name, "a kind of file that must not go out"))
    if d[:4] in (b"RPF9", b"9FPR", b"RPF7", b"7FPR", b"RSC9", b"RSC7", b"RSC8", b"8CSR", b"9CSR", b"7CSR"): out.append((name, "a file out of a game"))
    if path.endswith("plugin/modded_bodies.txt") and re.search(rb"^(body|host|look|piece|color|lid|rim|laser|pane|inside)\|", d, re.M): out.append((name, "cars of the developer in the start list"))
    if path.endswith(".pyc"):
        try: c = marshal.loads(d[16:]).co_filename
        except Exception as e: out.append((name, f"ready-made code that can't be read: {e!r}")); c = ""
        if re.match(r"[A-Za-z]:|[\\/]", c): out.append((name, "names a folder of this PC: "+c))
    return out+words(name, d, depth)
def folder(p): p = Path(p); return [x for f in sorted(p.rglob("*")) if f.is_file() for x in file(f.relative_to(p).as_posix(), f.read_bytes())]
def program(p):
    import pack
    rows, files, stub = pack.read(p); return words("(setup program)", stub)+[x for n, d in files for x in file(n, d)]
if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent)); p = Path(sys.argv[1]); bad = folder(p) if p.is_dir() else program(p)
    for b in bad: print("REFUSED", *b)
    print(f"{len(bad)} problems" if bad else "clean"); sys.exit(bool(bad))
