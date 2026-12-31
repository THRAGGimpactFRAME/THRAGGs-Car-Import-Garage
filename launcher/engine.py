"""engine.py: the engine of a car: which parts are its own, how much room there is under the closed hood, and other engines to put in.

    library()                                   [{"id", "name", "size", "tris", "picture", "glb"}]
    own_parts(glb, hood_parts=None)             [{"node", "mat", "tris"}] of the engine the car has itself, [] = none
    kind(glb, hood_parts=None)                  "engine" a real model, "flat" only a plate or a low cover, "none" an empty bay
    room(glb, hood_parts=None, own=None)        free space under the closed hood (own = parts that will be gone; None = own_parts)
    fit(engine, room)                           {"at", "scale", "turn"}: the biggest size that stays inside
    clip(engine, room, at, scale, turn)         (numbers of the triangles that stick out, one sentence for the user)
    merge(glb, engine, at, scale, turn)         puts the engine into an open Glb as node "engine_user"

Axes: those of vehicle.glb: x right, y up, z back (front of the car = negative z), metres. "at" is the middle of the engine.
Parts are addressed as in edits.py. No window and no graphics card needed, so everything here may run in a thread."""
import copy, json, math, re, sys, threading
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).parent))
from glb import Glb
from edits import ranges

HERE = Path(__file__).parent/"engines"
NODE = "engine_user"                        # name of the node merge() adds
CELL, GAP = .02, .02                        # grid of the maps, and air left between the engine and everything around it
BIGGEST = 1.15; MOST = .12
_LID = re.compile("bonnet|hood|motorhaube", re.I)
_lock, _cars, _rooms, _owns, _engines = threading.RLock(), {}, {}, {}, {}


# ---------------------------------------------------------------- helpers
def dots(P, F, step):
    """points spread evenly over triangles, at most `step` apart: (points, triangle of each)"""
    if not len(F): return np.zeros((0, 3), "f4"), np.zeros(0, int)
    p = P[F].astype("f4"); e = np.linalg.norm(p-np.roll(p, -1, 1), axis=2); k = e.argmax(1); r = np.arange(len(F))   # the longest side first
    a, b, c = p[r, k], p[r, (k+1) % 3], p[r, (k+2) % 3]; L = e[r, k]; h = np.linalg.norm(np.cross(b-a, c-a), axis=1)/np.maximum(L, 1e-9)
    size = np.array([1, 2, 3, 4, 6, 8, 12, 16, 24, 32, 48, 64, 96, 128, 192, 256]); up = lambda v: size[np.minimum(np.searchsorted(size, np.ceil(v/step)), len(size)-1)]
    n, m = up(L), up(h); out, who = [a, b, c], [r, r, r]
    for q in np.unique(n*1000+m):
        t = np.flatnonzero(n*1000+m == q); N, M = divmod(int(q), 1000)
        if N == 1: out.append((a[t]+b[t]+c[t])/3); who.append(t); continue
        w = np.array([(i/max(k2, 1)*(1-j/M), j/M) for j in range(M) for k2 in (max(1, math.ceil(N*(1-j/M))),) for i in range(k2+1)], "f4")
        out.append((a[t][:, None]+w[None, :, :1]*(b[t]-a[t])[:, None]+w[None, :, 1:]*(c[t]-a[t])[:, None]).reshape(-1, 3)); who.append(np.repeat(t, len(w)))
    return np.concatenate(out), np.concatenate(who)

def pieces(P, F):
    """number of the connected piece of each triangle (corners at the same place belong together)"""
    q = np.round((P[F.ravel()]-P.min(0))*1e4).astype(np.int64); f = np.unique(q[:, 0] | q[:, 1] << 21 | q[:, 2] << 42, return_inverse=True)[1].reshape(-1, 3); lab = np.arange(f.max()+1)
    while True:
        m = lab[f].min(1); new = lab.copy(); np.minimum.at(new, f.ravel(), np.repeat(m, 3)); new = new[new]
        if (new == lab).all(): return np.unique(lab[f[:, 0]], return_inverse=True)[1]
        lab = new

def _stamp(path): s = Path(path).stat(); return str(Path(path).resolve()).lower(), s.st_mtime_ns, s.st_size
def _key(parts): return None if parts is None else json.dumps([(p["node"], p["mat"], p.get("tris")) if isinstance(p, dict) else tuple(p) for p in parts], default=str)
def _keep(d, k, v, most=6):
    while len(d) >= most: d.pop(next(iter(d)))
    d[k] = v; return v
def _spread(a, how, rounds):
    """fills cells from their neighbours (how = np.minimum or np.maximum)"""
    for _ in range(rounds):
        for ax in (0, 1): f = how(a, np.roll(a, 1, ax)); a = how(f, np.roll(a, -1, ax))
    return a


# ---------------------------------------------------------------- the car
class _Car:
    """all triangles of the car without its wheels: P, F, part of the row list, number inside the piece (edits.py), material"""
    def __init__(self, path):
        g = Glb(path); d = g.g; P, F, R, I, M, at = [], [], [], [], [], 0; self.nodes, self.wheels = [], {}
        for x, m, wheel in g.walk():
            nm = x.get("name", "")
            w = re.match(r"(?:wheel|hub|suspension)_([lr][fr])", nm)
            if w and (nm.startswith("wheel_") or w[1] not in self.wheels) and np.abs(m[:3, 3]).max() > .3: self.wheels[w[1]] = m[:3, 3].copy()
            if "mesh" not in x or wheel or nm == NODE: continue
            self.nodes.append(nm); base = {}
            for q in d["meshes"][x["mesh"]]["primitives"]:
                if q.get("mode", 4) != 4 or "indices" not in q: continue
                f = g.acc(q["indices"]).reshape(-1, 3).astype(np.int64); k = q.get("material", -1); a = base.get(k, 0); base[k] = a+len(f)
                if not len(f): continue
                v = g.points(q, m); f2 = f[:, ::-1] if np.linalg.det(m[:3, :3]) < 0 else f
                P.append(v.astype("f4")); F.append(f2+at); at += len(v); R.append(np.full(len(f), len(self.nodes)-1)); I.append(np.arange(a, a+len(f))); M.append(np.full(len(f), k))
        self.P, self.F, self.R, self.I, self.M = (np.concatenate(z) for z in (P, F, R, I, M)); mats = d.get("materials", []); self.mats = [m.get("name", "") for m in mats]
        at = lambda a: np.array(a+[False])[self.M]
        self.glass = at([m.get("alphaMode") == "BLEND" or "KHR_materials_transmission" in m.get("extensions", {}) or "vehglass" in m.get("name", "") for m in mats])
        self.paint = at([bool(re.match("carpaint|vehicle_paint", n)) for n in self.mats]); self.lamp = at(["emissive" in n for n in self.mats])
        a, b, c = (self.P[self.F[:, i]] for i in range(3)); k = np.cross(b-a, c-a); s = np.linalg.norm(k, axis=1); self.area = s/2; self.normal = k/np.maximum(s, 1e-12)[:, None]; self.middle = (a+b+c)/3
        self.low = [n.lower() for n in self.nodes]
        self.gone = self.is_node(lambda n: re.match(r"(hub|suspension|wheel|brake)_?[lr][fr]", n))       # the game puts its own wheels there
    def is_node(self, test): return np.array([bool(test(n)) for n in self.low]+[False])[self.R]
    def pick(self, parts):
        """triangles of a list of parts (dicts or tuples node, mat, tris)"""
        on = np.zeros(len(self.F), bool)
        for p in parts or ():
            n, m, t = (p["node"], p["mat"], p.get("tris")) if isinstance(p, dict) else p
            q = np.flatnonzero(np.isin(self.R, [i for i, x in enumerate(self.nodes) if x == n]) & ((self.M == m) if m is not None else True)); i = self.I[q]
            if t is not None:
                ok = np.zeros(len(q), bool)
                for a, b in t: ok |= (i >= a) & (i <= b)
                q = q[ok]
            on[q] = True
        return on
    def parts(self, on):
        """the other way round. Nodes of the same name share their numbers in edits.py: only numbers that are right for all of them are given."""
        out = []; name = {n: i for i, n in reversed(list(enumerate(self.nodes)))}; R = np.array([name[n] for n in self.nodes])[self.R]; key = R*100000+self.M+1
        for k in np.unique(key[on]):
            q = np.flatnonzero(key == k); i, s = self.I[q], on[q]; yes = np.unique(i[s]); no = np.unique(i[~s]); yes = yes[~np.isin(yes, no)]
            if len(yes): out.append(dict(node=self.nodes[int(k//100000)], mat=int(k % 100000)-1, tris=None if not len(no) else ranges(yes)))
        return out

def _car(path):
    k = _stamp(path)
    with _lock: return _cars[k] if k in _cars else _keep(_cars, k, _Car(path), 2)

def _hood(car, parts, path):
    """triangles of the hood: from the caller, else from the file next to the car, else by name"""
    if parts:
        on = car.pick(parts)
        if on.any(): return on
    f = Path(path).parent/"body.vehicle"
    if f.is_file():
        try: names = {re.sub("__on_.*", "", x["node"]) if x["node"].startswith("extra") or "__on_" not in x["node"] else "" for x in json.loads(f.read_text(encoding="utf-8-sig"))["config"].get("panels", {}).get("hood", [])}-{""}
        except (ValueError, KeyError, OSError): names = set()
        on = np.array([n in names for n in car.nodes]+[False])[car.R]
        if on.any(): return on
    return car.is_node(_LID.search)


# ---------------------------------------------------------------- looking at the car from many sides
def _ways():
    """(direction to the viewer, its two picture axes, name for the user)"""
    out = []
    for name, d in (("hood", (0, 1, 0)), ("left", (-1, 0, 0)), ("right", (1, 0, 0)), ("front", (0, 0, -1)), ("hood", (0, 1, -1)), ("left", (-1, 0, -1)), ("right", (1, 0, -1)), ("left", (-1, 1, 0)), ("right", (1, 1, 0)),
                    ("hood", (0, .5, -1)), ("left", (-1, .35, -.5)), ("right", (1, .35, -.5)), ("left", (-1, .4, .6)), ("right", (1, .4, .6)), ("hood", (-.5, 1, -.6)), ("hood", (.5, 1, -.6))):
        d = np.array(d, float); d /= np.linalg.norm(d); a = np.cross([0, 0, 1.] if abs(d[1]) > .9 else [0, 1., 0], d); a /= np.linalg.norm(a); out.append((d.astype("f4"), np.stack([a, np.cross(d, a)]).astype("f4"), name))
    return out
WAYS = _ways()

class _Skin:
    """how far out the car reaches, looked at from each of WAYS: one map each. What lies deeper than its cell can not be seen from there."""
    def __init__(self, pts, close=2):
        self.maps = []
        for d, ax, _ in WAYS:
            c = np.floor(pts@ax.T/CELL).astype(int); lo = c.min(0)-3; n = c.max(0)-lo+4; m = np.full(n[0]*n[1], -9., "f4"); c -= lo; np.maximum.at(m, c[:, 0]*n[1]+c[:, 1], pts@d); m = m.reshape(n)
            far = m.copy(); big = _spread(m, np.maximum, close); big = -_spread(-big, np.maximum, close); m = np.where(m < -8, big, np.maximum(m, np.minimum(big, m+.25)))    # small gaps and the holes of a grille count as closed
            self.maps.append((m, lo))
    def out(self, pts, gap):
        """for each point: metres it reaches too far, and from which way (deepest)"""
        best, who = np.full(len(pts), -9., "f4"), np.zeros(len(pts), int)
        for i, ((d, ax, _), (m, lo)) in enumerate(zip(WAYS, self.maps)):
            c = np.floor(pts@ax.T/CELL).astype(int)-lo; n = m.shape; ok = (c >= 0).all(1) & (c[:, 0] < n[0]) & (c[:, 1] < n[1]); s = np.full(len(pts), -9., "f4"); s[ok] = m[c[ok, 0], c[ok, 1]]
            s = np.where(s < -8, pts@d-.5, s); o = pts@d+gap-s; b = o > best; best[b] = o[b]; who[b] = i
        return best, who

def _thin(pts, w=None, cell=.008):
    q = np.floor((pts-pts.min(0))/cell).astype(np.int64); i = np.unique(q[:, 0] | q[:, 1] << 21 | q[:, 2] << 42, return_index=True)[1]; return pts[i] if w is None else (pts[i], w[i])

def _axle(car, path):
    """height, place and radius of the front wheels, and how far in they reach"""
    for f in ("body.vehicle", "import.vehicle"):
        try: w = json.loads((Path(path).parent/f).read_text(encoding="utf-8-sig"))["config"]["wheel_measurements"]; a = [np.array(w[k].get("center") or w[k]["point"], float) for k in ("lf", "rf")]; r = float(w["lf"]["radius"]); break
        except (OSError, KeyError, ValueError, TypeError): pass
    else:
        a = []; r = .36
        for k in ("lf", "rf"):
            t = car.is_node(lambda n: re.match(rf"(hub|suspension|brake)_?{k}", n))
            if t.any(): q = car.P[car.F[t]].reshape(-1, 3); a.append((q.min(0)+q.max(0))/2)
        if not a: q = np.percentile(car.P[car.F[~car.gone]].reshape(-1, 3), (.5, 99.5), axis=0); a = [np.array([.8*(q[1][0]), q[0][1]+.22, q[0][2]+.92])]
    return dict(y=float(np.mean([p[1] for p in a])), z=float(np.mean([p[2] for p in a])), x=float(np.mean([abs(p[0]) for p in a])), r=r)

class _Bay:
    """what lies around the engine: all in car.P axes"""
    def __init__(self, car, hood, path):
        self.car, self.axle = car, _axle(car, path); Q = car.P[car.F[hood]].reshape(-1, 3); a = self.axle
        guess = not hood.any()
        if guess: hood = self.by_shape(car, a); Q = car.P[car.F[hood]].reshape(-1, 3)
        self.hood, self.ok = hood, bool(hood.any())
        if not self.ok: return
        self.lo, self.hi = np.percentile(Q, 1, 0), np.percentile(Q, 99, 0)
        near = ~car.gone & (car.middle[:, 2] < self.hi[2]+.75); self.near = np.flatnonzero(near)
        self.pts, w = dots(car.P, car.F[near], .012); self.of = self.near[w]; self.pts, self.of = _thin(self.pts, self.of)
        n = np.bincount(self.of, minlength=len(car.F)); self.weight = car.area[self.of]/n[self.of]            # what each point stands for, square metres
        self.middle = float((self.lo[0]+self.hi[0])/2); self.middle = 0. if abs(self.middle) < .04 else self.middle
        self.piece = np.full(len(car.F), -1); t = self.near[~hood[self.near] & ~car.glass[self.near] & (car.middle[self.near, 2] < self.hi[2]+.3)]; self.piece[t] = pieces(car.P, car.F[t])
        if guess: more = self.lining(car, hood, self.piece, self.near); self.hood = hood = hood | more; self.piece[more] = -1
    @staticmethod
    def by_shape(car, a):
        """a hood without a name: the largest painted piece in front that is wide, flat and faces up, with what lies right under it"""
        r = np.zeros(len(car.F), bool); t = np.flatnonzero(car.paint & ~car.gone & (car.middle[:, 2] < a["z"]+.95) & (car.middle[:, 1] > a["y"]+.1))
        if not len(t): return r
        k = pieces(car.P, car.F[t]); n = k.max()+1; lo, hi = np.full((n, 3), 9., "f4"), np.full((n, 3), -9., "f4"); p = car.P[car.F[t]]; np.minimum.at(lo, k, p.min(1)); np.maximum.at(hi, k, p.max(1)); d = hi-lo
        up = np.bincount(k, np.maximum(car.normal[t][:, 1], 0)*car.area[t], n); ok = (d[:, 0] > .9) & (d[:, 2] > .6) & (d[:, 2] < 1.9) & (d[:, 1] < .55) & (np.abs(lo+hi)[:, 0] < .2)
        if not ok.any(): return r
        b = np.argmax(np.where(ok, up, -1)); r[t[k == b]] = True; box = (car.middle > lo[b]-[0, .05, 0]).all(1) & (car.middle < hi[b]+[0, .02, 0]).all(1); return r | box & ~car.gone & ~car.glass & ~car.lamp & (np.abs(car.normal[:, 1]) > .5) & _over(car, r)
    @staticmethod
    def lining(car, hood, k, near):
        """plates that lie flat a hand below the hood over a good part of it: its inner side, when the hood was found by its shape"""
        t = near[k[near] >= 0]; under = _over(car, hood, .17)[t]; n = k.max()+1; flat = np.abs(car.normal[t][:, 1]); A = np.bincount(k[t], car.area[t]*flat, n); u = np.bincount(k[t], car.area[t]*flat*under, n)
        return (k >= 0) & np.r_[(u > .3) & (u > .8*A), False][k]
    def number(self): return self.piece.max()+1
    def wall(self, rest, lo, hi, back):
        """a wall across the car between z = lo and hi, seen from the middle of the bay: its place or None. back: the firewall, else the radiator"""
        p, c = self.pts, self.car; low, high = self.axle["y"]+.02, float(np.percentile(p[self.hood[self.of]][:, 1], 30))
        q = rest & ~self.hood[self.of] & (np.abs(p[:, 0]-self.middle) < .36) & (p[:, 1] > low) & (p[:, 1] < high) & (p[:, 2] > lo) & (p[:, 2] < hi) & (np.abs(c.normal[self.of, 2]) > .5)
        if not q.any(): return None
        z = p[q, 2]; full = .72*max(high-low, .2); order = np.argsort(z if back else -z); z = z[order]; cells = np.unique(np.stack([np.floor((p[q, 2][order]-lo)/.02), np.floor(p[q, 0][order]/.03), np.floor(p[q, 1][order]/.03)], 1).astype(int), axis=0)
        n = np.bincount(cells[:, 0], minlength=int((hi-lo)/.02)+4)*9e-4; s = n+np.r_[n[1:], 0]+np.r_[n[2:], 0, 0]; i = np.flatnonzero(s > .30*full)
        if not len(i): return None
        return float(lo+.02*(i[0] if back else i[-1]+3))

def _over(car, hood, deep=.05):
    """triangles right under the painted hood (its inner side)"""
    p, _ = dots(car.P, car.F[hood], .012); lo = p[:, [0, 2]].min(0); c = ((p[:, [0, 2]]-lo)/.02).astype(int); n = c.max(0)+1; m = np.full(n[0]*n[1], -9.); np.maximum.at(m, c[:, 0]*n[1]+c[:, 1], p[:, 1]); m = _spread(m.reshape(n), np.maximum, 1)
    c = ((car.middle[:, [0, 2]]-lo)/.02).astype(int); ok = (c >= 0).all(1) & (c < n).all(1); r = np.zeros(len(car.F), bool); d = m[c[ok, 0], c[ok, 1]]-car.middle[ok, 1]; r[ok] = (d > -.01) & (d < deep); return r

def _bay(path, hood):
    k = _stamp(path), _key(hood)
    with _lock:
        if k not in _rooms: c = _car(path); _keep(_rooms, k, _Bay(c, _hood(c, hood, path), path), 3)
        return _rooms[k]

def _own(b):
    """triangles of the car's own engine"""
    c, a = b.car, b.axle; none = np.zeros(len(c.F), bool)
    if not b.ok: return none
    k = b.piece[b.of]; on = (k >= 0); p, w, k, of = b.pts[on], b.weight[on], k[on], b.of[on]; n = b.number()
    lo, hi = np.full((n, 3), 99., "f4"), np.full((n, 3), -99., "f4"); np.minimum.at(lo, k, p); np.maximum.at(hi, k, p); A = np.bincount(k, w, n); size = hi-lo
    front, back = max(b.lo[2]+.12, a["z"]-.58), min(b.hi[2]+.10, a["z"]+.55); low = a["y"]-.12; half = b.hi[0]-b.middle
    named = np.bincount(k, w*np.array(["engine" in x or x in ("belts", "motor") for x in c.low]+[False])[c.R[of]], n) > .5*A
    bay = (np.abs(p[:, 0]-b.middle) < half-.08) & (p[:, 2] > front-.03) & (p[:, 2] < back+.05) & (p[:, 1] > low-.12)
    core = bay & (np.abs(p[:, 0]-b.middle) < .36)
    inside, central = np.bincount(k, w*bay, n)/np.maximum(A, 1e-9), np.bincount(k, w*core, n)/np.maximum(A, 1e-9); paint = np.bincount(k, w*c.paint[of], n) > .5*A; lamp = np.bincount(k, w*c.lamp[of], n) > .3*A
    maybe = (inside > .93) & ((central > .4) | named & (central > .1)) & (~paint | named | (A < .12) & (size.max(1) > 4*np.partition(size, 1, 1)[:, 1])) & ~lamp & (size[:, 0] < 1.6*half)
    maybe &= ~((size[:, 0] > .75) & (np.minimum(size[:, 1], size[:, 2]) < .05) & (np.maximum(size[:, 1], size[:, 2]) < .5) & ~named)          # rails, seals and radiators across the car
    maybe &= ~((size[:, 2] < .09) & (size[:, 0] > .5) & (size[:, 1] > .2) & ((lo[:, 2] < a["z"]-.3) | (hi[:, 2] > a["z"]+.35)))                # upright walls: radiator, firewall
    maybe &= named | ((lo+hi)[:, 2]/2 < min(b.hi[2]-.06, a["z"]+.47))                                                                         # wipers and what lies below the windscreen
    main = maybe & (lo[:, 2] < a["z"]+.06) & (central > .4)
    if main.any(): maybe &= ((lo+hi)[:, 2]/2 < np.percentile(p[main[k] & (p[:, 1] > hi[main, 1].max()-.12), 2], 98)) | ((lo+hi)[:, 1]/2 < hi[main, 1].max()-.03)                                                  # trays and wiper bits behind the engine and above its cover
    c2 = np.unique(np.floor((p[:, 0]-b.middle)/.02).astype(int)*4000003+np.floor(p[:, 2]/.02).astype(int)+k.astype(np.int64)*(1 << 40)); full = np.bincount((c2+(1 << 39)) >> 40, minlength=n)*4e-4/np.maximum(size[:, 0]*size[:, 2], 1e-6)
    maybe &= ~((size[:, 0] > .75) & (full < .33) & ~named)                                                                                      # the rubber seal around the bay
    maybe &= named | ((lo+hi)[:, 2]/2 > a["z"]-.44)                                                                                             # what is seen through the grille: frames, clips, fans
    maybe &= hi[:, 1] > a["y"]-.02                                                                                                              # below the wheel centres: the underbody
    if not maybe.any(): return none
    q = maybe[k]; out, _ = _Skin(b.pts).out(p[q], 0.); seen = np.bincount(k[q], w[q]*(out > -.012), n)/np.maximum(A, 1e-9); maybe &= seen < .25
    # what is far from the rest (a clip, a bolt, a wiper) does not belong to it: groups of pieces that lie within 2 cm
    q = maybe[k]; g = np.unique(np.c_[np.floor((p[q]-p.min(0))/.02).astype(int)+1, k[q]], axis=0); key = lambda x: x[:, 0] << 40 | x[:, 1] << 20 | x[:, 2]
    if not len(g): return none
    K = key(g); o = np.argsort(K, kind="stable"); K, I = K[o], g[o, 3]; G = g[o]; lab = np.arange(n); first = np.unique(K, return_index=True)[1]; cell = np.repeat(np.arange(len(first)), np.diff(np.r_[first, len(K)])); U = K[first]; pairs = []
    for d in [(x, y, z) for x in (0, 1) for y in (-1, 0, 1) for z in (-1, 0, 1)]:
        t = key(G[:, :3]+np.array(d)); j = np.minimum(np.searchsorted(U, t), len(U)-1); hit = U[j] == t; pairs.append((I[hit], j[hit]))
    while True:                                                  # pieces and cells give each other the smallest number
        old = lab.copy(); m = np.full(len(U), n)
        for i, j in pairs: np.minimum.at(m, j, lab[i])
        for i, j in pairs: np.minimum.at(lab, i, m[j])
        if (lab == old).all(): break
    mass = np.bincount(lab[maybe], A[maybe], n); best = mass.argmax(); main = maybe & (lab == best); z = (lo+hi)[:, 2]/2; keep = main | maybe & (mass[lab] > .12*mass[best]) & (z > lo[main, 2].min()) & (z < hi[main, 2].max())
    q = keep[k] & core & (p[:, 1] > np.percentile(b.pts[b.hood[b.of]][:, 1], 10)-.32); roof = len(np.unique(np.floor(p[q][:, [0, 2]]/.03).astype(int), axis=0))*9e-4 if q.any() else 0                        # how much of the middle it covers, seen from above
    if mass[best] < .3 or roof < .15: return none
    r = none.copy(); t = b.piece >= 0; r[t] = keep[b.piece[t]]; return r

def own_parts(glb_path, hood_parts=None):
    """parts of the engine the car has itself, [] when there is none"""
    b, on = _own_of(glb_path, hood_parts); return b.car.parts(on) if on.any() else []

def _own_of(path, hood):
    b = _bay(path, hood); k = _stamp(path), _key(hood)
    with _lock:
        if k not in _owns: _keep(_owns, k, _own(b))
        return b, _owns[k]

def kind(glb_path, hood_parts=None):
    """"engine": a real model; "flat": only a plate or a low cover; "none": an empty bay"""
    b, on = _own_of(glb_path, hood_parts)
    if not on.any(): return "none"
    p = b.pts[on[b.of]]; lo, hi = np.percentile(p, 3, 0), np.percentile(p, 97, 0); return "engine" if on.sum() > 2500 and hi[1]-lo[1] > .13 else "flat"


# ---------------------------------------------------------------- free space
def room(glb_path, hood_parts=None, own=None):
    """The free space under the closed hood. own: parts that will be gone (list as from own_parts); None = the car's own engine; [] = nothing goes.
    front, back, floor, left, right: limits in metres; top: height map of the underside of the hood; "own": box of the car's engine or None"""
    b = _bay(glb_path, hood_parts); k = "room", _stamp(glb_path), _key(hood_parts), _key(own)
    with _lock:
        if k in _rooms: return _rooms[k]
        r = _room(b, _own_of(glb_path, hood_parts)[1] if own is None else b.car.pick(own)); return _keep(_rooms, k, r, 6)

def _room(b, own):
    if not b.ok: return dict(ok=False, why="No hood was found on this car.")
    c, a, p, of = b.car, b.axle, b.pts, b.of; hood = b.hood[of]; gone = own[of]; rest = ~gone & ~hood & ~c.glass[of]
    # the underside of the hood; crumbs of it (screws, clips) do not count
    q = p[hood]; lo = np.floor(np.array([b.lo[0]-.06, b.lo[2]-.06])/CELL)*CELL; n = np.ceil((np.array([b.hi[0]+.06, b.hi[2]+.56])-lo)/CELL).astype(int); g = np.floor((q[:, [0, 2]]-lo)/CELL).astype(int); ok = (g >= 0).all(1) & (g < n).all(1)
    top = np.full(n[0]*n[1], 9., "f4"); np.minimum.at(top, g[ok, 0]*n[1]+g[ok, 1], q[ok, 1]); top = top.reshape(n); near = _spread(top, np.minimum, 2); top = np.minimum(top, np.where(top > 8, near, 9.)); high = float(np.percentile(top[top < 8], 60))
    has = top < 8; last = np.where(has.any(1), n[1]-1-has[:, ::-1].argmax(1), -1); j = np.arange(n[1])[None]; rear = top[np.arange(n[0]), np.maximum(last, 0)]                 # behind the rear edge of the hood: a hand lower, below the wipers
    top = np.where((last[:, None] >= 0) & (j > last[:, None]-2), np.minimum(top, rear[:, None]-.10), top)
    x, y, z = p.T; m = b.middle; low = a["y"]-.12
    front = b.wall(rest, b.lo[2]-.1, a["z"]-.30, False); front = max(b.lo[2]+.06, a["z"]-.62) if front is None else max(front, b.lo[2]+.04)
    back = b.wall(rest, a["z"]+.15, b.hi[2]+.6, True); back = min(b.hi[2]+.12, a["z"]+.62) if back is None else back
    box = None
    if own.any():
        w = p[gone]; box = np.percentile(w, 1, 0), np.percentile(w, 99, 0); front = min(front, float(box[0][2])-.01); back = max(back, float(box[1][2])+.01)            # where its own engine was there is room
    # the walls left and right: large sheets that stand upright
    k = b.piece[of]; ps = np.where(k >= 0, k, 0); N = b.number(); A = np.bincount(ps[k >= 0], b.weight[k >= 0], N); far = np.zeros(N); np.maximum.at(far, ps[k >= 0], np.abs(x[k >= 0]-m)); big = (A > .2) | (far > b.hi[0]-m)
    up = rest & (k >= 0) & big[ps] & (np.abs(c.normal[of, 0]) > .45) & (y > low) & (y < high) & (np.abs(x-m) > .30) & (z > front) & (z < back); nz, ny = max(int((back-front)/.04), 0)+1, int((high-low)/.04)+1; sides = []
    zs, ys = front+(np.arange(nz)+.5)[:, None]*.04, low+(np.arange(ny)+.5)[None]*.04; wheel = (zs-a["z"])**2+(ys-a["y"])**2 < (a["r"]+.03)**2
    for s in (-1, 1):
        lim = np.where(wheel, min(a["x"]-.17, b.hi[0]-m-.02), b.hi[0]-m-.02); t = up & ((x-m)*s > 0); h = np.zeros((nz, ny, 42)); np.add.at(h, (((z[t]-front)/.04).astype(int), ((y[t]-low)/.04).astype(int), np.minimum(((np.abs(x[t]-m)-.30)/.02).astype(int), 39)), b.weight[t])
        for ax in (0, 1): e = np.concatenate([h.take([0], ax), h, h.take([-1], ax)], ax); i = np.arange(h.shape[ax]); h = e.take(i, ax)+h+e.take(i+2, ax)      # 12 x 12 cm of wall count together
        h = h[..., :-2]+h[..., 1:-1]+h[..., 2:]; hit = h > .30*.0144; sides.append(np.where(hit.any(2), np.minimum(lim, .30+.02*hit.argmax(2)), lim))
    # the lid opens up to its rear edge: an engine that lies further back is not seen
    back = min(back, float(b.hi[2])+.10) if box is None else back
    skin = _Skin(p[~gone & (z < back+.6)])
    return dict(ok=True, front=float(front), back=float(back), floor=float(low), left=-sides[0]+m, right=sides[1]+m, middle=m, top=top, corner=lo, cell=CELL, high=high, axle=a, own=None if box is None else [v.tolist() for v in box],
                size=[float(np.median(sides[0])+np.median(sides[1])), float(high-low), float(back-front)], _skin=skin)


# ---------------------------------------------------------------- the other engines
def library():
    try: x = json.loads((HERE/"engines.json").read_text(encoding="utf-8"))
    except (OSError, ValueError): return []
    return [dict(e, picture=str(HERE/f"{e['id']}.png"), glb=str(HERE/f"{e['id']}.glb")) for e in x if (HERE/f"{e['id']}.glb").is_file()]

def _engine(id):
    """what measuring needs: few = one point per 1.2 cm, rough = one per 3 cm, tri / cell: triangle and few-number of every point, axis = middle of the engine block"""
    f = HERE/f"{id}.glb"; k = _stamp(f)
    with _lock:
        if k in _engines: return _engines[k]
        c = _Car(f); p, t = dots(c.P, c.F, .012); p = np.concatenate([p, c.P[c.F].reshape(-1, 3)]); t = np.r_[t, np.repeat(np.arange(len(c.F)), 3)]
        q = np.floor((p-p.min(0))/.012).astype(np.int64); _, i, back = np.unique(q[:, 0] | q[:, 1] << 21 | q[:, 2] << 42, return_index=True, return_inverse=True)
        link = np.unique(np.c_[back.ravel(), t], axis=0); axis = next((float(x.get("axis", 0)) for x in library() if x["id"] == id), 0.)
        return _keep(_engines, k, dict(few=p[i], rough=_thin(p[i], None, .03), cell=link[:, 0], tri=link[:, 1], n=len(c.F), lo=c.P.min(0), hi=c.P.max(0), axis=axis), 12)

def _turned(p, at, scale, turn):
    if turn: s, k = math.sin(math.radians(turn)), math.cos(math.radians(turn)); p = np.stack([p[:, 0]*k+p[:, 2]*s, p[:, 1], p[:, 2]*k-p[:, 0]*s], 1)
    return (p*scale+np.asarray(at)).astype("f4")

WORDS = {"hood": "through the hood", "left": "through the left side", "right": "through the right side", "front": "at the front", "back": "into the cabin", "floor": "below the car"}
_NAMES = list(WORDS)

def _over_by(r, p, skin=True):
    """for each point: metres it reaches out of the room (below 0 = inside) and through what (number in WORDS)"""
    o = np.stack([p[:, 2]-r["back"]+GAP/2, r["front"]+GAP/2-p[:, 2], r["floor"]-p[:, 1]], 1); w = np.array([4, 3, 5])[o.argmax(1)]; o = o.max(1)
    g = np.floor((p[:, [0, 2]]-r["corner"])/r["cell"]).astype(int); n = r["top"].shape; ok = (g >= 0).all(1) & (g[:, 0] < n[0]) & (g[:, 1] < n[1]); t = np.full(len(p), 9., "f4"); t[ok] = r["top"][g[ok, 0], g[ok, 1]]; t = p[:, 1]+GAP-t; m = t > o; o[m] = t[m]; w[m] = 0
    i = np.clip(((p[:, 2]-r["front"])/.04).astype(int), 0, len(r["left"])-1), np.clip(((p[:, 1]-r["floor"])/.04).astype(int), 0, r["left"].shape[1]-1)
    for s, d in ((1, r["left"][i]-p[:, 0]), (2, p[:, 0]-r["right"][i])): m = d > o; o[m] = d[m]; w[m] = s
    if skin: d, who = r["_skin"].out(p, GAP); m = (d > o) & ((o <= .001) | (d <= .001)); o[m] = np.minimum(d[m], MOST); w[m] = np.array([_NAMES.index(x[2]) for x in WAYS])[who[m]]
    return o, w

def clip(engine_id, room, at, scale=1., turn=0.):
    """(numbers of the engine's triangles that stick out, a sentence for the user)"""
    if not room.get("ok"): return np.zeros(0, int), room.get("why", "")
    e = _engine(engine_id); o, w = _over_by(room, _turned(e["few"], at, scale, turn)); bad = o > .001
    if not bad.any(): return np.zeros(0, int), "Fits."
    v, i = max((float(o[w == i].max()), i) for i in np.unique(w[bad])); much = "more than 10" if abs(v-MOST) < 1e-6 else max(1, round(v*100))
    return np.unique(e["tri"][bad[e["cell"]]]), f"Sticks out {WORDS[_NAMES[i]]}: {much} cm."

def fit(engine_id, room, turn=0.):
    """{"at", "scale", "turn"}: the biggest size up to 1.0 that stays inside, in the middle of the bay, close below the hood. "fits": False = even the smallest one sticks out"""
    e = _engine(engine_id); r = room
    if not r.get("ok"): return dict(at=[0., .3, -1.5], scale=1., turn=float(turn), fits=False)
    base = _turned(e["rough"], (0, 0, 0), 1., turn); full = _turned(e["few"], (0, 0, 0), 1., turn); own = r["own"]; ax = -e["axis"]*math.cos(math.radians(turn)); n = r["top"].shape
    want = (own[0][2]+own[1][2])/2 if own else r["axle"]["z"]-.08
    def ceiling(q):                                                # how high the middle may go
        g = np.floor((q[:, [0, 2]]-r["corner"])/r["cell"]).astype(int); ok = (g >= 0).all(1) & (g[:, 0] < n[0]) & (g[:, 1] < n[1]); t = np.full(len(q), 9.); t[ok] = r["top"][g[ok, 0], g[ok, 1]]; return float((t-GAP-q[:, 1]).min())
    def tries(p, s, places, skin):
        for x, z in places:
            q = p*s; q[:, 0] += x; q[:, 2] += z; y = min(ceiling(q)-.004, (max(r["high"], own[1][1]) if own else r["high"])-.01-q[:, 1].max()); q[:, 1] += y; o, w = _over_by(r, q, False)
            if (o > .001).any() or skin and (_out(r, q) > .001).any(): continue
            yield x, y, z
    for s, reach in sorted(((round(float(s), 3), k) for s in np.arange(1., .29, -.025) for k in (0, 1)), key=lambda v: -v[0]+.15*v[1]):      # reach 1 = far from the usual place: only when it gives much more size
        lo, hi = base.min(0)*s, base.max(0)*s; z0, z1 = r["front"]+GAP-lo[2], r["back"]-GAP-hi[2]
        if z1 < z0: continue
        zs = sorted({float(np.clip(want+d, z0, z1)) for d in (np.arange(-.12, .13, .03) if not reach else np.r_[np.arange(-.36, -.13, .04), np.arange(.16, .37, .04)])}, key=lambda z: abs(z-want)); xs = [r["middle"]+ax*s*k for k in ((1., .66, .33, 0.) if abs(ax) > .01 else (0.,))]
        places = sorted(((x, z) for x in xs for z in zs), key=lambda v: abs(v[0]-xs[0])*1.5+abs(v[1]-want))
        for x, y, z in tries(base, s, places, True):
            for d in (0., .012, .025, .04):                          # the exact check may ask for a little more air
                q = full*s+np.array([x, y-d, z]); o, _ = _over_by(r, q.astype("f4"))
                if not (o > .001).any(): return dict(at=[round(float(v), 4) for v in (x, y-d, z)], scale=round(float(s), 3), turn=float(turn), fits=True)
    s = .3; return dict(at=[r["middle"]+ax*s, r["high"]-.05-float(e["hi"][1])*s, float(np.clip(want, r["front"], r["back"]))], scale=s, turn=float(turn), fits=False)

def _out(r, q): return r["_skin"].out(q, GAP)[0]

def in_the_way(glb_path, hood_parts, engine_id, at, scale=1., turn=0., own=None):
    """loose parts in the engine bay (boxes, hoses) that the other engine would run through: parts list, best hidden together with the car's own engine"""
    b = _bay(glb_path, hood_parts)
    if not b.ok: return []
    mine = _own_of(glb_path, hood_parts)[1] if own is None else b.car.pick(own); q = _turned(_engine(engine_id)["few"], at, scale, turn); lo = q.min(0)-.04; g = np.floor((q[:, [0, 2]]-lo[[0, 2]])/.02).astype(int); n = g.max(0)+3
    low, top = np.full(n, 9., "f4"), np.full(n, -9., "f4"); np.minimum.at(low, (g[:, 0], g[:, 1]), q[:, 1]); np.maximum.at(top, (g[:, 0], g[:, 1]), q[:, 1])                      # the engine as columns
    k = b.piece[b.of]; on = (k >= 0) & ~mine[b.of]; p, k, w = b.pts[on], k[on], b.weight[on]; N = b.number(); A = np.bincount(k, w, N); g = np.floor((p[:, [0, 2]]-lo[[0, 2]])/.02).astype(int); ok = (g >= 0).all(1) & (g < n).all(1); hit = np.zeros(len(p), bool)
    hit[ok] = (p[ok, 1] > low[g[ok, 0], g[ok, 1]]-.005) & (p[ok, 1] < top[g[ok, 0], g[ok, 1]]+.02); a, c = np.full((N, 3), 99., "f4"), np.full((N, 3), -99., "f4"); np.minimum.at(a, k, p); np.maximum.at(c, k, p); size = c-a
    share = np.bincount(k, w*hit, N)/np.maximum(A, 1e-9); half = b.hi[0]-b.middle; take = (share > .22) & (A < .45) & (size[:, 0] < 1.3*half) & (a[:, 2] > b.lo[2]) & (c[:, 2] < b.hi[2]+.05) & (np.maximum(np.abs(a[:, 0]-b.middle), np.abs(c[:, 0]-b.middle)) < half) & (a[:, 1] > b.axle["y"]-.3)
    if not take.any(): return []
    q = take[k]; out, _ = _Skin(b.pts).out(p[q], 0.); take &= np.bincount(k[q], w[q]*(out > -.012), N)/np.maximum(A, 1e-9) < .2; r = np.zeros(len(b.car.F), bool); t = b.piece >= 0; r[t] = take[b.piece[t]]; return b.car.parts(r)


# ---------------------------------------------------------------- into the car
def merge(glb, engine_id, at, scale=1., turn=0.):
    """puts the engine into an open Glb: node "engine_user" in the scene, its points baked, with its own materials and pictures. An earlier one is replaced. Returns the number of the node"""
    g = glb.g; e = Glb(HERE/f"{engine_id}.glb"); d = e.g; new = lambda a, x: (g.setdefault(a, []).append(x), len(g[a])-1)[1]
    for x in g["nodes"]:
        if x.get("name") == NODE: x.pop("mesh", None); x["name"] = NODE+"_old"
    root = g["scenes"][g.get("scene", 0)].setdefault("nodes", []); root[:] = [i for i in root if g["nodes"][i].get("name") != NODE+"_old"]
    pics, mats = {}, {}
    def picture(ref):
        i = d["textures"][ref["index"]]["source"]
        if i not in pics: v = d["bufferViews"][d["images"][i]["bufferView"]]; o = v.get("byteOffset", 0); pics[i] = glb.add_picture(bytes(e.b[o:o+v["byteLength"]]))
        return dict(index=pics[i])
    def material(i):
        if i not in mats:
            m = copy.deepcopy(d["materials"][i]); p = m.get("pbrMetallicRoughness", {})
            for where, name in ((p, "baseColorTexture"), (m, "normalTexture")):
                if name in where: where[name] = picture(where[name])
            mats[i] = new("materials", m)
        return mats[i]
    def points(a, kind):
        a = np.ascontiguousarray(a, "<f4"); x = dict(bufferView=glb.add_bytes(a.tobytes(), 34962), componentType=5126, count=len(a), type=kind)
        if kind == "VEC3": x.update(min=a.min(0).tolist(), max=a.max(0).tolist())
        return new("accessors", x)
    out = []
    for x, m, _ in e.walk():
        if "mesh" not in x: continue
        for p in d["meshes"][x["mesh"]]["primitives"]:
            a = p["attributes"]; n = _turned(e.acc(a["NORMAL"]).astype(float)@np.linalg.inv(m[:3, :3]), (0, 0, 0), 1., turn); n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
            out.append(dict(attributes=dict(POSITION=points(_turned(e.points(p, m), at, scale, turn), "VEC3"), NORMAL=points(n, "VEC3"), TEXCOORD_0=points(e.acc(a["TEXCOORD_0"]), "VEC2")), indices=glb.add_index(e.acc(p["indices"])), material=material(p["material"])))
    root.append(new("nodes", dict(name=NODE, mesh=new("meshes", dict(name=NODE, primitives=out))))); return root[-1]
