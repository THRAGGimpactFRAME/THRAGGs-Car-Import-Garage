"""rigdata.py: what the player set on the pages Model parts, Structure, Pivots and Skeleton (doc["rig"]) and how it goes into a build.
No window code here (rigpages.py): a change in this file makes cars with "rig" build again.

doc["rig"], every key optional; a car without it is built exactly as before:
  "assign": [{"to": role, "parts": [{"node", "mat", "tris"}]}]   these triangles of the SHOWN file belong to that role now ("body" = they stay still). Later entries win.
  "hinges": {role: [x, y, z]}                                    hinge of an opening part, car axes (y up, front -z, left -x)
  "lids":   {role: {"axis", "angle", "slide"}}                   rear doors, sunroof, folding roof only: the plugin moves those; the game moves the others its own way
  "joints": {name: [x, y, z]}                                    plates, exhaust, door handles, engine ... (MOVABLE)
  "plate_on": "trunk" | "bumper" | "body"                        what the rear plate moves with
The SHOWN file: added cars vehicle.glb, ready-made cars the finished body (body-own.glb, else body.glb). tris = ranges [[first, last], ...] inside a piece
(node name, material) as view3d.Scene counts them; None = all of it.

Build (body hook): after prepare(), before the compiler, on body.glb, body.vehicle and lids.json of the folder. Parts are found again in body.glb by their
place; a node that is shared between two roles is split. Hinges and joints are written into body.vehicle. What the compiler would refuse (a hinge far from
its end of the panel) is not written; a sentence says so."""
import copy
import json
import re
from pathlib import Path

import numpy as np

import edits
import steps
from liveries import accessor, read_glb, scene, write_glb

# (id, plain name, kind, color on the screen)
ROLES = [("body", "Body (stays still)", "body", (.55, .57, .62)),
         ("door_left", "Left front door", "open", (.95, .55, .20)), ("door_right", "Right front door", "open", (.98, .60, .80)),
         ("door_left_rear", "Left rear door", "open", (.62, .82, .25)), ("door_right_rear", "Right rear door", "open", (.30, .78, .42)),
         ("hood", "Hood", "open", (.20, .75, .72)), ("trunk", "Trunk lid", "open", (.28, .58, .96)),
         ("sunroof", "Sunroof", "open", (.62, .50, .95)), ("roof", "Folding roof", "open", (.75, .45, .90)),
         ("bumper_front", "Front bumper", "loose", (.92, .38, .45)), ("bumper_rear", "Rear bumper", "loose", (.80, .30, .62)),
         ("fender_left", "Left front fender", "loose", (.72, .55, .38)), ("fender_right", "Right front fender", "loose", (.60, .45, .30)),
         ("pane_front", "Windshield", "glass", (.45, .88, .98)), ("pane_rear", "Rear window", "glass", (.40, .70, .90)),
         ("pane_left", "Left front window", "glass", (.68, .92, .90)), ("pane_right", "Right front window", "glass", (.55, .80, .82))]
IDS = [r[0] for r in ROLES]
NAME = {r[0]: r[1] for r in ROLES}
KIND = {r[0]: r[2] for r in ROLES}
COLOR = {r[0]: r[3] for r in ROLES}
OPENING = [r[0] for r in ROLES if r[2] == "open"]
MAIN = ("door_left", "door_right", "hood", "trunk")                      # the game's own hinges: only their place can be set
EXTRA = ("door_left_rear", "door_right_rear", "sunroof", "roof")         # turned by the plugin (lids.json): place, axis, angle, slide
HINGE_JOINT = {"door_left": "door_droop_dside_f", "door_right": "door_droop_pside_f", "hood": "bonnet", "trunk": "boot"}
# what a preview turns around and how far, car axes (as steps.OPEN): for a part that only the player gave the role
SWING = {"door_left": ((0, 1, 0), -65.), "door_right": ((0, 1, 0), 65.), "door_left_rear": ((0, 1, 0), -65.), "door_right_rear": ((0, 1, 0), 65.),
         "hood": ((1, 0, 0), 50.), "trunk": ((1, 0, 0), -70.), "sunroof": ((1, 0, 0), 0.), "roof": ((1, 0, 0), 35.)}

# joints a player may move (name in the game, plain name); plates go to config "plates", the rest to config "joints"
MOVABLE = {"plate_f": "Front license plate", "plate_r": "Rear license plate", "exhaust": "Exhaust pipe 1", "exhaust_2": "Exhaust pipe 2",
           "exhaust_3": "Exhaust pipe 3", "exhaust_4": "Exhaust pipe 4", "handle_dside_f": "Left door handle", "handle_pside_f": "Right door handle",
           "engine": "Engine (smoke and fire)", "overheat": "Steam under the hood, right", "overheat_2": "Steam under the hood, left",
           "platelight": "Light over the plate", "interiorlight": "Light in the cabin"}
PLATES = {"plate_r": "rear", "plate_f": "front"}
REACH = 1.2                       # metres a joint may be moved from where it was (the compiler refuses 1.5)


def rig_of(doc):
    return (doc or {}).get("rig") or {}


# ---------- files ----------
def reference_file(car, doc):
    """the file the window shows: selections are numbers in it"""
    if (doc or {}).get("hand"):
        home = Path(doc.get("home") or car)
        return home/"body-own.glb" if (home/"body-own.glb").is_file() else home/"body.glb"
    return Path(car)/"vehicle.glb"


def vf_names(g):
    """the name of every node as the compiler reads it: each once (glb_geometry.read_geometry_source)"""
    nodes = g.get("nodes", [])
    used, seen, out = {x.get("name") for x in nodes}, set(), []
    for i, x in enumerate(nodes):
        n = x.get("name", "")
        if not n.strip() or n in seen:
            n = f"{n or 'node'}__vf_{i}"
            while n in used:
                n += "_"
            used.add(n)
        seen.add(n)
        out.append(n)
    return out


class Shapes:
    """the triangles of a .glb, counted as view3d.Scene counts them: piece = (node name, material)"""

    def __init__(self, path):
        self.g, self.b = read_glb(path)
        self.chunks, size, have = [], {}, {}                              # (key, node, primitive, first in piece, corners (n,3,3))
        for i, x, m in scene(self.g):
            name = x.get("name") or f"node {i}"
            for k, p in enumerate(self.g["meshes"][x["mesh"]]["primitives"]):
                if p.get("mode", 4) != 4 or "POSITION" not in p["attributes"]:
                    continue
                a = p["attributes"]["POSITION"]
                if a not in have:
                    have = {a: accessor(self.g, self.b, a).astype(np.float32)}      # one list of points serves many primitives
                v = have[a]
                f = accessor(self.g, self.b, p["indices"]).reshape(-1).astype(np.int64) if "indices" in p else np.arange(len(v))
                f = f[:len(f)//3*3]
                if not len(f):
                    continue
                t = (v[f]@m[:3, :3].T.astype(np.float32)+m[:3, 3].astype(np.float32)).reshape(-1, 3, 3)
                key = name, p.get("material", -1)
                first = size.get(key, 0)
                size[key] = first+len(t)
                self.chunks.append((key, i, k, first, t))
        self.size = size
        self.keys = list(size)
        self.names = vf_names(self.g)

    def corners(self, key, which=None):
        t = [c[4] for c in self.chunks if c[0] == key]
        t = np.concatenate(t) if t else np.zeros((0, 3, 3), np.float32)
        return t if which is None else t[which]

    def every(self):
        """all triangles (n,3,3), in the order of the chunks"""
        return np.concatenate([c[4] for c in self.chunks])


_read = {}


def shapes(path):
    """Shapes of a file, the last two kept"""
    st = Path(path).stat()
    key = str(path), st.st_mtime_ns, st.st_size
    if key not in _read:
        while len(_read) > 1:
            _read.pop(next(iter(_read)))
        _read[key] = Shapes(path)
    return _read[key]


def numbers(tris, count):
    """ranges -> triangle numbers; None = all"""
    if tris is None:
        return np.arange(count)
    out = [np.arange(a, min(b+1, count)) for a, b in tris if a < count]
    return np.concatenate(out) if out else np.zeros(0, int)


def paint(codes, sh, parts, code):
    """codes: {piece: array}; the triangles of parts (dicts of launcher.json or (node, mat, numbers)) get a code"""
    for p in parts:
        node, mat, tris = (p["node"], p["mat"], p.get("tris")) if isinstance(p, dict) else p
        keys = [k for k in sh.keys if k[0] == node] if mat is None else [(node, mat)]
        for key in keys:
            n = sh.size.get(key)
            if not n:
                continue
            if key not in codes:
                codes[key] = np.full(n, -1, np.int8)
            if isinstance(p, dict) or tris is None:
                codes[key][numbers(tris, n)] = code
            else:
                w = np.asarray(tris, int)
                codes[key][w[(w >= 0) & (w < n)]] = code


def listed(codes, sh, code):
    """the triangles that carry a code, as parts of launcher.json"""
    out = []
    for key, c in codes.items():
        w = np.flatnonzero(c == code)
        if len(w):
            out.append(dict(node=key[0], mat=key[1], tris=None if len(w) == sh.size[key] else edits.ranges(w)))
    return out


# ---------- the same parts in another file of the car ----------
def _cells(p, size, base):
    q = np.floor((p-base)/size).astype(np.int64)
    return q[:, 0] << 42 | q[:, 1] << 21 | q[:, 2]


def _spread(T, size):
    """points all over triangles, at most `size` apart, and the triangle of each"""
    n = np.ceil(np.linalg.norm(T-np.roll(T, 1, 1), axis=2).max(1)/size).astype(int).clip(1, 120)
    pts, of = [], []
    for k in np.unique(n):
        a, b = [x.ravel() for x in np.meshgrid(np.arange(k+1), np.arange(k+1))]
        ok = a+b <= k
        w = (np.c_[a[ok], b[ok], k-a[ok]-b[ok]]/k).astype(np.float32)*.96+np.float32(.04/3)   # a little inside: corners are shared
        mine = np.flatnonzero(n == k)
        for part in np.array_split(mine, max(1, len(mine)*len(w)//1500000+1)):
            pts.append((w@T[part]).reshape(-1, 3))
            of.append(np.repeat(part, len(w)))
    return np.concatenate(pts), np.concatenate(of)


def _stems(sh, known):
    """per triangle of sh.every(): a number for the name its node had in the car file, and the way it faces"""
    s = np.concatenate([np.full(len(c[4]), known.setdefault(re.split(r"__(?:vf|on|rig)_", c[0][0])[0], len(known)), np.int32) for c in sh.chunks])
    T = sh.every()
    n = np.cross(T[:, 1]-T[:, 0], T[:, 2]-T[:, 0])
    return s, n/np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None]


def transfer(src, codes, dst):
    """codes {piece: per triangle, -1 = nothing to say} of src -> one array per chunk of dst, found by the place of the triangles"""
    T = src.every()
    code = np.concatenate([(codes[c[0]][c[3]:c[3]+len(c[4])] if c[0] in codes else np.full(len(c[4]), -1, np.int8)) for c in src.chunks])
    D = dst.every()
    out = np.full(len(D), -1, np.int8)
    on = code >= 0
    if on.any():
        lo, hi = T[on].min((0, 1))-.02, T[on].max((0, 1))+.02
        mid, want = T.mean(1), D.mean(1)
        near = np.flatnonzero(((want >= lo) & (want <= hi)).all(1))
        here = np.flatnonzero(((mid >= lo-.05) & (mid <= hi+.05)).all(1))
        base = np.minimum(lo, mid.min(0))-1.
        found = np.zeros(len(near), bool)
        # 1) the same triangle (nearly all of them): its middle within half a millimetre
        keys = _cells(mid[here], .001, base)
        order = np.argsort(keys, kind="stable")
        keys = keys[order]
        known = {}
        ssrc, nsrc = _stems(src, known)
        sdst, ndst = _stems(dst, known)
        # lamp glass and what lies behind it often share their middles: same part and same way of facing first
        for strict in (2, 1, 0):
            for d in np.ndindex(3, 3, 3):
                left = np.flatnonzero(~found)
                if not len(left):
                    break
                k = _cells(want[near[left]]+(np.array(d, np.float32)-1)*np.float32(.001), .001, base)
                first = np.searchsorted(keys, k)
                for step in range(4):
                    j = np.minimum(first+step, len(keys)-1)
                    t = here[order[j]]
                    ok = ~found[left] & (keys[j] == k) & (np.abs(mid[t]-want[near[left]]).max(1) < .0005)
                    if strict:
                        ok &= (nsrc[t]*ndst[near[left]]).sum(1) > .5
                    if strict == 2:
                        ok &= ssrc[t] == sdst[near[left]]
                    out[near[left[ok]]] = code[t[ok]]
                    found[left[ok]] = True
        # 2) cut or added triangles (a livery 1.5 mm above the paint, closed holes): the source surface closest to their middle
        left = near[~found]
        if len(left):
            P, of = _spread(T[here], .006)
            cell = .004
            k = _cells(P, cell, base)
            _, one = np.unique(k*2+on[here[of]], return_index=True)            # one point per cell and side of the question
            P, of, k = P[one], of[one], k[one]
            order = np.argsort(k, kind="stable")
            k = k[order]
            best = np.full(len(left), .012, np.float32)
            get = np.full(len(left), -1, np.int8)
            for d in np.ndindex(5, 5, 5):
                q = _cells(want[left]+(np.array(d, np.float32)-2)*np.float32(cell), cell, base)
                j = np.searchsorted(k, q)
                for step in range(2):
                    jj = np.minimum(j+step, len(k)-1)
                    o = order[jj]
                    dist = np.linalg.norm(P[o]-want[left], axis=1)
                    better = (k[jj] == q) & (dist < best)
                    best[better] = dist[better]
                    get[better] = code[here[of[o[better]]]]
            out[left] = get
    at, per = 0, []
    for c in dst.chunks:
        per.append(out[at:at+len(c[4])])
        at += len(c[4])
    return per


# ---------- what the car is made of now ----------
def config_of(car, name="body.vehicle"):
    f = Path(car)/name
    return json.loads(f.read_text(encoding="utf-8-sig")).get("config", {}) if f.is_file() else {}


def paint_roles(codes, sh, roles, only=None):
    """codes of the triangles of sh from {node name as the compiler reads it: role}"""
    for c in sh.chunks:
        role = roles.get(sh.names[c[1]])
        if role in IDS and (only is None or role in only):
            key, first = c[0], c[3]
            if key not in codes:
                codes[key] = np.full(sh.size[key], -1, np.int8)
            codes[key][first:first+len(c[4])] = IDS.index(role)


def auto_config(car):
    """config of body.vehicle with the joints and plates as they would be without the player's (an added car's file holds them after a build)"""
    config = config_of(car)
    f = Path(car)/"rig-auto.json"
    if f.is_file():
        for part, rows in json.loads(f.read_text(encoding="utf-8")).items():
            now = config.get(part) or {}
            for name, (new, old) in rows.items():
                if now.get(name) == new:                          # still what the last build wrote there
                    if old is None:
                        now.pop(name)
                    else:
                        now[name] = old
    return config


def node_roles(config):
    """{node name: role} of a body.vehicle"""
    m = config.get("moving_parts") or {}
    out = {s["node"]: r for r, rows in (config.get("panels") or {}).items() for s in rows}
    out.update({n: r for t in ("loose", "panes") for r, names in (m.get(t) or {}).items() for n in names})
    out.update({n: r for r, x in (m.get("extra") or {}).items() for n in x.get("nodes", [])})
    return out


_trunk_pane = set()                                                     # cars whose rear window opens with the trunk


def state_key(car, doc):
    """changes when base() would answer something else"""
    car = Path(car)
    home = Path(doc.get("home") or car) if doc.get("hand") else car
    files = [reference_file(car, doc), home/"body.vehicle"]
    return json.dumps([str(car), [(f.stat().st_size, f.stat().st_mtime_ns) for f in files if f.is_file()],
                       {k: doc.get(k) for k in ("select", "edits", "exclude", "body", "paint", "hand")}], sort_keys=True)


_base = {}


def base(car, doc):
    """{role: parts} of the shown file as a build without "rig" takes it apart; role "body" is left out. Takes seconds the first time."""
    key = state_key(car, doc)
    if key not in _base:
        if len(_base) > 3:
            _base.pop(next(iter(_base)))
        _base[key] = _split(car, doc)
    elif str(Path(car)) in _base[key][1]:
        _trunk_pane.add(str(Path(car)))
    return _base[key][0]


def _split(car, doc):
    car = Path(car)
    ref = shapes(reference_file(car, doc))
    codes = {}
    _trunk_pane.discard(str(car))
    if doc.get("hand"):
        config = config_of(Path(doc.get("home") or car))
        if (config.get("moving_parts") or {}).get("pane_on_trunk"):
            _trunk_pane.add(str(car))
        paint_roles(codes, ref, node_roles(config))
    else:
        d = dict(doc, select=steps.chosen(car, doc))
        p = steps.planned(car, d)
        if p.moving.get("pane_on_trunk"):
            _trunk_pane.add(str(car))
        number = {x["name"]: i for i, x in enumerate(p.g["nodes"])}
        find = {r: [k["node"] for k in rows] for r, rows in p.panels.items()}
        find.update({r: list(x) for t in ("loose", "panes") for r, x in p.moving.get(t, {}).items()})
        find.update({r: x["nodes"] for r, x in p.moving.get("extra", {}).items()})
        if p.whole:
            find.setdefault("hood", [])
        for role, names in find.items():
            rows = [p.was[id(q)] for n in names if n in number for q in p.prims(number[n]) if id(q) in p.was]
            for (i, r), L in p.done.items():
                if r == role:
                    rows += [(*p.was[id(q)][:2], p.was[id(q)][2][on]) for k, _, on in L for q in [p.prims(i)[k]] if id(q) in p.was]
            if role in IDS:
                paint(codes, ref, rows, IDS.index(role))
        missing = [r for r in ("bumper_front", "bumper_rear", "fender_left", "fender_right") if r not in find]
        try:                                                              # bumpers that only the build cuts out of the body (loose_parts.py)
            built = config_of(car)
            have = {n: r for n, r in node_roles(built).items() if "__rig_" not in n}      # not what the player's own choices made
            if (car/"body.glb").is_file() and any(r in have.values() for r in missing):
                b = shapes(car/"body.glb")
                bc = {}
                paint_roles(bc, b, have, missing)
                for c, got in zip(ref.chunks, transfer(b, bc, ref)):
                    if (got >= 0).any():
                        key, first = c[0], c[3]
                        if key not in codes:
                            codes[key] = np.full(ref.size[key], -1, np.int8)
                        mine = codes[key][first:first+len(got)]
                        mine[(mine < 0) & (got >= 0)] = got[(mine < 0) & (got >= 0)]
        except (OSError, ValueError, KeyError):
            pass
    out = {r: listed(codes, ref, i) for i, r in enumerate(IDS) if r != "body"}
    return {r: x for r, x in out.items() if x}, set(_trunk_pane)


def codes_of(ref, parts_by_role, assign):
    """{piece: role number per triangle} of the shown file: the base, then what the player said"""
    codes = {}
    for role, parts in parts_by_role.items():
        paint(codes, ref, parts, IDS.index(role))
    for a in assign or ():
        if a.get("to") in IDS:
            paint(codes, ref, a.get("parts") or [], IDS.index(a["to"]))
    return codes


def assigned(ref, assign, parts, role):
    """a new "assign" list: the triangles of parts [(node, mat, numbers)] go to role; older entries lose them"""
    codes = {}
    for a in assign or ():
        if a.get("to") in IDS:
            paint(codes, ref, a.get("parts") or [], IDS.index(a["to"]))
    paint(codes, ref, parts, IDS.index(role))
    return [dict(to=r, parts=listed(codes, ref, i)) for i, r in enumerate(IDS) if listed(codes, ref, i)]


def forgotten(ref, assign, parts):
    """the same list without what it said about these triangles"""
    codes = {}
    for a in assign or ():
        if a.get("to") in IDS:
            paint(codes, ref, a.get("parts") or [], IDS.index(a["to"]))
    paint(codes, ref, parts, -1)
    return [dict(to=r, parts=listed(codes, ref, i)) for i, r in enumerate(IDS) if listed(codes, ref, i)]


def corners_of(ref, codes, role):
    """corner points (n,3,3) of a role, car axes"""
    i = IDS.index(role)
    t = [ref.corners(k, np.flatnonzero(c == i)) for k, c in codes.items() if (c == i).any()]
    return np.concatenate(t) if t else np.zeros((0, 3, 3), np.float32)


# ---------- car axes <-> the game's ----------
_turns = {}


def turn(car, doc):
    """4x4: a point of the shown file (car axes) -> the game's axes of the finished car (x right, y forward, z up, metres)"""
    car = Path(car)
    home = Path(doc.get("home") or car) if doc.get("hand") else car
    f = home/"body.vehicle" if (home/"body.vehicle").is_file() else home/"import.vehicle"
    glb = home/"body.glb" if f.name == "body.vehicle" and (home/"body.glb").is_file() else home/"vehicle.glb"
    key = str(f), f.stat().st_mtime_ns, str(glb), glb.stat().st_mtime_ns
    if key not in _turns:
        M, scene_instances, affine, compose, ref = steps.donor()
        from glb_geometry import read_geometry_source
        config = json.loads(f.read_text(encoding="utf-8-sig"))["config"]
        d, _ = read_geometry_source(glb)
        m = np.asarray(compose(scene_instances(d, config, ref, placement_only=True), affine({"rotation": config["orientation"]})), float)
        _turns[key] = np.array([[1., 0, 0, 0], [0, 0, -1, 0], [0, 1, 0, 0], [0, 0, 0, 1]])@m
    return _turns[key]


def to_game(T, p):
    return T[:3, :3]@np.asarray(p, float)+T[:3, 3]


def to_car(T, p):
    return np.linalg.solve(T[:3, :3], np.asarray(p, float)-T[:3, 3])


def way_game(T, v):
    """a direction (axis of a hinge)"""
    q = T[:3, :3]@np.asarray(v, float)
    return q/max(np.linalg.norm(q), 1e-9)


def donor_joints():
    """{joint name: (place in the game's axes, parent name)} of the game's car that our bodies are built on"""
    ref = steps.donor()[4]
    bones = ref["drawable"]["skeleton"]
    return {b["name"]: (np.asarray(b["pivot"], float), bones[b["parent"]]["name"] if b["parent"] is not None else None) for b in bones}


# ---------- hinges ----------
def edge_hinge(role, P):
    """where the compiler would put the hinge from the shape alone; P: points in the game's axes"""
    M = steps.donor()[0]
    return np.asarray(M.edge(role, P), float)


def hinge_fault(role, g, boxes, donor=None):
    """why the compiler would not take this hinge (game axes), or "". boxes: [(lo, hi)] of the pieces of the part"""
    if role not in MAIN:
        return ""
    import panels
    steps.donor()
    donor = donor or donor_joints()
    if np.linalg.norm(np.asarray(g, float)-donor[HINGE_JOINT[role]][0]) > .99:
        return "That is more than a metre from the hinge of the game's car."
    try:
        panels.alignment(role, [float(v) for v in g], boxes)
    except ValueError:
        where = "back" if role == "hood" else "front"
        return f"The game needs this hinge near the {where} edge of the part."
    return ""


def auto_lids(car, doc):
    """{role: dict(hinge, axis, angle, slide)} in car axes, as a build without "rig" hinges it"""
    car = Path(car)
    plain = {k: v for k, v in doc.items() if k != "rig"}
    try:
        L = steps.lids(car, plain)
        return {r: {k: x.get(k) for k in ("hinge", "axis", "angle", "slide")} for r, x in L.items() if r != "notes"}
    except Exception:
        if not doc.get("hand"):
            raise
    T = turn(car, doc)                                                     # a ready-made car: what its body.vehicle says
    config = config_of(Path(doc.get("home") or car))
    m = config.get("moving_parts") or {}
    out = {}
    for r, h in (m.get("hinges") or {}).items():
        axis, angle = SWING[r]
        out[r] = dict(hinge=to_car(T, h).tolist(), axis=list(axis), angle=angle, slide=None)
    R = np.linalg.inv(T[:3, :3])
    for r, x in (m.get("extra") or {}).items():
        a = R@np.asarray(x["axis"], float)
        out[r] = dict(hinge=to_car(T, x["hinge"]).tolist(), axis=(a/np.linalg.norm(a)).tolist(), angle=x["angle"], slide=(R@np.asarray(x["slide"], float)).tolist())
    return out


def pivots(car, doc, ref, codes, auto):
    """{role: dict(hinge, axis, angle, slide, auto, box (lo, hi), own = set by hand, fault)} of every opening part the car has, car axes.
    auto = auto_lids() (kept by the caller)"""
    rig = rig_of(doc)
    out = {}
    T = None
    for role in OPENING:
        P = corners_of(ref, codes, role).reshape(-1, 3)
        if not len(P):
            continue
        a = auto.get(role)
        if not a:
            T = turn(car, doc) if T is None else T
            g = edge_hinge(role, P@T[:3, :3].T+T[:3, 3])
            axis, angle = SWING[role]
            a = dict(hinge=to_car(T, g).tolist(), axis=list(axis), angle=angle, slide=None)
        x = dict(a, auto=copy.deepcopy(a), box=(P.min(0).astype(float), P.max(0).astype(float)), own=False)
        if role in rig.get("hinges", {}):
            x["hinge"], x["own"] = list(rig["hinges"][role]), True
        for k, v in rig.get("lids", {}).get(role, {}).items():
            if role in EXTRA and v is not None:
                x[k], x["own"] = v, True
        out[role] = x
    return out


def fault_of(car, doc, role, hinge, ref, codes):
    """the sentence for a hinge (car axes) the game would not take, or \"\""""
    if role not in MAIN:
        return ""
    T = turn(car, doc)
    boxes = []
    i = IDS.index(role)
    for key, c in codes.items():
        w = np.flatnonzero(c == i)
        if len(w):
            P = ref.corners(key, w).reshape(-1, 3)@T[:3, :3].T+T[:3, 3]
            boxes.append((P.min(0), P.max(0)))
    return hinge_fault(role, to_game(T, hinge), boxes) if boxes else ""


def moves_with(car, role):
    """the roles that open together with this one"""
    with_ = {"door_left": ("pane_left",), "door_right": ("pane_right",)}.get(role, ())
    return (role, *with_, *(("pane_rear",) if role == "trunk" and str(Path(car)) in _trunk_pane else ()))


def lids(car, doc, view_scene, auto=None, parts_by_role=None):
    """for view.set_lids(): every part that opens with the player's parts and hinges. view_scene = the Scene of the shown file."""
    if not view_scene or not doc:
        return {}
    ref = shapes(reference_file(car, doc))
    codes = codes_of(ref, base(car, doc) if parts_by_role is None else parts_by_role, rig_of(doc).get("assign"))
    piv = pivots(car, doc, ref, codes, auto_lids(car, doc) if auto is None else auto)
    out = {}
    for role, x in piv.items():
        ids = [IDS.index(r) for r in moves_with(car, role)]
        parts = [(k[0], k[1], np.flatnonzero(np.isin(c, ids))) for k, c in codes.items() if np.isin(c, ids).any() and view_scene.piece(*k)]
        if parts:
            out[role] = dict(parts=parts, hinge=x["hinge"], axis=x["axis"], angle=x["angle"], slide=x.get("slide"), shrink=role == "roof")
    return out


# ---------- the build ----------
def _add_indices(g, b, F):
    while len(b) % 4:
        b.append(0)
    g["bufferViews"].append(dict(buffer=0, byteOffset=len(b), byteLength=F.size*4, target=34963))
    b.extend(np.ascontiguousarray(F, "<u4").tobytes())
    g["accessors"].append(dict(bufferView=len(g["bufferViews"])-1, componentType=5125, count=int(F.size), type="SCALAR"))
    return len(g["accessors"])-1


def split(body, per, config):
    """gives the triangles of body (Shapes) the roles in per (one array per chunk, -1 = leave) -> ({node name: role}, changed).
    A node with two roles gets a part of its own for each further one."""
    g, b = body.g, body.b
    now = node_roles(config)
    used = {x.get("name") for x in g["nodes"]}

    def unique(stem):
        n, k = stem, 1
        while n in used:
            k += 1
            n = f"{stem}_{k}"
        used.add(n)
        return n
    want = {}                                                            # node -> primitive -> role number of each triangle
    for c, got in zip(body.chunks, per):
        want.setdefault(c[1], {})[c[2]] = got
    above = {c: i for i, x in enumerate(g["nodes"]) for c in x.get("children", [])}
    roles, changed = dict(now), False
    for i, prims in want.items():
        x = g["nodes"][i]
        name = x.get("name") or ""
        if name.startswith("wheel_") or not any((v >= 0).any() for v in prims.values()):
            continue
        cur = IDS.index(now.get(name, "body"))
        final = {k: np.where(v >= 0, v, cur).astype(int) for k, v in prims.items()}
        have = {int(r): int(sum((f == r).sum() for f in final.values())) for f in final.values() for r in np.unique(f)}
        if set(have) == {cur}:
            continue
        keep = cur if cur in have else max(have, key=have.get)          # this node stays, with this role
        changed = True
        mesh = g["meshes"][x["mesh"]]
        for role in have:
            if role == keep:
                continue
            take = []
            for k, f in final.items():
                on = f == role
                if on.any():
                    p = mesh["primitives"][k]
                    F = accessor(g, b, p["indices"]).reshape(-1) if "indices" in p else np.arange(g["accessors"][p["attributes"]["POSITION"]]["count"])
                    F = F[:len(F)//3*3].reshape(-1, 3)
                    take.append(dict(p, indices=_add_indices(g, b, F[on])))
            g["meshes"].append(dict(primitives=take))
            new = {k: v for k, v in x.items() if k not in ("children", "extras")}
            new["name"] = unique(f"{name}__rig_{IDS[role]}")
            new["mesh"] = len(g["meshes"])-1
            g["nodes"].append(new)
            n = len(g["nodes"])-1
            if i in above:
                g["nodes"][above[i]]["children"].append(n)
            else:
                g["scenes"][g.get("scene", 0)]["nodes"].append(n)
            if role:
                roles[new["name"]] = IDS[role]
        # what stays in the node
        prims_out = []
        for k, p in enumerate(mesh["primitives"]):
            if k not in final:
                prims_out.append(p)
                continue
            on = final[k] == keep
            if on.all():
                prims_out.append(p)
            elif on.any():
                F = accessor(g, b, p["indices"]).reshape(-1) if "indices" in p else np.arange(g["accessors"][p["attributes"]["POSITION"]]["count"])
                F = F[:len(F)//3*3].reshape(-1, 3)
                prims_out.append(dict(p, indices=_add_indices(g, b, F[on])))
        g["meshes"].append(dict(mesh, primitives=prims_out))             # a copy: other nodes may show the same mesh
        x["mesh"] = len(g["meshes"])-1
        roles.pop(name, None)
        if keep:
            roles[name] = IDS[keep]
    return roles, changed


def _boxes(body, T, names):
    """[(lo, hi)] in the game's axes, one per node of these names"""
    out = []
    for i, x, m in scene(body.g):
        if x.get("name") in names:
            P = [accessor(body.g, body.b, p["attributes"]["POSITION"]).astype(float)[accessor(body.g, body.b, p["indices"]).reshape(-1) if "indices" in p else slice(None)]
                 for p in body.g["meshes"][x["mesh"]]["primitives"]]
            if P:
                q = np.concatenate(P)@m[:3, :3].T+m[:3, 3]
                q = q@T[:3, :3].T+T[:3, 3]
                out.append((q.min(0), q.max(0), q))
    return out


def body(car, doc, say=print):
    """the build hook: see the top of this file. Returns sentences for the player."""
    rig = rig_of(doc)
    if not any(rig.get(k) for k in ("assign", "hinges", "lids", "joints", "plate_on")):
        return []
    car = Path(car)
    f = car/"body.vehicle"
    project = json.loads(f.read_text(encoding="utf-8-sig"))
    config = project["config"]
    moving = config.get("moving_parts")
    if not moving:
        return ["This body has no moving parts of its own, so hinges and parts stay as they are."]
    say("Putting your parts and hinges in place")
    notes = []
    path = car/project.get("source", "body.glb")
    M = steps.donor()[0]
    T = turn(car, {k: v for k, v in doc.items() if k != "hand"} if doc.get("hand") else doc)
    b = Shapes(path)
    for x, n in zip(b.g["nodes"], b.names):                              # the names the compiler will read
        x["name"] = n
    touched = set()
    # 1) parts
    if rig.get("assign"):
        ref = shapes(reference_file(car, doc))
        codes = codes_of(ref, {}, rig["assign"])
        per = transfer(ref, codes, b)
        before = node_roles(config)
        roles, changed = split(b, per, config)
        touched = {r for r in IDS[1:] if {n for n, x in roles.items() if x == r} != {n for n, x in before.items() if x == r}}
        if touched:
            of = {r: [n for n, x in roles.items() if x == r] for r in IDS[1:]}
            old = {r: list(v) for r, v in (config.get("panels") or {}).items()}
            panels_ = {r: [s for s in old.get(r, []) if s["node"] in of[r]] for r in MAIN}
            for r in MAIN:
                panels_[r] += [{"node": n} for n in of[r] if n not in {s["node"] for s in panels_[r]}]
            config["panels"] = {r: v for r, v in panels_.items() if v}
            if not config["panels"]:
                del config["panels"]
            for t in ("loose", "panes"):
                moving[t] = {r: of[r] for r in IDS[1:] if KIND[r] == ("loose" if t == "loose" else "glass") and of[r]}
            extra = moving.setdefault("extra", {})
            for r in EXTRA:
                if of[r] and r in extra:
                    extra[r] = dict(extra[r], nodes=of[r])
                    extra[r].pop("cut", None)
                elif of[r]:
                    clash = r in ("roof", "sunroof") and ("roof" in extra or "sunroof" in extra)
                    if clash:
                        notes.append("A car opens either a sunroof or a folding roof. The second one stays closed.")
                        continue
                    axis, angle = {"door_left_rear": ([0., 0, 1], -65.), "door_right_rear": ([0., 0, 1], 65.), "sunroof": ([1., 0, 0], 0.), "roof": ([1., 0, 0], 35.)}[r]
                    got = _boxes(b, T, of[r])
                    P = np.concatenate([q for _, _, q in got])
                    lo, hi = P.min(0), P.max(0)
                    slide = [0., round(-.85*float(hi[1]-lo[1]), 3), .025] if r == "sunroof" else [0., round(-.35*float(hi[1]-lo[1]), 3), round(-.8*float(hi[2]-lo[2]), 3)] if r == "roof" else [0., 0., 0.]
                    extra[r] = dict(nodes=of[r], joint=M.EXTRA[r], hinge=np.round(M.edge(r, P), 4).tolist(), axis=axis, angle=angle, slide=slide)
                else:
                    extra.pop(r, None)
            if not extra:
                del moving["extra"]
        if changed:
            write_glb(path, b.g, b.b)
    # 2) hinges of the game's own parts
    hinges = moving.setdefault("hinges", {})
    donor = donor_joints()
    for role in MAIN:
        names = [s["node"] for s in (config.get("panels") or {}).get(role, [])]
        if not names:
            hinges.pop(role, None)
            continue
        own = (rig.get("hinges") or {}).get(role)
        if own is None and role not in touched:
            continue
        got = _boxes(b, T, names)
        boxes = [(lo, hi) for lo, hi, _ in got]
        auto = hinges.get(role) or np.round(edge_hinge(role, np.concatenate([q for _, _, q in got])), 4).tolist()
        if own is not None:
            g = np.round(to_game(T, own), 4).tolist()
            why = hinge_fault(role, g, boxes, donor)
            if not why:
                hinges[role] = g
                continue
            notes.append(f"{NAME[role]}: your hinge was not used. {why}")
        if hinge_fault(role, auto, boxes, donor):
            auto = np.round(edge_hinge(role, np.concatenate([q for _, _, q in got])), 4).tolist()
        if hinge_fault(role, auto, boxes, donor):
            notes.append(f"{NAME[role]}: these parts can't swing like this, so it stays closed.")
            config["panels"].pop(role)
            hinges.pop(role, None)
        else:
            hinges[role] = auto
    # 3) the parts the plugin moves
    extra = moving.get("extra") or {}
    for role, x in extra.items():
        own = (rig.get("hinges") or {}).get(role)
        if own is not None:
            x["hinge"] = np.round(to_game(T, own), 4).tolist()
        o = (rig.get("lids") or {}).get(role) or {}
        if o.get("axis"):
            x["axis"] = np.round(way_game(T, o["axis"]), 4).tolist()
        if o.get("angle") is not None:
            x["angle"] = float(np.clip(o["angle"], -110, 110))
        if o.get("slide"):
            x["slide"] = np.round(T[:3, :3]@np.asarray(o["slide"], float), 4).tolist()
    # 4) joints
    was = {part: copy.deepcopy(config.get(part) or {}) for part in ("joints", "plates")}
    for name, at in (rig.get("joints") or {}).items():
        if name not in MOVABLE:
            continue
        g = to_game(T, at)
        old = (config.get("plates") or {}).get(PLATES[name], {}).get("at") if name in PLATES else (config.get("joints") or {}).get(name)
        ref_at = np.asarray(old if old is not None else donor[name][0], float)
        if np.linalg.norm(g-ref_at) > REACH:
            notes.append(f"{MOVABLE[name]}: moved too far, it stays where it was.")
            continue
        g = np.round(g, 4).tolist()
        if name in PLATES:
            end = PLATES[name]
            plate = config.setdefault("plates", {}).get(end) or dict(out=[0., -1., 0.] if end == "rear" else [0., 1., 0.], on="body" if end == "rear" else "bumper")
            config["plates"][end] = dict(plate, at=g)
        else:
            config.setdefault("joints", {})[name] = g
    if rig.get("plate_on") in ("trunk", "bumper", "body") and (config.get("plates") or {}).get("rear"):
        config["plates"]["rear"] = dict(config["plates"]["rear"], on=rig["plate_on"])
    changed = {part: {n: [x, was[part].get(n)] for n, x in (config.get(part) or {}).items() if x != was[part].get(n)} for part in was}
    (car/"rig-auto.json").write_text(json.dumps(changed), encoding="utf-8")
    f.with_suffix(".vehicle.new").write_text(json.dumps(project, indent=1), encoding="utf-8")
    f.with_suffix(".vehicle.new").replace(f)
    bones = {name: i for i, name in enumerate(donor)}
    if extra or (car/"lids.json").is_file():
        (car/"lids.json").write_text(json.dumps(M.lids_file(moving, bones), indent=1), encoding="utf-8")
    return notes
