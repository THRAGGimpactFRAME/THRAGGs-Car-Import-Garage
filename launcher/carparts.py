"""carparts.py: everything on a car that one can use, see through, switch on or color, found in vehicle.glb: names of the old game's joints first, then material, then shape and place.
KINDS = the table of all kinds; find(car, doc, lids, lamps) -> {id: {"parts": [{"node", "mat", "tris"}], "sure": 0..1, "note": short sentence or "", and for some "center", "axis", "size", "seat"}}
Parts and axes as in edits.py: x right, y up, z back, metres of vehicle.glb. Nothing is changed here."""
import re
import numpy as np
import bodykit, bumpercut

def _k(id, name, group, side="", used=False, pick=False): return dict(id=id, name=name, group=group, side=side, used=used, pick=pick)
def _two(id, name, group, **k): return [_k(f"{id}_left", f"Left {name}", group, "left", **k), _k(f"{id}_right", f"Right {name}", group, "right", **k)]
# used: the build does something with this part already. pick: a choice by hand (doc["select"][id]) changes the build; without it a choice is only kept
KINDS = [
    *_two("door", "door", "Openings", used=True, pick=True),
    _k("door_left_rear", "Left rear door", "Openings", "left", True, True), _k("door_right_rear", "Right rear door", "Openings", "right", True, True),
    _k("hood", "Hood", "Openings", "", True, True), _k("trunk", "Trunk", "Openings", "", True, True), _k("sunroof", "Sunroof", "Openings", "", True, True), _k("roof", "Roof", "Openings", "", True, True),
    _k("windscreen", "Windscreen", "Glass", "", True, True), _k("window_rear", "Rear window", "Glass", "", True, True), *_two("window", "door window", "Glass", used=True, pick=True),
    _k("window_left_rear", "Left rear door window", "Glass", "left", True, True), _k("window_right_rear", "Right rear door window", "Glass", "right", True, True), *_two("quarter", "small side window", "Glass", used=True, pick=True),
    _k("glass_front", "Glass over the front lamps", "Lamps", "", True, True), _k("glass_rear", "Glass over the rear lamps", "Lamps", "", True, True),
    _k("light_front", "Light of the front lamps", "Lamps", "", True, True), _k("light_rear", "Light of the rear lamps", "Lamps", "", True, True),
    *_two("low_beam", "low beam", "Lamps", used=True, pick=True), *_two("high_beam", "high beam", "Lamps"), *_two("daytime", "daytime light", "Lamps", used=True, pick=True),
    *_two("indicator_front", "front turn signal", "Lamps", used=True, pick=True), *_two("indicator_rear", "rear turn signal", "Lamps", used=True, pick=True), *_two("indicator_side", "side turn signal", "Lamps"), *_two("indicator_mirror", "mirror turn signal", "Lamps"),
    *_two("tail", "tail light", "Lamps", used=True, pick=True), *_two("brake", "brake light", "Lamps", used=True, pick=True), _k("brake_middle", "Third brake light", "Lamps", "", True, True), *_two("reverse", "reverse light", "Lamps", used=True, pick=True),
    *_two("fog_front", "front fog light", "Lamps"), *_two("fog_rear", "rear fog light", "Lamps"), _k("plate_light", "Light over the plate", "Lamps", "", True, True),
    _k("steering_wheel", "Steering wheel", "Inside", "", True, True), _k("gauges", "Dials and needles", "Inside"), _k("screen", "Screen", "Inside"), *_two("seat", "front seat", "Inside", used=True, pick=True), _k("seats_rear", "Rear seats", "Inside", "", True, True),
    _k("engine", "Engine", "Outside", "", True, True), *_two("mirror", "mirror", "Outside", used=True, pick=True), *_two("handle", "door handle", "Outside", used=True, pick=True), _k("wipers", "Wipers", "Outside", "", True, True), _k("fuel_flap", "Fuel flap", "Outside", "", True, True), *_two("exhaust", "exhaust tip", "Outside", used=True, pick=True),
    *[_k(i, n, "Body kit", s, True, True) for i, n, s in bodykit.KINDS],
    _k("plate_front", "Front plate", "Outside"), _k("plate_rear", "Rear plate", "Outside"),
    _k("color_paint", "Body color", "Colors", "", True, True), _k("color_paint2", "Second body color", "Colors", "", False, True), _k("color_grille", "Grille", "Colors", "", True, True), _k("color_mesh", "Front bumper grille", "Colors", "", True, True), _k("color_logo_front", "Front logo", "Colors", "", True, True), _k("color_logo_rear", "Rear logo", "Colors", "", True, True),
    _k("color_seats", "Seats", "Colors", "", True, True), _k("color_dashboard", "Dashboard", "Colors", "", True, True), _k("color_trim", "Trim inside", "Colors", "", True, True)]


# ---------- finding ----------
def _w(*t): return re.compile("|".join(t), re.I)
_N = {   # what the authors call their joints and parts (GTA 5, English, Portuguese, German, French, Polish, Russian in our letters)
    "wheel": _w(r"steer", r"volante?\b", "lenkrad", "kierownica", r"\brul\b"), "gauges": _w(r"^dials?", "gauge", "compteur", "speedo", "needle", "tacho", "zegary", "pribor"), "seats": _w(r"seats?(?!_|belt)", "seats", "bancos?", r"^sit\b", "sitze?", "sedil", "si[eè]ge", "fotel", "siden"),
    "wipers": _w("wiper", "wischer", "essuie", "limpador", "palheta", "wycier", "dvornik"), "fuel": _w("petrol_?(cap|flap|door)", "fuel_?(cap|flap|door|lid)", "gas_?(cap|flap|door)", "tankdeckel", "wlew", "benzobak"), "mirror": _w(r"^mirror", "retrovisor", "spiegel", "r[eé]troviseur", "lusterk", "zerkal"),
    "exhaust": _w("exhaust", "escape\\b", "auspuff", "[eé]chappement", "wydech", "vyhlop", "muffler", "tailpipe"), "plate": _w("licen[sc]e", "licplate", r"\bplaca\b", r"^plate?t?$", "kennzeichen", "plaque", "tablica", r"(italian|number|euro)_?plate", "mercosul", r"\bnomer"),
    "plate_light": _w("plate_?light", "light_?plate", "luz_?placa", "licen[sc]e_?light", "platelamp"), "fog": _w(r"fog(?!g)", "nebel", "antibrouillard", "milha", "neblina", r"\bptf\b", "przeciwm"), "high": _w("high_?beam", "fernlicht", "farol_?alto", "full_?beam", "dalni"), "drl": _w(r"\bdrls?\d*\b", r"_drls?\b", "dlrs", "daytime", "daylight", "tagfahr", "angel_?eye"),
    "grille": _w(r"\bgrill?e?s?(?!.*(speaker|vent))", "grille", "nerki", "kidney", "honeycomb", "k[uü]hler"), "logo": _w("badge", "logo", "emblem", "symbol", "roundel"), "screen": _w("screen", "carplay", "car_play", r"navi(?!t)", "radio", "display", "infotain", r"\blcd", "lcd2", "multimedia", "tablet", "monitor"),
    "dash": _w("dials", "gauge", "speedo", "cluster", "needle", "tacho", "dash_?emissive", "dengbiao", "dash", r"\bhud"), "head": _w("headlight", "farol", "scheinwerf", "phare"), "tail": _w("taillight", "lanterna", "r[uü]cklicht", "feu_?arri"), "brake": _w("brakelight", "bremslicht", "stoplight"), "turn": _w(r"^ind(i|icator)?_[lr]", "indicator", "blinker", "turn_?sig", "pisca", "clignot"), "back": _w("reversing", "reverse_?light", "backup_?light")}
_ROLE = re.compile(r" (headlight|taillight|brakelight|indicator|reverse|daytime|foglight) \d+$"); _CH = {1: "headlight", 2: "headlight", 3: "taillight", 4: "taillight", 5: "indicator", 6: "indicator", 7: "indicator", 8: "indicator", 9: "brakelight", 10: "brakelight", 11: "middle", 12: "reverse", 13: "reverse", 14: "daytime", 15: "daytime", 16: "daytime", 17: "daytime"}      # 14 to 17 = the old game's four extra lights
_NOLOGO = _w("light", "lamp", r"\bplate", "licen", "glass", "reflect", "exhaust", r"\btow", "sensor", "camera", "wiper", "antenna", "screw", "bolt", "engine", "interior")
_SHAPE, _PLACE = "Found by its shape only. Please check it.", "Found by its place on the car. Please check it."

def _slot(extras):
    """which color of the old game this material takes (1 body, 2 second color, 3 pearl, 4 wheels, 6 trim, 7 dashboard), or None; gta5paint.py leaves the note"""
    c = (extras.get("gta5") or {}).get("color"); return int(c[1]) if c and len(c) > 1 and int(c[0]) == 2 else None
class _Car:
    """the car as it is after the edits, without wheels: corners T (n, 3, 3) of all triangles, the piece k (one node and material) and the number of each, and a table of its islands (triangles that hang together)"""
    def __init__(self, car, doc):
        import steps; steps.compiler(); import lightglass
        f, was, self.total = steps.opened(car, doc, ()); g = f.g; self.f = f; self.listed = steps.listed; T, K, I, Q = [], [], [], []; self.g = []; self.spot = {}; self.start = {}; at = 0; own = {}
        mats = g["materials"]; kinds = [lightglass.kind(m) for m in mats]
        for n, (x, m, wheel) in enumerate(f.walk()):
            name = x.get("name", ""); p = (x.get("extras") or {}).get("pivot")
            if p and (abs(p[0])+abs(p[2]) > .02): self.spot.setdefault(name.lower().strip(), np.array(p, float))
            if "mesh" not in x or wheel or re.match(r"(hub|suspension|wheel|brake)_?[lr][fr]\b", name.lower()): continue
            for q in g["meshes"][x["mesh"]]["primitives"]:
                if id(q) not in was or not len(was[id(q)][2]): continue
                v = f.points(q, m).astype("f4"); F = f.acc(q["indices"]).reshape(-1, 3).astype(np.int64); node, mat, num = was[id(q)]; now = q.get("material", -1); e = mats[now].get("extras") or {}; k = (n, now)
                if k not in own or self.g[own[k]]["ch"] != (q.get("extras") or {}).get("gta5LightChannel"): own[k] = len(self.g); r = _ROLE.search(mats[now].get("name", "")); ch = (q.get("extras") or {}).get("gta5LightChannel"); self.g.append(dict(node=node, low=(name if x.get("_canon") else node or "").lower(), mat=mat, now=now, name=mats[now].get("name", "").lower(), kind=kinds[now], ch=ch, role=_CH.get(ch) or (r and r[1]) or "", slot=_slot(e), pivot=p))
                w = np.round((v-[-9, -9, -9])*1e4).astype(np.int64); Q.append((w[:, 0] | w[:, 1] << 18 | w[:, 2] << 36)*1); self.start[id(q)] = sum(map(len, I)); T.append(v[F]); K.append(np.full(len(F), own[k])); I.append(num); own["f", len(I)] = F+at; at += len(v)
        self.T, self.K, self.I = np.concatenate(T), np.concatenate(K), np.concatenate(I); F = np.concatenate([own["f", i+1] for i in range(len(I))]); vk = np.concatenate([np.full(len(q), k[0]) for q, k in zip(Q, K)]); key = np.concatenate(Q)
        o = np.lexsort((key, vk)); new = np.r_[True, (key[o][1:] != key[o][:-1]) | (vk[o][1:] != vk[o][:-1])]; same = np.empty(len(o), np.int64); same[o] = np.cumsum(new)-1; self.L = _joined(same[F]); self.F = F; n = self.L.max()+1; self.lo = np.full((n, 3), 9., "f4"); self.hi = -self.lo; a, b = self.T.min(1), self.T.max(1)
        for c in range(3): np.minimum.at(self.lo[:, c], self.L, a[:, c]); np.maximum.at(self.hi[:, c], self.L, b[:, c])
        N = np.cross(self.T[:, 1]-self.T[:, 0], self.T[:, 2]-self.T[:, 0]); self.area = np.linalg.norm(N, axis=1)/2; self.N = N/np.maximum(2*self.area, 1e-12)[:, None]; self.C = self.T.mean(1)
        self.n = np.bincount(self.L); self.A = np.bincount(self.L, self.area)+1e-12; self.k = np.zeros(n, int); self.k[self.L] = self.K; self.mid = (self.lo+self.hi)/2; self.size = self.hi-self.lo
        self.nx = np.stack([np.bincount(self.L, self.area*np.abs(self.N[:, c])) for c in range(3)], 1)/self.A[:, None]      # how much each island looks to the side, up, along
        t = self.T.reshape(-1, 3); w = np.repeat(self.area, 3); self.a = t.min(0); self.b = t.max(0); y = b[:, 1]; o = np.argsort(y); self.b[1] = min(self.b[1], y[o][np.searchsorted(np.cumsum(self.area[o]), .985*self.area.sum())]+.05)
        W = {k: np.array(v, float) for k, v in (doc.get("wheels") or {}).items() if v}; self.zf = float(np.mean([v[2] for k, v in W.items() if k[1:] == "f"] or [self.a[2]*.62])); self.zr = float(np.mean([v[2] for k, v in W.items() if k[1:] == "r"] or [self.b[2]*.62])); self.wy = float(np.mean([v[1] for v in W.values()] or [self.a[1]+.25]))
        self.half = float(np.mean([abs(v[0]) for v in W.values()])+.11) if W else float(self.b[0])*.88; self.mx = float((self.a[0]+self.b[0])/2) if abs(self.a[0]+self.b[0]) < .1 else 0.
    def of(self, test, what="low"):
        """which islands belong to pieces that pass: test = pattern or function; what = "low" joint name, "name" material name, or None = the whole piece"""
        t = test if callable(test) else test.search; return np.array([bool(t(g if what is None else g[what])) for g in self.g])[self.k]
    def inside(self, lo, hi): return (self.lo >= lo).all(1) & (self.hi <= hi).all(1)
    def tris(self, isl):
        """numbers of the triangles of these islands (a mask, or numbers)"""
        m = isl if getattr(isl, "dtype", None) == bool else np.isin(np.arange(len(self.n)), isl); return np.flatnonzero(m[self.L])
    def parts(self, t):
        t = np.unique(t); rows = []
        for k in np.unique(self.K[t]): rows.append((self.g[k]["node"], self.g[k]["mat"], self.I[t[self.K[t] == k]]))
        return self.listed(rows, self.total)
    def pick(self, parts):
        """the triangles of a list of parts that are still on the car"""
        on = []; name = {}
        for i, g in enumerate(self.g): name.setdefault((g["node"], g["mat"]), []).append(i)
        for p in parts:
            q = np.flatnonzero(np.isin(self.K, name.get((p["node"], p["mat"]), [-1])))
            if p.get("tris") is not None: r = np.array(p["tris"], int).reshape(-1, 2); i = np.searchsorted(r[:, 0], self.I[q], "right")-1; q = q[(i >= 0) & (self.I[q] <= r[np.maximum(i, 0), 1])] if len(r) else q[:0]
            on.append(q)
        return np.concatenate(on) if on else np.zeros(0, int)
    def box(self, t): p = self.T[t].reshape(-1, 3); return p.min(0), p.max(0)

def _joined(F):
    """number of the connected piece of each triangle (corners F: numbers of points)"""
    if not len(F): return np.zeros(0, int)
    F = np.unique(F, return_inverse=True)[1].reshape(-1, 3); up = np.arange(F.max()+1)
    while True:
        low = up[F].min(1); new = up.copy()
        for c in range(3): np.minimum.at(new, up[F[:, c]], low)
        while (new[new] != new).any(): new = new[new]
        if (new == up).all(): return np.unique(up[F[:, 0]], return_inverse=True)[1].reshape(-1)
        up = new
def _patches(T, N, bend=25):
    """number of the smooth patch of each triangle: neighbours over an edge belong together unless the surface has a crease there. So a fuel flap that is one piece with its fender still ends at its gap"""
    n = len(T); q = np.round((T.reshape(-1, 3)-[-9, -9, -9])*5e3).astype(np.int64); p = np.unique(q[:, 0] | q[:, 1] << 20 | q[:, 2] << 40, return_inverse=True)[1].reshape(n, 3); e = np.sort(np.concatenate([p[:, [0, 1]], p[:, [1, 2]], p[:, [2, 0]]]), 1); w = np.tile(np.arange(n), 3); k = e[:, 0]*(p.max()+1)+e[:, 1]; o = np.argsort(k, kind="stable"); k, w = k[o], w[o]; a, b = [], []
    for d in (1, 2, 3): m = (k[d:] == k[:-d]) & ((N[w[d:]]*N[w[:-d]]).sum(1) > np.cos(np.radians(bend))); a.append(w[d:][m]); b.append(w[:-d][m])
    a, b = np.concatenate(a), np.concatenate(b); up = np.arange(n)
    while True:
        low = np.minimum(up[a], up[b]); new = up.copy(); np.minimum.at(new, up[a], low); np.minimum.at(new, up[b], low)
        while (new[new] != new).any(): new = new[new]
        if (new == up).all(): return np.unique(up, return_inverse=True)[1].reshape(-1)
        up = new
def _boxes(c, t, lab):
    """low corner, high corner, area of each group (lab) of the triangles t"""
    n = lab.max()+1 if len(t) else 0; a = np.full((n, 3), 9.); b = -a; T = c.T[t]; lo, hi = T.min(1), T.max(1)
    for k in range(3): np.minimum.at(a[:, k], lab, lo[:, k]); np.maximum.at(b[:, k], lab, hi[:, k])
    return a, b, np.bincount(lab, c.area[t], n)+1e-9
def _grip(c, w, s, p=None):
    """triangles of a door handle that is one piece with the skin of the front door: what stands out of the smooth door around the joint of the old game (p), or else around the best such spot on the rear part of the door"""
    d = c.got[f"door_{w}"]; a, b = c.box(d); d = d[c.N[d, 0]*s > .3]; A = np.bincount(c.L[d], c.area[d]*(np.array([g["kind"] not in ("glass", "lamp") for g in c.g])[c.K[d]]), len(c.n)); i = int(A.argmax()); all_ = np.flatnonzero(c.L == i); out, top = np.zeros(0, int), 0; a, b = c.lo[i], c.hi[i]
    for y, z in [p[1:]] if p is not None else [(y, z) for z in np.arange(b[2]-.12, a[2]+.5*(b[2]-a[2]), -.06) for y in np.arange(c.belt-.05, c.belt-.36, -.06)]:
        t = all_[(np.abs(c.C[all_, 1]-y) < .14) & (np.abs(c.C[all_, 2]-z) < .24)]
        if len(t) < 40: continue
        u, v, h = c.C[t, 1]-y, c.C[t, 2]-z, c.C[t, 0]*s; X = np.stack([np.ones(len(t)), u, v, u*u, v*v, u*v], 1); skin = c.N[t, 0]*s > .3; g = c.area[t]*skin+1e-12; k = None
        for _ in range(12):                                  # the smooth door: the steps count less each time
            k = np.linalg.lstsq(X*np.sqrt(g)[:, None], h*np.sqrt(g), rcond=None)[0]; g = c.area[t]*skin/(1+((h-X@k)/.003)**2)+1e-12
        up = h-X@k; q = t[up > .004]
        if len(q) < 12: continue
        lab = _patches(c.T[q], c.N[q], 180); lo, hi, area = _boxes(c, q, lab); e = hi-lo; m = (lo+hi)/2; far = np.zeros(len(e)); np.maximum.at(far, lab, up[up > .004])
        ok = (e[:, 2] > .1) & (e[:, 2] < .3) & (e[:, 1] > .02) & (e[:, 1] < .1) & (e[:, 2] > 2*e[:, 1]) & (e[:, 0] < .1) & (far > .008) & (area > .45*e[:, 1]*e[:, 2]) & (np.abs(m[:, 1]-y) < .07) & (np.abs(m[:, 2]-z) < .1) & (np.bincount(lab, minlength=len(e)) > 11)
        for j in np.flatnonzero(ok):
            if far[j]*area[j] > top: top = far[j]*area[j]; out = q[lab == j]
    return out
def _plane(p, w=None):
    """(middle, the direction in which these points spread least)"""
    w = np.ones(len(p)) if w is None else w; c = (p*w[:, None]).sum(0)/w.sum(); q = p-c; return c, np.linalg.eigh((q*w[:, None]).T@q)[1][:, 0]
def _ring(p, w=None):
    """middle, axis, radius of a steering wheel from its points: a circle through its outer edge; and how round that edge is (0..1)"""
    c, a = _plane(p, w)
    for _ in range(4):
        u = np.cross(a, [1., 0, 0] if abs(a[0]) < .8 else [0, 1., 0]); u /= np.linalg.norm(u); v = np.cross(a, u); q = np.stack([(p-c)@u, (p-c)@v], 1); turn = ((np.arctan2(q[:, 1], q[:, 0])+np.pi)/np.pi*18).astype(int) % 36; r = np.linalg.norm(q, axis=1); far = np.zeros(36); np.maximum.at(far, turn, r)
        rim = (r > .9*far[turn]) & (r > .75*np.median(far[far > 0])); m = np.c_[2*q[rim], np.ones(rim.sum())]; s = np.linalg.lstsq(m, (q[rim]**2).sum(1), rcond=None)[0]; R = float(np.sqrt(max(s[2]+s[0]**2+s[1]**2, 0))); c = c+u*s[0]+v*s[1]; e = p[rim]; mid, a2 = _plane(e)
        if (far > 0).sum() > 20: a = a2 if a2@a > 0 else -a2; c = c+a*((mid-c)@a)
    fit = np.abs(np.linalg.norm(np.stack([(p[rim]-c)@u, (p[rim]-c)@v], 1), axis=1)-R); return c, a if a[2] > 0 else -a, R, float((far > .8*R).mean()*np.clip(1-6*np.mean(fit)/max(R, .01), 0, 1))

def _rim(P):
    """the best circle of a steering wheel's size among points in the cabin, also when the rim is made of many pieces: every point votes for the middles it could belong to; middle, axis, radius, share of the circle that is there (0..1)"""
    P = P[np.unique(np.round(P/.012).astype(int), axis=0, return_index=True)[1]]; best = 0, None; turn = np.arange(36)*np.pi/18; full = np.zeros(36, bool)
    if len(P) < 60: return None
    if len(P) > 9000: P = P[::len(P)//9000+1]
    for deg in (14, 19, 24, 29):
        a = np.array([0, np.sin(np.radians(deg)), np.cos(np.radians(deg))]); v = np.array([0, a[2], -a[1]]); x, y, h = P[:, 0], P@v, P@a; x0, y0, h0 = x.min()-.25, y.min()-.25, h.min(); nx, ny, nh = int((np.ptp(x)+.5)/.02)+2, int((np.ptp(y)+.5)/.02)+2, int(np.ptp(h)/.03)+3
        for R in (.165, .18, .195):
            hit = np.zeros((nh, nx, ny, 36), bool); i, j = ((x[:, None]-R*np.cos(turn)-x0)/.02).astype(int), ((y[:, None]-R*np.sin(turn)-y0)/.02).astype(int)
            for off in (0, .5): hit[(((h-h0)/.03+off).astype(int))[:, None], i, j, np.arange(36)] = True
            n = hit.sum(3)
            for q in np.argsort(-n, axis=None)[:12]:
                k = np.unravel_index(q, n.shape); o = np.array([x0+(k[1]+.5)*.02, 0, 0])+v*(y0+(k[2]+.5)*.02)+a*(h0+k[0]*.03); d = P-o; e = np.abs(d@a) < .03; f = np.linalg.norm(d[e]-(d[e]@a)[:, None]*a, axis=1); score = n[k]/36-.8*((f > 1.14*R) & (f < 1.4*R)).sum()/max(((f > .86*R) & (f < 1.14*R)).sum(), 1)
                if score > best[0]: best = score, (o, a, R, n[k]/36)
    return best[1]

def find(car, doc, lids, lamps):
    """see the top of this file. One search that fails leaves the others alone"""
    import threading, traceback; own = []; job = threading.Thread(target=lambda: own.append(_engine(car, doc, lids)), daemon=True); job.start()      # the engine takes as long as all the rest: at the same time
    c = _Car(car, doc); out = {}
    def add(id, t, sure, note="", **more):
        t = np.unique(np.asarray(t, int)) if len(t) else np.zeros(0, int)
        if len(t):
            p = c.parts(t)
            if any(q["node"] in c.f.doubted_file for q in p): sure = min(sure, .55); note = note or "The name in the car file says otherwise. Taken by its place. Please check it."
            out[id] = dict(parts=p, sure=round(float(sure), 2), note=note, **more); c.got[id] = t
    c.got = {}
    for work in (_copied, _windows, _lights, _wheel, _dials, _seats, _outside, _plates, _colors, bodykit.find, _mesh, bumpercut.show, bodykit.riders):
        if work is bumpercut.show and doc.get("hand"): continue      # a finished car: its bumpers are what body.vehicle says
        try: work(c, car, doc, lids, lamps, out, add)
        except Exception: traceback.print_exc()
    job.join(); out.update(own[0] if own else {})
    return {k["id"]: out[k["id"]] for k in KINDS if k["id"] in out}
def _word(n): return n.split(" ", 1)[-1].replace("_", " ")       # authors glue their words with "_": "rsq8_grill"
def _box(c, t): a, b = c.box(t); return dict(center=[round(float(v), 4) for v in (a+b)/2], size=[round(float(v), 4) for v in b-a])

def _copied(c, car, doc, lids, lamps, out, add):
    """what the build finds itself"""
    W = {"door": _w("door", "porta", r"t[uü]r", "porte", "drzwi", "dver"), "hood": _w("bonnet", "hood", "capo", "haube", "maska", "kapot"), "trunk": _w("boot", "trunk", "tailgate", "hatch", "mala", "klappe", "coffre", "baga[jzsg]"), "sunroof": _w("roof", "teto", "pano?(glass|rama)", "dach", "toit", "misc", "window"), "glass": _w("light", "glass", "lens", "lente", "farol", "lanterna", "vitre"), "light": _w("light", "indicat", "daytime")}
    M = [m.get("name", "") for m in c.f.g["materials"]]+[""]
    for k in [x["id"] for x in KINDS]:
        L = lids[k].get("parts") if isinstance(lids.get(k), dict) else lamps.get(k) if k in ("glass_front", "glass_rear", "light_front", "light_rear") else None
        if L: w = W[k.split("_")[0]]; named = any(w.search(p["node"] or "") or k[1] in "li" and w.search(M[p["mat"]]) for p in L); out[k] = dict(parts=L, sure=.95 if named else .55, note="" if named else "Nothing in the car file is named like it. Please check it."); c.got[k] = c.pick(L)
def _engine(car, doc, lids):
    import detect
    L = [p for p in detect.engine(car, (lids.get("hood") or {}).get("parts") or None) if p["node"] not in (doc.get("exclude") or ())]; named = any(re.search("engine|motor|silnik|dvigatel", p["node"] or "", re.I) for p in L)
    return dict(engine=dict(parts=L, sure=.95 if named else .6, note="" if named else _PLACE)) if L else {}

_PANE = [("windscreen", _w(r"^windscreen$", r"^(?!.*rear).*windshield", "parabrisa", "frontscheibe", "pare_?brise")), ("window_rear", _w("windscreen_r", r"rear.*wind(shield|screen)", "heckscheibe", "lunette", "vigia")), *((id, _w(rf"^window_{n}\d*\b")) for id, n in (("window_left", "lf"), ("window_right", "rf"), ("window_left_rear", "lr"), ("window_right_rear", "rr"), ("quarter_left", "lm"), ("quarter_right", "rm")))]
def _windows(c, car, doc, lids, lamps, out, add):
    glass = c.of(lambda g: g["kind"] == "glass", None); high = c.b[1]-c.a[1]; four = "door_left_rear" in out or c.of(_w(r"^door_(dside_r|pside_r|lr|rr)\b")).any(); x = c.mid[:, 0]-c.mx
    pane = glass & (c.hi[:, 1] > c.a[1]+.7*high) & (c.mid[:, 1] > c.a[1]+.5*high) & (c.mid[:, 2] > c.zf+.1) & (c.size.max(1) > .15) & (c.nx[:, 1] < .93); used = np.zeros(len(x), bool); have = {}
    for id, test in _PANE:
        n = c.of(test); m = n & pane if (n & pane).any() else n & (c.mid[:, 1] > c.a[1]+.5*high) & (c.size.max(1) > .15)
        if not four and id in ("window_left_rear", "window_right_rear"): id = "quarter_"+id.split("_")[1]      # a car with two doors has no rear door window
        if "left" in id: m = m & (x < 0)
        if "right" in id: m = m & (x > 0)
        used |= n
        if m.any(): have[id] = np.union1d(have.get(id, np.zeros(0, int)), c.tris(m))
    for w in ("left", "right"):                              # authors also call the rear door window "middle" and the one behind it "rear": the order on the car decides
        a, b = f"window_{w}_rear", f"quarter_{w}"
        if a in have and b in have and c.box(have[a])[0][2] > c.box(have[b])[0][2]: have[a], have[b] = have[b], have[a]
    for id, t in have.items(): add(id, t, .95)
    rest = pane & ~used; side = rest & (np.abs(x) > .5*c.half) & (np.abs(x) < c.half+.02) & (c.nx[:, 0] > .5) & (c.size[:, 0] < .45); flat = glass & ~used & (c.nx[:, 1] < .98) & (c.size[:, 1] > .12) & (c.hi[:, 1] > c.a[1]+.7*high) & (c.mid[:, 1] > c.a[1]+.5*high) & (c.mid[:, 2] > c.zf+.1) & (c.nx[:, 0] < .5); mid = flat & (np.abs(x) < .12) & (c.size[:, 0] > .7); zc = float(np.median(c.mid[pane, 2])) if pane.any() else 0.
    for id, m in (("windscreen", mid & (c.mid[:, 2] < zc)), ("window_rear", mid & (c.mid[:, 2] > zc))):
        if id not in have and m.any(): i = np.flatnonzero(m)[c.A[m].argmax()]; add(id, c.tris(flat & c.inside(c.lo[i]-.04, c.hi[i]+.04)), .55, _SHAPE)      # the largest pane and what lies on it, not a lamp's glass behind it
    for s, w in ((-1, "left"), (1, "right")):
        left = side & (x*s > 0)
        for door, id in ((f"door_{w}", f"window_{w}"), (f"door_{w}_rear", f"window_{w}_rear")):
            if door in c.got and id not in have:
                m = left & np.isin(np.arange(len(x)), np.unique(c.L[c.got[door]]))
                if not m.any(): a, b = c.box(c.got[door]); m = left & (c.mid[:, 2] > a[2]) & (c.mid[:, 2] < b[2])
                if m.any() and door == f"door_{w}": i = np.flatnonzero(m)[c.A[m].argmax()]; out_ = (np.abs(x) >= max(c.mx-c.lo[i, 0], c.hi[i, 0]-c.mx)+.03) & (c.mid[:, 2] < c.lo[i, 2]+.2); m &= ~out_; left &= ~out_      # glass that stands further out than the window itself, at its front, is the mirror's: no window
                if m.any(): add(id, c.tris(m), .8 if door in out and out[door]["sure"] > .9 else .55, "" if out[door]["sure"] > .9 else _SHAPE); left &= ~m
        if f"window_{w}" not in c.got and left.any():          # nothing is named: the first pane belongs to the front door
            big = left & (c.size[:, 2] > .4)
            if big.any(): i = np.flatnonzero(big)[c.lo[big, 2].argmin()]; m = left & (c.mid[:, 2] < c.hi[i, 2]); add(f"window_{w}", c.tris(m), .55, _SHAPE); left &= ~m
        if left.any() and f"quarter_{w}" not in have: add(f"quarter_{w}", c.tris(left), .75 if out.get(f"door_{w}", {}).get("sure", 0) > .9 else .55, "Found by its place behind the doors.")
    p = [c.box(c.got[k]) for k in ("window_left", "window_right") if k in c.got]; c.belt = float(np.mean([a[1] for a, _ in p])) if p else c.a[1]+.62*high; c.front = float(np.mean([a[2] for a, _ in p])) if p else c.zf+.8; c.pane = float(np.mean([np.abs([a[0], b[0]]).max() for a, b in p])) if p else c.half*.85
    c.top = float(c.b[1]); w = [c.got[k] for k in ("windscreen", "window_rear") if k in c.got]; c.cab = (c.box(c.got["windscreen"])[0][2] if "windscreen" in c.got else c.front-.4), (c.box(c.got["window_rear"])[1][2] if "window_rear" in c.got else c.zr+.4)

def _plate_lamps(c, near=None):
    """islands that light the rear plate: small flat lamps that look down, close to the middle. The file has them as headlight or tail light; without a number they count only right above the plate (near = the middle of its upper edge)"""
    x = np.abs(c.mid[:, 0]-c.mx); s = c.size; m = c.of(lambda g: g["kind"] == "lamp" and g["role"] in ("", "headlight", "taillight"), None) & (c.mid[:, 2] > c.zr+.3) & (x < .3) & (s[:, 1] < .012) & (s[:, 0] > .03) & (s[:, 0] < .25) & (s[:, 2] > .015) & (s[:, 2] < .06) & (c.nx[:, 1] > .45)
    known = m & ~c.of(lambda g: g["role"] == "", None); close = np.zeros(len(m), bool) if near is None else (np.abs(c.mid-near) < [.22, .08, .12]).all(1) & (c.mid[:, 1] > near[1]-.03); return known if known.any() else m & close

def _daytime(c, day, lone, named, two, add):
    """daytime lights. day = the extra lights 14 to 17 of the old game (without fog lamps): they are the daytime lights, also the ones beside the low beam (the finished cars have it so, the build calls them daytime).
    named = called a daytime light: such a strip comes with them. Only on a side that has neither, a lamp that always glows inside the headlamp (lone = without a light number) is taken for it.
    Some cars have that strip in the low beam, a second time as the turn signal: the lamp then does both"""
    x = c.C[:, 0]-c.mx; side = lambda t, s: t[x[t]*s > 0]; SIDES = (("left", -1), ("right", 1))
    own = {w: side(np.flatnonzero(named & lone), s) for w, s in SIDES}; extra = {w: side(day, s) for w, s in SIDES}; strip, glued = {}, {}; glass = np.unique(c.L[c.got.get("glass_front", np.zeros(0, int))])
    joint = c.of(re.compile(r"^extralight"))[c.L]
    for w, s in SIDES:                                        # strips without a light number on the joint of an extra light, at the height of the headlamp, belong to it (M5)
        t = c.got.get(f"low_beam_{w}", np.zeros(0, int))
        if len(t) and len(extra[w]): own[w] = np.union1d(own[w], side(np.flatnonzero(lone & joint & (c.mid[c.L, 1] > c.box(t)[0][1]-.08)), s))
    for w, s in SIDES:
        t = c.got.get(f"low_beam_{w}", np.zeros(0, int)); q = c.got.get(f"indicator_front_{w}", np.zeros(0, int))
        if not len(t) or len(extra[w]) or len(own[w]): continue
        a, b = c.box(t); G = glass[((c.lo[glass] < b+.03) & (c.hi[glass] > a-.03)).all(1) & (c.size[glass] < [.6, .3, .8]).all(1)]
        for i in (*G, *(k for k in np.unique(c.L[q]) if c.hi[k, 1] > a[1] and c.lo[k, 1] < b[1])): a, b = np.minimum(a, c.lo[i]), np.maximum(b, c.hi[i])      # the whole headlamp
        n = np.flatnonzero(np.bincount(c.L[side(np.flatnonzero(lone), s)], minlength=len(c.n))); e = np.array([.02, .02, .1]); n = n[((c.mid[n] > a-e) & (c.mid[n] < b+e) & (c.lo[n] > a-.08-e/4) & (c.hi[n] < b+.08+e/4)).all(1) & (c.A[n] > 3e-4)]; n = n[c.A[n] > .1*c.A[n].max(initial=0)]
        twin = lambda i, J: any((np.abs(c.lo[i]-c.lo[j]) < .01).all() and (np.abs(c.hi[i]-c.hi[j]) < .01).all() and .85 < c.A[i]/c.A[j] < 1.18 for j in J)
        T = np.unique(c.L[q]); mine = np.array([i for i in n if not twin(i, T)], int); strip[w] = c.tris(mine if len(mine) else n)      # a second layer of the turn signal only when there is nothing else
        L = np.unique(c.L[t]); two_in_one = [i for i in L if twin(i, T)]; more = [i for i in L if any(.6 < c.A[i]/c.A[j] < 1.7 and np.abs(c.nx[i]-c.nx[j]).max() < .12 for j in two_in_one)]
        if more and len(more) < len(L): glued[w] = c.tris(np.array(more))
    how = .55
    if not all(len(strip.get(w, ())) for w, _ in SIDES): strip, how = (glued, .5) if len(glued) == 2 else ({}, .5)
    for w, s in SIDES:
        t = np.concatenate([own[w], extra[w]])
        if len(t): add(f"daytime_{w}", t, .8 if len(own[w]) else .9, "Found by its name." if len(own[w]) else "")
        elif w in strip: add(f"daytime_{w}", strip[w], how, "It always glows in the car file and lies in the headlamp. Please check it.")

def edits_by_hand(doc, id):
    import edits; return edits.by_hand(doc.get("select") or {}, id)
def _on_mirror(c, q, far):
    """lamps at the places q that sit on a door mirror: by the front side window; or high up at the widest point of the car and well behind the front wheel, for a file where another pane was taken for that window"""
    return (far > c.pane+.05) & (q[:, 1] > c.belt-.12) & (q[:, 2] > c.front-.35) & (q[:, 2] < c.front+.5) | (far > .98*c.half) & (q[:, 1] > c.wy+.5) & (q[:, 2] > c.zf+.75) & (q[:, 2] < c.zf+1.4)
def _lights(c, car, doc, lids, lamps, out, add):
    x, z, y = c.C[:, 0]-c.mx, c.C[:, 2], c.C[:, 1]; role = np.array([g["role"] for g in c.g])[c.K]; front, rear = z < c.zf+.5, z > c.zr+.25; lamp = np.array([g["kind"] == "lamp" for g in c.g])[c.K]
    def two(id, t, sure, note=""):
        for w, s in (("left", -1), ("right", 1)):
            q = t[x[t]*s > 0]
            if len(q) and f"{id}_{w}" not in out: add(f"{id}_{w}", q, sure, note)
    has = lambda id: f"{id}_left" in out or f"{id}_right" in out; name = lambda key, what="low": np.array([bool(_N[key].search(g[what])) for g in c.g])[c.K]
    two("low_beam", np.flatnonzero((role == "headlight") & front), .95)
    day = np.flatnonzero((role == "daytime") & front)
    if len(day):                                             # the old game calls fog lamps and daytime lights the same: a small lamp well below the headlamps is a fog lamp
        L = np.unique(c.L[day]); under = np.array([], int)
        if has("low_beam"): b = min(c.box(c.got[k])[0][1] for k in ("low_beam_left", "low_beam_right") if k in c.got); under = L[(c.hi[L, 1] < b-.08) & (np.abs(c.mid[L, 0]) > .3) & (c.size[L].max(1) < .2)]
        two("fog_front", day[np.isin(c.L[day], under)], .5, "The car file only calls it an extra light. Please check it."); day = day[~np.isin(c.L[day], under)]
    t = np.flatnonzero(role == "indicator"); L = c.L[t]; q = c.mid[L]; far = np.abs(q[:, 0]-c.mx); mirror = _on_mirror(c, q, far); end = q[:, 2] < c.zf-.2; back = q[:, 2] > c.zr+.2
    two("indicator_mirror", t[mirror], .95); two("indicator_front", t[end & ~mirror], .95); two("indicator_rear", t[back & ~mirror], .95); two("indicator_side", t[~end & ~back & ~mirror & (far > .8*c.half)], .85)
    _daytime(c, day, lamp & (role == ""), name("drl") & front, two, add)
    over = _plate_lamps(c, c.spot.get("platelight")); t = np.flatnonzero((role == "middle") & (z > 0)); L = c.L[t]; up = c.mid[L, 1] > c.mid[L, 1].max(initial=0)-.35 if len(t) else np.zeros(0, bool); up = up if up.any() else ~up; low = t[~up & (np.abs(x[t]) > .3)]      # the number of the third brake light on a lamp on one side: it brakes there
    two("tail", np.flatnonzero((role == "taillight") & rear & ~name("plate_light") & ~over[c.L]), .95); two("brake", np.concatenate([np.flatnonzero((role == "brakelight") & rear), low]), .95); two("reverse", np.flatnonzero((role == "reverse") & rear), .95); two("fog_front", np.flatnonzero((role == "foglight") & front), .9); two("fog_rear", np.flatnonzero((role == "foglight") & rear), .9)
    add("brake_middle", t[up], .95)
    # no light numbers: the names of the joints, then of the materials
    lit = lamp & (role == "") & ((np.abs(x) > .2) | front | rear) & ~((z > c.cab[0]+.15) & (z < c.cab[1]-.15) & (np.abs(x) < .8*c.half))
    for id, key, on in (("low_beam", "head", front), ("tail", "tail", rear), ("brake", "brake", rear), ("reverse", "back", rear), ("fog_front", "fog", front), ("fog_rear", "fog", rear), ("daytime", "drl", front), ("high_beam", "high", front)):
        if has(id): continue
        a = lit & on & name(key); two(id, np.flatnonzero(a if a.any() else lit & on & name(key, "name")), .75, "Found by its name.")
    if "brake_middle" not in out: t = np.flatnonzero(lit & (z > 0) & np.array([bool(re.search("brakelight_m|third_?brake|high_?mount", g["low"])) for g in c.g])[c.K]); add("brake_middle", t, .8, "Found by its name.")
    turn = lit & name("turn"); q = c.mid[c.L]; far = np.abs(q[:, 0]-c.mx); mirror = _on_mirror(c, q, far)
    for id, on in (("indicator_mirror", mirror), ("indicator_front", (z < c.zf-.2) & ~mirror), ("indicator_rear", rear & ~mirror), ("indicator_side", (z >= c.zf-.2) & ~rear & ~mirror & (far > .8*c.half))):
        if not has(id): two(id, np.flatnonzero(turn & on), .8, "Found by its name.")
    for id, k in (("low_beam", "light_front"), ("tail", "light_rear")):
        if not has(id) and k in c.got and len(c.got[k]): two(id, c.got[k][np.abs(x[c.got[k]]) > .3], .5, "All light of these lamps. The car file does not tell which one it is.")
    if not has("high_beam"):                                 # two separate lamps on each side: the inner one is the high beam on most cars
        got = {}
        for w, s in (("left", -1), ("right", 1)):
            t = c.got.get(f"low_beam_{w}", np.zeros(0, int)); L = np.unique(c.L[t])
            if len(L) < 2: continue
            L = L[np.argsort(np.abs(c.mid[L, 0]))]; a = np.where(c.mid[L, 0] < 0, -c.hi[L, 0], c.lo[L, 0]); b = np.where(c.mid[L, 0] < 0, -c.lo[L, 0], c.hi[L, 0]); e = np.maximum.accumulate(b)[:-1]; gap = np.flatnonzero(a[1:]-e > .025)
            if len(gap) and .03 < e[gap[-1]]-a[0] < .25 and c.size[L[gap[-1]+1:], 0].max() > .035: got[w] = t[np.isin(c.L[t], L[:gap[-1]+1])]
        if len(got) == 2: [add(f"high_beam_{w}", t, .3, "A guess: the inner one of two lamps. The car file has one light for both beams.") for w, t in got.items()]
    for w, sign in (("left", -1), ("right", 1)):              # one lamp for tail and brake light
        if f"brake_{w}" not in out and f"tail_{w}" in out: add(f"brake_{w}", c.got[f"tail_{w}"], .6, "The car file has one lamp for the tail light and the brake light. Please check it.")
    taken = np.zeros(len(role), bool)
    for t in c.got.items():
        if t[0].split("_")[0] in ("low", "high", "daytime", "indicator", "tail", "brake", "reverse", "fog", "plate"): taken[t[1]] = True
    lone = np.zeros(len(c.n), bool); lone[c.L[lamp & (role == "") & ~taken & ~name("plate_light")]] = True
    if not has("fog_rear"):                                   # a lamp of its own low in the middle of the tail, as under a diffuser
        m = lone & (np.abs(c.mid[:, 0]-c.mx) < .09) & (c.mid[:, 2] > c.zr+.5) & (c.mid[:, 1] < c.wy+.3) & (c.size.max(1) < .25)
        if c.size[m, 0].max(initial=0) > .03: add("fog_rear_left", c.tris(m), .45, "One lamp low in the middle of the tail: counts as left. Please check it.")
    for i in np.unique(c.L[np.isin(role, ("indicator", "headlight")) & front]): lone &= ~((np.abs(c.lo-c.lo[i]) < .01).all(1) & (np.abs(c.hi-c.hi[i]) < .01).all(1))      # a second layer of a lamp that has its task
    if not has("high_beam") and "low_beam_left" in c.got and "low_beam_right" in c.got:      # a small lamp without a task right beside the low beam, towards the middle
        got = {}
        for w, sign in (("left", -1), ("right", 1)):
            a, b = c.box(c.got[f"low_beam_{w}"]); inner = min(abs(a[0]-c.mx), abs(b[0]-c.mx)); at = (c.mid[:, 0]-c.mx)*sign
            m = lone & (at > max(inner-.3, .25)) & (at < inner) & (c.mid[:, 1] > a[1]-.02) & (c.mid[:, 1] < b[1]+.02) & (np.abs(c.mid[:, 2]-(a[2]+b[2])/2) < .15) & (c.size.max(1) < .15)
            if m.any(): got[w] = c.tris(m)
        if len(got) == 2: [add(f"high_beam_{w}", t, .3, "A guess: a small lamp beside the low beam. Please check it.") for w, t in got.items()]
    t = c.got.get("glass_front")      # glass in the engine bay is no cover of a lamp: on a joint of the engine, or behind the front wheels with no lamp under it
    if t is not None and not doc.get("hand") and not edits_by_hand(doc, "glass_front"):
        L = [c.got[k] for k in ("light_front", "low_beam_left", "low_beam_right", "daytime_left", "daytime_right") if k in c.got]; L = np.unique(c.L[np.concatenate(L)]) if L else np.zeros(0, int); G = np.unique(c.L[t]); engine = c.of(re.compile("engine|motor"))
        under = np.array([((c.lo[g] < c.hi[L]+.05) & (c.hi[g] > c.lo[L]-.05)).all(1).any() for g in G], bool); kept = t[np.isin(c.L[t], G[~(engine[G] | (c.mid[G, 2] > c.zf+.1) & ~under)])]
        if len(kept) and len(kept) < len(t): add("glass_front", kept, out["glass_front"]["sure"], out["glass_front"]["note"])
    # light over the plate: by name, else what glows at the place of that name
    on = name("plate_light") & (z > c.zr); p = c.spot.get("platelight"); thin = (c.size[:, 1] < .05)[c.L]; t = np.flatnonzero(on & (lamp | (np.array([g["kind"] == "glass" for g in c.g])[c.K])))
    if len(t) or on.any(): add("plate_light", t if len(t) else np.flatnonzero(on), .9 if len(t) else .7)
    elif over.any(): add("plate_light", c.tris(over), .8 if (role[c.tris(over)] != "").all() else .55, "Found by its shape and its place above the plate.")
    elif p is not None and p[2] > c.zr: t = np.flatnonzero(lamp & (role == "") & thin & (np.abs(c.C-p) < [.22, .06, .1]).all(1) & (c.size[c.L].max(1) < .3)); add("plate_light", t, .6, _PLACE)

def _wheel(c, car, doc, lids, lamps, out, add):
    named = c.of(_N["wheel"]) & (c.mid[:, 2] < .8); spot = next((p for n, p in c.spot.items() if _N["wheel"].search(n)), None); best = None
    def points(m): t = c.tris(m); return c.T[t].reshape(-1, 3).astype(float), np.repeat(c.area[t], 3)+1e-9
    if named.any() and c.n[named].sum() > 150:
        q = c.mid[named]; w = c.A[named]; o = np.median(np.repeat(q, np.maximum((w/w.sum()*400).astype(int), 1), 0), 0); m = named & (np.abs(c.mid-o) < .3).all(1) & (c.size.max(1) < .6)
        if m.any(): best = m, _ring(*points(m))
    note, sure = "", .95 if best and best[1][3] > .6 else .75
    if best is None:                                         # a ring that leans towards one of the front seats
        cab = (c.mid[:, 2] > c.cab[0]) & (c.mid[:, 2] < .6) & (np.abs(c.mid[:, 0]) > .15) & (np.abs(c.mid[:, 0]) < .65) & (c.mid[:, 1] < c.belt+.2) & (c.size.max(1) < .46) & ~c.of(lambda g: g["kind"] == "glass", None)
        for i in np.flatnonzero(cab & (c.size[:, 0] > .3) & (c.size[:, 1] > .2) & (c.size[:, 2] < .32) & (c.n > 60)):
            o, a, R, fit = _ring(*points(np.arange(len(cab)) == i))
            if .14 < R < .23 and a[2] > .55 and abs(a[0]) < .25 and fit > .55 and (best is None or fit*np.log(c.n[i]) > best[2]): best = None, (o, a, R, fit), fit*np.log(c.n[i])
        if best is None:                                     # a rim made of several pieces
            t = np.flatnonzero(cab[c.L]); t = t[c.C[t, 1] > c.belt-.45]; got = None
            for s in (-1, 1):
                q = _rim(c.C[t[c.C[t, 0]*s > .15]].astype(float))
                if q and q[3] > .7 and (got is None or q[3] > got[3]): got = q
            if got is None: return
            o, a, R, _ = got; d = c.C[t]-o; h = d@a; e = np.linalg.norm(d-h[:, None]*a, axis=1); on = t[(np.abs(h) < .035) & (np.abs(e-R) < .03)]; best = None, _ring(c.T[on].reshape(-1, 3).astype(float), np.repeat(c.area[on], 3)+1e-9); q = best[1]
            if not (.14 < q[2] < .23 and q[1]@a > .95 and np.linalg.norm(q[0]-o) < .05): best = None, got
        o, a, R, _ = best[1]; q = c.T.reshape(-1, 3)-o; along = q@a; e = np.zeros(len(cab)); np.maximum.at(e, np.repeat(c.L, 3), np.linalg.norm(q-along[:, None]*a, axis=1)); m = cab & (e < R*1.15) & (np.abs((c.mid-o)@a) < .16); best = m, best[1]; sure, note = .7, _SHAPE
    m, (o, a, R, fit) = best
    if spot is not None and sure < .9 and np.linalg.norm(spot-o) < .2: sure, note = .85, ""
    if a[2] < .3 or not .1 < R < .3: o, a, R = c.box(c.tris(m))[0]/2+c.box(c.tris(m))[1]/2, np.array([0, .35, .937]), .18; sure, note = min(sure, .6), "Its angle could not be measured. Please check it."
    c.wheel = o, a, R; add("steering_wheel", c.tris(m), sure, note, center=[round(float(v), 4) for v in o], axis=[round(float(v), 4) for v in a/np.linalg.norm(a)], seat="left" if o[0] < c.mx else "right")

def _dials(c, car, doc, lids, lamps, out, add):
    o, a, R = getattr(c, "wheel", (np.array([-.37, c.belt-.05, -.35]), None, .18)); dash = (c.mid[:, 2] > c.cab[0]) & (c.mid[:, 2] < o[2]+.12) & (c.mid[:, 1] > o[1]-.32) & (c.mid[:, 1] < o[1]+.42) & (np.abs(c.mid[:, 0]) < .75*c.half) & (c.size.max(1) < .75); no = np.zeros(len(dash), bool)
    if "steering_wheel" in c.got: no[np.unique(c.L[c.got["steering_wheel"]])] = True
    rt = c.of(_w("script_rt"), "name"); word = c.of(_N["dash"], "name") | c.of(_N["dash"]) | c.of(_N["gauges"]) | rt; near = dash & (np.abs(c.mid[:, 0]-o[0]) < .27) & (c.mid[:, 2] < o[2]+.02) & ~no & (c.mid[:, 1] > o[1]-.12) & (c.size[:, 0] < .5); joint = c.of(_N["gauges"]); low = c.of(_w("trim", "button"), "name")
    glow = c.of(lambda g: g["kind"] == "lamp" or "emissive" in g["name"] or "script_rt" in g["name"], None); fill = c.A/np.maximum(c.size[:, 0]*np.hypot(c.size[:, 1], c.size[:, 2]), 1e-6); up = c.mid[:, 1]-o[1]; x = c.mid[:, 0]-o[0]; pic = c.of(lambda g: "baseColorTexture" in (c.f.g["materials"][g["now"]].get("pbrMetallicRoughness") or {}) and g["kind"] != "glass", None) & (np.bincount(c.k, c.A, len(c.g))[c.k] < .12) & ~no      # a picture of its own on a small piece
    lit = near & glow & (np.abs(x) < .22) & (up > -.06) & (up < .16) & (c.mid[:, 2] < o[2]-.12) & (c.nx[:, 2] > .84)
    m = near & (joint | c.of(_w("dials", "gauge", "speedo", "cluster", "tacho", "needle", "dengbiao", "script_rt", "dash_?emissive"), "name")) & ~low
    m &= (rt | joint | (up < .25) | c.of(_w("dash_?emissive"), "name")) & ~((c.nx[:, 2] < .4) & (c.size.max(1) > .2) & ~joint); m |= lit & m.any()         # the lit face behind the needles belongs to them; no badge on the windshield, no light strip of the dashboard
    if m.any(): add("gauges", c.tris(m), .95 if (m & joint).any() and (m & rt).any() else .85)
    else:
        m = near & word & (c.nx[:, 2] > .4)
        if not m.any(): m = near & (c.nx[:, 2] > .4) & c.of(lambda g: g["kind"] == "lamp", None) & (c.size[:, 0] > .05) & (c.mid[:, 1] > o[1]) & (c.mid[:, 2] < o[2]-.08)
        if not m.any():
            m = near & pic & (c.nx[:, 2] > .8) & (fill > .7) & (fill < 1.1) & (up > -.06) & (up < .12) & (c.mid[:, 2] < o[2]-.12) & (c.size[:, 1] > .06) & (c.size[:, 1] < .17); i = np.flatnonzero(m & (c.size[:, 0] > .07)); two = [a for a in i if any(np.abs((c.mid[a]-c.mid[b])[1:]).max() < .02 and abs(x[a]+x[b]) < .03 and np.abs(c.size[a]-c.size[b]).max() < .02 for b in i if a != b)]; m &= (np.abs(x) < .06) & (c.size[:, 0] > .18); m[two] = True
        add("gauges", c.tris(m), .45, _PLACE)
    if "gauges" in c.got: no[np.unique(c.L[c.got["gauges"]])] = True
    # the screen: flat, upright, looks to the back, in the middle of the dashboard
    flat = np.zeros(len(no)); q = np.flatnonzero(dash & ~no & (np.abs(c.mid[:, 0]-c.mx) < .3) & (c.size[:, 0] > .1) & (c.size[:, 0] < .75) & (c.size[:, 1] > .05) & (c.size[:, 1] < .32) & (c.size[:, 2] < .2) & (c.nx[:, 2] > .6)); names = c.of(_N["screen"], "name") | c.of(_N["screen"]); clear = c.of(lambda g: g["kind"] == "glass", None)
    if len(q):
        s = (names[q]*2.+glow[q]*1.5+clear[q]*.7+np.clip(fill[q], 0, 1)-np.clip(fill[q]-1.3, 0, 1))*(c.A[q]**.25); ok = (names | glow | clear)[q] & (fill[q] > .5); own = pic[q] & (c.nx[q, 2] > .8) & (fill[q] > .8) & (fill[q] < 1.05) & (np.abs(c.mid[q, 0]-c.mx) < .15) & (c.size[q, 0] > .15) & (c.size[q, 0] < .45) & (c.size[q, 1] > .08) & (up[q] > -.12) & (up[q] < .15) & (c.mid[q, 2] < o[2]-.1)
        if own.any() and not (ok & (up[q] < .25)).any(): ok = own
        if ok.any():
            i = q[ok][s[ok].argmax()]; m = dash & ~no & (names | glow | clear) & (c.lo > c.lo[i]-.02).all(1) & (c.hi < c.hi[i]+.02).all(1); m[i] = True; good = bool(names[i]); add("screen", c.tris(m), .85 if good and glow[i] else .7 if good or glow[i] else .45, "" if good else _PLACE)

def _seats(c, car, doc, lids, lamps, out, add):
    solid = ~c.of(lambda g: g["kind"] in ("glass", "lamp") or "carpaint" in g["name"], None); no = np.zeros(len(solid), bool)
    for k in ("steering_wheel", "gauges", "screen", "door_left", "door_right", "door_left_rear", "door_right_rear", "trunk"):
        if k in c.got: no[np.unique(c.L[c.got[k]])] = True
    spot = {k: c.spot[k] for k in ("seat_dside_f", "seat_pside_f", "seat_dside_r", "seat_pside_r", "seat_dside_r2", "seat_pside_r2") if k in c.spot and np.abs(c.spot[k][0]) > .1}; joint = c.of(_N["seats"]); soft = c.of(_w("leather", "seat", "alcan", "alc", "suede", "fabric", "stitch", "cloth", "stof", "couro", "interior", "carbon", "belt"), "name"); wz, wy = (c.wheel[0][2], c.wheel[0][1]-.1) if hasattr(c, "wheel") else (c.front+.35, c.belt-.15)
    cab = solid & ~no & (c.mid[:, 2] > c.cab[0]+.3) & (c.mid[:, 2] < c.cab[1]+.1) & (c.hi[:, 1] < c.belt+.42)
    def seat(box_lo, box_hi):
        """islands that lie in this box, around the biggest upright one; the floor does not fit in, thin mats at the bottom are left out"""
        m = cab & c.inside(box_lo, box_hi)
        if not m.any(): return m
        base = np.percentile(np.repeat(c.lo[m, 1], np.maximum((c.A[m]*2000).astype(int), 1)), 2); m &= ~((c.size[:, 1] < .06) & (c.hi[:, 1] < base+.12) & (c.size[:, [0, 2]].max(1) > .2)); tall = m & (c.size[:, 1] > .3) & (c.size[:, 0] > .25)
        if not tall.any(): tall = m & (c.size[:, 1] > .15) & (c.A > .05)
        if not tall.any(): return m & False
        i = np.flatnonzero(tall); i = i[c.A[i] > .25*c.A[i].max()]; a, b = c.lo[i].min(0), c.hi[i].max(0); return m & c.inside(a-[.02, .35, .62], b+[.02, .24, .12]) & ~((c.mid[:, 2] < a[2]) & (c.hi[:, 1] > min(a[1]+.45, wy+.1)) & (c.size[:, 1] < .3)) & ~((c.mid[:, 2] < wz+.12) & (c.hi[:, 1] > wy)) & ~((c.lo[:, 1] > b[1]-.03) & (c.size[:, 0] < .14)) & ~((c.size[:, 2] > .4) & (c.size[:, :2].max(1) < .12))      # no belt holders under the roof, no strips of the side walls
    done = no.copy(); back = []
    for w, s, k in (("left", -1, "seat_dside_f"), ("right", 1, "seat_pside_f")):
        p = spot.get(k); o = p if p is not None and p[0]*s > 0 and abs(p[2]-wz-.35) < .5 else np.array([s*.37, c.wy+.2, wz+.32]); x = np.sort([s*.03, s*.74]); m = seat([x[0], c.a[1]+.02, wz-.25], [x[1], c.belt+.42, wz+1.02]) & ~((c.lo[:, 2] < wz-.12) & (c.size[:, 0] < .3))
        if m.any(): area = c.A[m].sum(); n = c.A[m & joint].sum() > .3*area; add(f"seat_{w}", c.tris(m), .9 if n else .8 if p is not None and c.A[m & soft].sum() > .3*area else .55, "" if n or p is not None else _SHAPE); done |= m; back.append(c.box(c.tris(m)))
    rows = [spot[k][2] for k in spot if "_r" in k]; z0 = np.mean([b[2] for _, b in back]) if back else wz+.95; low = np.mean([a[1] for a, _ in back]) if back else c.wy
    if rows or z0+.5 < c.cab[1]:
        cab &= ~done; m = seat([-.82*c.half, low-.05, z0-.35], [.82*c.half, c.belt+.4, (max(rows) if rows else z0+.45)+.75]) & (c.mid[:, 2] > z0-.1) & ~((c.nx[:, 1] > .8) & (c.lo[:, 1] > c.belt-.12))      # not the shelf under the rear window
        if m.any(): m &= ~((np.abs(c.mid[:, 0]) > .4*c.half) & (c.size[:, 0] < .35) & (c.lo[:, 2] > c.zr-.22) & (c.hi[:, 1] < c.wy+.5))      # not the springs of the rear wheels
        wide = m & (c.size[:, 0] > .3) & (c.size[:, 1] > .1)
        if wide.any(): m &= (c.mid[:, 2] > c.lo[wide, 2].min()-.02) & (c.mid[:, 2] < c.hi[wide, 2].max())          # not the end of the console between the front seats, nothing behind the bench
        few = c.A[m & wide].sum() < .7; big = solid & ~no & ~done & (c.A > 2) & (c.size[:, 0] > 1) & (c.size[:, 0] < 1.75*c.half) & (c.size[:, 2] > 1) & (c.lo[:, 2] < z0-.5) & (c.hi[:, 2] > z0+.6)
        if few and big.any():                                # a bench that is one piece with the whole interior: cut out by its place
            t = np.flatnonzero(big[c.L] & (np.abs(c.C[:, 0]-c.mx) < .72*c.half) & (c.C[:, 2] > z0) & (c.C[:, 2] < z0+.85) & (c.C[:, 1] > low+.02) & (c.C[:, 1] < c.belt+.2) & ~((np.abs(c.N[:, 1]) > .7) & (c.C[:, 1] > c.belt+.08)))
            if c.area[t].sum() > .5: add("seats_rear", t, .45, "The rear seats are one piece with the rest of the interior. Please check them."); m &= False
        if m.any() and c.A[m].sum() > .4: n = c.A[m & joint].sum() > .3*c.A[m].sum(); add("seats_rear", c.tris(m), .4 if few else .85 if n else .7 if rows else .5, "Only pieces of the rear seats were found. Please check them." if few else "" if n or rows else _SHAPE)

def _outside(c, car, doc, lids, lamps, out, add):
    x = c.mid[:, 0]-c.mx; paint = c.of(lambda g: g["name"].startswith(("carpaint", "vehicle_paint")), None); glass = c.of(lambda g: g["kind"] == "glass", None); lamp = c.of(lambda g: g["kind"] == "lamp", None); joint = c.of(_N["mirror"])
    pane = c.pane; side = [c.got[k] for k in ("window_left", "window_right") if k in c.got]
    if side and pane > .97*c.half:                           # a window that stands as wide as the car has the mirror's own glass in it: measure without that
        q = np.abs(c.T[np.concatenate(side)][:, :, 0]); q = q[q < .9*c.half]; pane = float(q.max()) if len(q) else pane
    for w, s in (("left", -1), ("right", 1)):                # mirrors: small islands that stand out from the side window, at its front lower corner
        lo, hi = np.where(s > 0, c.lo[:, 0], -c.hi[:, 0]), np.where(s > 0, c.hi[:, 0], -c.lo[:, 0]); m = (lo > pane-.14) & (hi > pane+.16) & (c.mid[:, 1] > c.belt-.09) & (c.mid[:, 1] < c.belt+.27) & (c.mid[:, 2] > c.front-.3) & (c.mid[:, 2] < c.front+.4) & (c.size < [.42, .32, .42]).all(1)
        if m.any(): i = np.flatnonzero(m); a, b = c.lo[i].min(0)-.012, c.hi[i].max(0)+.012; m = m | c.inside(a, b)
        n = joint & (x*s > 0); t = c.tris(m | n)
        far = np.flatnonzero(((c.C[:, 0]-c.mx)*s > c.pane+.13) & (c.C[:, 1] > c.belt-.03) & (c.C[:, 1] < c.belt+.27) & (c.C[:, 2] > c.front-.3) & (c.C[:, 2] < c.front+.4))
        t = np.union1d(t, far)                               # a mirror that is one piece with the door: what sticks out
        add(f"mirror_{w}", t, .95 if n.any() else .75, "" if n.any() else "Found by its shape and place.")
    grip = c.of(_w("handle(?!bar|brake)", "puxador", "ma[cç]aneta", "t[uü]rgriff", "poign", "klamk", "ruchk"))
    for w, s in (("left", -1), ("right", 1)):                # door handles outside: by name, else a small long piece on the skin of the front door, near the joint of the old game
        if f"door_{w}" not in c.got: continue
        a, b = c.box(c.got[f"door_{w}"]); there = (x*s > 0) & (c.mid[:, 2] > a[2]) & (c.mid[:, 2] < b[2]+.05); m = grip & there & (np.abs(c.mid[:, 0]) > .6*c.half); sure, note = .95, ""
        q = c.T[c.got[f"door_{w}"]].reshape(-1, 3); q = q[q[:, 1] < c.belt-.05, 0]; wide = max(abs(a[0]), abs(b[0])); skin = min(wide, float(np.abs(q).max())+.04) if len(q) else wide      # a mirror on the door makes its box wider than its skin: a handle is measured from the skin
        if not c.n[m].sum():
            on = np.zeros(len(x), bool); on[np.unique(c.L[c.got[f"door_{w}"]])] = True; e = c.size; p = c.spot.get(f"handle_{'dp'[s > 0]}side_f"); m = on & ~glass & (e[:, 2] > .08) & (e[:, 2] < .34) & (e[:, 1] < .13) & (e[:, 0] < .13) & (e[:, 2] > 1.3*e[:, 1]) & (np.maximum(c.hi[:, 0]*s, -c.lo[:, 0]*-s) > skin-.16) & (c.mid[:, 1] < c.belt+.03) & (c.mid[:, 1] > c.belt-.34) & (c.mid[:, 2] > a[2]+.55*(b[2]-a[2]))
            if p is not None and (m & (np.abs(c.mid-p) < [.12, .12, .2]).all(1)).any(): m &= (np.abs(c.mid-p) < [.12, .12, .2]).all(1); sure, note = .8, ""
            else: sure, note = .5, _SHAPE
            if not m.any():
                t = _grip(c, w, s, p)
                if len(t): add(f"handle_{w}", t, .5, _SHAPE, **_box(c, t))
            if m.any(): i = np.flatnonzero(m)[(c.size[m, 2]*c.A[m]).argmax()]; m = m & (np.abs(c.mid-c.mid[i]) < .12).all(1)
        if m.any(): add(f"handle_{w}", c.tris(m), sure, note, **_box(c, c.tris(m)))
    m = c.of(_N["wipers"]) | c.of(_N["wipers"], "name")
    if m.any(): add("wipers", c.tris(m), .95)
    elif "windscreen" in c.got:                              # long thin pieces that lie on the lower part of the windscreen
        t = c.got["windscreen"]; a, b = c.box(t); u = np.array([(i, j, 5-i-j) for i in range(6) for j in range(6-i)])/5.; P = np.einsum("uk,tkd->tud", u, c.T[t]).reshape(-1, 3); h = np.linspace(0, b[0], 9); edge = (h[:-1]+h[1:])/2, [P[(np.abs(P[:, 0]-c.mx) >= u-.03) & (np.abs(P[:, 0]-c.mx) <= v+.03), 2].min(initial=9.) for u, v in zip(h, h[1:])]; up = np.repeat(c.N[t]*np.where(c.N[t, 1:2] < 0, -1, 1), len(u), 0); ok = []
        for i in np.flatnonzero(~glass & ~paint & ~lamp & (c.size.max(1) > .25) & (c.size.max(1) < .95) & (c.size[:, 0] > .2) & (c.size[:, 1] < .25) & (c.lo[:, 1] > a[1]-.15) & (c.mid[:, 1] < a[1]+.22) & (c.mid[:, 2] > a[2]-.2) & (c.mid[:, 2] < a[2]+.4) & (np.abs(c.mid[:, 0]) < b[0]) & (c.n > 8)):
            q = c.T[c.L == i].reshape(-1, 3).astype(float); o = q-q.mean(0); v = np.linalg.eigh(o.T@o)[1]; e = np.ptp(o@v, 0); j = max(len(P)//1500, 1); w = q[::max(len(q)//24, 1)]; D = np.linalg.norm(P[::j, None]-w[None], axis=2); d = D.min(0); k = D.argmin(0); above = ((w-P[::j][k])*up[::j][k]).sum(1); on = w[:, 2] > np.interp(np.abs(w[:, 0]-c.mx), *edge)+.01
            if e[2] > .25 and e[1] < .09 and e[0] < .07 and e[2] > 6*e[1] and np.median(d) < .16 and not (on.mean() > .3 and np.median(above[on]) < .001): ok.append(i)      # below the glass = a slot in the dashboard
        if ok: i = np.array(ok); m = np.isin(np.arange(len(x)), i); add("wipers", c.tris(m), .55, _SHAPE)
    m = c.of(_N["fuel"])
    if m.any() and c.n[m].sum(): add("fuel_flap", c.tris(m), .95)
    else:                                                    # a small plate on one rear fender, without a twin on the other side: a piece of its own, or a smooth patch that ends at its gap
        zone = lambda p, more: (np.abs(p[:, 0]-c.mx) > (.7-more)*c.half) & (np.abs(p[:, 2]-c.zr) < .85+more) & (p[:, 1] > c.wy+.2-more) & (p[:, 1] < c.belt+.12+more); t = np.flatnonzero(np.array([g["kind"] not in ("glass", "lamp") for g in c.g])[c.K] & zone(c.C, .3)); pick, cuts = None, []
        for lab, fill in ((np.unique(c.L[t], return_inverse=True)[1].reshape(-1), .62), (_joined(c.F[t]), 1), (_patches(c.T[t], c.N[t]), .62)) if len(t) else ():      # (cut out of the fender by its points only: needs a rim turned inwards)
            a, b, A = _boxes(c, t, lab); n = len(A); s = b-a; o = (a+b)/2; cuts.append((lab, o, s))
            if pick: continue
            side = np.bincount(lab, c.area[t]*np.abs(c.N[t, 0]), n)/A; body = np.bincount(lab, paint[c.L[t]], n) > 0
            ok = zone(a, 0) & zone(b, 0) & (s[:, 1] > .085) & (s[:, 1] < .24) & (s[:, 2] > .085) & (s[:, 2] < .27) & (s[:, 0] < .12) & (side > .5) & (A > fill*s[:, 1]*s[:, 2]) & (A < 2.2*s[:, 1]*s[:, 2]) & (np.maximum(s[:, 1], s[:, 2]) < 1.9*np.minimum(s[:, 1], s[:, 2])); q = [i for i in np.flatnonzero(ok) if not ((np.abs(o-o[i]*[-1, 1, 1]) < .03).all(1) & (np.abs(s-s[i]) < .03).all(1)).any()]
            def outside(i): e = (np.abs(c.C[t, 1]-o[i, 1]) < .05) & (np.abs(c.C[t, 2]-o[i, 2]) < .05) & (c.C[t, 0]*o[i, 0] > 0); return np.abs(c.C[t[e], 0]).max() < np.abs([a[i, 0], b[i, 0]]).max()+.015
            q = [i for i in q if outside(i)]
            if q: i = max(q, key=lambda i: (body[i], A[i])); pick = o[i], s[i]
        if pick: add("fuel_flap", t[np.any([((np.abs(o-pick[0]) < [.06, .07, .07]).all(1) & (s < pick[1]+.03).all(1))[lab] for lab, o, s in cuts[::2]], 0)], .5, _SHAPE)
    # exhaust tips: tubes around the places that the old game calls exhaust
    P = [p for n, p in c.spot.items() if re.match(r"exhaust(_\d+)?$", n) and p[2] > c.zr+.2]; can = ~paint & ~glass & ~lamp & (c.size < [.34, .22, .75]).all(1) & (c.mid[:, 1] < c.wy+.45) & (c.hi[:, 2] > c.zr+.45) & (c.n > 11) & (c.size[:, :2].min(1) > .02); joint = c.of(_N["exhaust"]) & (c.hi[:, 2] > c.b[2]-.6); end = c.b[2]; tips = np.zeros(len(x), bool); word = c.of(_w("exhaust", "chrome", "steel", "pipe", "muffler", "tip"), "name")
    if joint.any(): tips |= joint & (c.hi[:, 2] > c.hi[joint, 2].max()-.4)
    if not tips.any():
        for p in P: d = np.maximum(np.maximum(c.lo-p, p-c.hi), 0); m = can & (d[:, :2].max(1) < .012) & (d[:, 2] < .16) & (c.hi[:, 2] > p[2]-.18) & (np.abs(c.mid[:, :2]-p[:2]).max(1) < .1) & (np.abs(c.size[:, 0]-c.size[:, 1]) < .75*c.size[:, :2].max(1)); tips |= m
    sure, note = (.95 if joint.any() else .85 if tips.any() else .5), ""
    if not tips.any():                                       # tubes that end low at the back, one on each side
        m = can & (c.mid[:, 1] < c.wy+.2) & (c.hi[:, 2] > end-.45) & (np.abs(c.size[:, 0]-c.size[:, 1]) < .35*c.size[:, :2].max(1)) & (c.size[:, 0] > .06) & (c.size[:, 0] < .2) & (c.nx[:, 2] < .5) & (c.nx.max(1) < .8) & (c.n > 30); q = np.flatnonzero(m)
        two = lambda q: [i for i in q if ((np.abs(c.mid[q]-c.mid[i]*[-1, 1, 1]) < .04).all(1)).any()]; q = two(q)
        if not q:                                            # wide or double tips: a tube that shows at the back
            m = can & (c.mid[:, 1] < c.wy+.2) & (c.hi[:, 2] > end-.5) & (c.size[:, 0] > .06) & (c.size[:, 0] < .28) & (c.size[:, 1] > .05) & (c.size[:, 1] < .17) & (c.size[:, 0] < 3.4*c.size[:, 1]) & (c.size[:, 2] > .05) & (c.nx[:, 2] < .45) & (c.nx.max(1) < .8) & (np.abs(x) > .25) & (c.n > 60) & (bodykit.seen(c).vis[5] > .1); q = two(np.flatnonzero(m))
            if q: a, b = c.lo[q].min(0), c.hi[q].max(0); q = [i for i in np.flatnonzero(can & (c.lo[:, 1] > a[1]-.01) & (c.hi[:, 1] < b[1]+.01) & (c.lo[:, 2] > a[2]-.05) & (c.hi[:, 2] < b[2]+.01)) if any((c.lo[i, 0] > c.lo[k, 0]-.01) & (c.hi[i, 0] < c.hi[k, 0]+.01) for k in q)]
        tips[q] = True; note = _SHAPE
    side = np.where(np.abs(x) < .02, -1, np.sign(x)); late = np.zeros(len(x), bool)     # a pipe right in the middle stays in one piece and goes with the left ones
    if not ((tips & (side < 0)).any() and (tips & (side > 0)).any()):     # a side has nothing: long pipes set back in the diffuser, a pair, that show a little from behind
        m = can & (c.mid[:, 1] < c.wy+.2) & (c.hi[:, 2] > end-.5) & (c.size[:, 0] > .06) & (c.size[:, 0] < .28) & (c.size[:, 1] > .05) & (c.size[:, 1] < .2) & (c.nx[:, 2] < .15) & (c.size[:, 2] > 1.2*c.size[:, :2].max(1)) & (c.n > 100)
        if m.any(): m &= bodykit.seen(c).vis[5] > .02
        q = np.flatnonzero(m); q = [i for i in q if ((np.abs(c.mid[q]-c.mid[i]*[-1, 1, 1]) < .04).all(1) & (np.abs(c.size[q]-c.size[i]) < .04).all(1) & (q != i)).any()]
        for s in (-1, 1):
            if not (tips & (side == s)).any(): late[[i for i in q if side[i] == s]] = True
    if (tips | late).any():
        if (np.abs(x[tips | late]) < .3).all(): note = "The exhaust is in the middle of this car: a middle pipe counts as left."
        for w, s in (("left", -1), ("right", 1)):
            q = c.tris((tips | late) & (side == s))
            if len(q): add(f"exhaust_{w}", q, .5 if late[side == s].any() else sure, note or _SHAPE if late[side == s].any() else note, **_box(c, q))

def _plates(c, car, doc, lids, lamps, out, add):
    x = c.mid[:, 0]-c.mx; named = c.of(_N["plate"]) | c.of(lambda g: "licenseplate" in g["name"] or bool(_N["plate"].search(g["name"].split(" ", 1)[-1])), None); named &= ~c.of(_N["plate_light"]); lamp = c.of(lambda g: g["kind"] == "lamp", None); size = c.size
    flat = (np.abs(x) < .06) & (size[:, 0] > .24) & (size[:, 0] < .62) & (size[:, 1] > .08) & (size[:, 1] < .24) & (size[:, 2] < .12) & (c.nx[:, 2] > .6)
    pipe = np.zeros(len(x), bool); pipe[np.unique(c.L[np.concatenate([c.got.get(k, np.zeros(0, int)) for k in ("exhaust_left", "exhaust_right")])])] = True
    for id, s, end in (("plate_front", -1, c.a[2]), ("plate_rear", 1, c.b[2])):
        zone = (c.mid[:, 2]*s > (c.zf*-1 if s < 0 else c.zr)+.25) & (np.abs(x) < .32) & ~pipe; m = named & zone & (size[:, 0] < .7) & (size[:, 1] < .3); sure, note = .95, ""
        if not (m & (size[:, 0] > .1)).any() and not c.A[m].sum() > .015:
            m = flat & zone & ~lamp & (c.n < 3000) & (c.A < 2.6*size[:, 0]*np.hypot(size[:, 1], size[:, 2])) & (c.A > .6*size[:, 0]*size[:, 1]) & (size[:, 0] > 1.2*size[:, 1]) & (size[:, 0] < 5.2*size[:, 1]) & ~c.of(_N["grille"], "name") & ~c.of(lambda g: g["name"].startswith(("carpaint", "vehicle_paint")), None); sure, note = .5, _SHAPE
            for i in np.flatnonzero(m):                      # a plate is never behind something else
                a, b = c.lo[i], c.hi[i]; q = ((c.C[:, :2] > a[:2]) & (c.C[:, :2] < b[:2])).all(1) & (c.C[:, 2]*s > max(a[2]*s, b[2]*s)+.015); m[i] = c.area[q] @ np.abs(c.N[q, 2]) < .15*size[i, 0]*size[i, 1]
            if m.any(): i = np.flatnonzero(m)[(c.mid[m, 2]*s).argmax()]; m = m & (np.abs(c.mid-c.mid[i]) < .04).all(1)
        if m.any():
            big = m & (size[:, 0] > .2) if (m & (size[:, 0] > .2)).any() else m; i = np.flatnonzero(big); a, b = c.lo[i].min(0)-.02, c.hi[i].max(0)+.02; m = m | c.inside(a, b) & (size[:, 2] < .1); t = c.tris(m); N = c.N[t]*c.area[t][:, None]; N = N*np.where(N[:, 2:]*s < 0, -1, 1); n = N[np.abs(N[:, 2]) > .5*np.abs(N).max(1)].sum(0); n[0] = 0; n /= max(np.linalg.norm(n), 1e-9); add(id, t, sure, note, **_box(c, c.tris(big)), axis=[round(float(v), 4) for v in n])
            if s > 0 and "plate_light" not in out: over = _plate_lamps(c, np.array([(a[0]+b[0])/2, b[1]-.02, (a[2]+b[2])/2])); add("plate_light", c.tris(over), .55, "Found by its shape and its place above the plate.")
            continue
        # no plate in the file: where it would be
        p = c.spot.get("platelight") if s > 0 else None
        if s > 0 and p is None and "plate_light" in out: a, b = c.box(c.got["plate_light"]); p = (a+b)/2      # below its light
        mid = np.abs(c.C[:, 0]-c.mx) < .15; t = np.flatnonzero(mid & (c.C[:, 2]*s > abs(end)-.6) & (c.area > 0)); P = np.concatenate([c.T[t].reshape(-1, 3), c.C[t]]); P = P[np.abs(P[:, 0]-c.mx) < .15]
        if not len(P): continue
        lo = c.wy-.15; step = np.floor((P[:, 1]-lo)/.02).astype(int); ok = (step >= 0) & (step < 50); wall = np.full(50, -9.); np.maximum.at(wall, step[ok], P[ok, 2]*s)
        if p is not None and p[2] > c.zr+.2: y = float(p[1])-.085
        else: score = [(-np.ptp(wall[i:i+7])*3+wall[i:i+7].mean()-(.004*i if s < 0 else .002*i), i) if wall[i:i+7].min() > 0 else (-99, i) for i in range(4, 43)]; y = lo+.02*(max(score)[1]+3.5)
        i = int((y-lo)/.02); z = wall[max(i-3, 0):i+4]; z = z[z > 0]
        if len(z): out[id] = dict(parts=[], sure=.4 if p is not None else .2, note="The car file has no plate here. This is the place where it would be.", center=[round(c.mx, 4), round(y, 4), round(float(np.median(z))*s, 4)], size=[.305, .155, .01], axis=[0., 0., float(s)])

def _logos(c, car, doc, lids, lamps, out, add):
    """the badges at both ends: what is named like one, names in letters (anywhere on that end), the emblem in the middle, and single finely made badges beside it. Everything has to be seen from that end"""
    taken = np.zeros(len(c.n), bool); taken[np.unique(c.L[np.concatenate([c.got[k] for k in c.got if k.startswith(("plate_", "exhaust", "handle", "wipers", "mirror", "door_", "engine"))] or [np.zeros(0, int)])])] = True
    x = c.mid[:, 0]-c.mx; clear = c.of(lambda g: g["kind"] == "glass" or bool(g["role"]), None); mine = c.of(lambda g: g["mine"], None); shader = c.of(lambda g: g["name"].startswith("vehicle_badges"), None); named = c.of(_N["logo"], "low") | c.of(lambda g: bool(_N["logo"].search(_word(g["name"]))), None)
    no = c.of(lambda g: bool(_NOLOGO.search(g["low"]+" "+_word(g["name"]))), None)
    for side, s in (("front", -1), ("rear", 1)):
        far = c.hi[:, 2].max() if s > 0 else -c.lo[:, 2].min(); z = c.mid[:, 2]*s; big = c.size.max(1); near = (z > far-.75) & (z > (c.zr if s > 0 else -c.zf)+.1) & (np.abs(x) < .8*c.half) & (c.mid[:, 1] > c.wy-.12) & (c.mid[:, 1] < c.belt+.25) & ~taken; seen = {}; faces = c.nx[:, 2] > .25
        end = np.flatnonzero(c.C[:, 2]*s > far-.9); C, flat = c.C[end], c.area[end]*np.abs(c.N[end, 2])
        def shown(i):
            """is less than half of the face of this island covered by what lies before it?"""
            if i not in seen: a, b = c.lo[i], c.hi[i]; seen[i] = flat[(C[:, 2]*s > max(a[2]*s, b[2]*s)+.015) & (C[:, 0] > a[0]) & (C[:, 0] < b[0]) & (C[:, 1] > a[1]) & (C[:, 1] < b[1])].sum() < .5*max(c.size[i, 0]*c.size[i, 1], 1e-6)
            return seen[i]
        def twin(i): return bool(((np.abs(c.mid-(c.mid[i]*[-1, 1, 1]+[2*c.mx, 0, 0])) < .03).all(1) & (np.abs(c.size-c.size[i]) < .012).all(1) & (np.abs(c.n-c.n[i]) < .1*c.n[i]+3) & (np.arange(len(c.n)) != i)).any())
        board = near & c.inside(*[v+q for v, q in zip(c.box(c.got[f"plate_{side}"]), (-.03, .03))]) if f"plate_{side}" in c.got else near & False; m = near & faces & (named | shader & (c.size[:, 2] < .1)) & ~no & ~board & ~clear & (c.size[:, 0] < np.where(c.size[:, 1] < .06, .45, .2)) & (big > .02) & (c.size[:, 1] < .16) & (c.size[:, 1] > .008); sure = [i for i in np.flatnonzero(m) if (abs(x[i]) < .03 or not twin(i)) and shown(i)]
        words = []; q = near & (c.nx[:, 2] > .15) & ~no & ~mine & ~board & (c.n >= 6) & (c.size[:, 1] > .008) & (c.size[:, 1] < .11) & (c.size[:, 0] < 4.2*c.size[:, 1]) & (c.size[:, 0] > .003) & (c.size[:, 2] < .06)
        for k in np.unique(c.k[q]):
            i = np.flatnonzero(q & (c.k == k)); i = i0 = i[np.argsort(c.mid[i, 0])]
            while len(i) >= 3:                               # a row: from left to right, same height, little room between them
                row = [i[0]]
                for j in i[1:]:
                    l = row[-1]; h = max(c.size[l, 1], c.size[j, 1])
                    if abs(c.mid[j, 1]-c.mid[l, 1]) < .4*h and min(c.size[l, 1], c.size[j, 1]) > .6*h and -.5*h < c.lo[j, 0]-c.hi[l, 0] < 4.2*h and abs(c.mid[j, 2]-c.mid[l, 2]) < .03: row.append(j)
                i = i[~np.isin(i, row)]; r = np.array(row)
                if not 3 <= len(r) <= 24: continue
                w = c.hi[r].max(0)-c.lo[r].min(0); alike = np.mean([((np.abs(c.mid[r, 0]+c.mid[j, 0]-2*c.mx) < .006) & (c.n[r] == c.n[j]) & (np.abs(c.size[r, 0]-c.size[j, 0]) < .002) & (r != j)).any() for j in r]); kinds = len(np.unique(c.n[r]))
                if .06 < w[0] < .9 and w[0] > 2*w[1] and alike < .6 and np.median(c.n[r]) >= 10 and kinds > .45*len(r) and np.mean([shown(j) for j in r]) > .6:
                    h = np.median(c.size[r, 1]); y = c.mid[i0, 1]-np.median(c.mid[r, 1]); more = (np.abs(y) > .6*h) & (np.abs(y) < 5*h) & (np.abs(c.size[i0, 1]-h) < .5*h) & (c.mid[i0, 0] > c.lo[r, 0].min()-w[0]) & (c.mid[i0, 0] < c.hi[r, 0].max()+w[0])      # the same again above and below: a grille
                    if more.sum() < .7*len(r): words.append(r)
        fill = c.A*c.nx[:, 2]/np.maximum(c.size[:, 0]*c.size[:, 1], 1e-6); fine = near & ~no & ~mine & ~board & ~clear & (c.size[:, 2] < .09)      # a badge is finely made and more or less flat
        one = fine & faces & (np.abs(x) > .15) & (c.n >= 120) & (c.size[:, 0] > .035) & (c.size[:, 0] < .26) & (c.size[:, 1] > .018) & (c.size[:, 1] < .125) & (fill > .25) & (fill < 1.2) & (c.mid[:, 1] < c.belt+.15); one = [i for i in np.flatnonzero(one) if not twin(i) and shown(i)]
        if not any(abs(x[i]) < .03 for i in sure):           # the emblem in the middle: the highest one, not below a name that is there; or a name that hangs together
            top = max([c.mid[r, 1].max() for r in words if abs(c.lo[r, 0].min()+c.hi[r, 0].max()-2*c.mx) < .06], default=-9.); m = fine & faces & (np.abs(x) < .012) & (z > far-.3) & (c.mid[:, 1] > top) & (c.n > 60) & (c.size[:, 0] > .05) & (c.size[:, 0] < .2) & (c.size[:, 1] > .03) & (c.size[:, 1] < .17) & (c.size[:, 0] < 2.2*c.size[:, 1]) & (c.size[:, 1] < 1.6*c.size[:, 0]) & (fill > .35) & (fill < 1.2); q = [i for i in np.flatnonzero(m) if shown(i)]
            if not q and top < -5: m = fine & (np.abs(x) < .012) & (c.nx[:, 2] > .15) & (z > far-.3) & (c.n > 300) & (c.size[:, 0] > .12) & (c.size[:, 0] < .45) & (c.size[:, 1] > .015) & (c.size[:, 1] < .06) & (fill < .5); q = [i for i in np.flatnonzero(m) if shown(i)]
            if not q and not sure and not one and not words: m = near & faces & ~no & ~board & ~clear & (np.abs(x) < .012) & (z > far-.3) & (c.n > 30) & (np.abs(c.size[:, 0]-.075) < .025) & (c.size[:, 1] > .03) & (c.size[:, 1] < .1) & (c.size[:, 2] < .09) & (fill > .6) & (fill < 1); q = [i for i in np.flatnonzero(m) if shown(i)]
            if q: one.append(max(q, key=lambda i: c.mid[i, 1]))
        got = [np.array([i]) for i in [*sure, *one]]+words
        if not got: continue
        for r in list(got):                                  # what goes on in the same line (rings, wings), its edge, its ground and the small pieces on it
            a, b = c.lo[r].min(0), c.hi[r].max(0); h = b[1]-a[1]; same = near & ~no & ~board & (c.k == c.k[r[0]]) & (c.lo[:, 1] > a[1]-.2*h) & (c.hi[:, 1] < b[1]+.2*h) & (c.lo[:, 2] > a[2]-.03) & (c.hi[:, 2] < b[2]+.03) & (c.size[:, 0] < 4*h)
            while abs(a[0]+b[0]-2*c.mx) < .06 or len(r) > 2:
                m = same & (c.hi[:, 0] > a[0]-.6*h) & (c.lo[:, 0] < b[0]+.6*h); a2, b2 = np.minimum(a, c.lo[m].min(0, initial=9.)), np.maximum(b, c.hi[m].max(0, initial=-9.)); got.append(np.flatnonzero(m))
                if (a2 == a).all() and (b2 == b).all() or b2[0]-a2[0] > .6: break
                a, b = a2, b2
            q = fine & (np.abs(c.mid-(a+b)/2) < .015).all(1) & (c.lo < a+.004).all(1) & (c.hi > b-.004).all(1) & (c.size[:, 0] < 1.5*(b-a)[0]) & (c.size[:, 1] < 2*h); got.append(np.flatnonzero(q)); m = near & ~no & ~mine & ~board & ~clear & (c.lo > a-[.012, .012, .03]).all(1) & (c.hi < b+[.012, .012, .03]).all(1); got.append(np.flatnonzero(m))
        add(f"color_logo_{side}", c.tris(np.unique(np.concatenate(got))), .8 if sure else .5, "" if sure else _SHAPE)

def _shown(c, s, deep=1.1, step=.007):
    """how many m2 of each island one sees from the front (s=-1) or rear (s=1): the nearest thing in every cell of 7 mm; panes hide nothing"""
    far = c.hi[:, 2].max() if s > 0 else -c.lo[:, 2].min(); t = np.flatnonzero((c.C[:, 2]*s > far-deep) & (c.C[:, 1] < c.belt+.1) & (np.abs(c.N[:, 2]) > .02) & ~c.of(lambda g: g["kind"] == "glass", None)[c.L]); n = np.clip(np.ceil(c.area[t]*np.abs(c.N[t, 2])/step**2*3), 1, 30000).astype(int); i = np.repeat(t, n)
    r = np.random.default_rng(1).random((len(i), 2)); f = r.sum(1) > 1; r[f] = 1-r[f]; T = c.T[i]; P = T[:, 0]+(T[:, 1]-T[:, 0])*r[:, :1]+(T[:, 2]-T[:, 0])*r[:, 1:]; k = np.floor(P[:, 0]/step).astype(np.int64)*100000+np.floor(P[:, 1]/step).astype(np.int64); o = np.lexsort((P[:, 2]*s, k)); top = o[np.r_[k[o][1:] != k[o][:-1], True]]
    return np.bincount(c.L[i[top]], minlength=len(c.n))*step**2
def _in_lamp(c, t):
    """which of the triangles t lie behind the glass of a front lamp, seen from in front"""
    G = c.T[c.got.get("glass_front", np.zeros(0, int))]
    if not len(G): return np.zeros(len(t), bool)
    k = np.ceil(np.linalg.norm(np.cross(G[:, 1]-G[:, 0], G[:, 2]-G[:, 0]), axis=1)/2/1e-4).astype(int).clip(1, 4000); i = np.repeat(np.arange(len(G)), k); w = np.random.default_rng(1).dirichlet((1, 1, 1), len(i)); P = np.concatenate([(G[i]*w[:, :, None]).sum(1), G.reshape(-1, 3)]); P = P[P[:, 2] < c.zf+.6]
    cell = lambda Q: (np.floor(Q[:, 0]/.02).astype(int)+512)*1024+np.floor(Q[:, 1]/.02).astype(int)+512
    front = np.full(1 << 20, np.inf); np.minimum.at(front, cell(P), P[:, 2]); front = np.min([np.roll(front, a) for a in (-1025, -1024, -1023, -1, 0, 1, 1023, 1024, 1025)], axis=0); z = c.C[t, 2]; gz = front[cell(c.C[t])]; return (z > gz+.01) & (z < gz+.6)

def _grille(c, car, doc, lids, lamps, out, add):
    """what fills the openings of the nose and is seen from there: by its name; else flat sheets, nets and rows of bars between the lamps"""
    x = c.mid[:, 0]-c.mx; clear = c.of(lambda g: g["kind"] in ("glass", "lamp"), None); mine = c.of(lambda g: g["mine"], None); end = c.mid[:, 2] < c.zf-.3; seen = _shown(c, -1); joint = c.of(_N["grille"]) & end & ~clear; name = c.of(lambda g: bool(_N["grille"].search(_word(g["name"]))), None) & end & ~clear & (c.mid[:, 1] < c.belt+.05); m = (joint | name) & ~mine
    if seen[m].sum() > .02 and c.A[m].sum() > .02: return add("color_grille", c.tris(m), .85 if joint.any() else .75)
    no = np.zeros(len(end), bool); no[np.unique(c.L[np.concatenate([c.got[k] for k in c.got if k.startswith(("plate_", "color_logo", "glass_", "light_", "engine", "fog", "splitter", "low_beam", "high_beam", "daytime", "indicator"))] or [np.zeros(0, int)])])] = True
    if "plate_front" in c.got: a, b = c.box(c.got["plate_front"]); no |= c.inside(a-.05, b+.05)      # the frame of the plate
    m = c.mid[:, 2] < c.zf-.45; box = np.maximum(c.size[:, 0]*c.size[:, 1], 1e-6); fill = c.A*c.nx[:, 2]/box; m &= ~clear & ~mine & ~no & (seen > 0) & (c.mid[:, 1] < c.belt) & (c.mid[:, 1] > c.wy-.25) & ~c.of(lambda g: g["name"].startswith(("carpaint", "vehicle_paint")) or bool(_N["plate"].search(_word(g["name"]))), None); mid = m & (np.abs(x)+c.size[:, 0]/2 < .68) & (c.size[:, 2] < .25)
    sheet = mid & (c.nx[:, 2] > .9) & (fill > .6) & (c.size[:, 0] > .2) & (c.size[:, 1] > .08) & (seen > .3*c.A*c.nx[:, 2]); net = (mid | m & (c.n > 10000) & (c.size[:, 2] < .5) & (seen < .17*box)) & (c.n >= 800) & (seen < .45*box) & (c.size[:, 0] > .08) & (c.size[:, 1] > .08); bar = mid & (np.abs(x) < .52) & (c.size[:, :2].min(1) < .06) & (c.size[:, :2].max(1) > .1); cell = mid & (c.size.max(1) < .12); part = mid & (c.nx[:, 2] > .9) & (fill > .6) & (c.size[:, :2].min(1) > .08) & (c.size[:, 0] < .2); take = []
    for k in np.unique(c.k[sheet | net | bar | cell | part]):
        for q, least in ((sheet, 1), (net, 1), (bar, 6), (part, 4), (cell, 60)):
            i = np.flatnonzero(q & (c.k == k))
            if seen[i].sum() > .03 and len(i) >= least: take.append(i)
    if take: t = c.tris(np.concatenate(take)); add("color_grille", t[~_in_lamp(c, t)], .5, _SHAPE)      # one black material often also lines the headlamps

# ---------- a mesh that is only a picture: paint shows no pictures and no holes, so a color area of it is a smooth plate ----------
PICTURE = "The mesh of this car is a picture, so it can't be colored."
ONE_GRILLE = "This car has only one grille. It is under \"Grille\"."
_HOLES, _FLAT, _SPREAD = .15, 120, 30       # share of the surface that is see-through; a flat plate has fewer triangles than this; how much such a plate's picture must vary

def _image(f, k, seen):
    """(RGBA picture of material k, its factor as seen on screen)"""
    if k not in seen:
        import io
        from PIL import Image
        g = f.g; w = (g["materials"][k] if k >= 0 else {}).get("pbrMetallicRoughness", {}); tex = w.get("baseColorTexture"); c = np.clip(np.array(w.get("baseColorFactor", [1, 1, 1, 1])[:3], float), 0, 1); c = np.where(c > .0031308, 1.055*np.maximum(c, 1e-9)**(1/2.4)-.055, 12.92*c); im = np.full((1, 1, 4), 255, "u1")
        if tex:
            try: v = g["bufferViews"][g["images"][g["textures"][tex["index"]]["source"]]["bufferView"]]; o = v.get("byteOffset", 0); im = np.asarray(Image.open(io.BytesIO(bytes(f.b[o:o+v["byteLength"]]))).convert("RGBA"))
            except (KeyError, IndexError, OSError, ValueError): pass      # a picture that can't be read says nothing
        seen[k] = im, c
    return seen[k]

def _looks(f, k, uv, area, seen):
    """what one sees of these triangles of material k (uv: (n, 3, 2)): share that is a hole, brightness 0..255, how much it varies"""
    if not len(area) or area.sum() <= 0: return 0., 255., 0.
    im, c = _image(f, k, seen); h, w = im.shape[:2]; r = np.random.default_rng(1)
    i = r.choice(len(area), min(6000, 12*len(area)), p=area/area.sum()); b = r.random((len(i), 2)); over = b.sum(1) > 1; b[over] = 1-b[over]
    q = (uv[i, 0]*(1-b.sum(1))[:, None]+uv[i, 1]*b[:, :1]+uv[i, 2]*b[:, 1:]) % 1; x = im[(q[:, 1]*h).astype(int) % h, (q[:, 0]*w).astype(int) % w].astype(float); lum = (x[:, :3]*c).mean(1)
    return float((x[:, 3] < 128).mean()), float(lum.mean()), float(lum.std())

def _is_picture(look, N, area, name):
    """True: a see-through picture, or a flat plate with a drawing on it"""
    if name.startswith(("carpaint", "vehicle_paint")): return False      # the see-through part of a paint's picture is its livery, not a hole
    hole, _, spread = look
    if _HOLES < hole < .97: return True
    if len(area) >= _FLAT or spread < _SPREAD: return False
    n = N*area[:, None]; top = n[np.argmax(area)]; n = np.where((n@top < 0)[:, None], -n, n); return bool(np.linalg.norm(n.sum(0)) > .95*area.sum())

def picture_parts(car, parts):
    """are these parts of vehicle.glb, taken together, mostly pictures? For parts chosen by hand; reads only the car file"""
    import glb
    f = glb.Glb(car/"vehicle.glb"); want = {}; got = {}; at = {}; seen = {}
    for p in parts: want.setdefault((p["node"], p["mat"]), []).append(p.get("tris"))
    for x, m, _ in f.walk():
        for q in f.g["meshes"][x["mesh"]]["primitives"] if "mesh" in x else ():
            k = x.get("name"), q.get("material", -1)
            if "indices" not in q: continue
            F = f.acc(q["indices"]).reshape(-1, 3); a = at.get(k, 0); at[k] = a+len(F)
            if k not in want: continue
            on = np.zeros(len(F), bool)
            for r in want[k]:
                for i, j in [[0, 1 << 40]] if r is None else r: on[max(i-a, 0):max(j+1-a, 0)] = True
            if not on.any(): continue
            T = f.points(q, m)[F[on]]; uv = f.acc(q["attributes"]["TEXCOORD_0"])[F[on]].astype(float) if "TEXCOORD_0" in q["attributes"] else np.zeros((int(on.sum()), 3, 2)); got.setdefault(k, []).append((T, uv))
    total = pictures = 0.
    for (node, mat), rows in got.items():
        T = np.concatenate([r[0] for r in rows]); uv = np.concatenate([r[1] for r in rows]); N = np.cross(T[:, 1]-T[:, 0], T[:, 2]-T[:, 0]); A = np.linalg.norm(N, axis=1)/2; N = N/np.maximum(2*A, 1e-12)[:, None]
        total += A.sum(); pictures += A.sum()*_is_picture(_looks(f, mat, uv, A, seen), N, A, (f.g["materials"][mat] if mat >= 0 else {}).get("name", "").lower())
    return bool(total > 0 and pictures > .5*total)

def _uv(c):
    """picture places of all triangles of the car, (n, 3, 2)"""
    if not hasattr(c, "uv"):
        c.uv = np.zeros((len(c.T), 3, 2), "f4")
        for x, _, _ in c.f.walk():
            for q in c.f.g["meshes"][x["mesh"]]["primitives"] if "mesh" in x else ():
                s = c.start.get(id(q))
                if s is None or "TEXCOORD_0" not in q["attributes"]: continue
                F = c.f.acc(q["indices"]).reshape(-1, 3); c.uv[s:s+len(F)] = c.f.acc(q["attributes"]["TEXCOORD_0"])[F]
    return c.uv

def _mesh(c, car, doc, lids, lamps, out, add):
    """color_mesh: what fills the openings low and at the sides of the nose, by name or because it is dark or a net. What is higher and in the middle stays the grille.
    A car with one grille only keeps it as the grille. What is a picture stays as it is and gets a sentence"""
    x = c.mid[:, 0]-c.mx; belt = getattr(c, "belt", None) or float(c.a[1]+.62*(c.b[1]-c.a[1])); c.belt = belt; seen = _shown(c, -1); none = np.zeros(0, int)
    got = lambda *k: np.concatenate([c.got[i] for i in c.got if i.startswith(k)] or [none])
    def islands(t): m = np.zeros(len(x), bool); m[np.unique(c.L[t])] = True; return m
    no = islands(got("plate_", "color_logo", "glass_", "light_", "low_beam", "high_beam", "daytime", "indicator", "fog", "engine", "wipers", "mirror"))
    if "plate_front" in c.got: a, b = c.box(c.got["plate_front"]); no |= c.inside(a-.05, b+.05)      # the frame of the plate
    no |= c.of(lambda g: bool(re.search("sensor|czujnik|parktronic|camera|radar", g["low"])), None)
    for k in ("splitter", "diffuser", "canard_left", "canard_right"):
        if k in c.got: no |= islands(c.got[k]) & (c.size[:, 1] < .12)
    lamp = got("low_beam", "light_front", "daytime", "glass_front"); lamp = lamp[c.C[lamp, 2] < c.zf] if len(lamp) else lamp
    low, top = (np.percentile(c.C[lamp, 1], [2, 98]) if len(lamp) else (c.wy+.3, c.wy+.55))
    clear = c.of(lambda g: g["kind"] in ("glass", "lamp") or bool(g["role"]), None); paint = c.of(lambda g: g["mine"] or g["name"].startswith(("carpaint", "vehicle_paint", "licenseplate")) or bool(_N["plate"].search(_word(g["name"]))), None)
    named = c.of(lambda g: bool(_N["grille"].search(_word(g["name"])) or _N["grille"].search(g["low"])) and "speaker" not in g["low"], None)
    base = (c.mid[:, 2] < c.zf-.3) & (c.mid[:, 2] < c.a[2]+.85) & (c.mid[:, 1] < min(belt, top+.12)) & (seen > 0) & (np.abs(x) < c.half+.1) & ~clear & ~paint & ~no
    base &= (c.nx[:, 1] < .8) & ~((c.size[:, 1] < .08) & (c.lo[:, 1] < c.a[1]+.15)) & (named | (seen > .12*c.A*c.nx[:, 2]))      # no flat lip at the bottom, no big sheet hidden behind
    have = c.got.get("color_grille", none); given = islands(have)      # what _grille found is an opening too, also slats that lie flat
    uv = _uv(c); images = {}; dark, net, pic = (np.zeros(len(x), bool) for _ in range(3))
    for k in np.unique(c.k[base | given]):
        g = c.g[k]; i = np.flatnonzero((base | given) & (c.k == k)); t = c.tris(i); w = c.area[t]; looks = _looks(c.f, g["now"], uv[t].astype(float), w, images)
        carbon = bool(re.search("carbon|fib(er|re|ra)|forged|karbon", g["name"]+" "+g["low"])) and not named[i].any()
        if carbon: base[i] = given[i] = False; continue
        dark[i] = looks[1] < 50; net[i] = _HOLES < looks[0] < .97
        for j in i: u = c.tris(np.array([j])); pic[j] = _is_picture((looks if len(u) == len(t) else _looks(c.f, g["now"], uv[u].astype(float), c.area[u], images)), c.N[u], c.area[u], g["name"])
    cand = base & (named | dark | net) | given
    middle = cand & (c.lo[:, 0]-c.mx < .12) & (c.hi[:, 0]-c.mx > -.12) & (seen > .008) & (c.mid[:, 2] < c.a[2]+.7)
    high = float(c.mid[middle, 1].max()) if middle.any() else None      # the middle of the highest opening in the middle of the nose = the grille
    sides = cand & (np.abs(x) > .45) & (c.hi[:, 1] < low+.06)
    if high is not None:
        grille = cand & (c.mid[:, 1] >= high-.09) & (np.abs(x) <= .45); top_ = np.flatnonzero(grille & middle); m_ = top_[np.argmax(seen[top_])]
        grille &= ~((c.lo[:, 1] < c.lo[m_, 1]-.09) & (c.mid[:, 1] < c.mid[m_, 1]-.05))      # a sheet that reaches into an opening further down is that opening's mesh
        mesh = cand & ~grille & ((c.mid[:, 1] < high-.03) | sides)
    else: grille = np.zeros(len(x), bool); mesh = sides
    if high is not None: mesh &= ~((np.abs(x) > .45) & (c.mid[:, 1] > high-.09) & (seen < .005))      # small trim beside the grille belongs to the lamps
    if seen[mesh & given].sum() > .02: mesh &= given | named | (c.size[:, 0] < 1.5) | (c.size[:, 2] < .35)      # the openings have slats of their own: a plate over the whole lower front is splitter and liners
    def covered(j, front, part):
        """is island j behind one of these?"""
        for i in np.flatnonzero(front):
            if i == j or c.mid[i, 2] > c.mid[j, 2]-.01: continue
            w = min(c.hi[i, 0], c.hi[j, 0])-max(c.lo[i, 0], c.lo[j, 0]); h = min(c.hi[i, 1], c.hi[j, 1])-max(c.lo[i, 1], c.lo[j, 1])
            if w > 0 and h > 0 and w*h > part*max(c.size[j, 0]*c.size[j, 1], 1e-6): return True
        return False
    moved = np.zeros(len(x), bool); back_ = np.zeros(len(x), bool)
    if high is not None:                                     # two tall kidneys are one opening: their lower slats are grille too, not bumper mesh
        thin = (c.size[:, 1] < .08) & (c.size[:, 0] < .4)      # a slat of one kidney, no bar across the car
        for _ in range(20):
            more = np.zeros(len(x), bool)
            for k in np.unique(c.k[grille]):
                i = np.flatnonzero(grille & (c.k == k)); more |= mesh & thin & (c.k == k) & (np.abs(x) <= .45) & (c.mid[:, 1] < c.mid[i, 1].max()) & (c.hi[:, 1] > c.lo[i, 1].min()-.045) & (np.abs(c.mid[:, 2]-np.median(c.mid[i, 2])) < .12)
            if not more.any(): break
            grille |= more; moved |= more; mesh &= ~more
    radiator = c.of(lambda g: bool(re.search("radiator|intercooler", g["name"]+" "+g["low"])) and not re.search("gril", g["name"]+" "+g["low"]), None); mesh &= ~radiator      # stands behind the opening
    dense = c.n/c.A; net_ = np.flatnonzero(mesh & (c.n >= 2000) & (dense > 1e5) & (c.nx[:, 2] > .2))      # a net that is modelled hole by hole
    if len(net_):                                            # the duct behind such a net: painted, it would fill its holes
        for j in np.flatnonzero(mesh & ~pic & (dense < .2*np.median(dense[net_]))):
            i = net_[c.mid[net_, 2] < c.mid[j, 2]-.01]
            if not len(i): continue
            w = np.minimum(c.hi[i, 0], c.hi[j, 0])-np.maximum(c.lo[i, 0], c.lo[j, 0]); h = np.minimum(c.hi[i, 1], c.hi[j, 1])-np.maximum(c.lo[i, 1], c.lo[j, 1])
            if (np.maximum(w, 0)*np.maximum(h, 0)).sum() > .6*max(c.size[j, 0]*c.size[j, 1], 1e-6): mesh[j] = False; back_[j] = True
    fine = mesh & (c.n >= 400) & ~pic; back = back_.copy()
    for j in np.flatnonzero(mesh & (c.n < 200) & ~pic):
        if covered(j, fine, .6): mesh[j] = False; back[j] = True      # the backing of a modelled net: painted, it would fill the holes of the net
    drawn = mesh & pic
    if drawn.any():
        for j in np.flatnonzero(mesh & ~pic):
            if covered(j, drawn, .5): mesh[j] = False
        solid = mesh & ~pic
        if seen[drawn].sum() >= seen[solid].sum() or seen[solid].sum() <= .015: out["color_mesh"] = dict(parts=[], sure=1., note=PICTURE); return
        mesh = solid
    if seen[mesh].sum() <= .015:
        if len(have): out["color_mesh"] = dict(parts=[], sure=1., note=ONE_GRILLE)
        return
    t = c.tris(mesh); sure = bool((named & mesh).any()); add("color_mesh", t, .85 if sure else .5, "" if sure else _SHAPE)
    rest = have[~np.isin(have, c.tris(mesh | back))]
    if len(rest):
        rest = np.union1d(rest, c.tris(moved))
        if len(rest) < len(have) or moved.any(): x_ = out["color_grille"]; add("color_grille", rest[~_in_lamp(c, rest)] if x_["sure"] <= .5 else rest, x_["sure"], x_["note"])
    else:
        out.pop("color_grille", None); c.got.pop("color_grille", None); rest = c.tris(grille)
        rest = rest[~_in_lamp(c, rest)]
        if len(rest) and seen[grille].sum() > .015: add("color_grille", rest, .5, _SHAPE)

def _colors(c, car, doc, lids, lamps, out, add):
    import lightglass
    slot = lambda n: c.of(lambda g: g["slot"] == n, None); mine = c.of(lambda g: g["now"] in (doc.get("paint") or ()) or g["name"] == "vehicle_paint launcher", None); add("color_paint", c.tris(mine), .95); own = {c.g[k]["now"] for k in np.unique(c.k[mine])}; [g.update(mine=g["now"] in own) for g in c.g]
    m = slot(2) & ~mine; note, sure = "", .95
    if not m.any(): m = c.of(lambda g: g["name"].startswith(("carpaint", "vehicle_paint")), None) & ~mine; note, sure = "Another paint in the car file. Please check it.", .5
    if c.A[m].sum() > .02: add("color_paint2", c.tris(m), sure if sure > .9 or c.A[m].sum() > .12 else .35, note)
    _logos(c, car, doc, lids, lamps, out, add); _grille(c, car, doc, lids, lamps, out, add)
    l = lightglass.Car((c.f.g, c.f.b)); l.picture = lambda ref: np.zeros((1, 1, 3), "u1"); by = {}          # only the sorting is wanted here, not the average colors
    for mi, pi, mat, t, rows in lightglass.apply(l, look="rows"):
        s = c.start.get(id(c.f.g["meshes"][mi]["primitives"][pi]))
        if t[0] == "i" and s is not None: by.setdefault(t[:2], []).append(s+rows)
    for id_, t, n in (("color_seats", "is", 6), ("color_dashboard", "id", 7), ("color_trim", "it", 6)):
        if t in by: add(id_, np.concatenate(by[t]), .8, "")
