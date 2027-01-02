"""sizedata.py: how big a car is. No window code.
Three cars are compared: the game's car (gamesizes.json, measured from the game's own files by tools/scratch-view/hostsizes.py), the model as its file has it (vehicle.glb),
and the car as it will be built (the model times the size factor of fit.size_of, on the game's wheels). All three are measured by the same functions below.
Axes here are the game's: x to the right, y forward, z up; metres."""
import base64, json, zlib
from pathlib import Path
import numpy as np

HERE = Path(__file__).parent
CELL = .02                                              # one square of an outline picture (m)
VIEWS = dict(side=(1, 2), front=(0, 2), top=(0, 1))      # which two axes a picture shows: across, up
WHEELS = ("lf", "rf", "lr", "rr")


# ---------- measuring ----------
def samples(T, step=.04):
    """points all over the triangles (n,3,3), about every `step` metres"""
    edge = np.linalg.norm(T-np.roll(T, 1, 1), axis=2).max(1); n = np.ceil(edge/step).astype(int).clip(1, 48); out = []
    for i in np.unique(n):
        u, v = np.meshgrid(np.arange(i+1), np.arange(i+1)); ok = u+v <= i; w = np.c_[u[ok], v[ok], i-u[ok]-v[ok]]/i
        out.append((w@T[n == i]).reshape(-1, 3))
    return np.concatenate(out)

def clearance(T, w):
    """the lowest point of the body between the axles, above the ground the wheels stand on. w: {"lf": (x, y, z, radius, width)}"""
    ground = np.mean([w[k][2]-w[k][3] for k in WHEELS])
    front, rear = (w["lf"][1]+w["rf"][1])/2, (w["lr"][1]+w["rr"][1])/2; r = max(w[k][3] for k in WHEELS); half = min(abs(w[k][0]) for k in WHEELS)-max(w[k][4] for k in WHEELS)/2
    y0, y1 = rear+r+.08, front-r-.08
    near = T[(T[:, :, 1].max(1) > y0) & (T[:, :, 1].min(1) < y1)]
    if not len(near): return None
    p = samples(near); p = p[(p[:, 1] > y0) & (p[:, 1] < y1) & (np.abs(p[:, 0]) < half)]
    return float(p[:, 2].min()-ground) if len(p) else None

def numbers(lo, hi, w, clear):
    """the table of one car out of its body box, its wheels and its ground clearance"""
    ground = float(np.mean([w[k][2]-w[k][3] for k in WHEELS]))
    y = lambda a, b: (w[a][1]+w[b][1])/2
    return dict(length=float(hi[1]-lo[1]), width=float(hi[0]-lo[0]), height=float(hi[2]-ground),
                wheelbase=float(y("lf", "rf")-y("lr", "rr")), track_front=float(abs(w["rf"][0]-w["lf"][0])), track_rear=float(abs(w["rr"][0]-w["lr"][0])),
                wheel_front=float(w["lf"][3]+w["rf"][3]), wheel_rear=float(w["lr"][3]+w["rr"][3]), tyre_front=float((w["lf"][4]+w["rf"][4])/2), tyre_rear=float((w["lr"][4]+w["rr"][4])/2),
                clearance=None if clear is None else float(clear))


# ---------- outlines ----------
def bounds(T, w):
    """the box around body and wheels (the picture needs the wheels too)"""
    ground = min(w[k][2]-w[k][3] for k in WHEELS)
    wl = np.array([[w[k][0]-w[k][4]/2, w[k][1]-w[k][3], ground] for k in WHEELS]); wh = np.array([[w[k][0]+w[k][4]/2, w[k][1]+w[k][3], w[k][2]+w[k][3]] for k in WHEELS])
    P = T.reshape(-1, 3); return np.minimum(P.min(0), wl.min(0)), np.maximum(P.max(0), wh.max(0))

def silhouette(T, view, lo, hi):
    """the triangles seen along one axis, filled, as a picture of squares CELL metres wide. Row 0 = the highest; u, v = the place of the left and top edge"""
    from PIL import Image, ImageDraw
    a, b = VIEWS[view]; w, h = (int(np.ceil((hi[i]-lo[i])/CELL))+1 for i in (a, b))
    S = 3; im = Image.new("L", (w*S, h*S), 0); d = ImageDraw.Draw(im)
    X = (T[:, :, a]-lo[a])/CELL*S; Y = (hi[b]-T[:, :, b])/CELL*S
    for x, y in zip(X.tolist(), Y.tolist()): d.polygon([(x[0], y[0]), (x[1], y[1]), (x[2], y[2])], fill=255, outline=255)
    m = np.asarray(im).reshape(h, S, w, S).mean((1, 3)) >= 96
    return dict(w=w, h=h, u=round(float(lo[a]), 3), v=round(float(hi[b]), 3), bits=base64.b64encode(zlib.compress(np.packbits(m).tobytes(), 9)).decode("ascii"))

def bits(o):
    """a stored outline back as a (h, w) array of yes and no"""
    return np.unpackbits(np.frombuffer(zlib.decompress(base64.b64decode(o["bits"])), np.uint8), count=o["w"]*o["h"]).reshape(o["h"], o["w"]).astype(bool)

def outlines(T, w):
    lo, hi = bounds(T, w); return {k: silhouette(T, k, lo, hi) for k in VIEWS}


# ---------- the game's cars ----------
def game_cars():
    """{hash: {"model", "box", "wheels", "clearance", "outline"}}; empty when the file is not there"""
    f = HERE/"gamesizes.json"
    try: key = f.stat().st_mtime_ns
    except OSError: return {}
    if getattr(game_cars, "key", None) != key: game_cars.all = json.loads(f.read_text(encoding="utf-8"))["cars"]; game_cars.key = key
    return game_cars.all

def game(hash_):
    """{"n": numbers, "wheels", "outline", "model"} of one car of the game, or None"""
    c = game_cars().get(hash_)
    if not c: return None
    return dict(n=numbers(c["box"][0], c["box"][1], c["wheels"], c.get("clearance")), wheels=c["wheels"], outline=c["outline"], model=c["model"])


# ---------- the model ----------
def body_file(car, doc):
    """(file, parts left out): an added car's model file; a ready-made car's finished body without pictures (the same metres as its model)"""
    car = Path(car)
    if not doc.get("hand"): return car/"vehicle.glb", doc.get("exclude") or ()
    import steps
    return steps.own_body(car), ()

def triangles(path, exclude=()):
    """the body in one 3D file, without its wheels and the parts left out, in the axes of the game"""
    from glb import Glb
    f = Glb(path); out = []; skip = set(exclude)
    for x, m, wheel in f.walk():
        if "mesh" not in x or wheel or x.get("name") in skip: continue
        for p in f.g["meshes"][x["mesh"]]["primitives"]:
            if "indices" in p: out.append(f.points(p, m)[f.acc(p["indices"]).reshape(-1, 3)])
    if not out: raise ValueError("no body")
    T = np.concatenate(out); return np.stack([T[..., 0], -T[..., 2], T[..., 1]], -1)

def file_wheels(car, doc):
    """the wheels as the car file has them: {"lf": (x, y, z, radius, width)} in game axes. A file without wheels of its own gets the usual size"""
    import fit
    places = doc["wheels"]; f = Path(car)/"vehicle.glb"; m = fit.measure(f if f.is_file() else body_file(car, doc)[0], places, doc.get("exclude") or ()); s = m["scale"]; out = {}
    ax = {e: m["axles"][e] for e in ("front", "rear")}
    for k in WHEELS:
        a, other = (ax["front"], ax["rear"]) if k[1] == "f" else (ax["rear"], ax["front"])
        r = a.get("model_radius") or other.get("model_radius"); w = a.get("model_width") or other.get("model_width")
        x, y, z = places[k]; out[k] = (float(x), float(-z), float(y), float(r/s) if r else .35, float(w/s) if w else .27)
    return out

def model(car, doc):
    """the model as it came: {"T", "wheels", "lo", "hi", "clear", "outline"}. Takes up to some seconds: call it beside the window"""
    T = triangles(*body_file(car, doc)); w = file_wheels(car, doc); P = T.reshape(-1, 3)
    return dict(T=T, wheels=w, lo=P.min(0), hi=P.max(0), clear=clearance(T, w), outline=outlines(T, w))


# ---------- as built ----------
def built_wheels(fitted, k, model_wheels):
    """the game's wheels on the built car: places = the model's times k, moved across as fitted (fit.built_fit) says; sizes = the game sizes in fitted"""
    import fit
    w = {}
    for c in WHEELS:
        x, y, z, r, wd = model_wheels[c]; e = "front" if c[1] == "f" else "rear"
        w[c] = (float(np.sign(x)*(fit.HUB[e]+fitted.get("out_"+e, 0.))), float(y*k), float(z*k), float(fitted.get("radius_"+e) or fit.near(fit.RADII, r*k)), float(fitted.get("width") or fit.near(fit.WIDTHS, wd*k)))
    return w

def built(car, doc, m):
    """the car as the build makes it out of model(): {"k", "mode", "limited", "wheels", "n"}, or None without four wheels"""
    import fit
    s = fit.size_of(car, doc)
    if not s: return None
    k = s["k"]; w = built_wheels(fit.built_fit(car, doc), k, m["wheels"]); size = fit.size_key(doc); mode = size.get("mode") or "old"
    limited = min(abs(s["wheelbase"]-fit.real_size.LIMITS[0]), abs(s["wheelbase"]-fit.real_size.LIMITS[1])) < 5e-4
    # under the body between the axles, measured on the model, grows with k; the ground comes from the game's tyre
    ground = np.mean([w[c][2]-w[c][3] for c in WHEELS]); clear = None
    if m["clear"] is not None: clear = (m["clear"]+np.mean([m["wheels"][c][2]-m["wheels"][c][3] for c in WHEELS]))*k-ground
    return dict(k=k, mode=mode, limited=limited, wheels=w, n=numbers(m["lo"]*k, m["hi"]*k, w, clear), real=size.get("wheelbase") if mode == "real" else None)
