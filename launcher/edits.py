"""edits.py: puts what the user clicked (remove, body color, own color) into the car: vehicle.glb -> edit.glb.
An edit: {"node": name or "*", "mat": number, "tris": [[first, last], ...] or none = the whole piece, "do": "hide"|"paint"|"color"|"area"|"glow" (a lamp: white at the front, red at the back)|"normal"|"use" (what it is for: see uses()), "area": "logo"|"edge"|"white"|"alt2" (with "area": a logo color of the mod shop), "rgb": [0-255 x3], "shine": 0..1}
Also what the player picked on the page "Doors, lamps" (tools/notes/select.md), after the edits: see choose()."""
import copy, io, json, re, sys
from pathlib import Path
import numpy as np
from PIL import Image
sys.path.insert(0, str(Path(__file__).parent))
from glb import Glb

GRAY = ((38/255+.055)/1.055)**2.4   # the gray that the game's own colors replace

def picture(rgb):
    a = np.clip(np.full((64, 64, 3), rgb, int)+np.random.default_rng(1).integers(-1, 2, (64, 64, 1)), 0, 255).astype("u1")   # not perfectly even: the game's texture tool wants a real picture
    o = io.BytesIO(); Image.fromarray(a).save(o, "PNG"); return o.getvalue()

def own_colors(source, edits):
    """{"logo_f": [r, g, b], ...}: the color each new logo area has in the file"""
    zone = lambda e: e.get("area") if e["do"] == "area" else "="+e["use"][5:] if e["do"] == "use" and e["use"].startswith("zone ") else None      # "=": front and rear are one area
    es = [e for e in edits if zone(e)]
    if not es: return {}
    f = Glb(source); g = f.g; seen = {}; pics = {}
    for x, m, _ in f.walk():
        if "mesh" not in x: continue
        at = {}
        for p in g["meshes"][x["mesh"]]["primitives"]:
            k = p.get("material", -1); faces = f.acc(p["indices"]).reshape(-1, 3); a = at.get(k, 0); at[k] = a+len(faces); on = {}
            for e in edits:
                if e["mat"] != k or e["node"] not in ("*", x.get("name")): continue
                for i, j in (e["tris"] if e.get("tris") is not None else [[0, 1 << 40]]): on.update(dict.fromkeys(range(max(i-a, 0), min(j+1-a, len(faces))), zone(e)))
            for area in {v for v in on.values() if v}:
                t = faces[[i for i, v in on.items() if v == area]]; w = g["materials"][k].get("pbrMetallicRoughness", {}); c = np.array(w.get("baseColorFactor", [1, 1, 1, 1])[:3], float); c = np.where(c > .0031308, 1.055*np.maximum(c, 1e-9)**(1/2.4)-.055, 12.92*c)*255; tex = w.get("baseColorTexture")
                if tex and "TEXCOORD_0" in p["attributes"]:
                    s = g["textures"][tex["index"]].get("source", -1)
                    if s not in pics:
                        try: v = g["bufferViews"][g["images"][s]["bufferView"]]; o = v.get("byteOffset", 0); pics[s] = np.asarray(Image.open(io.BytesIO(bytes(f.b[o:o+v["byteLength"]]))).convert("RGB"))
                        except Exception: pics[s] = None
                    if pics[s] is not None: im = pics[s]; uv = f.acc(p["attributes"]["TEXCOORD_0"])[t].mean(1) % 1; c = c/255*np.median(im[(uv[:, 1]*im.shape[0]).astype(int) % im.shape[0], (uv[:, 0]*im.shape[1]).astype(int) % im.shape[1]], axis=0)
                if area[0] == "=":
                    if len(t) > seen.get(area[1:], (0,))[0]: seen[area[1:]] = (len(t), [int(v) for v in np.clip(c, 0, 255)])
                    continue
                z = f.points(p, m)[t].mean(1)[:, 2]
                for end, n in (("f", int((z <= 0).sum())), ("r", int((z > 0).sum()))):
                    if n and n > seen.get(f"{area}_{end}", (0,))[0]: seen[f"{area}_{end}"] = (n, [int(v) for v in np.clip(c, 0, 255)])
    return {k: c for k, (_, c) in seen.items()}

def ranges(ids):
    ids = np.unique(np.asarray(ids, int)); cut = np.flatnonzero(np.diff(ids) > 1)
    return [[int(a), int(b)] for a, b in zip(ids[np.r_[0, cut+1]], ids[np.r_[cut, len(ids)-1]])] if len(ids) else []

# ---------- picked by hand: doors, lids, lamps, engine ----------
NAME = {"door_left": "door_dside_f", "door_right": "door_pside_f", "hood": "bonnet", "trunk": "boot", "sunroof": "sunroof_user", "door_left_rear": "door_dside_r_user", "door_right_rear": "door_pside_r_user", "roof": "roof_user"}   # the names moving_parts.py looks for
REST = {"door_left": "fixed_side_left", "door_right": "fixed_side_right", "hood": "fixed_front", "trunk": "fixed_rear", "door_left_rear": "fixed_side_left_rear", "door_right_rear": "fixed_side_right_rear"}    # what stays of the old part; no script takes these names for anything
OLD = {"door_left_rear": "door_dside_r", "door_right_rear": "door_pside_r"}     # what these are called in the file
PANE = {"door_left": "window_lf", "door_right": "window_rf"}         # its pane breaks: keeps a part of its own below the door
MORE = {"window_left": "window_lf", "window_right": "window_rf", "windscreen": "windscreen", "window_rear": "windscreen_r", "steering_wheel": "steering_wheel_user", "bumper_front": "bumper_f", "bumper_rear": "bumper_r"}      # these get a part of their own too: windows break, the steering wheel turns
WHEEL = re.compile(r"steer(ing)?[ _-]*wheel", re.I)                  # seat_group.py and refit.py find the steering wheel by this name
LENS, LIGHT = ("glass_front", "glass_rear"), ("light_front", "light_rear")

def new_names(select):
    """names of vehicle.glb that belong to something else, or to nothing, after choose()"""
    return {n for r in (*NAME, *MORE) if by_hand(select, r) for n in ({**NAME, **MORE}[r], OLD.get(r), PANE.get(r)) if n}
def by_hand(select, role): return (select or {}).get(role, {}).get("auto", True) is False
def picked(select, engine, source):
    """{role: parts} of the roles picked by hand, and "engine" when the car's own engine has to go"""
    out = {r: (select or {})[r].get("parts") or [] for r in (*NAME, *MORE, *LENS, *LIGHT) if by_hand(select, r)}
    if (engine or {}).get("mode") in ("hide", "other"):
        if by_hand(select, "engine"): out["engine"] = select["engine"].get("parts") or []
        else: import detect; out["engine"] = detect.engine(Path(source).parent)
        if engine["mode"] == "other": out["engine"] = [*out["engine"], *engine.get("away", [])]      # boxes and hoses in its way
    return out

# ---------- picked by hand: everything that only needs a surface of its own ----------
_sides = lambda r: (r+"_left", r+"_right")
USE = {"color_paint": "paint", "color_paint2": "zone fill7", "color_grille": "zone grille", "color_mesh": "zone mesh", "color_logo_front": "logo", "color_logo_rear": "logo", "color_seats": "inside seats", "seats_rear": "inside seats", "color_dashboard": "inside dashboard", "color_trim": "inside trim",
       "windscreen": "window front", "window_rear": "window rear", **dict.fromkeys(_sides("window"), "window front"), "window_left_rear": "window rear", "window_right_rear": "window rear", **dict.fromkeys(_sides("quarter"), "window rear"),
       **dict.fromkeys(_sides("low_beam"), "light headlight"), **dict.fromkeys(_sides("daytime"), "light daytime"), **dict.fromkeys(_sides("tail"), "light taillight"), **dict.fromkeys((*_sides("indicator_front"), *_sides("indicator_rear")), "lamp indicator"),
       **dict.fromkeys((*_sides("brake"), "brake_middle"), "lamp brakelight"), **dict.fromkeys(_sides("reverse"), "lamp reverse"), "plate_light": "lamp headlight"}
KEEP = ("color_paint2", "color_grille", "color_mesh", "seats_rear")      # parts of these that are not picked keep what they are: the build does nothing with them by itself
JOINTS = {"seat_left": "seat_dside_f", "seat_right": "seat_pside_f", "handle_left": "handle_dside_f", "handle_right": "handle_pside_f", "exhaust_left": "exhaust_7", "exhaust_right": "exhaust_8"}   # only the place counts: steps.joints()
def uses(select, auto, taken=()):
    """the picks of the player as edits. auto: steps.find_parts() without picks; what it has and the player did not pick loses its use. taken: color areas that the pictures of the car use already"""
    key = lambda p: json.dumps([p["node"], p["mat"], p.get("tris")])
    away, on = [], []; free = next((n for n in range(7, 0, -1) if f"grille{n}" not in taken), 7)
    for r, what in USE.items():
        if not by_hand(select, r): continue
        w = what+str(free) if what == "zone grille" else what
        tails = {key(p) for q in _sides("tail") if r.startswith("brake") and not by_hand(select, q) for p in (auto.get(q) or {}).get("parts", [])}      # on some cars the tail lamp is the brake lamp too: other brake lamps don't switch it off
        if r not in KEEP: away += [dict(node=p["node"], mat=p["mat"], tris=p.get("tris"), soft=True, **(dict(do="normal") if what == "logo" else dict(do="use", use="off"))) for p in (auto.get(r) or {}).get("parts", []) if key(p) not in tails]
        on += [dict(node=p["node"], mat=p["mat"], tris=p.get("tris"), soft=True, **(dict(do="paint") if w == "paint" else dict(do="area", area="logo") if w == "logo" else dict(do="use", use=w))) for p in select[r].get("parts") or []]
    return away+on

def numbers(f):
    """{id(primitive): number of each of its triangles}, counted as the 3D view does: through all primitives with this node name and material. Every node gets a mesh of its own"""
    g = f.g; seen, at, num = set(), {}, {}
    for x, _, _ in f.walk():
        if "mesh" not in x: continue
        if x["mesh"] in seen: g["meshes"].append(copy.deepcopy(g["meshes"][x["mesh"]])); x["mesh"] = len(g["meshes"])-1
        seen.add(x["mesh"])
        for p in g["meshes"][x["mesh"]]["primitives"]:
            if p.get("mode", 4) != 4: continue
            k = x.get("name"), p.get("material", -1); n = g["accessors"][p["indices"] if "indices" in p else p["attributes"]["POSITION"]]["count"]//3
            if "indices" not in p: p["indices"] = f.add_index(np.arange(3*n))
            a = at.get(k, 0); num[id(p)] = np.arange(a, a+n); at[k] = a+n
    return num

def moved(f, prim, m):
    """a copy of a primitive with its points moved by the matrix m; only the points that it uses"""
    faces = f.acc(prim["indices"]).reshape(-1, 3); used, again = np.unique(faces, return_inverse=True); q = dict(prim, attributes={}); turn = np.linalg.inv(m[:3, :3]).T
    for key, i in prim["attributes"].items():
        a = f.g["accessors"][i]; v = f.acc(i)[used]
        if key == "POSITION": v = (v.astype(float)@m[:3, :3].T+m[:3, 3]).astype("<f4")
        elif key in ("NORMAL", "TANGENT"): d = v[:, :3].astype(float)@(turn.T if key == "NORMAL" else m[:3, :3].T); d /= np.maximum(np.linalg.norm(d, axis=1), 1e-12)[:, None]; v = np.c_[d, v[:, 3:]].astype("<f4")
        step = v.dtype.itemsize*v.shape[1]; pad = -step % 4; raw = np.ascontiguousarray(v).view("u1").reshape(len(v), -1); view = f.add_bytes(np.pad(raw, ((0, 0), (0, pad))).tobytes(), 34962)
        if pad: f.g["bufferViews"][view]["byteStride"] = step+pad
        b = {k: x for k, x in a.items() if k not in ("bufferView", "byteOffset", "count", "min", "max", "sparse")}; b.update(bufferView=view, count=len(v))
        if key == "POSITION": b.update(min=v.min(0).tolist(), max=v.max(0).tolist())
        f.g["accessors"].append(b); q["attributes"][key] = len(f.g["accessors"])-1
    again = again.reshape(-1, 3); q["indices"] = f.add_index(again[:, ::-1] if np.linalg.det(m[:3, :3]) < 0 else again); return q

def choose(f, picks, num, old, colors, exclude=(), alive=None):
    """picks: {role: parts}. num: from numbers(), kept up to date by the edits. old: {id(primitive): its node name and material in vehicle.glb}. colors: {material: rgb} of own colors.
    Engine: these triangles go. Lamp glass and light: a material of their own that lightglass.py knows. Doors and lids: one part with the name the build looks for."""
    g = f.g; made = {}; NAMES = {**NAME, **MORE}; lids = list(r for r in NAMES if r in picks)
    want = {}                                               # (node, material) -> [(role, ranges or None)]
    for r, parts in picks.items():
        for p in parts: want.setdefault((p["node"], p["mat"]), []).append((r, p.get("tris")))
    def lens(k, end):
        if ("lens", k, end) not in made:
            m = copy.deepcopy(g["materials"][k]) if k >= 0 else {}; b = m.setdefault("pbrMetallicRoughness", {}); name = m.get("name", "")
            if not (m.get("alphaMode") == "BLEND" or m.get("extensions", {}).get("KHR_materials_transmission", {}).get("transmissionFactor")):
                c = b.get("baseColorFactor") or ([1.]*4 if "baseColorTexture" in b else [.6, .6, .6, 1.]); name = f"vehicle_vehglass {k}"      # paint without a color of its own: clear gray
                m = dict(alphaMode="BLEND", pbrMetallicRoughness=dict(baseColorFactor=[*c[:3], .25], metallicFactor=0., roughnessFactor=.2, **({"baseColorTexture": b["baseColorTexture"]} if "baseColorTexture" in b else {})))
            elif "glass" not in name: name = f"vehicle_vehglass {k}"
            for q in ("emissiveFactor", "emissiveTexture"): m.pop(q, None)
            m["name"] = f"{name} launcher cover {end}"; g["materials"].append(m); made["lens", k, end] = len(g["materials"])-1
        return made["lens", k, end]
    def light(k, end):
        c = colors.get(k); c = [1., .02, .02] if end == "rear" and c is None else [1., 1., 1.] if c is None or max(c) < 40 else [round(v/12.92 if v <= .04045 else ((v+.055)/1.055)**2.4, 4) for v in (x/255 for x in c)]     # an own color of the player shines in that color
        key = "light", tuple(c), end
        if key not in made:
            n = 902+sum(q[0] == "light" for q in made); g["materials"].append(dict(name=f"vehicle_lightsemissive launcher light {'taillight' if end == 'rear' else 'daytime'} {n}", doubleSided=True, pbrMetallicRoughness=dict(baseColorFactor=[*c, 1.], metallicFactor=0., roughnessFactor=.4), emissiveFactor=c, extensions=dict(KHR_materials_emissive_strength=dict(emissiveStrength=20)))); made[key] = len(g["materials"])-1
            used = g.setdefault("extensionsUsed", []); "KHR_materials_emissive_strength" in used or used.append("KHR_materials_emissive_strength")
        return made[key]
    alive = [] if alive is None else alive
    def note(q, p, some=None): num[id(q)] = num[id(p)] if some is None else num[id(p)][some]; old[id(q)] = old[id(p)]; alive.append(q)
    got = {}                                                # (role, pane?) -> [(primitive, matrix of its node)]
    for x, m, wheel in list(f.walk()):
        if "mesh" not in x or wheel or x.get("name") in exclude: continue
        out = []; prims = g["meshes"][x["mesh"]]["primitives"]
        for p in prims:
            n = num.get(id(p)); roles = want.get(old.get(id(p)), ()) if n is not None else ()
            if not roles: out.append(p); continue
            gone, pane = np.zeros(len(n), bool), np.zeros(len(n), bool); glass, glow, lid = (np.zeros(len(n), int) for _ in range(3))
            for r, tris in roles:
                on = np.ones(len(n), bool) if tris is None else np.zeros(len(n), bool)
                for a, b in tris or (): on |= (n >= a) & (n <= b)
                if r == "engine": gone |= on
                elif r in LENS: glass[on] = 1+LENS.index(r)
                elif r in LIGHT: glow[on] = 1+LIGHT.index(r)
                elif MORE.get(r) in PANE.values(): pane |= on; lid[on & (lid == 0)] = 1+lids.index(r)
                else: lid[on & (lid == 0)] = 1+lids.index(r)
            for d, n_ in PANE.items():                      # a picked window belongs to the picked door
                w = next(r for r, a in MORE.items() if a == n_)
                if d in lids and w in lids: lid[lid == 1+lids.index(w)] = 1+lids.index(d)
            code = np.where(gone, -1, glass+3*glow+9*lid+1000*(pane & (lid > 0)))
            if not code.any(): out.append(p); continue
            faces = f.acc(p["indices"]).reshape(-1, 3); one = len(np.unique(code)) == 1
            for k_ in np.unique(code):
                if k_ < 0: continue
                k = k_ % 1000; q = copy.deepcopy(p); mat = p.get("material", -1); note(q, p, code == k_)
                if not one: q["indices"] = f.add_index(faces[code == k_])
                if k//3 % 3: q["material"] = light(mat, ("front", "rear")[k//3 % 3-1])
                elif k % 3: q["material"] = lens(mat, ("front", "rear")[k % 3-1])
                if k < 9: out.append(q)
                else: r = lids[k//9-1]; got.setdefault((r, r in PANE and (k_ >= 1000 or PANE[r] == x.get("name"))), []).append((q, m))
        g["meshes"][x["mesh"]]["primitives"] = out
        if not out: x.pop("mesh")
    names = {x.get("name") for x in g["nodes"]}; pivot = {}
    def rename(now, new):
        for x in g["nodes"]:
            if x.get("name") != now: continue
            if x.get("name") in exclude: x.pop("mesh", None)          # was left out anyway; its name is free now
            n, k = new, 2
            while n in names: n = f"{new}_{k}"; k += 1
            names.add(n); x["name"] = n; pivot.setdefault(now, (x.get("extras") or {}).get("pivot"))
    for r in lids:                                          # the old part loses its name: only the picked triangles open
        if r == "steering_wheel":
            for n in {x.get("name", "") for x in g["nodes"] if WHEEL.search(x.get("name", ""))}: rename(n, "fixed_dash")
            for m in g["meshes"]: m.pop("name", None)      # seat_group.py looks at these names too
            continue
        rename(OLD.get(r, NAMES[r]), "window_rest_"+NAMES[r][-2:] if r in MORE and "bumper" not in r else REST.get(r, "fixed_"+r))
        if r in PANE: rename(PANE[r], "window_rest_"+PANE[r][-2:])
    roots = g["scenes"][g.get("scene", 0)]["nodes"]
    def node(name, rows, up=None):
        """a new part; what comes from parts with another place is moved into its axes"""
        size = {}
        for q, m in rows: k = m.tobytes(); size[k] = size.get(k, 0)+g["accessors"][q["indices"]]["count"]
        M = next(m for q, m in rows if m.tobytes() == max(size, key=size.get)); prims = []
        for q, m in rows:
            if not np.array_equal(m, M): w = moved(f, q, np.linalg.inv(M)@m); note(w, q); q = w
            prims.append(q)
        g["meshes"].append(dict(primitives=prims)); x = dict(name=name, mesh=len(g["meshes"])-1); T = M if up is None else np.linalg.inv(up)@M; T[3] = 0, 0, 0, 1
        if not np.array_equal(T, np.eye(4)): x["matrix"] = [float(v) for v in T.T.ravel()]
        g["nodes"].append(x); return len(g["nodes"])-1, M
    for r in lids:
        solid, pane = got.get((r, False)), got.get((r, True))
        if not solid and not pane: continue
        if solid: i, M = node(NAMES[r], solid)
        else: g["nodes"].append(dict(name=NAMES[r])); i, M = len(g["nodes"])-1, None
        roots.append(i)
        if pane: g["nodes"][i]["children"] = [node(PANE[r], pane, M)[0]]
        if pivot.get(OLD.get(r, NAMES[r])): g["nodes"][i]["extras"] = dict(pivot=pivot[OLD.get(r, NAMES[r])])
    hand = [r for r in picks if r != "engine"]
    if hand: g["asset"].setdefault("extras", {})["select"] = dict(manual=hand)

def apply(source, target, edits, select=None, engine=None, exclude=()):
    """returns the numbers of the materials that are body paint now because of an edit. select, engine: doc["select"], doc["engine"]; exclude: the parts that are left out anyway"""
    f = Glb(source); paint, _ = change(f, edits, picked(select, engine, source), exclude, body=(select or {}).get("_body"))
    if (engine or {}).get("mode") == "other" and engine.get("id"): add_engine(f, engine)
    import partnames, steps, unmerge
    partnames.apply(f, steps.names_kept(Path(source).parent, dict(exclude=list(exclude))))      # the build reads the same words as the search
    unmerge.apply(f, (steps.load(Path(source).parent/"launcher.json", {}) or {}).get("wheels"), steps.names_kept(Path(source).parent, dict(exclude=list(exclude))))
    for x in f.g["nodes"]: x.pop("_canon", None)
    f.save(target); return paint

def change(f, edits, picks=None, exclude=(), track=False, body=None, shared=False):
    """does it in the open file f. shared: triangle numbers run through all nodes of one name, as the 3D view counts them (ready-made cars have such twins). picks: from picked(); body: what the build must know of the kind of body (steps.chosen). -> (materials that are body paint now, where every triangle was in vehicle.glb: {id(primitive): (node name, material, numbers)}, empty without picks or track)"""
    g = f.g; count = {}; num = numbers(f) if picks or track else {}; old = {}; alive = []
    for x in g["nodes"]:
        if "mesh" in x: count[x["mesh"]] = count.get(x["mesh"], 0)+1
    for x in g["nodes"] if num else ():
        for p in g["meshes"][x["mesh"]]["primitives"] if "mesh" in x else (): old[id(p)] = x.get("name"), p.get("material", -1); alive.append(p)      # alive: no id is given to a second one
    def note(q, p, some=None):
        if id(p) in num: num[id(q)] = num[id(p)] if some is None else num[id(p)][some]; old[id(q)] = old[id(p)]; alive.append(q)
    made, paint = {}, []
    def use(e, k):
        """a copy of the material that says what it is for; lightglass.py, lampfix.py, refit.py and insideglass.py know these names"""
        what, _, kind = e["use"].partition(" ")
        if what == "zone":
            name = f"carpaint zone {kind}"
            if name not in made: g["materials"].append(dict(name=name, doubleSided=True, pbrMetallicRoughness=dict(baseColorFactor=[GRAY, GRAY, GRAY, 1.], metallicFactor=0., roughnessFactor=.3))); made[name] = len(g["materials"])-1
            return made[name]
        if what == "partcolor":                              # partcolordata.py: body paint while the car is built; its body() stage renames it
            name = f"carpaint body pc {kind}"
            if name not in made: g["materials"].append(dict(name=name, doubleSided=True, pbrMetallicRoughness=dict(baseColorFactor=[GRAY, GRAY, GRAY, 1.], metallicFactor=0., roughnessFactor=.3))); made[name] = len(g["materials"])-1
            return made[name]
        key = "use", e["use"], k
        if key in made: return made[key]
        m = copy.deepcopy(g["materials"][k]) if k >= 0 else {}; b = m.setdefault("pbrMetallicRoughness", {}); name = re.sub(r" (headlight|taillight|indicator|brakelight|reverse|daytime) \d+$| launcher .*$", "", m.get("name", "")); n = 920+sum(q[0] == "use" for q in made); glows = any(m.get("emissiveFactor", ()))
        if what in ("light", "lamp"):                       # its own picture stays when it glows in the file already
            c = dict(headlight=[1., 1., 1.], daytime=[1., 1., 1.], reverse=[1., 1., 1.], indicator=[1., .3, .01]).get(kind, [1., .02, .02])
            if not glows: b.clear(); b.update(baseColorFactor=[*c, 1.], metallicFactor=0., roughnessFactor=.4); m["emissiveFactor"] = c
            m["alphaMode"] = "OPAQUE" if not glows or m.get("alphaMode") == "BLEND" else m.get("alphaMode", "OPAQUE"); m.setdefault("extensions", {}).setdefault("KHR_materials_emissive_strength", {})["emissiveStrength"] = 20
            m["name"] = f"vehicle_lightsemissive launcher light {'taillight' if kind == 'taillight' else 'daytime' if kind == 'daytime' else 'headlight'} {n}" if what == "light" else f"vehicle_lightsemissive picked {kind} {n}"
            ext = g.setdefault("extensionsUsed", []); "KHR_materials_emissive_strength" in ext or ext.append("KHR_materials_emissive_strength")
        else:
            for q in ("emissiveFactor", "emissiveTexture"): m.pop(q, None)
            (m.get("extensions") or {}).pop("KHR_materials_emissive_strength", None)
            if what == "window" and not (m.get("alphaMode") == "BLEND" or m.get("extensions", {}).get("KHR_materials_transmission", {}).get("transmissionFactor")):
                c = b.get("baseColorFactor") or [.05, .05, .05, 1.]; m = dict(alphaMode="BLEND", pbrMetallicRoughness=dict(baseColorFactor=[*c[:3], .25], metallicFactor=0., roughnessFactor=.15)); name = "vehicle_vehglass"
            elif what == "window" and "glass" not in name: name = "vehicle_vehglass"
            if what == "inside" and m.get("alphaMode") == "BLEND": m["alphaMode"] = "OPAQUE"
            if what == "inside" or what == "off" and glows: name = name.replace("lightsemissive", "mesh").replace("emissive", "mesh")
            m["name"] = f"{name or 'vehicle_mesh'} {k} launcher {e['use']}"
        g["materials"].append(m); made[key] = len(g["materials"])-1; return made[key]
    def material(e, end="", k=-1):
        if e["do"] == "use": return use(e, k)
        if e["do"] == "area":
            name = f"carpaint zone {e['area']}_{end}"
            if name not in made: g["materials"].append(dict(name=name, doubleSided=True, pbrMetallicRoughness=dict(baseColorFactor=[GRAY, GRAY, GRAY, 1.], metallicFactor=0., roughnessFactor=.3))); made[name] = len(g["materials"])-1
            return made[name]
        if e["do"] == "glow":
            name = "vehicle_lightsemissive launcher "+("taillight 901" if end == "r" else "daytime 900"); c = [1., .02, .02] if end == "r" else [1., 1., 1.]
            if name not in made: g["materials"].append(dict(name=name, doubleSided=True, pbrMetallicRoughness=dict(baseColorFactor=[*c, 1.], metallicFactor=0., roughnessFactor=.4), emissiveFactor=c, extensions=dict(KHR_materials_emissive_strength=dict(emissiveStrength=20)))); made[name] = len(g["materials"])-1; used = g.setdefault("extensionsUsed", []); "KHR_materials_emissive_strength" in used or used.append("KHR_materials_emissive_strength")
            return made[name]
        if e["do"] == "paint":
            if "paint" not in made: g["materials"].append(dict(name="vehicle_paint launcher")); made["paint"] = len(g["materials"])-1; paint.append(made["paint"])
            return made["paint"]
        key = (tuple(e["rgb"]), round(float(e.get("shine", .7)), 2))
        if key not in made:
            g["materials"].append(dict(name=f"vehicle_mesh launcher color {len(made)}", doubleSided=True, pbrMetallicRoughness=dict(
                baseColorTexture=dict(index=f.add_picture(picture(key[0]))), metallicFactor=0.0, roughnessFactor=round(.9-.65*key[1], 3))))
            made[key] = len(g["materials"])-1
        return made[key]
    # the last edit of a triangle wins
    place = {id(x): m for x, m, *_ in f.walk()} if any(e["do"] in ("area", "glow") for e in edits) else {}
    every = {}
    for x in ([x for x, *_ in f.walk()] if shared else g["nodes"]):
        if "mesh" not in x: continue
        mine = [e for e in edits if e["node"] in ("*", x.get("name"))]
        if not mine: continue
        mesh = g["meshes"][x["mesh"]]
        if count[x["mesh"]] > 1: count[x["mesh"]] -= 1; mesh = copy.deepcopy(mesh); g["meshes"].append(mesh); x["mesh"] = len(g["meshes"])-1; count[x["mesh"]] = 1
        out = []; base = every.setdefault(x.get("name"), {}) if shared else {}
        for p in mesh["primitives"]:
            es = [e for e in mine if e["mat"] == p.get("material", -1)]
            if not es: out.append(p); continue
            faces = f.acc(p["indices"]).reshape(-1, 3); at = base.get(p.get("material", -1), 0); base[p.get("material", -1)] = at+len(faces)   # triangles are counted through all parts of one node with this material
            what = np.zeros(len(faces), int); gone = np.zeros(len(faces), bool)
            for k, e in enumerate(es, 1):
                on = np.zeros(len(faces), bool)
                if e.get("tris") is None: on[:] = True
                else:
                    for a, b in e["tris"]: on[max(a-at, 0):max(b+1-at, 0)] = True
                if e.get("soft"): on &= ~gone               # what the player removed stays away, although it is picked for something
                if e.get("under") is not None: on &= np.isin(what, [0, *(j for j, x_ in enumerate(es[:k-1], 1) if x_["do"] in e["under"])])   # a color area the build makes by itself: only where nothing else was said (under: looks it may replace)
                what[on] = k; gone[on] = e["do"] == "hide"
            for k in np.unique(what):
                e = es[k-1] if k else dict(do="normal")
                if e["do"] == "hide": continue
                if e["do"] in ("area", "glow"):   # front and rear logo have a color each, and so have the lamps
                    P = f.points(p, place[id(x)]); some = np.arange(len(faces)) if len(np.unique(what)) == 1 else np.flatnonzero(what == k); rear = P[faces[some]].mean(1)[:, 2] > 0
                    for end, on in (("f", ~rear), ("r", rear)):
                        if on.any(): q = copy.deepcopy(p); q["indices"] = f.add_index(faces[some[on]]); q["material"] = material(e, end); note(q, p, some[on]); out.append(q)
                    continue
                q = copy.deepcopy(p)
                if len(np.unique(what)) > 1: q["indices"] = f.add_index(faces[what == k])
                if e["do"] != "normal": q["material"] = material(e, k=p.get("material", -1))
                note(q, p, what == k); out.append(q)
        mesh["primitives"] = out
        if not out: x.pop("mesh")
    if picks: choose(f, picks, num, old, {i: k[0] for k, i in made.items() if isinstance(k, tuple)}, set(exclude), alive)
    body = dict(body or {}); joints = body.pop("joints", None) or {}; hand = body.pop("hand", None)
    for n, p in joints.items():                             # where a hand, a driver or the smoke goes; None: nowhere
        for x in g["nodes"]:
            if (x.get("name") or "").lower() == n: (x.get("extras") or {}).pop("pivot", None)
        if p is not None: g["nodes"].append(dict(name=n, extras=dict(pivot=[round(float(v), 5) for v in p], sourceJoint=n))); g["scenes"][g.get("scene", 0)]["nodes"].append(len(g["nodes"])-1)
    if hand: s = g["asset"].setdefault("extras", {}).setdefault("select", {}); s["manual"] = [*s.get("manual", []), *(r for r in hand if r not in s.get("manual", []))]
    if body: g["asset"].setdefault("extras", {}).setdefault("select", {}).update(body)
    return paint, {i: (*old[i], n) for i, n in num.items() if i in old} if picks or track else {}

def add_engine(f, e):
    """another engine; its materials get a name that no script takes for a lamp, a seat or trim"""
    import engine
    n = len(f.g["materials"]); engine.merge(f, e["id"], e.get("at"), e.get("scale", 1.), e.get("turn", 0.))
    for m in f.g["materials"][n:]: m["name"] = f"{m.get('name', '')} engine decor"
