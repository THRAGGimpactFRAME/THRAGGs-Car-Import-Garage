"""crashpreview.py: how the body bends in a crash, for the 3D view. No window code; works beside the window.

The game bends every car of ours with the dent cage of the Phoenix (src/vehicle-forge/compiler/moving_parts.py, Cage): 217 boxes whose corners move, and everything inside goes along. The same boxes
are used here, for the same parts as in the build (doors, hood, trunk, fenders, bumpers and windows have boxes of their own). HOW the corners move is not the game's own calculation: it was drawn after
pictures and numbers of crashes of our cars in the game (crash21.png, crashglass.txt: 16 and 30 m/s, front and rear). Hits from the side were never measured there: those are a guess.

  bind = Bind(scene, wheels, group)     where every point sits in the boxes; once per car, about a second or two
  bend(bind, "front", 2, stay) -> (way of every point, change of its normal), float32, in the axes of the 3D view"""
import os, threading
import numpy as np

SIDES = ("front", "rear", "left", "right")
CRUSH = dict(front=(.08, .17, .28), rear=(.08, .17, .28), left=(.10, .20, .32), right=(.10, .20, .32))      # metres at the place of the hit: light, medium, hard
# the groups of parts, and the joints of the game's car whose boxes they use; the first one takes all that is left
GROUPS = [("body", ("chassis",)), ("door_left", ("door_dside_f",)), ("door_right", ("door_pside_f",)), ("hood", ("bonnet_mesh",)), ("trunk", ("boot_mesh",)), ("bumper_front", ("bumper_f",)), ("bumper_rear", ("bumper_r",)),
          ("fender_left", ("wing_lf",)), ("fender_right", ("wing_rf",)), ("windscreen", ("windscreen",)), ("window_rear", ("windscreen_r",))]
GROUP = {k: i for i, (k, _) in enumerate(GROUPS)}
# what belongs to which group, later ones win: ids of the page Parts
OF = [("door_left", ("door_left", "door_left_rear", "window_left", "window_left_rear", "handle_left", "mirror_left")), ("door_right", ("door_right", "door_right_rear", "window_right", "window_right_rear", "handle_right", "mirror_right")),
      ("fender_left", ("fender_left",)), ("fender_right", ("fender_right",)), ("hood", ("hood", "hood_scoop")), ("trunk", ("trunk",)), ("bumper_front", ("bumper_front", "splitter")), ("bumper_rear", ("bumper_rear", "diffuser")),
      ("windscreen", ("windscreen",)), ("window_rear", ("window_rear",))]
LEFT_GLASS, RIGHT_GLASS = ("window_left", "window_left_rear", "quarter_left"), ("window_right", "window_right_rear", "quarter_right")
# windows that are gone: seen in the game for front and rear at 16 m/s (none) and 30 m/s; from the side: a guess
GLASS = {("front", 2): ("windscreen", *LEFT_GLASS, *RIGHT_GLASS), ("rear", 2): ("windscreen", "window_rear"), ("left", 1): ("window_left",), ("right", 1): ("window_right",), ("left", 2): LEFT_GLASS, ("right", 2): RIGHT_GLASS}
AHEAD = ("low_beam", "high_beam", "daytime", "indicator_front"); BEHIND = ("tail", "brake", "reverse", "indicator_rear")
LAMPS = {("front", 1): tuple(f"{n}_right" for n in AHEAD), ("front", 2): (*(f"{n}_{s}" for n in AHEAD for s in ("left", "right")), "light_front"),
         ("rear", 1): tuple(f"{n}_left" for n in BEHIND), ("rear", 2): (*(f"{n}_{s}" for n in BEHIND for s in ("left", "right")), "brake_middle", "light_rear", "plate_light")}
STEP = .09                  # metres between the places where the bending is worked out; in between it is mixed
_lock, _cage = threading.Lock(), []


def cage():
    """the boxes of the game's car; None when the building tools or the game's files for them are not there"""
    with _lock:
        if not _cage:
            import steps
            keep = {k: os.environ.get(k) for k in ("LOCALAPPDATA", "APPDATA")}
            try:
                steps.compiler(); M = steps.donor()[0]; os.environ.update({k: steps.env()[k] for k in keep}); c = M.cage("phoenix"); _cage.append((c, {b["name"]: b["pivot"] for b in steps.donor()[4]["drawable"]["skeleton"] if b.get("pivot") is not None}))
            except Exception:
                import traceback; traceback.print_exc(); return None
            finally:
                for k, v in keep.items(): os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
        return _cage[0]


def groups(scene, numbers):
    """group of each point; numbers(role) -> triangles"""
    out = np.zeros(len(scene.pos), np.int8)
    for name, roles in OF:
        for r in roles:
            n = numbers(r)
            if len(n): out[scene.tri[n].reshape(-1)] = GROUP[name]
    return out


class Bind:
    def __init__(self, scene, wheels, group):
        have = cage()
        if not have: raise LookupError("no cage")
        c, pivot = have; hub = np.array([pivot["wheel_lf"], pivot["wheel_rf"], pivot["wheel_lr"], pivot["wheel_rr"]], float); P = np.array([wheels[k] for k in ("lf", "rf", "lr", "rr")], float) if wheels and len(wheels) >= 4 else None
        pos = scene.pos.astype(float)
        if P is None: lo, hi = pos.min(0), pos.max(0); k = (c.points[:, 1].max()-c.points[:, 1].min())/max(hi[2]-lo[2], .1); mid = np.array([0., (lo[1]+.33/k), (lo[2]+hi[2])/2])      # no wheels known: as long as the cage
        else: k = abs(hub[:2, 1].mean()-hub[2:, 1].mean())/max(abs(P[:2, 2].mean()-P[2:, 2].mean()), .1); mid = np.array([0., P[:, 1].mean(), (P[:2, 2].mean()+P[2:, 2].mean())/2])
        at = np.array([0., hub[:, 1].mean(), hub[:, 2].mean()]); d = (pos-mid)*k; G = np.c_[d[:, 0], -d[:, 2]+at[1], d[:, 1]+at[2]]      # the game's axes: right, ahead, up
        self.k, self.lo, self.hi, self.count = k, np.percentile(G, .05, axis=0), np.percentile(G, 99.95, axis=0), len(G)
        # corners at the same place are one corner: then the boxes stay together
        key = np.round(c.points/.02).astype(int); _, first, self.same = np.unique(key, axis=0, return_index=True, return_inverse=True); self.same = self.same.reshape(-1); self.corners = c.points[first]
        self.node = np.zeros((len(G), 8), np.int32); self.part = np.zeros((len(G), 3), "f4"); self.index, W, C, J, self.of = group, [], [], [], []; n = 0
        for g, (_, joints) in enumerate(GROUPS):
            on = np.flatnonzero(group == g)
            if not len(on): continue
            cells = np.unique(np.concatenate([c.allowed(c.names.index(j)) for j in joints])); q = (G[on]-self.lo)/STEP+50; i = np.floor(q).astype(np.int64); f = q-i
            code = np.stack([(i[:, 0]+(b & 1)) << 40 | (i[:, 1]+(b >> 1 & 1)) << 20 | (i[:, 2]+(b >> 2)) for b in range(8)], 1); new, back = np.unique(code, return_inverse=True)
            X = (np.c_[new >> 40, new >> 20 & 0xFFFFF, new & 0xFFFFF]-50)*STEP+self.lo; cell, u, _ = c.locate(X, cells); corner = self.same[c.cells[cell]]
            one = lambda a, v: c.weights(np.where(np.arange(3) == a, v, u)); D = np.stack([one(a, 1.)-one(a, 0.) for a in range(3)], 2)       # (n, 8, 3): change of the weights along the box
            E = np.einsum("nca,ncx->nxa", D, c.points[c.cells[cell]]); E = np.linalg.inv(E+np.eye(3)*1e-6); W.append(c.weights(u)); C.append(corner); J.append(np.einsum("nca,nax->ncx", D, E)); self.of += [g]*len(new)
            self.node[on] = back.reshape(code.shape)+n; self.part[on] = f; n += len(new)
        self.W, self.C, self.J, self.of = np.concatenate(W).astype("f4"), np.concatenate(C), np.concatenate(J).astype("f4"), np.array(self.of)


def field(b, side, level, group, stay):
    """(way of every corner of the cage, for one group), metres in the game's axes"""
    X = b.corners; a = CRUSH[side][level]; name = GROUPS[group][0]; rng = np.random.default_rng([SIDES.index(side), level, 7]); R = rng.uniform(-1, 1, (len(X), 3)); out = np.zeros((len(X), 3)); x, y, z = X.T; top = max(b.hi[2], .6); free = name not in stay
    if side in ("front", "rear"):
        s = 1. if side == "front" else -1.; end = b.hi[1] if s > 0 else -b.lo[1]; d = np.maximum(end-s*y, 0.); f = np.exp(-(d/(.46+.85*a))**2); low = 1-.55*np.clip((z-.35)/(top-.35), 0, 1)      # the roof holds
        out[:, 1] = -s*a*f*low*(1+.45*R[:, 1]); out[:, 2] = a*f*.30*R[:, 2]; out[:, 0] = a*f*(.20*R[:, 0]+.16*np.sign(x)*(np.abs(x) > .3))
        if name in ("hood", "trunk"):
            row = np.exp(-((d-(.55 if name == "hood" else .35))/.30)**2); out[:, 2] += a*((.42 if name == "hood" else .22)*row*(1+.6*R[:, 0])-.16*np.exp(-((d-1.)/.3)**2))      # the metal folds upward
            if level == 2 and free: out[:, 2] += (.08 if name == "hood" else .05)*np.clip(1-d/1.3, 0, 1)                                       # the lock has gone: it stands ajar
        if name in ("bumper_front", "bumper_rear") and level and free: out[:, 2] -= (.03 if level == 1 else .07)*(1+.9*np.sign(rng.uniform(-1, 1))*x/.85); out[:, 1] += s*(.02 if level == 1 else .06)*np.abs(x)/.85      # hangs lower at one end, the ends stick out
    else:
        s = -1. if side == "left" else 1.; end = float((s*x).max()); d = np.maximum(end-s*x, 0.); f = np.exp(-(d/.85)**2)*np.exp(-((y+.05)/(.95+.7*a))**2)*(1-.75*np.clip((z-.35)/(top-.35), 0, 1))
        out[:, 0] = -s*a*f*(1+.40*R[:, 0]); out[:, 1] = a*f*.25*R[:, 1]; out[:, 2] = a*f*.35*R[:, 2]
        if level == 2 and free and name == ("door_left" if s < 0 else "door_right"): out[:, 0] += s*.05*np.clip((.45-y)/1.2, 0, 1)      # the lock has gone: the door stands ajar
    return out


def bend(b, side, level, stay=()):
    way, turn = np.zeros((len(b.W), 3), "f4"), np.zeros((len(b.W), 3, 3), "f4")
    for g in np.unique(b.of):
        on = b.of == g; F = field(b, side, level, int(g), stay).astype("f4")[b.C[on]]; way[on] = np.einsum("nc,ncx->nx", b.W[on], F); turn[on] = np.einsum("ncx,ncy->nxy", F, b.J[on])       # turn: d way x / d place y
    return way, turn


def points(b, way, turn, normals):
    """the numbers for every point of the car, in the axes of the 3D view"""
    n = b.count; off, nor = np.zeros((n, 3), "f4"), np.zeros((n, 3), "f4"); some = (np.abs(way).max(1) > 4e-4) | (np.abs(turn).max((1, 2)) > 4e-3); on = np.flatnonzero(some[b.node].any(1)); T = np.concatenate([way, turn.reshape(-1, 9)], 1)
    for a in range(0, len(on), 120000):
        i = on[a:a+120000]; f = b.part[i]; X = np.zeros((len(i), 12), "f4")
        for c in range(8): X += T[b.node[i, c]]*((f[:, 0] if c & 1 else 1-f[:, 0])*(f[:, 1] if c >> 1 & 1 else 1-f[:, 1])*(f[:, 2] if c >> 2 else 1-f[:, 2]))[:, None]
        off[i] = np.c_[X[:, 0], X[:, 2], -X[:, 1]]/b.k; N = normals[i]; G = np.c_[N[:, 0], -N[:, 2], N[:, 1]]; J = X[:, 3:].reshape(-1, 3, 3); G = -np.einsum("nxy,nx->ny", J, G); G = np.clip(G, -1.2, 1.2); nor[i] = np.c_[G[:, 0], G[:, 2], -G[:, 1]]
    return off, nor
