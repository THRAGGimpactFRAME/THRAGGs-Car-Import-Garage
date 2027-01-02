"""fit.py: where the game's wheels must go so that they fill the arches of this body like the model's own wheels did."""
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).parent))
from glb import Glb
BASE = 2.73013                       # wheelbase of the car the bodies are built on (m)
HUB = dict(front=.79044, rear=.76273)   # middle of its wheels from the middle of the car
STOCK_R, STOCK_W = .324, .265
RADII = {.324: "", .3365: "81b0f228", .349: "5da0aa08", .3615: "4b9685f4", .374: "391fe107", .3865: "36e8dc99"}
REAR_ONLY = {.3365: "0089a21f"}
WIDTHS = {.265: "544b1504", .275: "61f4b057", .285: "71a9cfc1", .295: "8436fb70", .305: "51f996f6", .315: "088a841d", .325: "2646bf95", .335: "2d5d4dc2"}
near = lambda table, v: min(table, key=lambda k: abs(k-v))
SIZE = {"mode": "real", "percent": 100}      # a car without the key "size" is built in the real car's size
# the real cars' wheelbases (m), by name and model years: many models are up to 10 % larger than the car they show
REAL = [(r"trackhawk|grand cherokee", 2011, 2022, 2.915), (r"durango", 2011, 2030, 3.043), (r"challenger", 2008, 2024, 2.950), (r"charger", 2015, 2023, 3.058),
        (r"jetta", 2019, 2030, 2.688), (r"\bm2\b", 2023, 2030, 2.747), (r"m240i", 2021, 2030, 2.741), (r"\bm3\b", 2021, 2030, 2.857), (r"\bm4\b", 2021, 2030, 2.857),
        (r"\bm5\b", 2018, 2023, 2.982), (r"purosangue", 0, 3000, 3.018), (r"urus", 0, 3000, 3.003), (r"rs ?q8", 2019, 2030, 2.998), (r"s ?63 (coupe|mafia)", 2015, 2021, 2.945)]
def real_wheelbase(doc):
    """wheelbase of the real car, when its name says which one it is; None else"""
    import re
    name = f"{doc.get('maker') or ''} {doc.get('name') or ''}".lower(); year = int(str(doc.get("year") or 0)[:4]) if str(doc.get("year") or "")[:4].isdigit() else 0
    return next((wb for p, a, b, wb in REAL if re.search(p, name) and (not year or a <= year <= b)), None)
def size_key(doc):
    """doc["size"] as the builder gets it: in mode "real" with the real car's wheelbase"""
    size = dict(doc.get("size") or SIZE)
    if size.get("mode") == "real" and real_wheelbase(doc): size["wheelbase"] = real_wheelbase(doc)
    return size
def _sizes():
    """compiler/real_size.py: the one place where the size of a body as built is worked out (the builder uses it too)"""
    import importlib.util
    spec = importlib.util.spec_from_file_location("real_size", Path(__file__).resolve().parents[1]/"src/vehicle-forge/compiler/real_size.py"); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
real_size = _sizes()

def wheelbase_of(wheels): return abs((wheels["lf"][2]+wheels["rf"][2]-wheels["lr"][2]-wheels["rr"][2])/2)
def size_scale(wheelbase_model, size=None, length=None):
    """k: metres as built per metre of the model"""
    return real_size.scale(wheelbase_model, size or SIZE, length)
def size_of(car, doc):
    """dict(mode, k = as built : model, wheelbase (m, as built), model_wheelbase, ratio = as built : the old size that doc["fit"] is in); None without four wheels"""
    w = doc.get("wheels") or {}
    if len(w) < 4 or not wheelbase_of(w) > 1: return None
    size = size_key(doc); wb = wheelbase_of(w); length = None
    if size.get("mode") == "game":
        car = Path(car); f = (car/"body-own.glb" if (car/"body-own.glb").is_file() else car/"body.glb") if doc.get("hand") else car/"vehicle.glb"
        if f.is_file(): B, _ = read(f, w, doc.get("exclude") or ()); length = float(np.ptp(B[:, 2]))
    k = size_scale(wb, size, length)
    return dict(mode=size.get("mode") or "old", k=float(k), wheelbase=float(k*wb), model_wheelbase=float(wb), ratio=float(k*wb/BASE))
def sized(f, ratio):
    """the wheel choice f (in the old size, as the window holds it) for a car built ratio times as large: the game's nearest tire, and the wheels where the arches are now"""
    if abs(ratio-1) < 1e-3: return dict(f)
    out = dict(f); front = near(RADII, f["radius_front"]*ratio); rear = near(RADII, f["radius_rear"]*ratio)
    if front != rear and not (front == STOCK_R and rear in REAR_ONLY): front = rear = near(RADII, (front+rear)/2)      # as in propose()
    width = near(WIDTHS, min(f["width"]*ratio, .335)); out.update(radius_front=front, radius_rear=rear, width=float(width))
    for a, n in (("front", "out_front"), ("rear", "out_rear")): out[n] = round(float(np.clip((HUB[a]+f[n]+f["width"]/2)*ratio-width/2-HUB[a], -.15, .15)), 3)
    return out
def built_fit(car, doc):
    """doc["fit"] as it goes into the game"""
    s = size_of(car, doc)
    if not s: return dict(doc["fit"])
    if not doc.get("hand"): return sized(doc["fit"], s["ratio"])
    # a ready-made car: the game's list holds the tires as built last time; those it was made with are kept in fit-made.json
    import handcar
    made = handcar.made(car, doc.get("model"))["fit"]; mine = handcar.chosen(car, doc).get("fit") or {}; keys = ("radius_front", "radius_rear", "width")
    out = sized({**doc["fit"], **made_fit(car, made)}, s["ratio"])
    out.update({k: mine[k] for k in keys if k in mine and mine[k] != made[k]})      # a size picked by hand is taken as it is
    return out
def made_fit(car, now):
    """tire radius and width a ready-made car was made with (now: what the game's list says, right as long as it was never built in another size)"""
    import json
    f = Path(car)/"fit-made.json"; old = json.loads(f.read_text(encoding="utf-8")) if f.is_file() else now
    return {k: old[k] for k in ("radius_front", "radius_rear", "width")}

def read(path, wheels, skip=()):
    """body points (skip = node names that are not part of the body) and wheel points, both in metres of the file"""
    f = Glb(path); B, O = [], []; skip = set(skip)
    for x, m, wheel in f.walk():
        if "mesh" not in x: continue
        for p in f.g["meshes"][x["mesh"]]["primitives"]:
            v = f.points(p, m); t = v[f.acc(p["indices"]).reshape(-1, 3)]
            if wheel: O.append(t.reshape(-1, 3))
            elif x.get("name") not in skip: B.append(np.concatenate([t[:, 0], t[:, 1], t[:, 2], (t[:, 0]+t[:, 1])/2, (t[:, 1]+t[:, 2])/2, (t[:, 0]+t[:, 2])/2, t.mean(1)]))
    return np.concatenate(B), (np.concatenate(O) if O else np.zeros((0, 3)))

def _circle(E):
    """(middle, radius, share of the points on it) of the circle that most of these points lie on, or None"""
    best = None; rng = np.random.default_rng(1)
    for _ in range(300):
        a = E[rng.choice(len(E), 3, replace=False)]; M = np.c_[2*a, np.ones(3)]
        if abs(np.linalg.det(M)) < 1e-4: continue
        s = np.linalg.solve(M, (a**2).sum(1)); r = np.sqrt(max(s[2]+s[0]**2+s[1]**2, 0))
        if not .3 < r < .6: continue
        n = (np.abs(np.hypot(*(E-s[:2]).T)-r) < .006).sum()
        if best is None or n > best[0]: best = n, s[:2], r
    if best is None: return None
    on = np.abs(np.hypot(*(E-best[1]).T)-best[2]) < .01; a = E[on]; s = np.linalg.lstsq(np.c_[2*a, np.ones(len(a))], (a**2).sum(1), rcond=None)[0]
    return s[:2], float(np.sqrt(max(s[2]+s[0]**2+s[1]**2, 0))), best[0]/len(E)
def _arch(e, z, y):
    """the wheel arch around (z, y): the innermost points of the body in every direction, and the circle through them"""
    out = None
    for _ in range(5):
        A = np.degrees(np.arctan2(e[:, 1]-y, e[:, 2]-z)); r = np.hypot(e[:, 1]-y, e[:, 2]-z); E = []
        for lo in range(5, 175, 4):
            h = np.flatnonzero((A >= lo) & (A < lo+4) & (r > .27))
            if len(h): E.append(e[h[r[h].argmin()]][[2, 1]])
        out = _circle(np.array(E)) if len(E) >= 12 else None
        if out is None: return None
        z, y = .5*(z+out[0][0]), .5*(y+out[0][1])
    return out
def centres(path, wheels, skip=()):
    """(wheels, [sentences]): the centres of the file, moved to the middle of the wheel arches where the file is clearly wrong. Both sides must agree"""
    P = {k: np.array(v, float) for k, v in wheels.items()}; f = Glb(path); skip = set(skip); near = {k: [] for k in P}; tyre = []; notes = []
    for x, m, wheel in f.walk():
        if "mesh" not in x or not wheel and x.get("name") in skip: continue
        for p in f.g["meshes"][x["mesh"]]["primitives"]:
            t = f.points(p, m)[f.acc(p["indices"]).reshape(-1, 3)]
            if wheel: tyre.append(t.reshape(-1, 3)); continue
            a, b = t.min(1), t.max(1)
            for k, c in P.items():
                s = np.sign(c[0]) or 1; far = b[:, 0] if s > 0 else -a[:, 0]; q = t[(far > abs(c[0])-.02) & (b[:, 2] > c[2]-.62) & (a[:, 2] < c[2]+.62) & (b[:, 1] > c[1]-.12) & (a[:, 1] < c[1]+.7)]
                if not len(q): continue
                n = np.ceil(np.linalg.norm(q-np.roll(q, 1, 1), axis=2).max(1)/.02).astype(int).clip(1, 40)      # points every 2 cm
                for i in np.unique(n):
                    u, v = np.meshgrid(np.arange(i+1), np.arange(i+1)); ok = u+v <= i; w = np.c_[u[ok], v[ok], i-u[ok]-v[ok]]/i; e = (w@q[n == i]).reshape(-1, 3)
                    near[k].append(e[(e[:, 0]*s > abs(c[0])-.02) & (np.abs(e[:, 2]-c[2]) < .62) & (e[:, 1] > c[1]-.12) & (e[:, 1] < c[1]+.7)])
    A = {k: _arch(np.concatenate(near[k]), P[k][2], P[k][1]) if near[k] else None for k in P}; low = 0.
    for a, b, word in (("lf", "rf", "front"), ("lr", "rr", "rear")):
        if a not in P or b not in P or A[a] is None or A[b] is None: continue
        z = (A[a][0][0]+A[b][0][0])/2; d = z-(P[a][2]+P[b][2])/2; on = min(A[a][2], A[b][2])
        if abs(A[a][0][0]-A[b][0][0]) < .02 and abs(d) < .2 and (on >= .9 and abs(d) > .02 or on > .5 and abs(d) > .045):
            P[a][2] = P[b][2] = z; notes.append(f"The {word} wheels sat {abs(d)*100:.0f} cm too far {'back' if d < 0 else 'forward'} in the car file. They are in the middle of the wheel arches now.")
        o = np.concatenate(tyre) if tyre else np.zeros((0, 3)); c = np.array(wheels[a], float); o = np.hypot(o[:, 1]-c[1], o[:, 2]-c[2]); o = o[o < .6]
        if len(o) and on > .75 and abs(A[a][0][1]-A[b][0][1]) < .02: low = max(low, P[a][1]+np.percentile(o, 99.5)+.01-(A[a][0][1]+A[a][1]))      # the file's own tyre must have 1 cm of room above it
    if low > .01:
        for v in P.values(): v[1] -= min(low, .03)
    return {k: [round(float(x), 5) for x in v] for k, v in P.items()}, notes

def measure(path, wheels, skip=()):
    """wheels: {"lf": (x, y, z), ...} centres. Everything returned is in game size (the body is scaled so that its wheelbase fits)."""
    B, O = read(path, wheels, skip); P = {k: np.array(v, float) for k, v in wheels.items()}
    s = BASE/abs((P["lf"][2]+P["rf"][2]-P["lr"][2]-P["rr"][2])/2); out = dict(scale=round(float(s), 4), axles={})
    for name, a, b in (("front", "lf", "rf"), ("rear", "lr", "rr")):
        q = (np.abs(P[a])*[1, 0, 0]+np.abs(P[b])*[1, 0, 0])/2+(P[a]+P[b])/2*[0, 1, 1]
        d = dict(model_center=round(float(q[0]*s), 4)); o = O[np.hypot(O[:, 1]-q[1], O[:, 2]-q[2]) < .6]
        if len(o):
            r = np.hypot(o[:, 1]-q[1], o[:, 2]-q[2])*s; x = np.abs(o[:, 0])*s
            d.update(model_radius=round(float(np.percentile(r, 99.5)), 4), model_width=round(float(np.percentile(x, 99.9)-np.percentile(x[r > np.percentile(r, 80)], .5)), 4), model_face=round(float(np.percentile(x, 99.9)), 4))
        y, z = (B[:, 1]-q[1])*s, (B[:, 2]-q[2])*s; rr = np.hypot(y, z); an = np.degrees(np.arctan2(y, z)); x = np.abs(B[:, 0])*s; lip, room = [], []
        for t in (60, 75, 90, 105, 120):
            k = (np.abs(an-t) < 6) & (x > q[0]*s-.02) & (rr > .28)
            if not k.any(): continue
            n = rr[k].min(); room.append(n); k = (np.abs(an-t) < 6) & (rr > n-.001) & (rr < n+.05) & (x > .6)
            if k.any(): lip.append(x[k].max())
        if lip: d.update(lip=round(float(np.median(lip)), 4), room=round(float(np.median(room)), 4))
        out["axles"][name] = d
    return out

def propose(m):
    """sizes the game has, closest to the model's own wheels, and how far each axle must move out"""
    f, r = m["axles"]["front"], m["axles"]["rear"]; fr = {}
    for n, a in (("front", f), ("rear", r)):
        want = next((v for v in (a.get("model_radius"), f.get("model_radius")) if v and v > .29), a.get("room", .36)-.03)   # many files hold one wheel only
        fr[n] = near(RADII, min(want, a.get("room", 9)-.004) if a.get("room", 9) > .3 else want)
    if fr["front"] != fr["rear"] and not (fr["front"] == STOCK_R and fr["rear"] in REAR_ONLY):   # the game sizes both axles together, except one larger rear size
        fr["front"] = fr["rear"] = near(RADII, (fr["front"]+fr["rear"])/2)
    w = [a["model_width"] for a in (f, r) if a.get("model_width")]; width = near(WIDTHS, min((np.mean(w) if max(w) < 1.15*min(w) else min(w)) if w else .285, .335)); out = []
    for n, a in (("front", f), ("rear", r)):
        face = a["lip"]-.006 if "lip" in a else a.get("model_face", HUB[n]+width/2)
        if "model_face" in a and abs(a["model_face"]-face) > .05: face = a["model_face"]   # the arch could not be read well: the model's own wheel is the better guide
        out.append(round(float(np.clip(face-width/2-HUB[n], -.12, .2)), 3))
    return dict(radius_front=fr["front"], radius_rear=fr["rear"], width=float(width), out_front=out[0], out_rear=out[1])

def from_items(rows):
    """the other way round: the sizes that these shop items give"""
    r = next((k for k, v in RADII.items() if v and v in rows), STOCK_R); back = next((k for k, v in REAR_ONLY.items() if v in rows), r); return dict(radius_front=r, radius_rear=back, width=next((k for k, v in WIDTHS.items() if v in rows), STOCK_W))
def items(w):
    """the shop items that give these sizes"""
    r = [] if w["radius_rear"] == STOCK_R else [REAR_ONLY[w["radius_rear"]] if w["radius_front"] == STOCK_R else RADII[w["radius_rear"]]]
    return r+[WIDTHS[w["width"]]]
