"""detect.py: what the launcher finds by itself: doors, hood, trunk, sunroof, the engine and the lamps. For the page "Doors, lamps" (pick.py) and the build.
Parts are listed as in edits.py: {"node", "mat", "tris": [[first, last], ...] or none = the whole piece}, in the axes of vehicle.glb (x right, y up, z back, metres)."""
import sys, traceback
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).parent)); sys.path.insert(1, str(Path(__file__).parent.parent/"src/vehicle-forge/compiler"))

ANGLE = {"door_left": 65, "door_right": 65, "hood": 50, "trunk": 70, "door_left_rear": 65, "door_right_rear": 65, "roof": 35}
NAMES = {"door_left": "Left door", "door_right": "Right door", "hood": "Hood", "trunk": "Trunk", "sunroof": "Sunroof", "door_left_rear": "Left rear door", "door_right_rear": "Right rear door", "roof": "Roof"}

def engine(car, hood=None):
    """the engine that comes with the file"""
    import engine as e
    return e.own_parts(Path(car)/"vehicle.glb", hood)

def everything(car, doc):
    """{"roles": {role: parts}, "hinges": {role: how it opens}, "notes": [plain sentences]}; one search that fails leaves the others alone"""
    import steps
    roles, hinges, notes = {}, {}, []; failed = False
    try:
        r = dict(steps.lids(car, dict(doc, select={}))); notes += r.pop("notes", [])
        for k, v in r.items(): roles[k] = v["parts"]; hinges[k] = {x: v.get(x) for x in ("hinge", "axis", "angle", "slide")}
    except Exception: traceback.print_exc(); notes.append("The doors could not be looked for. Choose Manual."); failed = True
    try: r = dict(steps.lamps(car, dict(doc, select={}))); notes += r.pop("notes", []); roles.update(r)
    except Exception: traceback.print_exc(); notes.append("The lamps could not be looked for. Choose Manual."); failed = True
    try: roles["engine"] = engine(car, [(p["node"], p["mat"], p.get("tris")) for p in roles.get("hood", [])] or None)
    except Exception: traceback.print_exc(); notes.append("Engine: it could not be looked for. Choose Manual.")
    return dict(roles=roles, hinges=hinges, notes=notes, failed=failed)

def points(scene, parts):
    t = []
    for p in parts:
        ids = None if p.get("tris") is None else np.concatenate([np.arange(a, b+1) for a, b in p["tris"]]) if p["tris"] else []
        x = scene.triangles(p["node"], p["mat"], ids)
        if x is not None and len(x): t.append(np.asarray(x, float).reshape(-1, 3))
    return np.concatenate(t) if t else np.zeros((1, 3))

def hinge(role, parts, scene, own=None):
    """{"hinge", "axis", "angle", "slide"}: how these parts open. own = what the build found itself. For parts chosen by hand: the same rule as the build (moving_parts.edge)"""
    if own and own.get("hinge"): return own
    p = points(scene, parts); lo, hi = p.min(0), p.max(0); left = role.startswith("door_left")
    if role == "sunroof": return dict(hinge=((lo+hi)/2).tolist(), axis=[1., 0., 0.], angle=0., slide=[0., .03, float(min(.95*(hi[2]-lo[2]), .7))])
    if role == "roof": d = hi-lo; return dict(hinge=[0., float(lo[1]+.02), float(hi[2]-.1*d[2])], axis=[1., 0., 0.], angle=ANGLE[role], slide=[0., float(-.8*d[1]), float(.35*d[2])])
    if role.endswith("_rear"): near = p[p[:, 2] < lo[2]+.2]; h = [(-1 if left else 1)*(np.abs(near[:, 0]).max()-.06), (lo[1]+hi[1])/2, lo[2]+.085]
    else:
        import moving_parts
        h = moving_parts.edge(role, np.c_[p[:, 0], -p[:, 2], p[:, 1]]); h = [h[0], h[2], -h[1]]
    if role.startswith("door"): return dict(hinge=[float(x) for x in h], axis=[0., 1., 0.], angle=-ANGLE[role] if left else ANGLE[role], slide=None)     # left = -x: its back edge swings to the left
    return dict(hinge=[float(x) for x in h], axis=[1., 0., 0.], angle=ANGLE[role] if role == "hood" else -ANGLE[role], slide=None)
