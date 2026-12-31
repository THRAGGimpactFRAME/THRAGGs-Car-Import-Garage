"""rimcut.py <vehicle.glb> <output folder> [compiler folder]: takes the model's own rims out of a converted car file: never its tires, brakes or calipers. Read from stdin: {"wheels": {corner: middle}, "exclude": [node names]}.
Writes rims.npz (points, normals, uvs, triangles, material for lf rf lr rr in three levels) and rims.json (sizes, materials, "ok", "why": none / check / broken). steps.cut_rims() runs it as a program of its own with a time limit.
How: a tire is what reaches the outer edge and is open in the middle; spokes are the pieces that reach the tire's opening; a brake is what lies clearly behind the back of the spokes. No name is needed.
Axes as in the file: x right, y up, z back, metres, middle of the wheel = 0. The right rim is the left one turned half round, so letters stay readable. KNOWN: files whose rims the rules alone get wrong (rimcut.json), found by their shape"""
import sys, re, io, json, time, hashlib
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); sys.path.append(sys.argv[3] if __name__ == "__main__" and len(sys.argv) > 3 else str(HERE.parent/"src/vehicle-forge/compiler"))
from glb import Glb
from rimthin import thin, pack, careful, shade
CORNERS = ("lf", "rf", "lr", "rr")
BUDGET = (("near", 12000, .0014), ("mid", 3000, .003), ("far", 600, .004))      # triangles, largest error of the first step (m)
gains = dict(near=2, mid=6, far=25)                             # how much more the lip counts: it must stay round
BRAKE = re.compile(r"^(hub|suspension|brake|cal+iper|disc|disk|rotor|pin[cz]a|bremss|supp?ort_)|_lowlod|_lod\d|_l[1-4]$|^extra_", re.I)
STOPS = re.compile(r"brake|cal+iper|\b(disc|disk|rotor)s?\b|brembo|pin[cz]a", re.I)      # materials of a brake

class NoRims(Exception): pass

def wheels(path, middles, exclude=()):
    """(Glb, {corner: dict(P, N, U, T, M)}, {corner: middle}): what hangs on the wheel joints, and rims that stand beside them under a name of their own (left out of the body, wholly at one wheel, no hub or brake)"""
    f = Glb(path); g = f.g; rows = {}; piv = {}; out = {}; exclude = set(exclude); middles = {k: np.array(v, float) for k, v in middles.items() if k in CORNERS}
    for x, m, wheel in f.walk():
        nm = x.get("name", ""); own = re.fullmatch("wheel_([lr][fr])", nm, re.I); on = re.fullmatch("wheel_([lr][fr])", wheel or "", re.I)
        if own: piv.setdefault(own[1].lower(), np.array((x.get("extras") or {}).get("pivot") or m[:3, 3], float))
        if "mesh" not in x or wheel and not on or not wheel and (nm not in exclude or BRAKE.search(nm)): continue
        part = []
        for p in g["meshes"][x["mesh"]]["primitives"]:
            v = f.points(p, m); a = p["attributes"]
            n = f.acc(a["NORMAL"]).astype(float)@np.linalg.inv(m[:3, :3]) if "NORMAL" in a else np.zeros_like(v)
            u = f.acc(a["TEXCOORD_0"]).astype(float) if "TEXCOORD_0" in a else np.zeros((len(v), 2))
            t = f.acc(p["indices"]).reshape(-1, 3).astype(int) if "indices" in p else np.arange(len(v)).reshape(-1, 3)
            if np.linalg.det(m[:3, :3]) < 0: t = t[:, ::-1]
            if len(t): part.append((v, n, u, t, p.get("material", -1)))
        if not part: continue
        if on: k = on[1].lower()
        else:
            v = np.concatenate([q[0] for q in part]); c = (v.min(0)+v.max(0))/2; k = min(middles, key=lambda k: np.linalg.norm(middles[k]-c), default=None)
            if k is None or np.linalg.norm(middles[k]-c) > .25 or np.ptp(v, 0).max() > 1.1: continue
        rows.setdefault(k, []).extend(part)
    for k, r in rows.items():
        off = np.cumsum([0]+[len(q[0]) for q in r])
        w = out[k] = dict(P=np.concatenate([q[0] for q in r]), N=np.concatenate([q[1] for q in r]), U=np.concatenate([q[2] for q in r]), T=np.concatenate([q[3]+o for q, o in zip(r, off)]), M=np.concatenate([np.full(len(q[3]), q[4]) for q in r]))
        v = w["P"][w["T"].ravel()]; c = (v.min(0)+v.max(0))/2; at = piv.get(k, middles.get(k, c)).copy()
        if np.hypot(*(at-c)[1:]) > .01: at[1:] = c[1:]            # the joint is not in the middle of the wheel
        piv[k] = at
    return f, out, piv

def pieces(P, T, digits=5):
    """number of the connected piece of each triangle (points at one place are one)"""
    _, inv = np.unique(np.round(P, digits), axis=0, return_inverse=True); t = inv.ravel()[T]; lab = np.arange(t.max()+1)
    while True:
        m = lab[t].min(1); new = lab.copy()
        for k in range(3): np.minimum.at(new, t[:, k], m)
        new = new[new]
        if (new == lab).all(): break
        lab = new
    return np.unique(lab[t[:, 0]], return_inverse=True)[1].ravel()

class Pics:
    """color of a material: small texture array or plain color"""
    def __init__(self, f): self.f, self.c = f, {}
    def get(self, i):
        if i not in self.c:
            from PIL import Image
            g = self.f.g; m = g["materials"][i] if i >= 0 else {}; b = m.get("pbrMetallicRoughness", {})
            col = np.array(b.get("baseColorFactor", [1, 1, 1, 1])[:3], float)
            col = np.where(col <= .0031308, col*12.92, 1.055*np.maximum(col, 1e-9)**(1/2.4)-.055); a = None
            if "baseColorTexture" in b:
                im = g["images"][g["textures"][b["baseColorTexture"]["index"]]["source"]]; v = g["bufferViews"][im["bufferView"]]
                im = Image.open(io.BytesIO(bytes(self.f.b[v.get("byteOffset", 0):v.get("byteOffset", 0)+v["byteLength"]]))).convert("RGBA")
                im.thumbnail((512, 512)); a = np.asarray(im).astype(float)/255
            self.c[i] = (col, a)
        return self.c[i]

class Pics:
    """color of a material: small texture array or plain color"""
    def __init__(self, f): self.f, self.c = f, {}
    def get(self, i):
        if i not in self.c:
            from PIL import Image
            g = self.f.g; m = g["materials"][i] if i >= 0 else {}; b = m.get("pbrMetallicRoughness", {}); a = None
            col = np.array(b.get("baseColorFactor", [1, 1, 1, 1])[:3], float); col = np.where(col <= .0031308, col*12.92, 1.055*np.maximum(col, 1e-9)**(1/2.4)-.055)
            if "baseColorTexture" in b:
                try:
                    im = g["images"][g["textures"][b["baseColorTexture"]["index"]]["source"]]; v = g["bufferViews"][im["bufferView"]]
                    im = Image.open(io.BytesIO(bytes(self.f.b[v.get("byteOffset", 0):v.get("byteOffset", 0)+v["byteLength"]]))).convert("RGBA"); im.thumbnail((512, 512)); a = np.asarray(im).astype(float)/255
                except (KeyError, IndexError, OSError, ValueError): pass
            self.c[i] = (col, a)
        return self.c[i]

def samples(P, T, n=60000):
    A = np.linalg.norm(np.cross(P[T[:, 1]]-P[T[:, 0]], P[T[:, 2]]-P[T[:, 0]]), axis=1)+1e-12; o = np.random.default_rng(0); t = o.choice(len(T), n, p=A/A.sum()); b = o.dirichlet((1, 1, 1), n); return t, (P[T[t]]*b[:, :, None]).sum(1)

def split(w, at, names, sp, axle, out):
    """class of every triangle: 0 rim, 1 tire, 2 brake. P relative to the middle; outward side found here"""
    P = w["P"]-at; T, M = w["T"], w["M"]; r = np.hypot(P[:, 1], P[:, 2]); R = r[T].max(); kind = np.zeros(len(T), int); why = {}
    lowr = r[T].min(1); topr = r[T].max(1); tiremats = []
    for m in np.unique(M):
        s = M == m
        if topr[s].max() > .92*R and np.percentile(lowr[s], 1) > .7*R: tiremats.append(int(m))
    if tiremats:                                                # a side wall under a material of its own: starts at the opening like the tire and goes clearly past it, a lip never does
        hole = np.percentile(lowr[np.isin(M, tiremats)], 1); tiremats += [int(m) for m in np.unique(M) if m not in tiremats and np.percentile(lowr[M == m], 1) > .97*hole and topr[M == m].max() > 1.1*hole]
    kind[np.isin(M, tiremats+sp.get("tire", []))] = 1; named = [m for m in np.unique(M) if m not in tiremats and STOPS.search(names(m)) and topr[M == m].max() < .8*R]
    for m, c in sp.get("cut", {}).items(): kind[(M == int(m)) & (lowr > c)] = 1
    rest = np.flatnonzero(kind == 0); L = np.full(len(T), -1); L[rest] = pieces(P, T[rest])
    for i in range(L.max()+1):
        s = L == i
        if topr[s].max() > .92*R: kind[s] = 1
    hole = r[T[kind == 1]].min()                               # the tire's inner edge
    side = P[T[kind == 1].ravel(), 0]*out; rt = r[T[kind == 1].ravel()]; opening = rt[side > .5*side.max()].min()
    ids = [i for i in range(L.max()+1) if not (kind[L == i] == 1).any()]; top = {i: topr[L == i].max() for i in ids}; low = {i: lowr[L == i].min() for i in ids}
    spokes = np.isin(L, [i for i in ids if top[i] > .86*opening])
    t, q = samples(P, T[spokes]); mid = np.hypot(q[:, 1], q[:, 2])
    xs = q[:, 0]*out; bins = np.linspace(0, .85*hole, 18); back = np.full(17, np.nan)
    for j in range(17):
        s = (mid >= bins[j]) & (mid < bins[j+1])
        if s.sum() > 40: back[j] = np.percentile(xs[s], 12)
    good = np.flatnonzero(~np.isnan(back)); back = np.interp(np.arange(17), good, back[good]); rows = []
    for i in ids:
        s = np.flatnonzero(L == i)
        if top[i] > .86*opening or low[i] > .8*hole: rows.append((i, "rim", 0.)); continue
        _, q = samples(P, T[s], 600); rr = np.hypot(q[:, 1], q[:, 2]); d = float(np.median(q[:, 0]*out-back[np.clip(np.searchsorted(bins, rr)-1, 0, 16)])); x1 = (P[T[s].ravel(), 0]*out).max()
        front = d > -.0095 and not np.isin(M[s], sp.get("brake", [])+named).all()
        for rule in sp.get("pieces", []):
            fits = rule.get("axle", axle) == axle and rule["r"][0] <= low[i]/R and top[i]/R <= rule["r"][1] and rule["x"][0] <= x1 <= rule["x"][1] and ("mat" not in rule or (M[s] == rule["mat"]).any())
            if fits: front = rule["keep"]
        rows.append((i, "rim" if front else "brake", d))
        if not front: kind[s] = 2
    table = {}
    for i, what, d in rows:
        s = L == i; x = P[T[s].ravel(), 0]*out; key = (what, int(s.sum()), round(low[i]/R, 2), round(top[i]/R, 2), round(d, 3)); e = table.setdefault(key, [0, x.min(), x.max(), sorted({names(m) for m in M[s]})]); e[0] += 1
    return kind, hole, table, L

def lathe(P, N, U, T, M, segments=26, tol=.0025):
    """the barrel and lip as one clean turned surface, and which triangles it stands for"""
    t, q = samples(P, T, 200000); r = np.hypot(q[:, 1], q[:, 2]); face = np.hypot(P[T.ravel(), 1], P[T.ravel(), 2]).max(); s = r > .6*face; q, r = q[s], r[s]; x0, x1 = q[:, 0].min(), q[:, 0].max()
    lip = P[np.hypot(P[:, 1], P[:, 2]) > .985*face, 0]; lip = lip[lip > (x0+x1)/2]; x1 = float(np.median(lip)) if len(lip) else x1; nb = max(8, int((x1-x0)/.004)); i = np.floor((q[:, 0]-x0)/(x1-x0)*nb).astype(int); k = ((np.arctan2(q[:, 1], q[:, 2])/np.pi+1)*36).astype(int) % 72
    s = (i >= 0) & (i < nb); low = np.full((nb, 72), np.nan); o = np.argsort(-r[s], kind="stable"); low[i[s][o], k[s][o]] = r[s][o]; have = (~np.isnan(low)).sum(1) > 50; c = x0+(np.arange(nb)+.5)*(x1-x0)/nb
    if have.sum() < 4: return None
    prof = np.array([np.nanpercentile(v, 75) if h else np.nan for v, h in zip(low, have)]); prof = np.interp(c, c[have], prof[have]); line = np.r_[[(x0, prof[0])], np.c_[c, prof], [(x1, face)]]
    def simple(a, b):
        d = line[b]-line[a]; m = line[a:b+1]-line[a]; h = np.abs(d[0]*m[:, 1]-d[1]*m[:, 0])/max(np.hypot(*d), 1e-9); j = int(h.argmax())
        return simple(a, a+j)+simple(a+j, b)[1:] if h[j] > tol else [a, b]
    pts = line[simple(0, len(line)-1)]
    while len(pts) > 6:                                         # the point that matters least goes
        e = [abs(np.cross(np.r_[pts[j+1]-pts[j-1], 0], np.r_[pts[j]-pts[j-1], 0])[2]) for j in range(1, len(pts)-1)]; pts = np.delete(pts, 1+int(np.argmin(e)), 0)
    rr = np.hypot(P[:, 1], P[:, 2]); near = rr > np.interp(P[:, 0], pts[:, 0], pts[:, 1])-.006; mine = near[T].all(1)
    if not mine.any(): return None
    A = np.linalg.norm(np.cross(P[T[:, 1]]-P[T[:, 0]], P[T[:, 2]]-P[T[:, 0]]), axis=1); cx = P[T, 0].mean(1); G = np.cross(P[T[:, 1]]-P[T[:, 0]], P[T[:, 2]]-P[T[:, 0]]); C = P[T].mean(1); C[:, 0] = 0; C /= np.maximum(np.linalg.norm(C, axis=1), 1e-9)[:, None]; shown = np.maximum(0, G[:, 0]-(G*C).sum(1))
    def paint(some):
        w = shown*some; w = w if w.sum() > 0 else A*some; m = max(np.unique(M[some]), key=lambda m: w[M == m].sum()); return m, np.median(U[T[some & (M == m)].ravel()], 0)
    whole = paint(mine)
    ang = 2*np.pi*np.arange(segments+1)/segments; V, Q, F, UV, MM = [], [], [], [], []
    for (xa, ra), (xb, rb) in zip(pts[:-1], pts[1:]):
        d = np.array([xb-xa, rb-ra]); d /= max(np.hypot(*d), 1e-9); n = np.array([d[1], -d[0]]); base = sum(map(len, V))
        ring = lambda x, r: np.c_[np.full(segments+1, x), r*np.sin(ang), r*np.cos(ang)]
        V.append(np.r_[ring(xa, ra), ring(xb, rb)]); Q.append(np.tile(np.c_[np.full(segments+1, n[0]), n[1]*np.sin(ang), n[1]*np.cos(ang)], (2, 1))); j = np.arange(segments); o = segments+1
        F.append(np.r_[np.c_[j, j+o, j+1], np.c_[j+1, j+o, j+o+1]]+base); some = mine & (cx >= xa-.002) & (cx <= xb+.002); m, uv = paint(some) if some.any() else whole; UV.append(np.tile(uv, (2*segments+2, 1))); MM.append(np.full(2*segments, m))
    # a plate behind the middle: caps and nuts are left out far away, nothing may shine through there
    cr = np.hypot(P[T, 1], P[T, 2]).mean(1); hub = (cr < .24*face) & (G[:, 0] > 0)
    if hub.any():
        m, uv = max(np.unique(M[hub]), key=lambda m: A[hub & (M == m)].sum()), None; uv = np.median(U[T[hub & (M == m)].ravel()], 0); px = float(np.percentile(cx[hub], 15))-.004; base = sum(map(len, V)); a12 = 2*np.pi*np.arange(12)/12; rp = .27*face
        V.append(np.c_[np.full(12, px), rp*np.sin(a12), rp*np.cos(a12)]); Q.append(np.tile([1., 0, 0], (12, 1))); UV.append(np.tile(uv, (12, 1))); F.append(np.array([(0, i, i+1) for i in range(1, 11)])+base); MM.append(np.full(10, m))
    mine = mine | ((np.hypot(P[:, 1], P[:, 2])[T].min(1) > .6*face) & (P[T, 0].max(1) < x0+.5*(x1-x0)))
    V, Q, F, UV, MM = map(np.concatenate, (V, Q, F, UV, MM)); g = np.cross(V[F[:, 1]]-V[F[:, 0]], V[F[:, 2]]-V[F[:, 0]]); f = (g*Q[F[:, 0]]).sum(1) < 0; F[f] = F[f][:, ::-1]
    return (V, Q, UV, F, MM), mine

def corner(w, at, f, sp, axle, out, say, painted):
    names = lambda m: f.g["materials"][m].get("name", "").split(" ", 1)[-1][:22] if m >= 0 else ""
    kind, hole, table, L = split(w, at, names, sp, axle, out)
    if say:
        for (what, n, a, b, d), (c, x0, x1, ms) in sorted(table.items(), key=lambda z: (z[0][0], -z[0][1]))[:60]: print(f"     {what:5s} x{c} tris {n} r {a}-{b} x {x0:+.3f}..{x1:+.3f} front {d:+.3f} {ms}")
    P = (w["P"]-at)*np.array([out, 1, out])*1.                 # seen as a right wheel: +x is outward (turned about the up axis when it was a left one)
    N = w["N"]*np.array([out, 1, out]); N = N/np.maximum(np.linalg.norm(N, axis=1), 1e-9)[:, None]; T, M, U = w["T"], w["M"], w["U"]; r = np.hypot(P[:, 1], P[:, 2]); tire = T[kind == 1].ravel(); tr, tx = r[tire], P[tire, 0]; keep = kind == 0; T0, M0 = T[keep], M[keep]
    if "clamp" in sp and axle in sp["clamp"]: s = r < sp["clamp"]["r"]; P = P.copy(); P[s, 0] = np.maximum(P[s, 0], sp["clamp"][axle])
    # triangles whose own shading looks the other way: count per piece, turn the pieces that are wrong as a whole
    g = np.cross(P[T0[:, 1]]-P[T0[:, 0]], P[T0[:, 2]]-P[T0[:, 0]]); area = np.linalg.norm(g, axis=1); wrong = (g*N[T0].sum(1)).sum(1) < 0; Lk = L[keep]; turned = 0
    for i in np.unique(Lk):
        s = Lk == i
        if area[s & wrong].sum() > .5*area[s].sum(): T0[s] = T0[s][:, ::-1]; turned += int(s.sum()); wrong[s] = ~wrong[s]
    new_shading = area[wrong].sum() > .1*area.sum()
    if new_shading:                                             # the file's shading is broken as a whole: made new from the shape
        _, one, back = np.unique(np.round(P, 5), axis=0, return_index=True, return_inverse=True); ns = shade(P[one], back.ravel()[T0], M0, 40.).reshape(-1, 3); c = T0.ravel(); P, U, r, N = P[c], U[c], r[c], ns; T0 = np.arange(len(c)).reshape(-1, 3)
    elif wrong.any():                                             # a side whose shading belongs to its other side: own points with the shading turned round
        i = np.flatnonzero(wrong); c = T0[i].ravel(); f3 = np.repeat(np.cross(P[T0[i, 1]]-P[T0[i, 0]], P[T0[i, 2]]-P[T0[i, 0]]), 3, 0); n = N[c]; n = np.where(((n*f3).sum(1) < 0)[:, None], -n, n); T0[i] = np.arange(len(c)).reshape(-1, 3)+len(P); P, N, U, r = np.r_[P, P[c]], np.r_[N, n], np.r_[U, U[c]], np.r_[r, r[c]]
    solid = area > 1e-12; T0, M0 = T0[solid], M0[solid]
    if "flip_u" in sp:
        U = U.copy(); c = np.unique(T0[np.isin(M0, sp["flip_u"])]); U[c, 0] = U[c, 0].min()+U[c, 0].max()-U[c, 0]
    g0 = np.cross(P[T0[:, 1]]-P[T0[:, 0]], P[T0[:, 2]]-P[T0[:, 0]]); rc = r[T0].mean(1); s = (rc > .25*hole) & (rc < .85*hole); back_share = float(round(-g0[s & (g0[:, 0] < 0), 0].sum()/max(g0[s & (g0[:, 0] > 0), 0].sum(), 1e-9), 2))
    full = pack(P, N, U, T0, M0); lv = {}; how = {}
    # barrel side under the tire: only needed without a tire, so only near
    P1, N1, U1, T1, M1 = full; r1 = np.hypot(P1[:, 1], P1[:, 2]); c = P1[T1].mean(1); g = np.cross(P1[T1[:, 1]]-P1[T1[:, 0]], P1[T1[:, 2]]-P1[T1[:, 0]]); g /= np.maximum(np.linalg.norm(g, axis=1), 1e-30)[:, None]
    rad = c[:, 1:]/np.maximum(np.hypot(c[:, 1], c[:, 2]), 1e-9)[:, None]; face = r1.max(); lipx = P1[r1 > .97*face, 0].max()
    under = ((g[:, 1:]*rad).sum(1) > .5) & (np.hypot(c[:, 1], c[:, 2]) > .84*hole) & (c[:, 0] < lipx-.03)
    q = pieces(P1, T1); reach = np.zeros(q.max()+1); np.maximum.at(reach, q, r1[T1].max(1)); cap = reach[q] < .125*face     # the small parts of a cap logo
    P9 = P1
    for name, goal, most in BUDGET:
        P1 = P9.copy(); i = np.unique(T1[np.isin(M1, sp.get("overlay", []))]); P1[i, 0] += dict(near=0, mid=.002, far=.005)[name]      # thin sheets that lie on the spokes stay on top
        s = np.ones(len(T1), bool) if name == "near" else ~under
        if name == "far":                                       # letters, bolts and stems are not seen there
            q = pieces(P1, T1); lo, hi = np.full((q.max()+1, 3), 9.), np.full((q.max()+1, 3), -9.)
            for k in range(3): np.minimum.at(lo, q, P1[T1[:, k]]); np.maximum.at(hi, q, P1[T1[:, k]])
            big = np.linalg.norm(hi-lo, axis=1) > .045; s &= big[q] & ~((np.hypot(c[:, 1], c[:, 2]) < .3*face) & (g[:, 0] < -.3))
        turned_part = lathe(P1, N1, U1, T1[s], M1[s]) if name == "far" else None
        if turned_part:
            (lp, ln, lu, lt, lm), mine = turned_part; s[np.flatnonzero(s)[mine]] = False; (a, b, u, t, m), h = thin(P1, N1, U1, T1[s], M1[s], goal-len(lt), most)
            lv[name] = np.r_[a, lp], np.r_[b, ln], np.r_[u, lu], np.r_[t, lt+len(a)], np.r_[m, lm]; how[name] = f"barrel turned anew ({len(lt)}); rest {h}"; continue
        logo = s & ((np.isin(M1, painted) & (np.hypot(c[:, 1], c[:, 2]) < .24*face)) | cap) if name != "far" else None
        kept = careful(P1, N1, U1, T1[logo], M1[logo], goal//4 if name == "mid" else goal//6) if logo is not None and logo.any() else None
        if kept:
            (a, b, u, t, m), h = thin(P1, N1, U1, T1[s & ~logo], M1[s & ~logo], goal-len(kept[3]), most, (lambda v, w=gains[name]: 1+w*(np.hypot(v[:, 1], v[:, 2]) > .9*face)))
            
            if name == "mid" and "collapse" in h and int(h.split(" to ")[1].split(",")[0]) > 1.7*goal:        # very fine meshes: start from the near one
                n1 = lv["near"]; c1 = n1[0][n1[3]].mean(1); g1 = np.cross(n1[0][n1[3][:, 1]]-n1[0][n1[3][:, 0]], n1[0][n1[3][:, 2]]-n1[0][n1[3][:, 0]]); g1 /= np.maximum(np.linalg.norm(g1, axis=1), 1e-30)[:, None]; rc1 = np.hypot(c1[:, 1], c1[:, 2])
                hid = ((g1[:, 1:]*c1[:, 1:]).sum(1)/np.maximum(rc1, 1e-9) > .5) & (rc1 > .84*hole) & (c1[:, 0] < lipx-.03); lg = np.isin(n1[4], painted) & (rc1 < .24*face)
                (a, b, u, t, m), h = thin(n1[0], n1[1], n1[2], n1[3][~hid & ~lg], n1[4][~hid & ~lg], goal-len(kept[3]), .0007, (lambda v: 1+6*(np.hypot(v[:, 1], v[:, 2]) > .9*face))); h = "from near: "+h
            lv[name] = np.r_[a, kept[0]], np.r_[b, kept[1]], np.r_[u, kept[2]], np.r_[t, kept[3]+len(a)], np.r_[m, kept[4]]; how[name] = f"logo {len(kept[3])}; rest {h}"; continue
        lv[name], how[name] = thin(P1, N1, U1, T1[s], M1[s], goal, most, (lambda v, w=gains[name]: 1+w*(np.hypot(v[:, 1], v[:, 2]) > .9*face)))
    P1 = P9; rf = r1; xo = P1[:, 0]; lip = rf > .94*face; outer = lip & (xo > 0)
    info = dict(rim_radius=float(face), lip_x=float(xo[outer].max()), lip_inner_x=float(xo[lip].min()), rim_width=float(xo[lip].max()-xo[lip].min()), face_x=float(xo.max()), back_x=float(xo.min()), hub_back_x=float(xo[rf < .3*face].min()),
                barrel_inner_radius=float(np.percentile(rf[(rf > .7*face) & (xo < 0)], 2)) if ((rf > .7*face) & (xo < 0)).any() else None,
                tire_radius=float(tr.max()), tire_width=float(np.ptp(tx)), tire_outer_x=float(tx.max()), tire_inner_x=float(tx.min()), tire_opening_radius=float(tr[tx > .5*tx.max()].min()),
                triangles=dict(cut=int(len(T0)), **{k: int(len(v[3])) for k, v in lv.items()}), dropped=dict(tire=int((kind == 1).sum()), brake=int((kind == 2).sum())), turned_faces=turned, new_shading=bool(new_shading), shading_turned=int(wrong.sum()), shading_turned_area_share=float(round(area[wrong].sum()/area.sum(), 4)), back_share=back_share, thinned=how)
    return lv, info, out, kind

def print_of(w):
    """a mark of one wheel's shape, the same however the file's parts are called"""
    v = np.round((w["P"]-w["P"].min(0))[w["T"].ravel()[::7]], 3)+0.; return hashlib.sha256(v.astype("<f4").tobytes()+w["M"][::7].astype("<i4").tobytes()).hexdigest()[:16]

def faults(js, z):
    """what is wrong with a finished cut: the car then gets the game's rims"""
    C = js["corners"]; out = []
    for k, c in C.items():
        if not .2 < c["tire_radius"] < .62: out.append(f"{k}: tire radius {c['tire_radius']:.3f}")
        if not .5 < c["rim_radius"]/c["tire_radius"] < .97: out.append(f"{k}: rim {c['rim_radius']:.3f} in a tire of {c['tire_radius']:.3f}")
        if c["rim_radius"] < .95*c["tire_opening_radius"]: out.append(f"{k}: rim radius {c['rim_radius']:.3f}, tire opening {c['tire_opening_radius']:.3f}: lip or barrel is missing")
        if c["rim_radius"] > 1.12*c["tire_opening_radius"]: out.append(f"{k}: rim radius {c['rim_radius']:.3f}, tire opening {c['tire_opening_radius']:.3f}: a piece of the tire is in it")
        if c["lip_x"] <= 0 or c["triangles"]["cut"] < 60: out.append(f"{k}: lip at {c['lip_x']:.3f}, {c['triangles']['cut']} triangles")
        P, T = z[f"{k}_near_points"], z[f"{k}_near_triangles"]; r = np.hypot(P[:, 1], P[:, 2]); a = np.arctan2(P[:, 1], P[:, 2])[r > .96*r.max()]
        if abs(r.max()-c["rim_radius"]) > .003: out.append(f"{k}: points reach {r.max():.3f}, not {c['rim_radius']:.3f}")
        if len(np.unique(np.floor((a+np.pi)/(2*np.pi)*12).astype(int) % 12)) < 12: out.append(f"{k}: the lip does not go all the way round")
        q = P[T]; g = np.cross(q[:, 1]-q[:, 0], q[:, 2]-q[:, 0])[:, 0]*(-1 if k[0] == "l" else 1); rc = np.hypot(q[..., 1], q[..., 2]).mean(1); s = (rc < .8*r.max()) & (g > 0); seen = g[s].sum()/2/(np.pi*(.8*r.max())**2)
        if seen < .12: out.append(f"{k}: only {seen:.0%} of the face is there: no spokes")
        if not all(np.isfinite(z[f"{k}_{l}_{n}"]).all() for l, *_ in BUDGET for n in ("points", "normals", "uvs")): out.append(f"{k}: numbers missing")
    for f, r in (("lf", "lr"), ("rf", "rr")):
        F, R = C[f], C[r]; rim, tire, hole = (R[n]/F[n] for n in ("rim_radius", "tire_radius", "tire_opening_radius"))
        if abs(rim-1) > .10 and abs(rim-tire) > .10 and not (F["triangles"]["cut"] == R["triangles"]["cut"] and abs(rim/hole-1) < .03): out.append(f"{r}: rim {rim:.2f} x the front one, tire {tire:.2f} x")
    return out

def cut(path, d, middles, exclude=(), say=False):
    f, W, piv = wheels(path, middles, exclude); pics = Pics(f); done = {}; info = {}
    if not W: raise NoRims("no wheels in the file")
    known = json.loads((HERE/"rimcut.json").read_text(encoding="utf-8")) if (HERE/"rimcut.json").is_file() else {}; sp = next((known[q] for q in map(print_of, W.values()) if q in known), {})
    painted = [m for m in range(len(f.g["materials"])) if "vehicle_tire" in f.g["materials"][m].get("name", "") and pics.get(m)[1] is not None and pics.get(m)[1][..., :3].std((0, 1)).max() > .03] if any((w["M"] >= 0).any() for w in W.values()) else []
    raw = {k: W[k]["P"]-piv[k] for k in W}
    for k in CORNERS:
        if k not in W: continue
        twin = next((o for o in done if len(raw[o]) == len(raw[k]) and np.abs(raw[o]-raw[k]).max() < 1e-4), None)
        if twin: done[k], info[k] = done[twin], dict(info[twin], source=f"same mesh as {twin} in the file"); continue
        o = "l"+k[1]                                            # GTA files hold the right wheel as a plain copy of the left one (outer face to the left); a real mirror image looks right
        out = -1. if k[0] == "l" or o not in raw or (len(raw[o]) == len(raw[k]) and np.abs(raw[o]-raw[k]).max() < 1e-3) else 1.
        lv, i, out, _ = corner(W[k], piv[k], f, sp, "front" if k[1] == "f" else "rear", out, say, painted); done[k], info[k] = lv, dict(i, source="own mesh in the file", file_outward="+x" if out > 0 else "-x")
    for k in CORNERS:
        if k not in done: o = next(q for q in (("r" if k[0] == "l" else "l")+k[1], k[0]+"f", "lf", "rf", "lr", "rr") if q in done); done[k], info[k] = done[o], dict(info[o], source=f"copy of {o}")
    used = sorted({int(m) for lv in done.values() for v in lv.values() for m in np.unique(v[4])}); num = {m: i for i, m in enumerate(used)}; mats = []; arrays = {}
    for m in used:
        x = f.g["materials"][m] if m >= 0 else {}; b = x.get("pbrMetallicRoughness", {}); ref = {}; _, tex = pics.get(m)
        if tex is not None:
            e = b["baseColorTexture"]; im = f.g["textures"][e["index"]]["source"]; v = f.g["bufferViews"][f.g["images"][im]["bufferView"]]; o = v.get("byteOffset", 0); raw_ = bytes(f.b[o:o+v["byteLength"]]); name = f"image{im}.{'png' if raw_[:4] == b'\x89PNG' else 'jpg'}"; (d/name).write_bytes(raw_); ref["base"] = dict(file=name, glb_image=im, glb_texture=e["index"])
        mats.append(dict(index=num[m], glb_material=m, name=x.get("name", "none"), base_color=b.get("baseColorFactor", [1, 1, 1, 1]), metallic=b.get("metallicFactor", 1.), roughness=b.get("roughnessFactor", 1.), textures=ref,
            texture_mean_srgb=None if tex is None else [round(float(q), 3) for q in tex[..., :3].mean((0, 1))], texture_spread=None if tex is None else round(float(tex[..., :3].std((0, 1)).max()), 3), triangles_near=int((done["lf"]["near"][4] == m).sum())))
    for k in CORNERS:
        side = -1 if k[0] == "l" else 1; turn = np.array([side, 1, side], np.float32)          # half a turn about the up axis: a turn, no mirror image, so letters stay readable
        for lv, (P, N, U, T, M) in done[k].items():
            arrays[f"{k}_{lv}_points"] = (P*turn).astype("<f4"); arrays[f"{k}_{lv}_normals"] = (N*turn).astype("<f4"); arrays[f"{k}_{lv}_uvs"] = U.astype("<f4"); arrays[f"{k}_{lv}_triangles"] = T.astype("<u4"); arrays[f"{k}_{lv}_material"] = np.array([num[int(m)] for m in M], "<u2")
        info[k]["outward"] = "+x" if side > 0 else "-x"
    js = dict(format=1, materials=mats, corners={k: info[k] for k in CORNERS}); js["check"] = faults(js, arrays); return js, arrays

def main():
    t0 = time.time(); path, d = Path(sys.argv[1]), Path(sys.argv[2]); ask = json.loads(sys.stdin.read() or "{}"); d.mkdir(parents=True, exist_ok=True); js, arrays = {}, None
    try: js, arrays = cut(path, d, ask.get("wheels") or {}, ask.get("exclude") or ()); js.update(ok=not js["check"], why="check" if js["check"] else "")
    except NoRims as e: js = dict(ok=False, why="none", check=[str(e)])
    except Exception as e:                                      # an odd model must not stop anything: it gets the game's rims
        import traceback; js = dict(ok=False, why="broken", check=[repr(e)]); traceback.print_exc()
    if js["ok"]:
        t = d/"rims.npz.new.npz"; np.savez(t, **arrays); t.replace(d/"rims.npz")
    js["seconds"] = round(time.time()-t0, 1); t = d/"rims.json.new"; t.write_text(json.dumps(js, indent=1), encoding="utf-8"); t.replace(d/"rims.json"); print(js["ok"], js["why"], *js["check"], f"{js['seconds']} s")

if __name__ == "__main__": main()
