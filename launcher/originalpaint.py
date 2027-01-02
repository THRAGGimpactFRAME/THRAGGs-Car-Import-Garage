"""originalpaint.py: the painting a car file brings with it (its livery pictures), as ordinary picture layers of liveries.json.

A GTA V model paints with the picture of the sampler DiffuseSampler2 of its paint shader (second set of UVs) and with decal sheets that show the same
picture. The conversion keeps neither the first nor can the game show it on paint, so it is read from the car file once more and drawn as seen from each
side. The build, the preview and the mod shop take these like any pictures (liveries.py, pieces.py). The other pictures of the same name series in the
car file (the game of GTA V swaps them) are offered too.

extract(car) reads the car file (slow: run it beside the window, "python originalpaint.py <car folder>") and writes car/original.json + livery/op_*.png
offered(car)  -> the names it found, None = not looked yet
put(car, layers, names, start) -> the list of layers with exactly these paintings"""
import hashlib
import io
import json
import re
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

import liveries

ROOT = Path(__file__).resolve().parents[1]
FILE, NAME, VERSION = "original.json", "Original paint", 1
NEAR = .012                                 # metres a painted surface may lie behind the outermost one (liveries: OUTER)
PIXELS, FINEST = 2048, .0012                # a picture of one side: longest side, and no finer than this (metres)


def is_original(layer):
    """the layers made here (their "cur" starts with four zeros: kept by copies and shared cars, unlike a key of their own)"""
    return str(layer.get("cur") or "").startswith("0000") and not layer.get("curated")


def names_on(layers):
    """the paintings that are on the car, in their order"""
    return list(dict.fromkeys(l.get("design") or NAME for l in layers if is_original(l)))


def _saved(car):
    try:
        d = json.loads((Path(car)/FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return d if isinstance(d, dict) and d.get("v") == VERSION else None


def has_file(car):
    """True when there is a car file to look into (a quick look, nothing is read)"""
    car = Path(car)
    return (car/"source"/"model.yft").is_file() or (car/"import.vehicle").is_file() and _download(car) is not None


def offered(car):
    """the paintings found in the car file: their names; [] = the file has none; None = not looked yet (or its pictures are gone)"""
    d = _saved(car)
    if d is None or any(not (Path(car)/l["image"]).is_file() for p in d["paints"] for l in p["layers"]):
        return None
    return [p["name"] for p in d["paints"]]


def put(car, layers, names, start=True):
    """the list of layers with these paintings of the car file and no other painting of it; start: they come first (on from the start)"""
    found = {p["name"]: p["layers"] for p in (_saved(car) or dict(paints=[]))["paints"]}
    new = [dict(l) for n in names for l in found.get(n) or [x for x in layers if is_original(x) and x.get("design") == n]]
    rest = [l for l in layers if not is_original(l)]
    return new+rest if start else rest+new


# ---------- reading the car file ----------
def _converter():
    F = ROOT/"src/vehicle-forge"
    for p in (F, F/"studio", F/"compiler", F/"research", ROOT/"tools/scripts"):
        if str(p) not in sys.path:
            sys.path.append(str(p))
    import gta5_convert
    return gta5_convert


def _download(car):
    for f, key in ((car/"launcher.json", "download"), (ROOT/"tools/logs/model-colors.json", car.name)):
        try:
            d = json.loads(f.read_text(encoding="utf-8-sig"))
            d = d.get(key) if f.name == "launcher.json" else d.get(key, {}).get("download")
        except (OSError, ValueError, AttributeError):
            continue
        if d and (ROOT/"downloads"/d).is_dir():
            return ROOT/"downloads"/d
    return None


def parts_of(car):
    """{file name: bytes} of the model (its .yft and .ytd files), None when the car file is gone"""
    car = Path(car)
    own = car/"source"
    if (own/"model.yft").is_file():                              # a hand-made car keeps them
        return {f.name: f.read_bytes() for f in own.iterdir() if f.suffix.lower() in (".yft", ".ytd")}
    folder = _download(car)
    if folder is None:
        return None
    G = _converter()
    from gta5_archive import discover
    model = json.loads((car/"import.vehicle").read_text(encoding="utf-8-sig"))["model"].lower()
    files = discover(next((x for x in (folder/"unpacked", folder/"x") if x.is_dir() and any(x.rglob("*.rpf"))), folder))
    rows = list(G.models(files))
    key = next((k for k, _ in rows if k.rsplit("/", 1)[-1].removesuffix(".yft").removesuffix("_hi") == model), None) or next((k for k, _ in rows if model in k.rsplit("/", 1)[-1]), None)
    return G.resources(files, key)[1] if key else None


def _series(name, textures):
    """name and the other pictures of its series (x_sign_2 -> x_sign_1, x_sign_2, ..), the one the shader takes first"""
    stem = re.sub(r"_?\d+$", "", name)
    more = sorted((k for k in textures if k != name and re.fullmatch(re.escape(stem)+r"_?\d+", k)), key=lambda k: int(re.search(r"\d+$", k)[0]))
    return [k for k in [name, *more] if k in textures]


def _picture(path):
    """the picture as it is (RGBA, at most 4096), None when there is nothing on it or it is one flat color all over"""
    G = _converter()
    with G.picture(path, 0) as im:
        im = im.convert("RGBA")
        im.thumbnail((4096, 4096))
        a = np.asarray(im).copy()
    on = a[..., 3] > 127
    if on.sum() < max(64, .0004*on.size) or on.mean() > .98 and a[..., :3][on].std(0).max() < 3:
        return None
    return a


def _scene(car, root, folder, name, signs):
    """triangles of the car file: painted ones {series: (points, uv)} and all of them"""
    G = _converter()

    def tag(material, shader):
        kind = shader.findtext("Name", "").lower()
        S = {p.get("name", "").lower(): p.findtext("Name", "").lower() for p in shader.findall("Parameters/Item") if p.get("type") == "Texture"}
        if "paint" in kind and S.get("diffusesampler2") in signs:
            material["extras"] = dict(sign=signs[S["diffusesampler2"]], uv=1)
        elif "decal" in kind and S.get("diffusesampler") in signs:
            material["extras"] = dict(sign=signs[S["diffusesampler"]], uv=0)
    (folder/"textures.json").write_text("{}", encoding="utf-8")      # no pictures into this file: only shapes are needed, much faster
    G.write_glb(root, folder, folder/"painted.glb", name, None, tag)
    g, b = liveries.read_glb(folder/"painted.glb")
    try:
        s = json.loads((car/"settings.json").read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        s = {}
    skip = {str(x).lower() for x in s.get("exclude") or []}
    painted, everything = {}, []
    for _, x, m in liveries.scene(g):
        label = str(x.get("name", "")).lower()
        if label in skip or label.startswith(("wheel_", "hub_")):
            continue
        for p in g["meshes"][x["mesh"]]["primitives"]:
            v = liveries.accessor(g, b, p["attributes"]["POSITION"]).astype(float) @ m[:3, :3].T+m[:3, 3]
            f = liveries.accessor(g, b, p["indices"]).reshape(-1, 3).astype(np.int64)
            everything.append(v[f])
            e = g["materials"][p["material"]].get("extras") or {}
            if "sign" in e and f"TEXCOORD_{e['uv']}" in p["attributes"]:
                uv = liveries.accessor(g, b, p["attributes"][f"TEXCOORD_{e['uv']}"]).astype(float)
                n = liveries.accessor(g, b, p["attributes"]["NORMAL"]).astype(float) @ np.linalg.inv(m[:3, :3]) if "NORMAL" in p["attributes"] else None
                t = v[f]
                face = np.cross(t[:, 1]-t[:, 0], t[:, 2]-t[:, 0])
                if n is not None:
                    face *= np.where((face*n[f].sum(1)).sum(1) < 0, -1, 1)[:, None]
                face /= np.maximum(np.linalg.norm(face, axis=1), 1e-12)[:, None]
                painted.setdefault(e["sign"], []).append((t, uv[f], face))
    painted = {k: tuple(np.concatenate([r[i] for r in rows]) for i in range(3)) for k, rows in painted.items()}
    return painted, np.concatenate(everything)


def _sample(pic, uv):
    """colors of the picture at uv (wrapping), premultiplied, 0..255"""
    H, W = pic.shape[:2]
    x, y = (uv[:, 0] % 1)*W-.5, (uv[:, 1] % 1)*H-.5
    x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = (x-x0)[:, None], (y-y0)[:, None]
    out = 0.
    for dy, wy in ((0, 1-fy), (1, fy)):
        for dx, wx in ((0, 1-fx), (1, fx)):
            c = pic[(y0+dy) % H, (x0+dx) % W].astype(float)
            c[:, :3] *= c[:, 3:]/255
            out = out+c*wx*wy
    return out


def _view(side, painted, everything, pic):
    """the painting as seen from one side: (RGBA picture, center (u, v), width in metres) or None"""
    views = {k: liveries.SIDES[k][2] for k in liveries.SIDES}
    t, uv, face = painted
    dots = np.stack([face @ v for v in views.values()], 1)
    at = list(views).index
    mine, aside = dots[:, at(side)], dots[:, [at("left"), at("right")]].max(1)
    keep = mine > .2 if side in ("left", "right") else (mine > .15) & (aside <= .3) & (mine >= dots.max(1)-.3)      # the sides first; top, front, back: what they don't see well
    if not keep.any():
        return None
    t, uv = t[keep], uv[keep]
    q, h = liveries.project(side, t), t @ views[side]
    lo, hi = q.reshape(-1, 2).min(0), q.reshape(-1, 2).max(0)
    px = max(float((hi-lo).max())/PIXELS, FINEST)/2             # drawn twice as fine, then halved: smooth edges
    lo = lo-8*px
    W, H = (int(np.ceil((s+16*px)/px/2))*2 for s in hi-lo+0)
    zall = np.full((H//2)*(W//2), -1e9)                         # what lies in front: half as fine is enough
    qa, ha = liveries.project(side, everything), everything @ views[side]
    near = (ha.max(1) > h.min()+NEAR) & (qa.max(1) > lo).all(1) & (qa.min(1) < lo+np.array([W, H])*px).all(1)
    for cell, _, d in liveries.raster(qa[near], ha[near], lo, (W//2, H//2), 2*px):
        np.maximum.at(zall, cell, d)
    zall = np.repeat(np.repeat(zall.reshape(H//2, W//2), 2, 0), 2, 1).ravel()
    z, who = np.full(W*H, -1e9), np.full(W*H, -1, np.int64)
    for cell, r, d in liveries.raster(q, h, lo, (W, H), px):
        np.maximum.at(z, cell, d)
        won = d >= z[cell]
        who[cell[won]] = r[won]
    cells = np.flatnonzero((who >= 0) & (z >= zall-NEAR))
    if not len(cells):
        return None
    r = who[cells]
    p = np.c_[cells % W+.5, cells//W+.5]*px+lo
    a, u, v = q[r, 0], q[r, 1]-q[r, 0], q[r, 2]-q[r, 0]
    d = u[:, 0]*v[:, 1]-u[:, 1]*v[:, 0]
    X = p-a
    k1, k2 = (X[:, 0]*v[:, 1]-X[:, 1]*v[:, 0])/d, (u[:, 0]*X[:, 1]-u[:, 1]*X[:, 0])/d
    at = uv[r, 0]+k1[:, None]*(uv[r, 1]-uv[r, 0])+k2[:, None]*(uv[r, 2]-uv[r, 0])
    out = np.zeros((W*H, 4), np.float32)
    for s in range(0, len(cells), 500_000):
        out[cells[s:s+500_000]] = _sample(pic, at[s:s+500_000])
    out = out.reshape(H, W, 4)
    out = (out[::2, ::2]+out[1::2, ::2]+out[::2, 1::2]+out[1::2, 1::2])/4      # premultiplied, row 0 = lowest
    on = out[..., 3] > 127
    if on.sum()*(2*px)**2 < 4e-4:                                # less than 2 x 2 cm: nothing worth a picture
        return None
    ys, xs = np.nonzero(out[..., 3] > 8)
    x0, x1, y0, y1 = max(0, xs.min()-3), min(out.shape[1], xs.max()+4), max(0, ys.min()-3), min(out.shape[0], ys.max()+4)
    out = out[y0:y1, x0:x1]
    al = out[..., 3:]
    img = np.concatenate([out[..., :3]*255/np.maximum(al, 1e-3), al], -1)
    img = Image.fromarray(np.clip(img+.5, 0, 255).astype(np.uint8)[::-1])
    center = lo+np.array([x0+x1, y0+y1])/2*2*px
    return img, [round(float(c), 4) for c in center], round(float((x1-x0)*2*px), 4), float(on.sum()*(2*px)**2)


def extract(car, say=lambda text: None):
    """reads the car file and writes the pictures of its own paintings; answers their names"""
    car = Path(car)
    G = _converter()
    paints = []
    parts = parts_of(car)
    if parts:
        with tempfile.TemporaryDirectory(dir=car) as tmp:
            tmp = Path(tmp)
            say("Reading the car file")
            root = G.read_source(parts, tmp)
            textures = {k.lower(): v for k, v in json.loads((tmp/"textures.json").read_text()).items()}
            signs, series = {}, {}                              # sampler -> series; series -> picture names
            for shader in root.find("Drawable").find("ShaderGroup/Shaders"):
                S = {p.get("name", "").lower(): p.findtext("Name", "").lower() for p in shader.findall("Parameters/Item") if p.get("type") == "Texture"}
                name = S.get("diffusesampler2")
                if "paint" in shader.findtext("Name", "").lower() and name in textures:
                    stem = re.sub(r"_?\d+$", "", name)
                    series.setdefault(stem, _series(name, textures))
                    signs.update(dict.fromkeys(series[stem], stem))
            if series:
                painted, everything = _scene(car, root, tmp, json.loads((car/"import.vehicle").read_text(encoding="utf-8-sig"))["model"], signs)
                seen = set()
                for stem, names in series.items():
                    if stem not in painted:
                        continue
                    for sign in names:
                        pic = _picture(tmp/textures[sign])
                        if pic is None or (digest := hashlib.sha1(pic.tobytes()).hexdigest()) in seen or len(paints) >= 8:
                            continue
                        seen.add(digest)
                        say(f"Drawing the painting {len(paints)+1}")
                        number, layers = len(paints), []
                        label = NAME if not number else f"{NAME} {number+1}"
                        views = {side: v for side in liveries.SIDES if (v := _view(side, painted[stem], everything, pic))}
                        most = max((v[3] for v in views.values()), default=0)
                        for side, (img, center, width, area) in views.items():
                            if area < .03*most:                 # slivers at an edge: the view that sees them well has them
                                continue
                            data = io.BytesIO()
                            img.save(data, "PNG", compress_level=6)
                            rel = f"livery/op_{hashlib.sha1(data.getvalue()).hexdigest()[:14]}.png"      # never written over: undo may ask for it
                            (car/"livery").mkdir(exist_ok=True)
                            if not (car/rel).is_file():
                                (car/rel).write_bytes(data.getvalue())
                            layers.append(dict(id=f"op{number}{side[:2]}", image=rel, side=side, center=center, width=width, rotate=0, both=False,
                                               on="doors", color=None, flip=False, kind="livery", design=label, cur=f"0000{number:x}"))
                        if layers:
                            paints.append(dict(name=label, sign=sign, layers=layers))
            del root
    (car/FILE).write_text(json.dumps(dict(v=VERSION, paints=paints), indent=1), encoding="utf-8")
    return [p["name"] for p in paints]


def signs(car):
    """the texture names of the paintings (the decal sheets that show them belong to them)"""
    return {p["sign"] for p in (_saved(car) or dict(paints=[]))["paints"]}


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    print(extract(sys.argv[1], say=lambda text: print(text, flush=True)))
