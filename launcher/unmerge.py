"""unmerge.py: a car file in which all parts of one material are one mesh (common in files from the internet) has no doors to find: the names and joints are gone.
Its meshes still hold their own pieces: triangles that share corners (same place, same side turned out). Doors, their windows, the hood and the trunk lid are put together from these pieces and given the GTA 5 names,
once, before all searches and before the build (steps.opened, edits.apply). Only for such files; what has no seam in the skin stays as it is."""
import re
import numpy as np
NOTE_CUT = "The parts of this car file are joined into one mesh per material. The doors and lids were put together from the pieces in it. Please check them."
NOTE_NONE = "The doors of this car are not separate in this file (the skin has no seam there), so they stay closed. You can pick them by hand."
_WHEEL = re.compile(r"(wheel|hub|suspension|brake)_?[lr][fmr]\b", re.I)
_LID = re.compile(r"^(door_[dp]side_[fr]|bonnet|boot)$")

def _pieces(F):
    """number of the piece of each triangle: pieces share no corner of the file (the meshes that were joined kept their own)"""
    up = np.arange(F.max()+1)
    while True:
        low = up[F].min(1); new = up.copy()
        for c in range(3): np.minimum.at(new, up[F[:, c]], low)
        while (new[new] != new).any(): new = new[new]
        if (new == up).all(): return np.unique(up[F[:, 0]], return_inverse=True)[1].reshape(-1)
        up = new

def merged(f, keep=()):
    """are the meshes of this file joined by material: about one piece of mesh for each material (with its lamp number), and no door named.
    A file with separate parts has each material many times over (measured: 2 to 7 times on 22 cars, 1.0 to 1.13 on joined copies of them)"""
    prims = 0; kinds = set()
    for x, _, wheel in f.walk():
        n = (x.get("name") or "")
        if _LID.match(n.lower()) and n.lower().startswith("door") and n not in keep: return False
        if "mesh" not in x or wheel or _WHEEL.match(n) or n in keep: continue
        for q in f.g["meshes"][x["mesh"]]["primitives"]: prims += 1; kinds.add((q.get("material", -1), (q.get("extras") or {}).get("gta5LightChannel")))
    return len(kinds) > 5 and prims <= 1.3*len(kinds)

class _Piece:
    __slots__ = "x q on lo hi mid size area P kind".split()

def apply(f, wheels, keep=(), was=None):
    """moves the triangles of doors, windows and the trunk lid of a joined file into nodes with their GTA 5 names. wheels: doc["wheels"]; was: as edits.change() returns it, kept up to date.
    Sets f.unmerged: None (not such a file), or the names of what was found (they are less sure: also in f.doubted)"""
    f.unmerged = None
    import edits                                             # doors picked by hand are already parts: they don't make the file a named one
    man = ((f.g["asset"].get("extras") or {}).get("select") or {}).get("manual") or ()
    mine = {**edits.NAME, **edits.MORE}; hand = {mine[r] for r in man if r in mine} | {edits.PANE[r] for r in man if r in edits.PANE}
    skip = hand | {n.replace("_user", "") for n in hand}      # what was picked by hand is not put together a second time
    W = {k: np.array(v, float) for k, v in (wheels or {}).items() if v}
    if not all(k in W for k in ("lf", "rf", "lr", "rr")) or not merged(f, set(keep) | hand): return
    zf = (W["lf"][2]+W["rf"][2])/2; zr = (W["lr"][2]+W["rr"][2])/2; half = float(np.mean([abs(v[0]) for v in W.values()])+.11); wy = float(np.mean([v[1] for v in W.values()])); mx = float(np.mean([v[0] for v in W.values()]))
    g = f.g; tri = {}; found = []; both = ([], [])          # the pieces, cut two ways: corners welded, and the file's own corners
    for x, m, wheel in f.walk():
        n = x.get("name") or ""
        if "mesh" not in x or wheel or _WHEEL.match(n) or n in keep: continue
        for q in g["meshes"][x["mesh"]]["primitives"]:
            if "indices" not in q or q.get("mode", 4) != 4: continue
            F = f.acc(q["indices"]).reshape(-1, 3).astype(np.int64)
            if not len(F): continue
            V = f.points(q, m)-[mx, 0, 0]; T = V[F]; a = np.linalg.norm(np.cross(T[:, 1]-T[:, 0], T[:, 2]-T[:, 0]), axis=1)/2
            name = (g["materials"][q["material"]].get("name") or "").lower() if "material" in q else ""
            kind = "paint" if name.startswith(("vehicle_paint", "carpaint")) else "glass" if "vehglass" in name or "glass" in name and "light" not in name else "other"
            vn = np.round(f.acc(q["attributes"]["NORMAL"]).astype(float)*10) if "NORMAL" in q["attributes"] else np.zeros_like(V)      # corners at one place that turn one way: one corner (a file splits them where its pictures have seams)
            key = np.unique(np.c_[np.round(V*2000), vn].astype(np.int64), axis=0, return_inverse=True)[1].reshape(-1); tri[id(q)] = F
            for all_, lab in zip(both, (_pieces(key[F]), _pieces(F))):
                order = np.argsort(lab, kind="stable"); cut = np.r_[0, np.flatnonzero(np.diff(lab[order]))+1, len(order)]
                for i, j in zip(cut[:-1], cut[1:]):
                    on = order[i:j]; p = _Piece(); p.x, p.q, p.on, p.kind = x, q, on, kind; t = T[on]; P = np.concatenate([t.reshape(-1, 3), t.mean(1)])
                    p.lo, p.hi = P.min(0), P.max(0); p.mid = (p.lo+p.hi)/2; p.size = p.hi-p.lo; p.area = float(a[on].sum()); p.P = P[::max(len(P)//600, 1)]; all_.append(p)
    if not both[0]: return
    out = []; taken = {k: np.zeros(len(F), bool) for k, F in tri.items()}          # (name, pieces)
    def free(p): return taken[id(p.q)][p.on].mean() < .5
    def take(L):
        for p in L: taken[id(p.q)][p.on] = True
    def like(a, b):
        """the same part on the other side"""
        return abs(a.mid[0]+b.mid[0]) < .07 and (np.abs(a.mid-b.mid)[1:] < .07).all() and (np.abs(a.size-b.size) < .12).all()
    def doors(all_):
        """the doors from front to back: [z0, z1, their skin]"""
        skin = [p for p in all_ if p.kind == "paint"] or [p for p in all_ if p.kind == "other"]
        seeds = [p for p in skin if abs(p.mid[0]) > .6*half and p.size[0] < .4 and .55 < p.size[2] < 1.75 and .3 < p.size[1] < 1.35 and p.area > .25 and p.lo[2] > zf+.2 and p.hi[2] < zr+.45 and p.lo[1] > wy-.4 and zf+.3 < p.mid[2] < zr-.1]
        seeds = [p for p in seeds if any(like(p, o) for o in seeds if o.mid[0]*p.mid[0] < 0)]      # doors come in pairs
        rows = []
        for p in sorted(seeds, key=lambda p: -p.area):
            r = next((r for r in rows if min(r[1], p.hi[2])-max(r[0], p.lo[2]) > .6*min(r[1]-r[0], p.size[2])), None)
            if r is None: rows.append([p.lo[2], p.hi[2], [p]])
            else: r[2].append(p)
        rows.sort(key=lambda r: r[0]+r[1])
        if len(rows) > 1:                                    # a second door begins where the first ends and stops before the rear wheel's middle
            a = rows[0]; rows = [a]+[b for b in rows[1:] if b[0] > a[1]-.3 and (b[0]+b[1])/2 < zr-.15 and b[1]-b[0] > .55 and sum(p.area for p in b[2]) > .45*sum(p.area for p in a[2])][:1]      # a coupe's rear wing is no second door (measured: wing .37 of the front door, rear doors .58 to 1.4)
        return rows
    rows, own_cut = doors(both[0]), both[0]
    if len(rows) < 2 and len(r := doors(both[1])) > len(rows): rows, own_cut = r, both[1]       # welding can hang a door on the wing next to it
    all_ = own_cut; skin = [p for p in all_ if p.kind == "paint"] or [p for p in all_ if p.kind == "other"]
    CELL = .01
    for end, (z0, z1, own) in zip("fr", rows):
        for s, side in ((-1, "dside"), (1, "pside")):
            mine = [p for p in own if p.mid[0]*s > 0 and free(p)]
            if not mine: continue
            P = np.concatenate([p.P for p in mine]); ya, yb = P[:, 1].min(), P[:, 1].max(); za, zb = P[:, 2].min(), P[:, 2].max()
            if zb-za < .55 or yb-ya < .35: continue
            nz = int((zb-za)/CELL)+1; lo = np.full(nz, 9.); hi = -lo; i = ((P[:, 2]-za)/CELL).astype(int); np.minimum.at(lo, i, P[:, 1]); np.maximum.at(hi, i, P[:, 1])
            for _ in range(8): lo = np.minimum(lo, np.minimum(np.r_[lo[1:], 9.], np.r_[9., lo[:-1]])); hi = np.maximum(hi, np.maximum(np.r_[hi[1:], -9.], np.r_[-9., hi[:-1]]))      # no gaps between the corners
            X = P[:, 0]*s; xin, xout = np.percentile(X, 3)-.22, X.max()+.09; belt = float(np.percentile(P[:, 1], 98)); roof = max(p.hi[1] for p in all_)
            def inside(Q):
                """share of the points that lie inside the outline of the door, within its thickness"""
                j = ((Q[:, 2]-za)/CELL).astype(int); ok = (j >= -2) & (j < nz+2); j = j.clip(0, nz-1); x = Q[:, 0]*s
                return float((ok & (Q[:, 1] > lo[j]-.025) & (Q[:, 1] < hi[j]+.025) & (x > xin) & (x < xout)).mean())
            door, pane = list(mine), []
            for p in all_:
                if p in mine or p.mid[0]*s < .4*half or not free(p): continue
                if p.hi[2] < za-.1 or p.lo[2] > zb+.15: continue
                if p.kind != "glass" and p.size[2] < zb-za+.08 and inside(p.P) > .9: door.append(p); continue
                up = (p.P[:, 1] > belt-.2) & (p.P[:, 0]*s > .45*half) & (p.P[:, 2] > za-(.06 if p.kind != "glass" else .1)) & (p.P[:, 2] < zb+(.08 if p.kind != "glass" else .14))
                if p.kind == "glass":                        # the pane in the door: glass in the door's upper half and above it
                    if (up_glass := (p.P[:, 1] > (ya+yb)/2) & (p.P[:, 0]*s > .45*half) & (p.P[:, 2] > za-.1) & (p.P[:, 2] < zb+.14)).mean() > .95 and p.hi[1] > (ya+yb)/2+.2 and p.size[1] > .15: pane.append(p); continue
                elif up.mean() > .95 and p.hi[1] > belt-.02: door.append(p); continue      # what frames the window
                if p.mid[0]*s > half-.04 and p.size.max() < .45 and za-.12 < p.mid[2] < za+.35 and belt-.12 < p.mid[1] < belt+.3: door.append(p)      # the mirror
            take(door+pane)
            out.append((f"door_{side}_{end}", door))
            if pane: out.append((f"window_{side[0].replace('d', 'l').replace('p', 'r')}{end}", pane))
    # the lids: painted pieces of their own in the middle of the back and of the front, that end before the bumpers do; with what lies under them
    all_ = both[0]; skin = [p for p in all_ if p.kind == "paint"] or [p for p in all_ if p.kind == "other"]
    def lid(name, fits, hood):
        L = [p for p in skin if abs(p.mid[0]) < .15 and p.size[0] > .75 and p.lo[1] > wy+.22 and p.area > .15 and p.size[2] < 1.6 and p.size[1] < 1.15 and fits(p) and free(p)]
        if not L or max(p.area for p in L) < .3: return
        own = [max(L, key=lambda p: p.area)]; lo, hi = own[0].lo.copy(), own[0].hi.copy()
        for p in sorted(L, key=lambda p: -p.area):           # the deck and the back face of one lid
            if p not in own and (p.lo < hi+.07).all() and (p.hi > lo-.07).all(): own.append(p); lo = np.minimum(lo, p.lo); hi = np.maximum(hi, p.hi)
        if hi[2]-lo[2] > 1.7: return
        flat = hi[1]-lo[1] < hi[2]-lo[2]; k = [0, 2] if flat else [0, 1]; d = 1 if flat else 2      # a lid seen from above, a hatch seen from behind
        if hood:                                              # only what lies close under its skin: the engine stays
            Q = np.concatenate([p.P for p in own]); u = lambda A: np.floor((A[:, [0, 2]]-lo[[0, 2]]+.06)/.06).astype(int); size = u(hi[None])[0]+2; top = np.full(size, -9.); i = u(Q); np.maximum.at(top, (i[:, 0], i[:, 1]), Q[:, 1])
            wide = top.copy()
            for ax in (0, 1):
                for step in (-1, 1): wide = np.maximum(wide, np.roll(top, step, ax))
        for p in all_:
            if p in own or p.kind == "glass" or not free(p): continue
            if not ((p.lo[k] > lo[k]-.04).all() and (p.hi[k] < hi[k]+.04).all()): continue
            if hood:
                i = u(p.P); ok = ((i >= 0) & (i < size)).all(1); i = i.clip(0, size-1); h = wide[i[:, 0], i[:, 1]]
                if (ok & (p.P[:, 1] < h+.03) & (p.P[:, 1] > h-.1)).mean() > .95: own.append(p)
            elif p.hi[d] > lo[d]-.1 and p.lo[d] < hi[d]+.12 and p.lo[d] > lo[d]-.18: own.append(p)
        if not hood and not flat:                             # a hatch takes its window with it
            own += [p for p in all_ if p.kind == "glass" and abs(p.mid[0]) < .1 and p.size[0] > .6 and p.mid[2] > zr-.2 and abs(p.lo[1]-hi[1]) < .2 and free(p)]
        take(own); out.append((name, own))
    if rows:
        lid("boot", lambda p: p.lo[2] > zr-.35, False)
        lid("bonnet", lambda p: p.hi[2] < zf+.75 and p.mid[2] > zf-.9 and p.size[2] > .5 and p.size[1] < .6, True)
    # ---------- the pieces become parts ----------
    placed = {id(x): m for x, m, _ in f.walk()}; used = {}; gone = {}; roots = g["scenes"][g.get("scene", 0)]["nodes"]; names = {x.get("name") for x in g["nodes"]}; alive = []
    for name, L in out:
        if name in names or name in skip: continue
        by = {}
        for p in L: by.setdefault((id(p.x), id(p.q)), (p.x, p.q, []))[2].append(p.on)
        kids = []
        for x, q, ons in by.values():
            on = np.unique(np.concatenate(ons)); on = on[~used.setdefault(id(q), np.zeros(len(tri[id(q)]), bool))[on]]; used[id(q)][on] = True
            if not len(on): continue
            n = dict(q, indices=f.add_index(tri[id(q)][on])); gone.setdefault(id(q), (x, q, []))[2].append(on)
            if was is not None and id(q) in was: node, mat, num = was[id(q)]; was[id(n)] = node, mat, num[on]
            kids.append((x, n))
        place = {}
        for x, n in kids: m = placed[id(x)]; place.setdefault(m.tobytes(), (m, []))[1].append(n)
        for i, (m, prims) in enumerate(place.values()):
            g["meshes"].append(dict(primitives=prims)); k = name if not i else f"{name}_{i+1}"; new = dict(name=k, mesh=len(g["meshes"])-1, _canon=True)
            if not np.array_equal(m, np.eye(4)): new["matrix"] = [float(v) for v in m.T.ravel()]
            g["nodes"].append(new); roots.append(len(g["nodes"])-1); found.append(k)
    for x, q, ons in gone.values():
        F = tri[id(q)]; left = np.ones(len(F), bool); left[np.concatenate(ons)] = False; prims = g["meshes"][x["mesh"]]["primitives"]; i = next(i for i, p in enumerate(prims) if p is q); alive.append(q)
        if left.any():
            n = dict(q, indices=f.add_index(F[left])); prims[i] = n
            if was is not None and id(q) in was: node, mat, num = was[id(q)]; was[id(n)] = node, mat, num[left]
        else: del prims[i]
        if not prims: x.pop("mesh", None)
    f.alive = [*getattr(f, "alive", []), *alive]             # no id of a piece that went is given to a new one (was is kept by id)
    f.unmerged = found; f.doubted = set(getattr(f, "doubted", ()))|{n for n in found if not n.startswith("window_")}
