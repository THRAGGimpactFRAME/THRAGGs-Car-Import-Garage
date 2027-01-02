"""handcar.py: the ready-made cars (body.glb + body.vehicle, no launcher.json) as cars that are edited like added ones. No window code.
What the finished car has is what is "already chosen": it is read from the names that body.glb and body.vehicle carry (lamps "~fl", windows "~wf", color areas "carpaint zone x", doors in config.panels ...).
The player's choices are kept in cars/<car>/handcar.json, only what differs from the car as it was made. The finished files are never written: every build takes a fresh copy of them into
cars/<car>/handbuild/ and changes that copy, so "As it was made" is always one step away and a car without changes gives exactly the files it gave before."""
import copy, hashlib, json, re, shutil, sys
from pathlib import Path
import numpy as np
import areas, buildhooks, edits, fit, zones
import steps

FILE, WORK = "handcar.json", "handbuild"
CHOICES = ("name", "maker", "year", "edits", "exclude", "select", "body", "engine", "look", "fit", "rims", "own_rims", "seen", "color", "size", *buildhooks.KEYS)   # the player's
RECORD = ("package", "built_from", "built_of", "built", "hook_words")                                                   # what the last build left
COPIED = ("body.vehicle", "settings.json", "lids.json", "pieces.json", "rims-game.npz", "import.vehicle")
TAG = re.compile(r" ~(?:(is|id|it)([0-9a-f]{6})?|(f[lrm]|r[lrm]|w[frt]|l[ft]|s\d\d|r[lrc][bBv]|[fr][lr]i|pl))$")
SUB = dict(indicator="i", daytime="d", headlight="h", reverse="v", brakelight="b", taillight="t")
TWO = ("low_beam", "daytime", "indicator_front", "indicator_rear", "tail", "brake", "reverse")
LAMPS = {*(f"{n}_{s}" for n in TWO for s in ("left", "right")), "brake_middle", "plate_light", "light_front", "light_rear"}
COVERS = {"glass_front": "lf", "glass_rear": "lt"}
WINDOWS = {"windscreen": ("windscreen", "wf", "pane_front"), "window_rear": ("windscreen_r", "wr", "pane_rear"), "window_left": ("window_lf", "wf", "pane_left"), "window_right": ("window_rf", "wf", "pane_right"),
           "window_left_rear": ("window_lr", "wr", None), "window_right_rear": ("window_rr", "wr", None), "quarter_left": ("window_lm", "wr", None), "quarter_right": ("window_rm", "wr", None)}   # role: node, tag, pane of body.vehicle
INSIDE = {"color_seats": "is", "seats_rear": "is", "color_dashboard": "id", "color_trim": "it"}
AREAS = {"color_grille": "grille", "color_mesh": "mesh", "color_logo_front": "logo_f", "color_logo_rear": "logo_r", "color_paint2": "fill7"}
DOORS = ("door_left", "door_right", "hood", "trunk"); EXTRA = ("door_left_rear", "door_right_rear", "sunroof", "roof"); REAR = EXTRA[:2]; BUMPERS = ("bumper_front", "bumper_rear")
PANED = tuple(r for r, w in WINDOWS.items() if w[2])
JOINT = {"sunroof": "slipstream_l", "roof": "slipstream_l", "door_left_rear": "sunvisor_l", "door_right_rear": "sunvisor_r"}        # moving_parts.EXTRA
MAIN = {**edits.NAME, "door_left_rear": "door_dside_r", "door_right_rear": "door_pside_r", "bumper_front": "bumper_f", "bumper_rear": "bumper_r", "steering_wheel": "steeringwheel"}
FIXED = ("seat_left", "seat_right")          # the seats of these cars were fitted by hand (seatfit, tried in the game): no other part can be named a seat
BY_SHAPE = ("seat_left", "seat_right", "seats_rear", "screen", "mirror_left", "mirror_right", "wipers", "fuel_flap", "gauges", "handle_left", "handle_right", "splitter", "canard_left", "canard_right", "skirt_left", "skirt_right", "diffuser", "spoiler", "fender_left", "fender_right", "flare_left", "flare_right", "hood_scoop", "roof_rails", "trim_outside")   # what no name in the finished body says
LAMP_LOOK = dict(headlight=[1., 1., 1.], daytime=[1., 1., 1.], reverse=[1., 1., 1.], indicator=[1., .3, .01], taillight=[1., .02, .02], brakelight=[1., .02, .02])
AS_MADE = "vehicle_mesh as made"


def load(f, default=None): return steps.load(f, default)
def body_of(car): return steps.own_body(car)
def is_hawk(model): return model.startswith("rcb_trackhawk")

# ---------- reading the finished car ----------
def unique(g):
    """the node names as the builder reads them: a second node with a name gets its number behind it; body.vehicle speaks of these"""
    seen, out = set(), []
    for i, x in enumerate(g["nodes"]):
        n = x.get("name", "")
        if not n.strip() or n in seen: n = f"{n or 'node'}__vf_{i}"
        seen.add(n); out.append(n)
    return out

def members(moving, config):
    """{role: [node names of body.vehicle]} of everything that moves or can come off; panes: {"pane_front": [...]}"""
    out = {r: [k["node"] for k in rows] for r, rows in config.get("panels", {}).items()}
    out.update(moving.get("loose", {})); out.update({r: x["nodes"] for r, x in moving.get("extra", {}).items()})
    return out, moving.get("panes", {})

def window_role(r, lists):
    """on a car with two doors the windows behind them are small side windows, not rear door windows"""
    return "quarter_"+r.split("_")[1] if r.endswith("_rear") and r != "window_rear" and not any(d in lists for d in REAR) else r

def lamp_roles(tag, name, x):
    """which lamp roles a triangle with this tag has; x: its place across the car (left = -)"""
    side = "left" if x < 0 else "right"; words = re.findall(r" (headlight|daytime|taillight|indicator|brakelight|reverse) \d+", name); sub = SUB[words[-1]] if words else "o"
    if tag in ("lf", "lt"): return ["glass_front" if tag == "lf" else "glass_rear"]
    if tag == "pl": return ["plate_light"]
    if re.fullmatch(r"[fr][lr]i", tag): return [f"indicator_{'front' if tag[0] == 'f' else 'rear'}_{side}"]
    if re.fullmatch(r"r[lrc][bBv]", tag):
        if tag[2] == "v": return [f"reverse_{side}"]
        brake = "brake_middle" if tag[1] == "c" else f"brake_{side}"
        return [brake, "light_rear", *([f"tail_{side}"] if tag[2] == "B" else [])]
    if tag[0] == "f": return [f"low_beam_{side}", "light_front"] if sub == "h" else [f"daytime_{side}", "light_front"] if sub == "d" else [f"indicator_front_{side}"] if sub == "i" else ["light_front"]
    if tag[0] == "r":
        if sub == "b": return ["brake_middle" if abs(x) < .15 else f"brake_{side}", "light_rear"]
        return [f"reverse_{side}"] if sub == "v" else [f"indicator_rear_{side}"] if sub == "i" else [f"tail_{side}", "light_rear"]
    return []

_facts = {}
def turn_of(g, config):
    """4x4 from the game's axes, laid like the file's (x, z, -y), into the file's axes of this body (as steps.find_lids has it)"""
    M, scene_instances, affine, compose, ref = steps.donor()
    nodes, seen = [], set()
    for i, n in enumerate(g["nodes"]):      # names that occur twice are told apart as the builder does it (compiler/glb_geometry.py): body.vehicle names its wheels that way
        name = n.get("name") or ""; name = f"{name or 'node'}__vf_{i}" if not name.strip() or name in seen else name; seen.add(name); nodes.append({**n, "name": name})
    g = {**g, "nodes": nodes}
    return np.linalg.inv(np.asarray(compose(scene_instances(g, config, ref, placement_only=True), affine({"rotation": config["orientation"]})), float))
def to_view(t, p, move=True): return [round(float(v), 4) for v in (t@[p[0], p[2], -p[1], 1. if move else 0.])[:3]]
def to_game(t, p, move=True): u = np.linalg.inv(t)@[p[0], p[1], p[2], 1. if move else 0.]; return [round(float(v), 4) for v in (u[0], -u[2], u[1])]

def facts(car):
    """what the finished car has: {"parts": {role: parts}, "hinges": {role: how it opens, in the axes of the 3D view}, "paint": [materials], "exclude": [names], "back": rear doors open backwards, "total": {(node, material): triangles}}"""
    car = Path(car); files = [body_of(car), car/"body.vehicle", car/"lids.json"]
    key = tuple((str(f), f.stat().st_size, f.stat().st_mtime_ns) for f in files if f.is_file())
    if _facts.get(str(car), [None])[0] == key: return _facts[str(car)][1]
    f = edits.Glb(files[0]); g = f.g; config = load(car/"body.vehicle")["config"]; moving = config.get("moving_parts", {}); num = edits.numbers(f)
    names = unique(g); index = {n: i for i, n in enumerate(names)}; node_of = {id(x): i for i, x in enumerate(g["nodes"])}
    lists, panes = members(moving, config); roles_of = {}
    for r, rows in lists.items():
        for n in rows:
            if n in index: roles_of.setdefault(index[n], []).append(r)
    for pane, door in (("pane_left", "door_left"), ("pane_right", "door_right"), ("pane_rear", "trunk" if moving.get("pane_on_trunk") else None)):
        if door in lists:
            for n in panes.get(pane, []):
                if n in index: roles_of.setdefault(index[n], []).append(door)
    pane_of = {index[n]: r for r, (_, _, pane) in WINDOWS.items() if pane for n in panes.get(pane, []) if n in index}
    for r, (node, _, pane) in WINDOWS.items():
        if not pane: pane_of.update({i: window_role(r, lists) for i, x in enumerate(g["nodes"]) if x.get("name") == node})
    by, total, paint = {}, {}, set()
    def add(role, key_, ids):
        if len(ids): by.setdefault(role, []).append((*key_, ids))
    for x, m, _ in f.walk():
        if "mesh" not in x: continue
        i = node_of[id(x)]; node = x.get("name", "")
        for p in g["meshes"][x["mesh"]]["primitives"]:
            if id(p) not in num: continue
            ids = num[id(p)]; mat = p.get("material", -1); k = node, mat; total[k] = total.get(k, 0)+len(ids); name = g["materials"][mat].get("name", "") if mat >= 0 else ""
            for r in roles_of.get(i, ()): add(r, k, ids)
            if re.fullmatch(r"(?i)engine(block)?(_\d+)?|engine__.*", node): add("engine", k, ids)
            if edits.WHEEL.search(node) or node.lower() == "steeringwheel": add("steering_wheel", k, ids)
            tag = TAG.search(name); mid = None
            def middle():
                nonlocal mid
                if mid is None: mid = f.points(p, m)[f.acc(p["indices"]).reshape(-1, 3)].mean(1)
                return mid
            def sides(role, on=None):
                left = middle()[:, 0] < 0
                add(role+"_left", k, ids[left]); add(role+"_right", k, ids[~left])
            if name.startswith("carpaint body"): add("color_paint", k, ids); paint.add(mat)
            elif name.startswith("carpaint zone "):
                z = name.split()[2]
                if z.startswith("grille"): add("color_grille", k, ids)
                elif z == "mesh": add("color_mesh", k, ids)
                elif z in ("logo_f", "edge_f", "white_f"): add("color_logo_front", k, ids)
                elif z in ("logo_r", "edge_r", "white_r"): add("color_logo_rear", k, ids)
                elif z.startswith("fill"): add("color_paint2", k, ids)
                elif z == "pipe": sides("exhaust")
            if i in pane_of and (name.startswith("vehicle_vehglass") or tag and tag[3] in ("wf", "wr", "wt")): add(pane_of[i], k, ids)
            elif tag and tag[3] == "wr": sides("quarter")
            if tag and tag[1]: add({"is": "color_seats", "id": "color_dashboard", "it": "color_trim"}[tag[1]], k, ids)
            elif tag and tag[3] and tag[3][0] not in "ws":
                xs = middle()[:, 0]; got = {}
                for side in (xs < 0, xs >= 0):
                    if side.any():
                        for r in lamp_roles(tag[3], name, float(xs[side].mean())): got.setdefault(r, []).append(ids[side])
                for r, l in got.items(): add(r, k, np.concatenate(l))
    parts = {r: steps.listed(rows, total) for r, rows in by.items()}
    turn = turn_of(g, config); hinges = {}
    for r in DOORS:
        if r in lists and r in moving.get("hinges", {}):
            axis, angle = steps.OPEN[r]; hinges[r] = dict(hinge=to_view(turn, moving["hinges"][r]), axis=axis, angle=angle, slide=None)
    back = False
    for x in load(car/"lids.json", []):
        if x["role"] in EXTRA and x["role"] in lists:
            hinges[x["role"]] = dict(hinge=to_view(turn, x["hinge"]), axis=to_view(turn, x["axis"], False), angle=x["angle"], slide=to_view(turn, x["slide"], False))
            if x["role"] == "door_left_rear": back = x["angle"] > 0
    off = set(config.get("exclude_nodes", [])); exclude = sorted({x.get("name", "") for i, x in enumerate(g["nodes"]) if names[i] in off or x.get("name") in off})
    out = dict(parts=parts, hinges=hinges, paint=sorted(paint), exclude=exclude, back=back, total=total)
    _facts[str(car)] = key, out; return out

def shaped(car):
    """the parts that no name says, found by shape and place as in an added car (carparts.py), on the finished body; kept in view-hand.json of the car"""
    car = Path(car); body = body_of(car); store = car/"view-hand.json"; code = Path(__file__).parent
    now = hashlib.sha256(json.dumps([body.stat().st_size, body.stat().st_mtime_ns, *((code/n).stat().st_mtime_ns for n in ("carparts.py", "bodykit.py", "handcar.py"))]).encode()).hexdigest()
    try: old = load(store)
    except ValueError: old = None
    if old and old.get("of") == now: return old["is"]
    import carparts, tempfile, traceback
    F = facts(car); out = {}
    with tempfile.TemporaryDirectory(prefix="hand-") as t:
        t = Path(t); shutil.copyfile(body, t/"vehicle.glb")
        lids = {r: dict(parts=F["parts"][r], **h) for r, h in F["hinges"].items() if r in F["parts"]}
        lamps = {r: F["parts"].get(r, []) for r in (*edits.LENS, *edits.LIGHT)}
        try:
            for k, x in carparts.find(t, dict(hand=True, select={}, exclude=F["exclude"], edits=[], paint=F["paint"], body={}, wheels=(made(car) or {}).get("wheels", {})), lids, lamps).items():
                if k in BY_SHAPE: out[k] = dict(parts=x["parts"], sure=x.get("sure", 1.), note=x.get("note", ""))
        except Exception: traceback.print_exc()
    steps.save(store, {"of": now, "is": out}); return out

# ---------- the car as the window knows it ----------
def made(car, model=None):
    """the car as it was made, in the keys of launcher.json + "hand": True; None when its files are not all there"""
    car = Path(car); s = load(car/"settings.json", {}); p = load(car/"body.vehicle") or {}; config = p.get("config", {}); w = config.get("wheel_measurements", {})
    if len(w) < 4 or not body_of(car).is_file() or not s: return None
    model = model or s.get("model") or p.get("model")
    P = {k: list(v.get("center") or v["point"]) for k, v in w.items()}; base = abs((P["lf"][2]+P["rf"][2]-P["lr"][2]-P["rr"][2])/2) or fit.BASE; scale = fit.BASE/base
    h = steps.model_hash(model); line = next((a for a, b in steps.WINGS.items() if b == h), h)
    rows = [l.split("|") for l in [*steps.lines(), *(load(car/"put-back.json") or {}).get("lines", [])]]
    row = next((c for c in rows if c[0] == "body" and c[1] == line), None); r = [v.get("radius") or .35 for v in w.values()]; r = fit.near(fit.RADII, max(r)*scale); size = dict(radius_front=r, radius_rear=r, width=.285)
    rim = ""
    if row: items = row[3].split(","); size = fit.from_items(items); rim = items[0]
    out = (s.get("config") or {}).get("axle_out") or (0., 0.); size.update(out_front=float(out[0]), out_rear=float(out[1]))
    host = next((dict(hash=c[1], name=c[3]) for c in rows if c[0] == "host" and row and len(c) > 3 and c[2] == row[2]), None)
    color = next((dict(item=c[2]) for c in rows if c[0] == "color" and c[1] == h and len(c) > 2), None)
    F = facts(car)
    return dict(hand=True, home=str(car), model=model, name=s["name"], maker=s.get("manufacturer", ""), year=str(s.get("year", "")), author=(s.get("author") or "").removesuffix(" (GTA V mod)"),
                exclude=list(F["exclude"]), edits=[], paint=list(F["paint"]), wheels=P, measured=dict(scale=scale), fit=size, rims=rim, own_rims=bool(config.get("rims")), host=host, color=color,
                download=None, state="installed", pictures=not is_hawk(model))

def open_car(car, model):
    """made() with the player's saved choices; None for a car that can't be edited"""
    d = made(car, model)
    if d is None: return None
    try: saved = load(Path(car)/FILE) or {}
    except ValueError: saved = {}
    d.update({k: saved[k] for k in (*CHOICES, *RECORD) if k in saved})
    return d

def chosen(car, doc):
    """only what the player changed: {key: value}"""
    m = made(car, doc.get("model")); out = {}
    for k in CHOICES:
        v = doc.get(k)
        if k == "select": v = {r: e for r, e in (v or {}).items() if not e.get("auto", True)}
        if k == "body": v = {a: b for a, b in (v or {}).items() if b != "auto"}
        if k == "engine" and (v or {}).get("mode") in (None, "file"): v = None
        if k == "exclude": v = sorted(v or []);
        if v is None or v == {} or (v == [] and k != "exclude") or v == m.get(k): continue
        out[k] = v
    return out

def save(car, doc):
    car = Path(car); out = chosen(car, doc); out.update({k: doc[k] for k in RECORD if doc.get(k)}); f = car/FILE
    if out: steps.save(f, dict(version=1, model=doc["model"], **out))
    else: f.unlink(missing_ok=True)

def as_made(car, doc, what=None):
    """"As it was made": what = None (everything), "colors", "parts", "wheels", or the id of one part. The window saves afterwards"""
    m = made(car, doc.get("model"))
    def back(*keys):
        for k in keys:
            if k in m: doc[k] = copy.deepcopy(m[k])
            else: doc.pop(k, None)
    if what is None: back(*CHOICES)
    elif what == "colors": doc["edits"] = [e for e in doc.get("edits") or [] if "part" in e]; back("materials", "color", "partcolors")
    elif what == "parts": back("select", "body", "engine", "look", "exclude"); doc["edits"] = [e for e in doc.get("edits") or [] if "part" not in e]
    elif what == "wheels": back("fit", "rims", "own_rims")
    else:
        (doc.get("select") or {}).pop(what, None); doc["edits"] = [e for e in doc.get("edits") or [] if e.get("part") != what]
        if what == "engine": doc.pop("engine", None)
    return doc

def look(car, doc=None):
    """{material: (r, g, b) 0..1}: the color each color area of the finished car starts with, for the 3D view"""
    g = edits.Glb(body_of(car)).g; s = load(Path(car)/"settings.json", {}); rgb = dict(zones.paints())
    kinds = {z["name"]: z["kind"] for z in s.get("zones", [])}; kinds.update(s.get("area_kinds", {})); out = {}
    for i, m in enumerate(g["materials"]):
        n = m.get("name", "")
        if not n.startswith("carpaint zone "): continue
        z = n.split()[2]; k = kinds.get(z) or ("48fd1864" if z in ("edge_hawk", "hawk") else "2a13d29a")
        out[i] = tuple(c/255 for c in rgb.get(k, (13, 13, 13)))
    return out

# ---------- what the 3D view and the page Parts ask for ----------
def lids(car, doc):
    F = facts(car); s = {} if Path(car).name == WORK else doc.get("select") or {}; out = {}      # a build step asks about the work copy: its pieces are numbered anew
    for r, h in F["hinges"].items():
        parts = s[r].get("parts", []) if edits.by_hand(s, r) else F["parts"].get(r, [])
        if parts: out[r] = dict(parts=parts, sure=1., **h)
    return {**out, "notes": []}
def lamps(car, doc):
    F = facts(car); return {**{r: F["parts"].get(r, []) for r in (*edits.LENS, *edits.LIGHT)}, "notes": []}
def find_parts(car, doc):
    F = facts(car); out = {k: dict(x) for k, x in shaped(car).items()}
    out.update({k: dict(parts=p, sure=1., note="") for k, p in F["parts"].items() if p})
    return out
def body_found(car, doc):
    F = facts(car); rear = any(r in F["hinges"] for r in REAR); sun = "sunroof" in F["hinges"]
    return {"doors": ("4" if rear else "2", "The car has rear doors that open." if rear else "This car has no rear doors that open. Pick them on the car."),
            "rear_doors": ("back" if F["back"] else "normal", ""), "sunroof": ("yes" if sun else "no", "The glass roof of this car opens." if sun else "This car has no roof that slides."),
            "roof": ("fixed", "The roof belongs to the body.")}
def search(car, doc):
    """the same shape as kinds.search(): everything is known, nothing has to be guessed"""
    found = find_parts(car, doc); F = facts(car)
    return dict(roles={k: x["parts"] for k, x in found.items()}, hinges={r: {**h, "shrink": False} for r, h in F["hinges"].items()}, notes=[],
                sure={k: x.get("sure", 1.) for k, x in found.items()}, say={k: x.get("note", "") for k, x in found.items()}, body=body_found(car, doc), paint=[], full=True, failed=False)

# ---------- changing the copy ----------
class Body:
    """the work copy, open: body.glb, body.vehicle, lids.json"""
    def __init__(self, work):
        self.work = work; self.f = edits.Glb(work/"body.glb"); self.g = self.f.g; self.proj = load(work/"body.vehicle"); self.config = self.proj["config"]
        self.moving = self.config.setdefault("moving_parts", {"version": 1}); self.lids = load(work/"lids.json", []); self.names = unique(self.g); self.notes = []
    def material(self, name):
        return next((i for i, m in enumerate(self.g["materials"]) if m.get("name") == name), None)
    def add(self, m):
        self.g["materials"].append(m); return len(self.g["materials"])-1
    def node(self, name):
        self.g["nodes"].append(dict(name=name)); self.g["scenes"][self.g.get("scene", 0)]["nodes"].append(len(self.g["nodes"])-1); self.names.append(name); return len(self.g["nodes"])-1
    def save(self):
        self.f.save(self.work/"body.glb"); steps.save(self.work/"body.vehicle", self.proj)
        if self.lids or (self.work/"lids.json").is_file(): steps.save(self.work/"lids.json", self.lids)

def lit(b):
    ext = b.g.setdefault("extensionsUsed", []); "KHR_materials_emissive_strength" in ext or ext.append("KHR_materials_emissive_strength")
def plain_name(name):
    """without the tag and the words that make a lamp of it"""
    name = TAG.sub("", name); name = re.sub(r" (headlight|taillight|indicator|brakelight|reverse|daytime) \d+", "", name); return re.sub(r" launcher .*$", "", name)
def bare(name): return re.sub(r"^vehicle_[a-z_0-9]+ ?", "", plain_name(name))
def mean_color(b, k):
    """sRGB of a material: its color times the middle of its picture"""
    m = b.g["materials"][k]; w = m.get("pbrMetallicRoughness", {}); c = np.array(w.get("baseColorFactor", [1, 1, 1, 1])[:3], float); c = np.where(c > .0031308, 1.055*np.maximum(c, 1e-9)**(1/2.4)-.055, 12.92*c)*255; tex = w.get("baseColorTexture")
    if tex:
        import io; from PIL import Image
        try:
            v = b.g["bufferViews"][b.g["images"][b.g["textures"][tex["index"]]["source"]]["bufferView"]]; o = v.get("byteOffset", 0)
            c = c/255*np.median(np.asarray(Image.open(io.BytesIO(bytes(b.f.b[o:o+v["byteLength"]]))).convert("RGB").resize((64, 64))).reshape(-1, 3), axis=0)
        except (OSError, KeyError, IndexError, ValueError): pass
    return [int(v) for v in np.clip(c, 0, 255)]

def new_material(b, k, spec, cache):
    """material k changed as spec = (what, value...) says; the same change of the same material is one material"""
    if (k, spec) in cache: return cache[k, spec]
    what = spec[0]; m = copy.deepcopy(b.g["materials"][k]) if k >= 0 else {}; name = m.get("name", ""); pbr = m.setdefault("pbrMetallicRoughness", {}); n = 930+len(cache)
    def unglow():
        m.pop("emissiveFactor", None); m.pop("emissiveTexture", None); (m.get("extensions") or {}).pop("KHR_materials_emissive_strength", None)
    clear = m.get("alphaMode") == "BLEND"
    def shared(name_):                                       # one material of this name for everybody
        have = b.material(name_)
        if have is None: have = b.add(dict(name=name_, doubleSided=True, pbrMetallicRoughness=dict(baseColorFactor=[edits.GRAY]*3+[1.], metallicFactor=0., roughnessFactor=.3)))
        cache[k, spec] = have; return have
    if what == "area": return shared("carpaint zone "+spec[1])
    if what == "paint": return shared("carpaint body launcher")
    if what == "lamp":
        word, tag = spec[1], spec[2]
        if not any(m.get("emissiveFactor", ())): pbr.clear(); pbr.update(baseColorFactor=[*LAMP_LOOK[word], 1.], metallicFactor=0., roughnessFactor=.4); m["emissiveFactor"] = LAMP_LOOK[word]
        if clear: m["alphaMode"] = "OPAQUE"
        m.setdefault("extensions", {}).setdefault("KHR_materials_emissive_strength", {})["emissiveStrength"] = 20; lit(b)
        m["name"] = f"vehicle_lightsemissive {bare(name)} {word} {n} ~{tag}"
    elif what == "dark":                                     # no lamp any more: it looks the same and stays dark
        unglow(); m["name"] = f"vehicle_mesh {bare(name)} off {n}"
    elif what in ("cover", "window"):
        unglow()
        if not clear:
            c = pbr.get("baseColorFactor") or ([1.]*4 if "baseColorTexture" in pbr else [.6, .6, .6, 1.])
            m = dict(alphaMode="BLEND", pbrMetallicRoughness=dict(baseColorFactor=[*c[:3], .25], metallicFactor=0., roughnessFactor=.15, **({"baseColorTexture": pbr["baseColorTexture"]} if "baseColorTexture" in pbr else {}))); name = "vehicle_vehglass"
        m["name"] = f"{plain_name(name) if 'glass' in name else 'vehicle_vehglass'} {n} ~{spec[1]}"
    elif what == "inside":
        unglow()
        if clear: m["alphaMode"] = "OPAQUE"
        c = mean_color(b, k) if k >= 0 else [128]*3; m["name"] = f"{plain_name(name).replace('lightsemissive', 'mesh') or 'vehicle_mesh'} {n} ~{spec[1]}{''.join(f'{v:02x}' for v in c)}"
    elif what == "outside": m["name"] = f"{plain_name(name)} {n}"
    elif what == "color":                                    # the start color, but no longer one the mod shop can change
        m = dict(name=f"{AS_MADE} {n}", doubleSided=True, pbrMetallicRoughness=dict(baseColorTexture=dict(index=b.f.add_picture(edits.picture(spec[1]))), metallicFactor=0., roughnessFactor=.35))
    cache[k, spec] = b.add(m); return cache[k, spec]

def mask(parts_by, key, ids):
    """which of the triangles ids of piece (node, material) are in parts_by = {key: [ranges or None]}"""
    on = np.zeros(len(ids), bool)
    for r in parts_by.get(key, ()):
        if r is None: on[:] = True
        else:
            for a, c in r: on |= (ids >= a) & (ids <= c)
    return on
def indexed(parts):
    out = {}
    for p in parts: out.setdefault((p["node"], p["mat"]), []).append(p.get("tris"))
    return out

class Points:
    """what detect.hinge() asks of a 3D view: the triangles of the picked parts"""
    def __init__(self, t): self.t = t
    def triangles(self, node, mat, ids): return self.t

def kind_of_body(car, doc):
    want = steps.body_of(doc); found = body_found(car, doc); out = {}
    if want["doors"] == "2": out["doors"] = "2"
    if want["rear_doors"] != "auto" and want["rear_doors"] != found["rear_doors"][0]: out["rear_doors"] = want["rear_doors"]
    if want["sunroof"] == "no" and found["sunroof"][0] == "yes": out["sunroof"] = "no"
    if want["roof"] in ("opens", "off"): out["roof"] = want["roof"]
    return out

def lamp_spec(role):
    """(word, tag without the side) of a lamp picked by hand; side letter goes where "?" is"""
    if role.startswith("low_beam"): return "headlight", "f?"
    if role.startswith(("daytime", "light_front")): return "daytime", "f?"
    if role.startswith("indicator_front"): return "indicator", "f?i"
    if role.startswith("indicator_rear"): return "indicator", "r?i"
    if role.startswith(("tail", "light_rear")): return "taillight", "r?"
    if role == "brake_middle": return "brakelight", "rcb"
    if role.startswith("brake"): return "brakelight", "r?b"
    if role == "plate_light": return "headlight", "pl"
    return "reverse", "r?v"

def change_body(car, work, doc, F):
    """colors, parts picked by hand, body type and engine of doc, in the work copy. -> sentences for the player"""
    b = Body(work); g = b.g; f = b.f; s = doc.get("select") or {}; hand = [r for r in s if edits.by_hand(s, r) and r not in FIXED]; kind = kind_of_body(car, doc); engine = doc.get("engine") or {}
    edit = [dict(e) for e in doc.get("edits") or []]
    picked = {r: indexed(s[r].get("parts") or []) for r in hand}; have = {r: indexed(p) for r, p in F["parts"].items()}
    if kind.get("doors") == "2":
        for r in REAR: picked.pop(r, None)
    roof = picked.pop("roof", None)
    if kind.get("roof") == "off" and roof: edit += [dict(node=n, mat=m, tris=t, do="hide") for (n, m), l in roof.items() for t in l]
    if kind.get("roof") in ("opens", "off") and not roof: b.notes.append("Pick the roof on the car first: it was left as it is.")
    if engine.get("mode") in ("hide", "other"):
        gone = picked.get("engine", have.get("engine", {}))
        edit += [dict(node=n, mat=m, tris=t, do="hide") for (n, m), l in gone.items() for t in l]
        edit += [dict(node=e["node"], mat=e["mat"], tris=e.get("tris"), do="hide") for e in engine.get("away", [])]
    want = steps.body_of(doc); found = body_found(car, doc)
    if want["doors"] == "4" and found["doors"][0] == "2" and not any(picked.get(r) for r in REAR): b.notes.append("Pick the rear doors on the car first: they stay closed for now.")
    if want["sunroof"] == "yes" and found["sunroof"][0] == "no" and not picked.get("sunroof"): b.notes.append("Pick the glass roof on the car first: it stays closed for now.")
    pipes = [e for e in edit if e["do"] == "color" and str(e.get("part", "")).startswith("exhaust")]
    if pipes and any(m.get("name", "").startswith("carpaint zone pipe") for m in g["materials"]):      # the mod shop colors the exhaust tips: this is the color they start with
        e = pipes[-1]; kind_ = e["kind"] if e.get("kind") in steps.PIPES.values() else steps.PIPES["black"] if max(e["rgb"]) <= 20 else zones.nearest(e["rgb"])[0]
        t = load(work/"settings.json"); t.setdefault("area_kinds", {})["pipe"] = kind_; steps.save(work/"settings.json", t); edit = [x for x in edit if x not in pipes]
    zone_of = lambda i: n.split()[2] if i is not None and i >= 0 and (n := g["materials"][i].get("name", "")).startswith("carpaint zone ") else None
    count = len(g["materials"]); before = {zone_of(i) for i in range(count)}; starts = {}
    _, where = edits.change(f, edit, None, (), track=True, shared=True)     # where: {id(piece): (node name, material, numbers as in the finished body)}
    same = {}
    for i, m in enumerate(g["materials"]):                  # an edit made a color area or the paint that the car has already: use the car's own
        n = m.get("name", "")
        if n == "vehicle_paint launcher": m["name"] = "carpaint body launcher"
        elif i < count and n.startswith("carpaint zone "): same.setdefault(n, i)
        elif i >= count and n in same:
            for mesh in g["meshes"]:
                for p in mesh["primitives"]:
                    if p.get("material") == i: p["material"] = same[n]
    lists, panes = members(b.moving, b.config); index = {n: i for i, n in enumerate(b.names)}; inside = {r: {index[n] for n in rows if n in index} for r, rows in lists.items()}
    for r, (node, _, pane) in WINDOWS.items():
        if pane: inside[r] = {index[n] for n in panes.get(pane, []) if n in index}
        else: inside.setdefault(window_role(r, lists), set()).update(i for i, x in enumerate(g["nodes"]) if x.get("name") == node)
    inside["steering_wheel"] = {i for i, x in enumerate(g["nodes"]) if edits.WHEEL.search(x.get("name", "")) or x.get("name", "").lower() == "steeringwheel"}
    with_door = {"door_left": inside["window_left"], "door_right": inside["window_right"], "trunk": inside["window_rear"] if b.moving.get("pane_on_trunk") else set()}
    moved_roles = [r for r in picked if r in (*DOORS, *EXTRA, *BUMPERS, *WINDOWS, "steering_wheel")]
    target, fresh = {}, {}
    def node_for(r):
        """the node that gets the triangles which join role r"""
        if r not in target:
            old = sorted(inside.get(r, ())); name = MAIN.get(r) or (WINDOWS[r][0] if r in WINDOWS else r)
            main = next((i for i in old if b.names[i].split("__vf_")[0] == name), old[0] if old else None)
            target[r] = b.node(name if name not in b.names else name+"_hand") if main is None else main
        return target[r]
    def rest(r):
        if r not in fresh: fresh[r] = b.node(f"fixed_{r}")
        return fresh[r]
    order = {id(x): i for i, x in enumerate(g["nodes"])}; places = {order[id(x)]: m for x, m, _ in f.walk()}
    cache, moves, joined = {}, [], {}; start = look(car)
    taken = {m.get("name", "").split()[2] for m in g["materials"] if m.get("name", "").startswith("carpaint zone grille")}
    free = next((f"grille{n}" for n in range(7, 0, -1) if f"grille{n}" not in taken), "grille7")
    row = next((c for c in (l.split("|") for l in steps.lines()) if c[0] == "color" and c[1] == steps.model_hash(doc["model"])), None)
    car_rgb = tuple(dict(zones.paints()).get(row[2], (13, 13, 13)) if row else (13, 13, 13))
    for x, m, _ in list(f.walk()):
        if "mesh" not in x: continue
        i = order[id(x)]; mesh = g["meshes"][x["mesh"]]; out = []
        for p in mesh["primitives"]:
            if id(p) not in where: out.append(p); continue
            node, mat0, ids = where[id(p)]; key = node, mat0; mat = p.get("material", -1); n = len(ids)
            sel = {r: mask(picked[r], key, ids) for r in picked}; was = {r: mask(have.get(r, {}), key, ids) for r in picked}
            what = [None]*n; dest = np.full(n, -1); mid = None
            def put(on, spec):
                for k in np.flatnonzero(on): what[k] = spec
            name = g["materials"][mat].get("name", "") if mat >= 0 else ""
            if name.startswith("vehicle_lightsemissive launcher "):      # "Make it glow": front parts as daytime lamps, rear ones as tail lamps
                mid = f.points(p, m)[f.acc(p["indices"]).reshape(-1, 3)].mean(1); word, end = ("taillight", "r") if "taillight" in name else ("daytime", "f")
                for s_, side in (("l", mid[:, 0] < 0), ("r", mid[:, 0] >= 0)): put(side, ("lamp", word, end+s_))
            for r in picked:
                on, off = sel[r] & ~was[r], was[r] & ~sel[r]
                for q in picked:                              # what is picked for another part of the same sort keeps that
                    if q != r and ((r in LAMPS and q in LAMPS) or ((r in AREAS or r == "color_paint") and (q in AREAS or q == "color_paint"))): off = off & ~sel[q]
                if not (on.any() or off.any()): continue
                if r in LAMPS:
                    put(off, ("dark",))
                    if on.any():
                        if mid is None: mid = f.points(p, m)[f.acc(p["indices"]).reshape(-1, 3)].mean(1)
                        word, tag = lamp_spec(r)
                        for s_, side in (("l", mid[:, 0] < 0), ("r", mid[:, 0] >= 0)): put(on & side, ("lamp", word, tag.replace("?", s_)))
                elif r in COVERS: put(off, ("outside",)); put(on, ("cover", COVERS[r]))
                elif r in WINDOWS: put(on, ("window", WINDOWS[r][1]))
                elif r in INSIDE: put(off, ("outside",)); put(on, ("inside", INSIDE[r]))
                elif r in AREAS or r.startswith("exhaust"):
                    put(off, ("color", tuple(int(round(v*255)) for v in start.get(mat0, (.05, .05, .05)))))
                    put(on, ("area", "pipe" if r.startswith("exhaust") else free if r == "color_grille" else AREAS[r]))
                elif r == "color_paint": put(off, ("color", car_rgb)); put(on, ("paint",))
            for k_, r in enumerate(moved_roles):              # where a triangle now hangs
                if i in inside.get(r, ()): dest[~sel[r] & (dest == -1)] = -2-k_
                elif i not in with_door.get(r, ()) and sel[r].any():
                    on = sel[r] if r in WINDOWS else sel[r] & (dest < 0)
                    dest[on] = node_for(r)
                if sel[r].any(): joined.setdefault(r, []).append((p, sel[r], m))
            if all(w is None for w in what) and (dest == -1).all(): out.append(p); continue
            faces = f.acc(p["indices"]).reshape(-1, 3); groups = {}
            for k in range(n): groups.setdefault((what[k], int(dest[k])), []).append(k)
            for (spec, d), tris in groups.items():
                q = copy.deepcopy(p)
                if len(groups) > 1: q["indices"] = f.add_index(faces[tris])
                if spec is not None: q["material"] = new_material(b, mat, spec, cache)
                z = zone_of(q.get("material"))
                if z and z not in before and z not in starts: starts[z] = zones.nearest(mean_color(b, mat0) if mat0 >= 0 else [13]*3)[0]      # a color area the car did not have: it starts with the part's own color
                if d == -1 or d == i: out.append(q)
                else: moves.append((q, m, rest(moved_roles[-d-2]) if d < -1 else d))
        mesh["primitives"] = out
    for q, m, to in moves:
        x = g["nodes"][to]; M = places.get(to, np.eye(4))
        if not np.array_equal(M, m): q = edits.moved(f, q, np.linalg.inv(M)@m)
        if "mesh" not in x: g["meshes"].append(dict(primitives=[])); x["mesh"] = len(g["meshes"])-1
        g["meshes"][x["mesh"]]["primitives"].append(q)
    away = set(doc.get("exclude") or ())-set(F["exclude"])                 # parts the player left out
    for x in g["nodes"]:
        if "mesh" in x and (not g["meshes"][x["mesh"]]["primitives"] or x.get("name") in away): x.pop("mesh")
    if engine.get("mode") == "other" and engine.get("id"): edits.add_engine(f, engine)
    if starts:
        t = load(work/"settings.json"); t["area_kinds"] = {**starts, **t.get("area_kinds", {})}; steps.save(work/"settings.json", t)
    change_moving(b, F, picked, moved_roles, target, joined, kind, roof)
    joints(car, b, picked)
    b.save(); return b.notes

def change_moving(b, F, picked, moved_roles, target, joined, kind, roof):
    """body.vehicle and lids.json: which nodes each door, bumper and window has now, hinges, and what the body type asks for"""
    g = b.g; moving = b.moving; config = b.config; panels = config.setdefault("panels", {}); extra = moving.get("extra", {}); turn = turn_of(g, config)
    def lists_of(r):
        if r in DOORS: return [k["node"] for k in panels.get(r, [])]
        if r in BUMPERS: return list(moving.get("loose", {}).get(r, []))
        if r in WINDOWS: return list(moving.get("panes", {}).get(WINDOWS[r][2], [])) if WINDOWS[r][2] else []
        return list(extra.get(r, {}).get("nodes", []))
    def set_list(r, rows):
        if r in DOORS:
            if rows: panels[r] = [{"node": n} for n in rows]
            else: panels.pop(r, None); moving.get("hinges", {}).pop(r, None)
        elif r in BUMPERS:
            if rows: moving.setdefault("loose", {})[r] = rows
            else: moving.get("loose", {}).pop(r, None)
        elif r in WINDOWS:
            if WINDOWS[r][2] and rows: moving.setdefault("panes", {})[WINDOWS[r][2]] = rows
            elif WINDOWS[r][2]: moving.get("panes", {}).pop(WINDOWS[r][2], None)
        elif r in extra:
            if rows: extra[r]["nodes"] = rows
            else: drop(r)
    def drop(r):
        extra.pop(r, None); b.lids[:] = [x for x in b.lids if x["role"] != r]
    for r in moved_roles:
        if r == "steering_wheel": continue
        rows = lists_of(r); new = r in target and b.names[target[r]] not in rows
        if not picked[r]: set_list(r, []); continue          # picked nothing: it stays closed
        if new: rows.append(b.names[target[r]])
        if r in WINDOWS:
            if WINDOWS[r][2]: set_list(r, rows)
            elif new:                                        # a window of a rear door moves with that door
                door = "door_left_rear" if "left" in r else "door_right_rear"
                if door in extra: extra[door]["nodes"] = [*extra[door]["nodes"], b.names[target[r]]]
            continue
        old = indexed(F["parts"].get(r, [])); shared = size = 0
        for key, ranges in picked[r].items():
            for t in ranges:
                n = F["total"].get(key, 0) if t is None else sum(c-a+1 for a, c in t); size += n; shared += n if key in old else 0
        if (r in EXTRA and r not in extra) or (r in DOORS and r not in panels) or (r not in BUMPERS and shared < .5*size):      # new, or a different part: its own hinge
            hinge(b, r, joined.get(r, []), turn)
        if r in DOORS or r in BUMPERS or r in extra: set_list(r, rows)
    have = {b.names[i] for i, x in enumerate(g["nodes"]) if "mesh" in x}      # a node that lost all its triangles (removed, hidden) can't be named any more
    for r in (*DOORS, *BUMPERS, *EXTRA, *PANED):
        rows = lists_of(r)
        if rows and any(n not in have for n in rows): set_list(r, [n for n in rows if n in have])
    if kind.get("doors") == "2": drop(REAR[0]); drop(REAR[1])
    if kind.get("sunroof") == "no" or kind.get("roof") == "off": drop("sunroof")
    if kind.get("roof") == "opens" and roof:
        drop("sunroof"); order = {id(x): i for i, x in enumerate(g["nodes"])}; to = b.node("roof_user"); prims, rows = [], []
        num = edits.numbers(b.f)
        for x, m, _ in list(b.f.walk()):
            if "mesh" not in x or order.get(id(x)) is None: continue
            out = []
            for p in g["meshes"][x["mesh"]]["primitives"]:
                k = x.get("name"), p.get("material", -1); on = mask(roof, k, num[id(p)]) if id(p) in num else np.zeros(0, bool)
                if not on.any(): out.append(p); continue
                faces = b.f.acc(p["indices"]).reshape(-1, 3); q = copy.deepcopy(p); q["indices"] = b.f.add_index(faces[on]); prims.append(q if np.array_equal(m, np.eye(4)) else edits.moved(b.f, q, m)); rows.append((p, on, m))
                if not on.all(): q = copy.deepcopy(p); q["indices"] = b.f.add_index(faces[~on]); out.append(q)
            g["meshes"][x["mesh"]]["primitives"] = out
            if not out: x.pop("mesh")
        if prims:
            g["meshes"].append(dict(primitives=prims)); g["nodes"][to]["mesh"] = len(g["meshes"])-1; extra["roof"] = dict(nodes=["roof_user"], joint=JOINT["roof"]); hinge(b, "roof", rows, turn)
        else: b.notes.append("The picked roof is not on the car any more.")
    if kind.get("rear_doors"):
        backwards = kind["rear_doors"] == "back"
        for entry in b.lids:
            if entry["role"] not in REAR or entry["role"] not in extra: continue
            t = door_points(b, extra[entry["role"]]["nodes"]); left = entry["role"] == "door_left_rear"
            if not len(t): continue
            y = t[:, 1].min()+.085 if backwards else t[:, 1].max()-.085; near = t[np.abs(t[:, 1]-y) < .2]
            entry["hinge"] = extra[entry["role"]]["hinge"] = [round(float((-1 if left else 1)*(np.abs((near if len(near) else t)[:, 0]).max()-.06)), 4), round(float(y), 4), entry["hinge"][2]]
            entry["angle"] = extra[entry["role"]]["angle"] = (65. if left else -65.) if backwards else (-65. if left else 65.)
    if extra: moving["extra"] = extra
    else: moving.pop("extra", None)

def door_points(b, rows):
    """points of these nodes in the game's axes"""
    g = b.g; order = {id(x): i for i, x in enumerate(g["nodes"])}; out = [np.zeros((0, 3))]; inv = np.linalg.inv(turn_of(g, b.config))
    for x, m, _ in b.f.walk():
        if b.names[order[id(x)]] in rows and "mesh" in x:
            for p in g["meshes"][x["mesh"]]["primitives"]:
                v = b.f.points(p, m)[np.unique(b.f.acc(p["indices"]))]; u = np.c_[v, np.ones(len(v))]@inv.T; out.append(np.c_[u[:, 0], -u[:, 2], u[:, 1]])
    return np.concatenate(out)

def hinge(b, r, rows, turn):
    """a door or lid that is new on this car (or a different part now): where it turns, by the rule of the added cars (detect.hinge). rows: [(piece, which of its triangles, place)]"""
    import detect
    t = []
    for p, on, m in rows:
        faces = b.f.acc(p["indices"]).reshape(-1, 3); t.append(b.f.points(p, m)[faces[on] if len(faces) == len(on) else faces])
    if not t: return
    h = detect.hinge(r, [dict(node="", mat=0, tris=None)], Points(np.concatenate(t))); at = to_game(turn, h["hinge"])
    if r in DOORS: b.moving.setdefault("hinges", {})[r] = at; return
    x = dict(hinge=at, axis=to_game(turn, h["axis"], False), angle=float(h["angle"]), slide=to_game(turn, h["slide"] or [0., 0., 0.], False))
    extra = b.moving.setdefault("extra", {}); extra.setdefault(r, dict(nodes=[], joint=JOINT[r])).update(x)
    ref = steps.donor()[4]; bone = next(q["index"] for q in ref["drawable"]["skeleton"] if q["name"] == extra[r]["joint"])
    b.lids[:] = [q for q in b.lids if q["role"] != r and not (r in ("sunroof", "roof") and q["role"] in ("sunroof", "roof"))]+[dict(role=r, bone=bone, **x)]

def joints(car, b, picked):
    """where a hand opens a door and where the smoke comes out, for parts picked by hand"""
    turn = turn_of(b.g, b.config); have = b.config.setdefault("joints", {})
    for r, name in (("handle_left", "handle_dside_f"), ("handle_right", "handle_pside_f"), ("exhaust_left", "exhaust"), ("exhaust_right", "exhaust_2")):
        if r not in picked: continue
        t = steps.corners(edits.Glb(body_of(car)), [dict(node=n, mat=m, tris=x) for (n, m), l in picked[r].items() for x in l])
        left = r.endswith("left"); pipe = r.startswith("exhaust")
        if pipe:
            for n in [n for n in have if re.fullmatch(r"exhaust(_\d+)?", n) and (have[n][0] < 0) == left]: del have[n]
        if len(t) < 4:
            if not pipe: have.pop(name, None)
            continue
        q = t.mean(1); a, c = np.percentile(q, 2, 0), np.percentile(q, 98, 0); at = (a+c)/2
        if pipe: at[2] = float(t[..., 2].max())-.06; name = next(n for n in ("exhaust", *(f"exhaust_{k}" for k in range(2, 17))) if n not in have)
        have[name] = to_game(turn, at)

# ---------- pictures, wheels ----------
def add_pictures(car, work, layers, say):
    """liveries and logos into the work copy; the choices of the shop that the finished car has already (its own logos) stay"""
    import liveries, pieces
    shutil.copyfile(car/"liveries.json", work/"liveries.json")
    if (car/"livery").is_dir(): shutil.copytree(car/"livery", work/"livery", dirs_exist_ok=True)
    designs = load(work/"pieces.json", []); g, bin_ = pieces.read_glb(work/"body.glb"); note = g["asset"].get("extras", {}).get("pieces")
    if designs:
        base = lambda n: re.sub(r"( piece \d+)+$", "", n)
        for mesh in g["meshes"]:
            for p in mesh["primitives"]:
                if "material" not in p: continue
                n = base(g["materials"][p["material"]].get("name", "")); of = [k for k, d in enumerate(designs) if n in {base(x) for x in d["materials"]}]
                if of: p.setdefault("extras", {})["design"] = of[0]
    if note:                                                  # the copies that tag() made become their originals again; the unused ones lose their names
        for mesh in g["meshes"]:
            for p in mesh["primitives"]:
                k = p.get("material", -1)-note["count"]
                if 0 <= k < len(note["copies"]): p["material"] = note["copies"][k]
        for k in range(len(note["copies"])): g["materials"][note["count"]+k]["name"] = f"unused {k}"
        g["asset"]["extras"].pop("pieces")
    pieces.write_glb(work/"body.glb", g, bin_)
    say("Cutting the liveries"); done = liveries.apply(work)
    if designs:
        g, bin_ = pieces.read_glb(work/"body.glb"); mine = [dict(name=d["name"], kind=d["kind"], prims=set()) for d in designs]; marks = set()
        for i, mesh in enumerate(g["meshes"]):
            for k, p in enumerate(mesh["primitives"]):
                if (p.get("extras") or {}).get("design") is not None: mine[p["extras"]["design"]]["prims"].add((i, k))
                if (p.get("extras") or {}).get(pieces.MARK) is not None: marks.add(p["extras"][pieces.MARK])
        new = []
        for x in pieces.designs(layers):
            found = sorted(m for m in marks for i in x["ids"] if m == i or re.fullmatch(re.escape(i)+r"_\d", m))
            if found: new.append(dict(name=x["name"], kind=x["kind"], layers=found))
        pieces.tag(work, [*new, *[d for d in mine if d["prims"]]])
    else: pieces.split_up(work, layers)
    s = load(work/"settings.json"); s["area_kinds"] = {**{n: k for n, k in s.get("area_kinds", {}).items() if not n.startswith("livery_")}, **{n: zones.nearest(c)[0] for n, c in areas.own_colors(work, layers).items()}}; steps.save(work/"settings.json", s)
    return done

def cut_folder(car, model=None):
    """the finished cut of this car's own rims (rims.npz, rims.json), made when the car was built by hand; None = not there"""
    base = steps.ROOT/"tools/scratch-rims/cut"
    for name in (Path(car).name, (model or load(Path(car)/"settings.json", {}).get("model", "")).removeprefix("rcb_").replace("_", "-")):
        if name and (base/name/"rims.npz").is_file() and (base/name/"rims.json").is_file(): return base/name
    return None

def change_wheels(car, work, doc, mine, m):
    """offset of the axles; rims of the model on or off; rims of another size when the wheels got another size. -> sentences"""
    s = load(work/"settings.json"); p = load(work/"body.vehicle"); config = p["config"]; now, was = mine.get("fit") or m["fit"], m["fit"]; notes = []; touched = False
    if (now["out_front"], now["out_rear"]) != (was["out_front"], was["out_rear"]):
        config["axle_out"] = [now["out_front"], now["out_rear"]]; s.setdefault("config", {})["axle_out"] = list(config["axle_out"]); touched = True
    if config.get("rims") and not doc.get("own_rims", True):
        config.pop("rims"); s.pop("rim_item", None); (work/"rims-game.npz").unlink(missing_ok=True); touched = True
    elif config.get("rims") and (fit.items(now) != fit.items(was) or "rims" in mine):
        cut = cut_folder(car, doc["model"])
        if cut is None: notes.append("The rims of this car keep their size: the rim files of this car are missing.")
        else:
            sys.path.append(str(steps.RIM_TOOLS)); import rimfit, rimhub
            spec = load(cut/"rims.json"); items = [doc.get("rims") or "1793424d", *fit.items(now)]; size = rimfit.fit(spec["corners"], rimfit.game_tires(items))
            g = edits.Glb(work/"body.glb").g; first = min(i for i, x in enumerate(g["materials"]) if x.get("name", "").startswith(("carpaint zone rim", "vehicle_mesh rim ")))
            with np.load(cut/"rims.npz", allow_pickle=False) as z:
                placed, _ = rimhub.place(z, size); out = {}
                for (c, l), (P, N) in placed.items():
                    k = f"{c}_{l}_"; out |= {k+"points": P.astype("f4"), k+"normals": N.astype("f4"), k+"uvs": z[k+"uvs"], k+"triangles": z[k+"triangles"], k+"material": z[k+"material"].astype("i4")+first}
            np.savez(work/"rims-game.npz", **out); config["rims"]["sha256"] = hashlib.sha256((work/"rims-game.npz").read_bytes()).hexdigest(); s["rim_item"] = size["item"]; touched = True
    if touched: steps.save(work/"settings.json", s); steps.save(work/"body.vehicle", p)
    return notes

# ---------- build, install ----------
def prepare(car, doc, say=print):
    """the finished car, copied, with the player's choices -> (work folder, sentences). Without choices the copy is the finished car"""
    car = Path(car); work = car/WORK; shutil.rmtree(work, ignore_errors=True); work.mkdir(); notes = []; m = made(car, doc["model"]); mine = chosen(car, doc); F = facts(car)
    say("Cutting out the body"); shutil.copyfile(body_of(car), work/"body.glb")
    for n in COPIED:
        if (car/n).is_file(): shutil.copyfile(car/n, work/n)
    added = buildhooks.run("more_edits", doc, car, doc, say)          # part colors
    if added: doc = dict(doc, edits=[*(doc.get("edits") or []), *added])
    if added or any(k in mine for k in ("edits", "exclude", "select", "body", "engine")): notes += change_body(car, work, doc, F)
    layers = load(car/"liveries.json", [])
    if not m["pictures"]: import originalpaint; layers = [l for l in layers if originalpaint.is_original(l)]      # a Trackhawk takes no own pictures, but its file's painting
    if layers:
        done = add_pictures(car, work, layers, say); notes += done.get("notes", []) if isinstance(done, dict) else []
    if any(k in mine for k in ("fit", "rims", "own_rims")): notes += change_wheels(car, work, doc, mine, m)
    if any(k in mine for k in ("name", "maker", "year")): rename(work, doc)
    notes += buildhooks.run("body", doc, work, doc, say)
    return work, notes

def rename(work, doc):
    """name, maker and year in the two files of the copy that hold them; who made the car stays as it was"""
    s = load(work/"settings.json"); s.update(name=doc["name"], manufacturer=doc["maker"] or "Car", year=doc["year"] or "2020"); steps.save(work/"settings.json", s)
    f = work/"body.vehicle"; p = load(f); p.update(name=s["name"], modelName=s["name"], manufacturer=s["manufacturer"], modelYear=s["year"]); steps.save(f, p)

def choices_of(car, doc):
    """changes as soon as the player's choices or the files of the car change, not with a newer launcher or builder: for the line "Build it again\""""
    car = Path(car); mine = {k: v for k, v in chosen(car, doc).items() if k not in ("seen", "look")}; h = hashlib.sha256(json.dumps(mine, sort_keys=True).encode())
    for f in (body_of(car), *(car/n for n in COPIED), car/"liveries.json", *sorted((car/"livery").rglob("*"))):
        if f.is_file(): h.update(f"{f.name} {f.stat().st_size} ".encode()); h.update(f.read_bytes() if f.stat().st_size < 9 << 20 else str(f.stat().st_mtime_ns).encode())
    return h.hexdigest()

def state_of(car, doc):
    """changes as soon as anything that goes into the build of this car changes"""
    car = Path(car); mine = {k: v for k, v in chosen(car, doc).items() if k not in ("seen", "look")}; code = Path(__file__).parent
    h = hashlib.sha256(json.dumps(mine, sort_keys=True).encode())
    files = [body_of(car), *(car/n for n in COPIED), car/"liveries.json", *sorted((car/"livery").rglob("*")),
             *(code/n for n in ("handcar.py", "edits.py", "pieces.py", "liveries.py", "glb.py")), *(code/f"{n}.py" for n, k in buildhooks.HOOKS if mine.get(k)), steps.FORGE_RUN,
             *sorted(f for k in ("compiler", "research", "studio") for f in (steps.FORGE/k).glob("*") if f.suffix in (".py", ".dll"))]
    for f in files:
        if f.is_file(): h.update(f"{f.name} {f.stat().st_size} ".encode()); h.update(f.read_bytes() if f.stat().st_size < 9 << 20 else str(f.stat().st_mtime_ns).encode())
    return h.hexdigest()

def state(car, doc, inside=True):
    """the line of the car in the list: "Not in the game", "In the game", "Build it again\""""
    if not inside: return "Not in the game"
    if doc.get("built_of"): return "In the game" if doc["built_of"] == choices_of(car, doc) else "Build it again"
    built = doc.get("built_from")      # built by an older launcher
    if built: return "In the game" if built == state_of(car, doc) else "Build it again"
    changed = {k for k in chosen(car, doc) if k not in ("seen", "look")}
    return "Build it again" if changed else "In the game"

def lines_of(car, doc, work, keep):
    """the game's list with the lines of this car renewed; keep = the list as it is"""
    car = Path(car); h = steps.model_hash(doc["model"]); base = next((a for a, b in steps.WINGS.items() if b == h), h); m = made(car, doc["model"]); mine = chosen(car, doc)
    look_ = steps.run("matroles.py", doc["package"], work/"body.glb", log=f"mr-{car.name}.log").splitlines()
    new = steps.rim_lines(work, doc["model"], doc["package"]) + [l for l in look_ if l.startswith(("look|", "inside|", "pane|", "laser|"))]
    words = {"look", "inside", "pane", "piece", "laser", "rim"}
    if (work/"lids.json").is_file(): new += steps.lid_lines(work, doc["model"]); words |= {"lid", "doors"}
    import pieces; ps = load(work/"pieces.json", []); new += pieces.plugin_lines(h, pieces.numbers(Path(doc["package"]).parent, ps)) if ps else []
    if "color" in mine: words.add("color"); new += [f"color|{h}|{mine['color']['item']}"] if (mine.get("color") or {}).get("item") else []
    rows = [l for l in keep if not (l.split("|")[0] in words and l.split("|")[1:2] == [h])]+new
    rows = steps.with_hooked(rows, work, doc, h)
    for i, l in enumerate(rows):
        if l.startswith(f"body|{base}|"):
            c = l.split("|")
            c[4] = f"{(0 if base == h else int(c[4], 16)) | zones.bits(work/'body.glb'):x}"
            if "fit" in mine or "rims" in mine: c[3] = ",".join([doc.get("rims") or m["rims"] or "1793424d", *fit.items(doc["fit"])])
            if "name" in mine or "maker" in mine: title = " ".join(x for x in (doc["maker"], doc["name"]) if x); c[5] = steps.clean(title); c[6] = f"{steps.clean(title)} on the game's wheels."
            rows[i] = "|".join(c)
    return rows

# ---------- the four Trackhawks ----------
def twins(car):
    """the other ready-made cars with the same shape"""
    car = Path(car)
    if not is_hawk(load(car/"settings.json", {}).get("model", "")): return []
    return [d for d in sorted(car.parent.iterdir()) if d != car and d.is_dir() and not (d/"launcher.json").is_file() and is_hawk(load(d/"settings.json", {}).get("model", "")) and body_of(d).is_file()]

def middles(car):
    """{(node, material): middle of each triangle} of the finished body, numbered as the parts are"""
    f = edits.Glb(body_of(car)); num = edits.numbers(f); out = {}
    for x, m, _ in f.walk():
        for p in f.g["meshes"][x["mesh"]]["primitives"] if "mesh" in x else ():
            if id(p) in num: out.setdefault((x.get("name"), p.get("material", -1)), []).append(f.points(p, m)[f.acc(p["indices"]).reshape(-1, 3)].mean(1))
    return {k: np.concatenate(v) for k, v in out.items()}

def give(car, doc, others):
    """this car's choices for the other cars of the same shape: parts are found again by where they are. -> {folder name: triangles not found there}"""
    src = middles(car); key = lambda t: [tuple(v) for v in np.round(t*1000).astype(int).tolist()]; out = {}; mine = chosen(car, doc)
    for other in others:
        o = open_car(other, load(Path(other)/"settings.json")["model"]); own = made(other, o["model"])
        there, total = {}, {}
        for (node, mat), t in middles(other).items():
            total[node, mat] = len(t)
            for i, k in enumerate(key(t)): there.setdefault(k, []).append((node, mat, i))
        lost = 0
        def carry(part):
            nonlocal lost
            t = src.get((part["node"], part["mat"]))
            if t is None: return []
            ids = np.arange(len(t)) if part.get("tris") is None else np.concatenate([np.arange(a, b+1) for a, b in part["tris"]]) if part["tris"] else np.arange(0)
            rows, used = [], set()
            for k in key(t[ids]):
                got = there.get(k)
                if not got: lost += 1; continue
                free = [x for x in got if x not in used] or got      # two faces back to back have the same middle: each gets its own
                best = next((x for x in free if x[0] == part["node"]), free[0]); used.add(best); rows.append((best[0], best[1], np.array([best[2]])))
            return steps.listed(rows, total)
        for k in CHOICES:
            if k in ("name", "maker", "year", "seen", "edits", "select", "exclude", "color"): continue
            if k in mine: o[k] = copy.deepcopy(doc[k])
            elif k in own: o[k] = own[k]
            else: o.pop(k, None)
        o["exclude"] = sorted({*own["exclude"], *(set(doc.get("exclude") or ())-set(facts(car)["exclude"]))})
        o["edits"] = [dict(e, **p) for e in doc.get("edits") or [] for p in carry(e)]
        o["select"] = {r: dict(v, parts=[q for p in v.get("parts", []) for q in carry(p)]) for r, v in (doc.get("select") or {}).items() if not v.get("auto", True)}
        save(other, o); out[Path(other).name] = lost
    return out
