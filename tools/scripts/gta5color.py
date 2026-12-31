"""The first (default) paint color of a GTA V car mod, and the GTA VI paint that comes closest.
usage: gta5color.py <download folder or file> <gta5 model name>   one JSON line
       gta5color.py --all                                         all cars of the project > tools/logs/model-colors.json
import: color_of(download, model) -> dict, gta6_paint(rgb) -> dict
Run with -I -B. Reads the archives in memory: nothing is unpacked, nothing from a download is run."""
import importlib.util, io, json, re, struct, subprocess, sys, zipfile
from pathlib import Path
R = Path(__file__).resolve().parents[2]
_s = importlib.util.spec_from_file_location("gta5_archive", R/"src/vehicle-forge/studio/gta5_archive.py")
A = importlib.util.module_from_spec(_s); _s.loader.exec_module(A)   # the RPF reader the import uses
TAR = r"C:\Windows\System32\tar.exe"   # reads rar; the tar of Git Bash does not
PICTURES = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}
WANTED = re.compile(r"(carvariations|carcols)[^/]*\.meta$", re.I)
SMALL = 16 << 20

# The game's own 160 colors (carcols), number = place in the list. RGB as the game stores it; on a metallic car in the sun it looks lighter.
RGB = """080808 0F0F0F 1C1E21 292C2E 5A5E66 777C87 515459 323B47 333333 1F2226 23292E 121110 050505 121212 2F3233 080808 121212 202224 575961 23292E
323B47 0F1012 212121 5B5D5E 888A99 697187 3B4654 690000 8A0B00 6B0000 611009 4A0A0A 470E0E 380C00 26030B 630012 802800 6E4F2D BD4800 780000
360000 AB3F00 DE7E00 520000 8C0404 4A1000 592525 754231 210804 001207 001A0B 00211E 1F261E 003805 0B4145 418503 0F1F15 023613 162419 2A3625
455C56 000D14 001029 1C2F4F 001B57 3B4E78 272D3B 95B2DB 3E627A 1C3140 0055C4 1A182E 161629 0E316D 395A83 09142E 0F1021 152A52 324654 152563
223BA1 1F1FA1 030E2E 0F1E73 001C32 2A3754 303C5E 3B6796 F5890F D9A600 4A341B A2A827 568F00 57514B 291B06 262117 120D07 332111 3D3023 5E5343
37382B 221918 575036 241309 3B1700 6E6246 998D73 CFC0A5 1F1709 3D311D 665847 F0F0F0 B3B9C9 615F55 241E1A 171413 3B372F 3B4045 1A1E21 5E646B
000000 B0B0B0 999999 B56519 C45C33 47783C BA8425 2A77A1 243022 6B5F54 C96E34 D9D9D9 F0F0F0 3F4228 FFFFFF B01259 F69799 8F2F55 C26610 69BD45
00AEEF 000108 050008 080000 565751 320642 00080F 080808 320642 050008 6B0B00 121710 323325 3B352D 706656 2B302B 414347 6690B5 47391B 47391B""".split()
assert len(RGB) == 160
MATTE = {12, 13, 14, 39, 40, 41, 42, 55, 82, 83, 84, 128, 129, 131, 148, 149, 151, 152, 153, 154, 155}
CLASSIC = {*range(15, 27), *range(43, 49), *range(56, 61), *range(75, 82), *range(85, 88), *range(108, 111), *range(113, 117),   # "util" and "worn"
           121, 122, 123, 124, 126, 127, 130, 132, 133, 134, 138, 139, 140, 144, 147, 156, 157}
PALETTE = [([int(h[i:i+2], 16) for i in (0, 2, 4)], "chrome" if n == 120 else "matte" if n in MATTE else "classic" if n in CLASSIC else "metallic") for n, h in enumerate(RGB)]


def small_rpf(stream):
    """a copy of the archive with only the files needed here: some hold 600 MB with the data files at the end. Read once, front to back"""
    head = stream.read(16)
    if len(head) < 16 or head[:4] != b"7FPR" or head[12:] not in (b"OPEN", bytes(4)): raise ValueError("encrypted or not a GTA V archive")
    count, size = struct.unpack_from("<II", head, 4)
    if count > 100000 or size > SMALL: raise ValueError("invalid archive directory")
    toc = bytearray(stream.read(16*count)); first = bytes(toc); names = stream.read(size); at, rows = 16 + 16*count + size, []; base = at + -at % 512
    if len(toc) + len(names) + 16 != at: raise ValueError("archive cut off")
    for i in range(count):
        off, flags, a, _ = struct.unpack_from("<4I", toc, 16*i)
        if flags == 0x7fffff00: continue   # a folder
        toc[16*i+2:16*i+16] = bytes(3) + (base//512).to_bytes(3, "little") + bytes(8)   # empty, unless it is wanted (below)
        if flags >> 31: continue   # a model or picture file
        name = names[off & 65535:].split(b"\0", 1)[0].decode("utf8", "replace").lower()
        rows.append(((flags >> 8 & 0x7fffff)*512, int.from_bytes(first[16*i+2:16*i+5], "little") or a, i, name))
    meta = [r for r in rows if WANTED.search(r[3])]
    if not any("carvariations" in r[3] for r in meta): meta += [r for r in rows if r[3].endswith(".rpf") and r[1] <= 400 << 20]   # then look into the archives inside
    body = bytearray()
    for pos, length, i, _ in sorted(meta):
        if pos < at: continue
        while at < pos:
            n = len(stream.read(min(1 << 20, pos - at))); at += n
            if not n: raise ValueError("archive cut off")
        toc[16*i:16*i+16] = first[16*i:16*i+16]; toc[16*i+5:16*i+8] = ((base + len(body))//512).to_bytes(3, "little")   # only its place changes
        d = stream.read(length); at += len(d); body += d + bytes(-len(d) % 512)
    wanted = {r[3] for r in meta}
    return b"".join((head, toc, names, bytes(base - 16 - len(toc) - len(names)), body)), wanted


def rpf_metas(name, stream, notes, depth=0):
    """{path: bytes} of the wanted files; archives inside the archive only when the outer one has none"""
    old, found, inner = A.KINDS, {}, []
    try:
        data, wanted = small_rpf(stream); A.KINDS = {".meta", ".rpf"} if any(w.endswith(".rpf") for w in wanted) else {".meta"}
        for p, d in A.rpf(data):
            if p.lower().endswith(".rpf"): inner.append((p, d))
            elif WANTED.search(p): found[f"{name}/{p}"] = d
        del data
    except Exception as e: notes.append(f"{name}: {e}")
    finally: A.KINDS = old
    while inner and depth < 6:
        p, d = inner.pop(0)
        if "/lang/" not in p: found.update(rpf_metas(f"{name}/{p}", io.BytesIO(d), notes, depth + 1))
    return found


def tar(path, member=None):
    cmd = [TAR, "-tf", str(path)] if member is None else [TAR, "-xOqf", str(path), "--", re.sub(r"([*?\[\]\\])", r"\\\1", member)]
    return subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=A.FLAGS)


def containers(path, notes, pictures):
    """one {path: bytes} per place that can hold a car: an .rpf, or a folder with loose .meta files; in the order of the archive"""
    ext = path.suffix.lower()
    if ext == ".rpf":
        with open(path, "rb") as f: yield rpf_metas(path.name, f, notes)
    elif ext in (".zip", ".rar"):
        z = zipfile.ZipFile(path) if ext == ".zip" else None
        if z: names = z.namelist()
        else:
            with tar(path) as p: names = p.stdout.read(4 << 20).decode("utf8", "replace").splitlines()   # one unreadable name in it is no reason to give up
            if not names: notes.append(f"{path.name}: cannot be read")
        def data(n, use):
            if z:
                with z.open(n) as f: return use(f)
            with tar(path, n) as p:
                try: return use(p.stdout)
                finally: p.kill()
        done = set()
        for n in names:
            n = n.replace("\\", "/") if not z else n; low = n.lower(); folder = n.rpartition("/")[0]
            try: A.safe(n)
            except ValueError as e: notes.append(str(e)); continue
            if Path(low).suffix in PICTURES: pictures.append(f"{path.name}/{n}")
            elif low.endswith(".rpf"): yield data(n, lambda f: rpf_metas(f"{path.name}/{n}", f, notes))
            elif WANTED.search(low) and folder not in done:
                done.add(folder)
                yield {f"{path.name}/{m}": data(m, lambda f: f.read(SMALL)) for m in names if WANTED.search(m) and m.rpartition("/")[0] == folder}
            elif low.endswith((".zip", ".rar")): notes.append(f"{path.name}/{n}: an archive inside the archive, not read")


def xml(data):
    """tags of a .meta file as (item text) lookups; regular expressions, because many mods hold broken XML"""
    return re.sub(r"<!--.*?-->", " ", data.decode("utf-8-sig", "replace"), flags=re.S)


def variations(text):
    """[(model, [first color numbers, second, ...])]"""
    out = []
    for part in re.split(r"<modelName>", text, flags=re.I)[1:]:
        lists = [[int(x) for x in re.findall(r"\d+", m)] for m in re.findall(r"<indices[^>]*>(.*?)</indices>", part, re.S | re.I)]
        out.append((part.split("<", 1)[0].strip().lower(), [l for l in lists if l]))
    return out


def own_palette(text):
    """colors a mod brings along in carcols.meta; they take the place of the game's list"""
    m = re.search(r"<Colors>(.*?)</Colors>", text, re.S | re.I); out = []
    for item in re.findall(r"<Item\b.*?</Item>", m[1], re.S | re.I) if m else ():
        c = re.search(r"""<color\s+value\s*=\s*["'](0x[0-9a-f]+|\d+)["']""", item, re.I)
        if not c: return []   # the numbers would shift
        v = int(c[1], 0); k = re.search(r"<metallicID>[^<]*?_(\w+?)\s*</metallicID>", item, re.I); k = k[1].lower() if k else ""
        out.append(([v >> 16 & 255, v >> 8 & 255, v & 255], next((f for f in ("matte", "chrome", "metallic") if f in k), "classic")))
    return out


def color_of(download, model):
    download, model = Path(download).resolve(strict=True), model.lower().removesuffix(".yft"); notes, pictures, near = [], [], {}
    files = [download] if download.is_file() else [p for p in sorted(download.rglob("*")) if p.is_file() and p.resolve().is_relative_to(download)]
    pictures += [str(p.relative_to(download)) for p in files if p.suffix.lower() in PICTURES and download.is_dir()]
    def places():   # what is unpacked already goes first: the same data, faster
        for d in sorted({p.parent for p in files if WANTED.search(p.name)}): yield {str(p): p.read_bytes() for p in files if p.parent == d and WANTED.search(p.name) and p.stat().st_size < SMALL}
        for e in (".rpf", ".zip", ".rar"):
            for p in files:
                if p.suffix.lower() == e:
                    try: yield from containers(p, notes, pictures)
                    except Exception as x: notes.append(f"{p.name}: {x}")
    def result(name, lists, place, meta):
        own = [c for n, d in place.items() if "carcols" in n.lower() for c in own_palette(xml(d))]; table = own or PALETTE; l = lists[0]
        pick = lambda i: table[i] if i < len(table) else PALETTE[i] if i < 160 else None
        a, b = pick(l[0]), pick(l[1] if len(l) > 1 else l[0])
        if not a: notes.append(f"color number {l[0]} is not in the palette"); return None
        r = dict(source="carvariations", primary=a[0], secondary=(b or a)[0], finish=a[1], indices=l, model=name, file=meta)
        six = (l + [0]*6)[:6]; r["colors"] = [(pick(i) or PALETTE[0])[0] for i in six]; r["finishes"] = [(pick(i) or PALETTE[0])[1] for i in six]   # primary, secondary, pearl, wheels, trim, dashboard; a number that is not there is 0 (gta5paint.py)
        if own: r["palette"] = "own"
        return r
    for place in places():
        for f, d in place.items():
            if "carvariations" not in f.lower(): continue
            for name, lists in variations(xml(d)):
                if not lists: continue
                if name == model:
                    r = result(name, lists, place, f)
                    if r: return r
                else: near.setdefault(name, (lists, place, f))
    if len(near) == 1:   # "replace" files carry the name of a game car (baller), the add-on in the same download its own (srt8)
        name, x = next(iter(near.items())); r = result(name, *x)
        if r: r["note"] = f"{model} is not listed; the download has one car, {name}"; return r
    why = f"{model} is not in carvariations (it has {', '.join(sorted(near))})" if near else "no readable carvariations.meta"
    return dict(source="none", primary=None, secondary=None, finish=None, indices=[], reason="; ".join([why, *notes]), pictures=pictures)


def lab(c):
    r, g, b = ((v/255/12.92 if v <= 10.31475 else ((v/255 + .055)/1.055)**2.4) for v in c)
    f = lambda t: t**(1/3) if t > 216/24389 else (24389/27*t + 16)/116
    x, y, z = f((.4124564*r + .3575761*g + .1804375*b)/.95047), f(.2126729*r + .7151522*g + .0721750*b), f((.0193339*r + .1191920*g + .9503041*b)/1.08883)
    return 116*y - 16, 500*(x - y), 200*(y - z)
def delta(a, b): return sum((x - y)**2 for x, y in zip(lab(a), lab(b)))**.5   # CIE76


# our own names for paints of the same slot that are not in the plugin's list yet; others get their color code as a name
LABELS = {0xf67dc2a7: "Blue silver", 0x4d51534e: "Garnet red", 0x6dd1e799: "Ultra blue", 0x3c221160: "Steel gray", 0x0237f55a: "Deep lime"}


def gta6_paint(rgb, limit=12):
    """the nearest paint of the plugin's list; farther than the limit: the nearest item of the same slot. exact_*: the nearest of the slot in any case"""
    text = (R/"plugin/modded_bodies.cpp").read_text("utf-8", "replace").split("kPaints[] = {", 1)[1].split("};", 1)[0]
    named = [(int(m[1], 16), m[2], [int(m[i]) for i in (3, 4, 5)]) for m in re.finditer(r'\{0x(\w+), "([^"]+)"\},\s*// \((\d+), (\d+), (\d+)\)', text)]
    items = re.findall(r"^item (\w+) slot (\w+) rgb (\d+),(\d+),(\d+)", (R/"tools/logs/paint-items.txt").read_text(), re.M)
    slot = {int(i, 16): s for i, s, *_ in items}[named[0][0]]; labels = {i: l for i, l, _ in named}
    every = [(int(i, 16), labels.get(int(i, 16)), list(map(int, c))) for i, s, *c in items if s == slot]
    best = lambda l: min(l, key=lambda p: (round(delta(rgb, p[2]), 3), p[1] is None, p[0]))
    n, e = best(named), best(every); p = n if delta(rgb, n[2]) <= limit else e
    out = dict(gta6_item=f"0x{p[0]:08x}", gta6_label=p[1] or LABELS.get(p[0]) or "#%02x%02x%02x" % tuple(p[2]), gta6_rgb=p[2], delta_e=round(delta(rgb, p[2]), 1), gta6_slot="0x"+slot)
    if p is not n: out.update(plugin_label=n[1], plugin_delta_e=round(delta(rgb, n[2]), 1))
    return out | dict(exact_item=f"0x{e[0]:08x}", exact_rgb=e[2], exact_delta_e=round(delta(rgb, e[2]), 1))


def all_cars():
    """every folder in cars/ whose body the plugin knows (and m240i-test) -> tools/logs/model-colors.json"""
    import mmh3   # the game's number of a model name
    known = {int(l.split("|")[1], 16) for l in (R/"plugin/modded_bodies.txt").read_text("utf-8").splitlines() if l.startswith("body|")}
    known |= {int(h, 16) for h in re.findall(r"0x(\w+)ULL", re.search(r"kHawks\[2\].*?;", (R/"plugin/modded_bodies.cpp").read_text("utf-8", "replace"), re.S)[0], re.I)}
    out = {}
    for car in sorted((R/"cars").iterdir()):
        try: model = json.loads((car/"settings.json").read_text("utf-8"))["model"]; name = json.loads((car/"import.vehicle").read_text("utf-8"))["model"]
        except (OSError, KeyError): continue
        if mmh3.hash64(model.encode(), signed=False)[0] not in known and car.name != "m240i-test": continue
        own = R/"downloads"/car.name; c = color_of(own, name) if own.is_dir() else None
        if not c:   # built from the download of another car
            for d in sorted((R/"downloads").iterdir()):
                c = color_of(d, name)
                if c.get("model") == name.lower(): own = d; break
            else: c = dict(source="none", finish=None, indices=[], reason="no download has this model")
        row = dict(model=model, source=c["source"], rgb=c.get("primary"), finish=c["finish"])
        row |= gta6_paint(c["primary"]) if c.get("primary") else dict(gta6_item=None, gta6_label=None, gta6_rgb=None, delta_e=None)
        out[car.name] = row | dict(indices=c["indices"], secondary=c.get("secondary"), gta5_model=c.get("model", name), download=own.name) | {k: c[k] for k in ("note", "reason") if k in c}
    return out


if __name__ == "__main__":
    if sys.argv[1:] == ["--all"]:
        rows = all_cars(); (R/"tools/logs/model-colors.json").write_text("{\n" + ",\n".join(f" {json.dumps(k)}: {json.dumps(v)}" for k, v in rows.items()) + "\n}\n", encoding="utf-8")
        print(len(rows), "cars > tools/logs/model-colors.json")
    elif len(sys.argv) == 3: print(json.dumps(color_of(sys.argv[1], sys.argv[2])))
    else: sys.exit(__doc__)
