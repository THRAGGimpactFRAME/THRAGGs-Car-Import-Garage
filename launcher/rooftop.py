"""rooftop.py: which parts of a car are its roof, for a roof that opens or is left off. By name when the file has a top of its own, else by shape and place.
find(car, doc, names_only) -> {"parts": as in edits.py, "sure": 0..1, "note": short sentence} or None. rear_doors(car, doc) looks harder for rear doors. Axes of vehicle.glb: x right, y up, z back."""
import re
import numpy as np
import carparts
TOP = re.compile(r"soft_?top|hard_?top|rag_?top|convertible|cabrio|kabrio|capota|verdeck|cappott|capotte|roof_?(2|open|fold|soft|hard|up|closed)|(fold|open|soft|hard)(ing|ed)?_?roof|dach_?(auf|zu)|targa", re.I)      # what the authors call a top that opens
NOT = re.compile(r"(convertible|soft_?top|hard_?top|roof|capota|verdeck).*(cover|lid|deck|frame_?low|switch|button|down|stowed)", re.I)
CELL = .03

def rows_of(c, tri, step=.02):
    """points spread over these triangles, and the triangle of each"""
    T = c.T[tri]; L = np.linalg.norm(T-np.roll(T, 1, 1), axis=2).max(1); k = np.ceil(L/step).astype(int).clip(1, 60); P, I = [], []
    for q in np.unique(k):
        a, b = np.meshgrid(np.arange(q+1), np.arange(q+1)); ok = a+b <= q; w = np.c_[a[ok], b[ok], q-a[ok]-b[ok]].astype("f4")/q; on = np.flatnonzero(k == q); P.append((w@T[on]).reshape(-1, 3)); I.append(np.repeat(tri[on], len(w)))
    return np.concatenate(P), np.concatenate(I)

def named(c):
    """the triangles of a top that the author gave a name; it must have the size of a roof"""
    up = {k["name"]: x.get("name", "") for x in c.f.g["nodes"] for i in x.get("children", []) for k in [c.f.g["nodes"][i]] if "name" in k}
    def top(n, deep=6):
        while n and deep:
            if TOP.search(n) and not NOT.search(n): return True
            n, deep = up.get(n), deep-1
        return False
    on = np.array([top(g["node"]) for g in c.g])[c.K]; t = np.flatnonzero(on)
    if not len(t): return None
    a, b = c.box(t); return t if b[0]-a[0] > .8 and b[2]-a[2] > .5 and b[1] > c.b[1]-.25 else None

def grow(on, by):
    """a grid with every filled cell made bigger by its neighbours"""
    for _ in range(by):
        for ax in range(on.ndim): m = on.copy(); s = [slice(None)]*on.ndim; e = list(s); s[ax] = slice(1, None); e[ax] = slice(None, -1); m[tuple(s)] |= on[tuple(e)]; m[tuple(e)] |= on[tuple(s)]; on = m
    return on

def shape(c, W, lids):
    """everything above the lower edge of the windows between the windscreen's top edge and the rear deck, without doors, seats and what stands in the cabin; and no piece that would hang in the air without it"""
    get = lambda *k: np.unique(np.concatenate([np.zeros(0, int), *[c.pick(W[i]["parts"]) for i in k if i in W]])); wind = get("windscreen"); side = get("window_left", "window_right"); rear = get("window_rear")
    if not len(wind) or not len(side): return None
    p = c.T[wind].reshape(-1, 3); x = p[:, 0]; bins = np.digitize(np.abs(x), np.linspace(0, np.abs(x).max(), 9)[1:-1]); e = []
    for b in range(8):
        q = p[bins == b]
        if len(q): k = q[q[:, 1] > q[:, 1].max()-.015]; e.append((np.abs(k[:, 0]).mean(), k[:, 2].max(), k[:, 1].max()))
    e = np.array(e); high = e[:, 2].max(); e = e[e[:, 2] > high-.14]
    for _ in range(3):                                       # a cut-out for the mirror or the rain sensor is no edge
        fit = np.polyfit(e[:, 0], e[:, 1], 2 if len(e) > 4 else 0); ok = e[:, 1] > np.polyval(fit, e[:, 0])-.012
        if ok.all() or ok.sum() < 3: break
        e = e[ok]
    if len(e) > 4 and fit[0] > 0: fit = np.polyfit(e[:, 0], e[:, 1], 0)      # its middle never lies behind its corners
    front = lambda x: np.polyval(fit, np.minimum(np.abs(x), e[:, 0].max()))+.05      # the frame of the windscreen stays
    a, b = c.box(side); belt, back = float(a[1])+.03, float(b[2])
    hatch = False
    if len(rear): ra, rb = c.box(rear); low, end = float(ra[1])+.012, float(rb[2]); hatch = "trunk" in W and len(np.intersect1d(rear, c.pick(W["trunk"]["parts"]))) > .5*len(rear)
    else: low, end = belt, c.zr+.3
    low = max(low, belt); line = lambda z: np.interp(z, [back, max(end, back+.05)], [belt, low]); keep = [k for k in W if k.startswith(("door_", "seat", "steering", "engine", "gauges", "screen", "exhaust", "plate_front", "tail", "reverse", "hood", "windscreen", "mirror"))]+([] if hatch else ["trunk"])
    stay = np.zeros(len(c.T), bool); stay[get(*keep)] = True; far = end+(.6 if hatch else .035); C = c.C; zone = (C[:, 2] > front(C[:, 0])) & (C[:, 2] < far) & (C[:, 1] > line(C[:, 2]))
    # how deep below the outside of the car each triangle lies: from above, from the side, from behind
    P, I = rows_of(c, np.flatnonzero(C[:, 1] > belt-.25)); o = np.array([-1.5, belt-.3, -3.5]); g = np.floor((P-o)/CELL).astype(int); n = g.max(0)+2; ok = (g >= 0).all(1); P, I, g = P[ok], I[ok], g[ok]
    def deep(u, v, h, sign=None):
        top = np.full((n[u], n[v], 2), -np.inf); half = np.zeros(len(P), int) if sign is None else sign; np.maximum.at(top, (g[:, u], g[:, v], half), h); d = top[g[:, u], g[:, v], half]-h; out = np.full(len(c.T), 9.); np.minimum.at(out, I, d); return out
    up, out, rearward = deep(0, 2, P[:, 1]), deep(2, 1, np.abs(P[:, 0]-c.mx), (P[:, 0] > c.mx).astype(int)), deep(0, 1, P[:, 2]); shell = (up < .13) | (out < .13) & (np.abs(C[:, 0]-c.mx) > .35) | (rearward < .1) & (C[:, 2] > back)
    L = c.L; w = c.area; lining = np.bincount(L, w*(up < .07), len(c.n))/c.A > .5; stay &= ~(zone & lining[L] & np.isin(np.arange(len(stay)), get(*[k for k in keep if k.startswith(("seat", "screen", "gauges"))])))      # hooks and handles under the roof are no seats
    pick = zone & (shell | np.isin(np.arange(len(stay)), get("trunk")) if hatch else shell) & ~stay; whole = np.bincount(L, w*zone, len(c.n))/c.A; got = np.bincount(L, w*pick, len(c.n))/np.maximum(np.bincount(L, w*(zone & ~stay), len(c.n)), 1e-9)
    pick |= (zone & ~stay) & (got > .6)[L]; pick &= ~((got < .12) & (whole > .97))[L]      # a piece goes as a whole, or stays as a whole
    # what no longer touches the car goes too, except what hangs on the windscreen's frame
    ground = np.zeros(n, bool); left = ~pick[I]; full = np.zeros(n, bool); full[tuple(g[left].T)] = True; full = grow(full, 1); ground[:, :8] = full[:, :8]; ground[tuple(g[left & stay[I]].T)] = True; ground &= full
    while True:
        new = grow(ground, 1) & full
        if (new == ground).all(): break
        ground = new
    air = np.ones(len(c.n), bool); np.logical_and.at(air, L[I[left]], ~ground[tuple(g[left].T)]); seen = np.zeros(len(c.n), bool); seen[L[I[left]]] = True; near = (np.abs(c.mid[:, 0]-c.mx) < .3) & (c.lo[:, 2] < front(0)+.2)
    pick |= (air & seen & ~near)[L] & ~stay & (C[:, 1] > belt-.2); t = np.flatnonzero(pick)
    if len(t) < 50: return None
    a, b = c.box(t); return t if b[0]-a[0] > .7 and b[2]-a[2] > .5 else None

def find(car, doc, names_only=False):
    import steps
    plain = dict(doc, select={}, body={})
    if names_only and not any(TOP.search(x.get("name") or "") for x in steps.edits.Glb(car/"vehicle.glb").g["nodes"]): return None
    c = carparts._Car(car, plain); t = named(c)
    if t is not None: return dict(parts=c.parts(t), sure=.9, note="")
    if names_only: return None
    W = dict(steps.find_parts(car, plain)); t = shape(c, W, None)
    return None if t is None else dict(parts=c.parts(t), sure=.4, note="The roof was found by its shape only. Please check the marked parts.")

def edits_names(): import edits; return edits.NAME
def rear_doors(car, doc):
    """{role: parts}: a panel right behind each front door that is only a piece of a bigger part, with everything that lies in its box; {} when not on both sides"""
    import steps
    plain = dict(doc, select={}, body={}); c = carparts._Car(car, plain); lids = steps.lids(car, plain); paint = np.array([g["kind"] == "paint" or "paint" in g["name"] for g in c.g])[c.k]; out = {}; size = {}
    if "door_left" not in lids or "door_right" not in lids: return {}
    used = np.zeros(len(c.T), bool)
    for r in edits_names(): used[c.pick((lids.get(r) or {}).get("parts") or [])] = True
    for role, front, s in (("door_left_rear", "door_left", -1), ("door_right_rear", "door_right", 1)):
        a, b = c.box(c.pick(lids[front]["parts"])); d = c.size; m = c.mid; taken = np.bincount(c.L, used, len(c.n)) > 0
        ok = paint & ~taken & (d[:, 0] < .5) & (d[:, 2] > .55) & (d[:, 2] < 1.35) & (d[:, 1] > .4) & (d[:, 1] < 1.3) & (m[:, 0]*s > .5) & (np.abs(c.lo[:, 2]-b[2]) < .25) & (c.hi[:, 2] < c.zr+.1)
        if not ok.any(): return {}
        i = np.flatnonzero(ok)[c.A[ok].argmax()]; lo, hi = c.lo[i]-.03, c.hi[i]+[.03, .3, .03]; mine = c.inside(lo, hi) & ~taken; mine[i] = True; size[role] = c.lo[i, 2], c.hi[i, 2]; out[role] = c.parts(c.tris(mine))
    (a, b), (p, q) = size.values(); return out if abs(a-p) < .1 and abs(b-q) < .1 else {}
