"""collisiondata.py: the page Collisions (doc["collisions"]): how far the car's collision shape reaches beyond the body (or stays inside it).
No window code (collisionpage.py): a change here makes cars with "collisions" build again.

doc["collisions"] = {"width", "front", "rear", "roof"}: metres, each -0.25 .. +0.25, missing = 0. They move the outline that the compiler (moving_parts.py, collide) fits the
game car's collision shapes into: width = each side. The shapes of doors, hood, trunk, bumpers and glass are fitted to those parts themselves (page Model parts)."""
import json
import os
import struct
from pathlib import Path

import numpy as np

import rigdata
import steps

KEYS = ("width", "front", "rear", "roof")
LIMIT = .25


def values(doc):
    c = (doc or {}).get("collisions") or {}
    return {k: float(np.clip(c.get(k, 0.) or 0., -LIMIT, LIMIT)) for k in KEYS}


def body(car, doc, say=print):
    """build hook: into body.vehicle, where the compiler reads it"""
    v = values(doc)
    f = Path(car)/"body.vehicle"
    project = json.loads(f.read_text(encoding="utf-8-sig"))
    moving = project["config"].get("moving_parts")
    if not moving:
        return ["This body has no moving parts of its own, so its collision shape stays as it is."] if any(v.values()) else []
    if any(v.values()):
        moving["collision_adjust"] = v
    else:
        moving.pop("collision_adjust", None)
    f.with_suffix(".vehicle.new").write_text(json.dumps(project, indent=1), encoding="utf-8")
    f.with_suffix(".vehicle.new").replace(f)
    return []


# ---------- what the car gets, for the screen ----------
_stock = []


def stock():
    """the game car's collision shapes: [(joint group, points in the game's axes, edges (n,2) of point numbers, is a box)]"""
    if not _stock:
        M = steps.donor()[0]
        keep = {k: os.environ.get(k) for k in ("LOCALAPPDATA", "APPDATA")}
        os.environ.update({k: steps.env()[k] for k in keep})
        try:
            from reference_data import reference
            from reference_fragment import ReferenceFragment
            import panels
            path, r = reference("phoenix_hi.zft")
            f = ReferenceFragment(path)
            groups = panels.read_groups(f, r["drawable"]["skeleton"])
        finally:
            for k, x in keep.items():
                if x is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = x
        v = f.v
        _, count, pointers, mats = M.composite(f)
        owner = {k: n for n, g in groups.items() for k in g["children"]}
        out = []
        for i in range(count):
            a = f.ptr(pointers+8*i)
            kind = v[a+0x10]
            m = np.array(struct.unpack_from("<16f", v, mats+64*i)).reshape(4, 4)
            R, t = m[:3, :3], m[3, :3]
            if kind == 4:
                n = struct.unpack_from("<I", v, a+0xD0)[0]
                at = f.ptr(a+0xB0)
                scale, mid = (np.array(struct.unpack_from("<3f", v, a+o)) for o in (0x90, 0xA0))
                P = np.frombuffer(bytes(v[at:at+6*n]), "<i2").reshape(-1, 3)*scale+mid
                polys, table = struct.unpack_from("<I", v, a+0xD4)[0], f.ptr(a+0x88)
                F = np.array([struct.unpack_from("<IHHHHHH", v, table+16*k)[1:4] for k in range(polys)], int).reshape(-1, 3) & 0x7FFF
                E = np.unique(np.sort(np.r_[F[:, :2], F[:, 1:], F[:, ::2]], axis=1), axis=0)
                out.append((owner[i], P@R+t, E[(E < n).all(1)], False))
            elif kind == 3:
                lo, hi = np.array(struct.unpack_from("<3f", v, a+0x30)), np.array(struct.unpack_from("<3f", v, a+0x20))
                out.append((owner[i], np.array([lo, hi])@R+t, None, True))
        _stock.append(out)
    return _stock[0]


_EDGES = [(a, a | 1 << b) for a in range(8) for b in range(3) if not a >> b & 1]


_measured = [None, None]


def measured(car, doc, ref, codes):
    """the outline of the body and the box of every part, in the game's axes; kept while the parts stay the same (a slider asks often)"""
    home = Path(doc.get("home") or car) if doc.get("hand") else Path(car)
    f = home/"body.glb"
    key = (str(car), str(ref is not None and id(ref)), f.stat().st_mtime_ns if f.is_file() else 0,
           json.dumps([rigdata.rig_of(doc).get("assign"), doc.get("exclude"), doc.get("select"), doc.get("body")], sort_keys=True))
    if _measured[0] == key:
        return _measured[1]
    T = rigdata.turn(car, doc)
    game = lambda P: P@T[:3, :3].T+T[:3, 3]
    whole = rigdata.shapes(f) if f.is_file() else ref
    rows = [c[4] for c in whole.chunks if not c[0][0].startswith("wheel_") and c[0][0] not in (doc.get("exclude") or ())]
    every = game(np.concatenate(rows).reshape(-1, 3))
    low = every[every[:, 2] < .5]
    wide = np.percentile(np.abs(low[:, 0]), 99.7)
    box = np.array([[-wide, every[:, 1].min(), 0], [wide, every[:, 1].max(), every[:, 2].max()]])
    parts = {}
    for role in rigdata.IDS[1:]:
        if role in rigdata.EXTRA:
            continue                                        # no collision shapes of their own
        P = rigdata.corners_of(ref, codes, role).reshape(-1, 3)
        if len(P):
            P = game(P)
            parts[role] = [P.min(0), P.max(0)]
    _measured[:] = key, (T, box, parts)
    return _measured[1]


def shapes(car, doc, ref, codes):
    """[(joint group, segments (n,2,3) in car axes, follows: "part" | "body" | "game")] of the car's collision shapes as a build makes them.
    ref = rigdata.Shapes of the shown file, codes = rigdata.codes_of() (which part each triangle belongs to)."""
    M = steps.donor()[0]
    T, box, parts = measured(car, doc, ref, codes)
    v = values(doc)
    box = box+[[-v["width"], -v["rear"], 0], [v["width"], v["front"], v["roof"]]]
    donor = np.array([[-.935, -2.54, -.22], [.935, 2.50, .884]])
    turn = M.body_map(box, donor)
    mine = {M.GROUP.get(role, role): x for role, x in parts.items()}
    out = []
    for name, P, E, is_box in stock():
        if name.startswith(M.STAY) or name.startswith("mirror") or name.startswith("door_droop"):
            new, follows = P, "game"
        elif name in mine:
            new, follows = M.fit_into(P, mine[name]), "part"
        else:
            new, follows = turn(P), "body"
        if is_box:
            lo, hi = new.min(0), new.max(0)
            C = np.array([[(lo, hi)[k >> b & 1][b] for b in range(3)] for k in range(8)])
            S = C[np.array(_EDGES)]
        else:
            S = new[E]
        flat = S.reshape(-1, 3)
        out.append((name, np.linalg.solve(T[:3, :3], (flat-T[:3, 3]).T).T.reshape(-1, 2, 3).astype(np.float32), follows))
    return out
