"""share.py: one finished car with all choices in ONE file (ENDING), for another PC. No window code here.
export(car, doc, target) writes it, about(car, doc) says what to ask before, look(file) reads its label, take(file) makes a car of it.
The file is a zip: manifest.json, vehicle.glb, import.vehicle, settings.json, launcher.json, liveries.json, thumb.png, livery/p<n>.png and p<n>_areas.png.
It comes from strangers: it is only read as data. Nothing is unpacked by its own names, only known keys are taken over, and everything that
is refused is a steps.Problem. The same checks run when a file is made, so nothing that is not on these lists (paths, builds, times) can get in."""
import datetime, hashlib, io, json, math, os, re, shutil, stat, struct, tempfile, zipfile, zlib
from pathlib import Path
import numpy as np
from PIL import Image
import steps, carparts, edits, extras, fit, gamecars, liveries, startlook

FORMAT, VERSION, ENDING = "gta6-car", 1, ".gta6car"
MB = 1 << 20
MOST_FILE, MOST_TOTAL, MOST_FILES, MOST_DIR = 400*MB, 500*MB, 210, 128 << 10      # the whole file, unpacked, files, the zip's list of files
NAMES = re.compile(r"manifest\.json|vehicle\.glb|import\.vehicle|settings\.json|launcher\.json|liveries\.json|thumb\.png|livery/p[0-9]{1,3}(_areas)?\.png")
def limit(name): return 300*MB if name == "vehicle.glb" else 40*MB if name.endswith(".png") else 64 << 10 if name == "manifest.json" else 8*MB
PIXELS, THUMB_PIXELS = 40_000_000, 16_000_000
BAD, NOT_OURS = "This car file is damaged or was changed by hand, so it can't be used.", "This is not a car file of THRAGG's Car Import Garage."
BROKEN = (ValueError, KeyError, TypeError, IndexError, AttributeError, OverflowError, ZeroDivisionError, RecursionError, EOFError, NotImplementedError, struct.error, zlib.error, zipfile.BadZipFile, zipfile.LargeZipFile, Image.DecompressionBombError)
PATHLIKE = re.compile(r"(?<![A-Za-z])[A-Za-z]:[\\/]|[\\/]Users[\\/]|\\\\", re.I)

# ---------- small checks ----------
def need(ok, say=BAD):
    if not ok: raise steps.Problem(say)
def num(x, low=-1e6, high=1e6):
    need(type(x) in (int, float) and math.isfinite(x) and low <= x <= high); return x
def whole(x, low=0, high=2**31): need(type(x) is int); return num(x, low, high)
def flag(x): need(type(x) is bool); return x
def arr(x, most=100_000): need(isinstance(x, list) and len(x) <= most); return x
def obj(x): need(isinstance(x, dict)); return x
def vec(x, n, size=1e4): need(len(arr(x, n)) == n); return [num(v, -size, size) for v in x]
def token(x, pattern=r"[A-Za-z0-9_]{1,64}"): need(isinstance(x, str) and re.fullmatch(pattern, x)); return x
def words(x, most=60):
    """a text that people read: one line, no | (the game's list), no < > (the window would take it for markup), no leading -"""
    if x is None: return ""
    need(isinstance(x, (str, int)) and not isinstance(x, bool)); x = "".join(c if c.isprintable() else " " for c in str(x)[:4*most] if c not in "<>")
    return " ".join(x.replace("|", " ").split())[:most].strip().lstrip("- ")
def name_in_file(x):
    """the name of a part or material: taken as it is, so it must be harmless as it is"""
    need(isinstance(x, str) and len(x) <= 200 and "|" not in x and all(c >= " " for c in x)); return x
def private(text):
    user = os.environ.get("USERNAME") or ""
    return bool(PATHLIKE.search(text) or re.search(r"https?:|discord|t\.me/", text, re.I) or steps.ROOT.name.lower() in text.lower() or len(user) > 2 and user.lower() in text.lower())

def parse(data, most=8*MB, depth=32):
    """JSON with a size limit, a depth limit and no NaN"""
    def no(_): raise ValueError("not a number")
    need(len(data) <= most); x = json.loads(data.decode("utf-8-sig"), parse_constant=no); todo = [(x, 1)]
    while todo:
        v, d = todo.pop(); need(d <= depth)
        if isinstance(v, float): need(math.isfinite(v))
        elif isinstance(v, (dict, list)): todo += [(w, d+1) for w in (v.values() if isinstance(v, dict) else v)]
    return x
def dump(x): return json.dumps(x, indent=1, ensure_ascii=False, allow_nan=False).encode("utf-8")

# ---------- pictures ----------
def picture(data, areas=False, strict=True, pixels=PIXELS):
    """the picture anew as a clean PNG: no camera data, no comments. strict = a file from outside: only PNG, and not too big"""
    try:
        with Image.open(io.BytesIO(data), formats=["PNG"] if strict else None) as im:
            big = im.width*im.height > pixels; need(im.width > 0 and im.height > 0 and not (big and (strict or areas)), "A picture in this car is too big.")
            im.load(); out = im.convert("L" if areas else "RGBA")
    except (OSError, SyntaxError): raise steps.Problem("A picture in this car can't be read.")
    if big: k = math.sqrt(pixels/(out.width*out.height)); out = out.resize((max(1, int(out.width*k)), max(1, int(out.height*k))), Image.LANCZOS)
    o = io.BytesIO(); out.save(o, "PNG"); return o.getvalue()

# ---------- vehicle.glb ----------
KEPT = ("scene", "scenes", "nodes", "meshes", "accessors", "bufferViews", "materials", "images", "textures", "samplers", "extensionsUsed", "buffers")
SIZE = {5121: 1, 5123: 2, 5125: 4, 5126: 4}; WIDE = dict(SCALAR=1, VEC2=2, VEC3=3, VEC4=4, MAT4=16)
def car_model(data):
    """vehicle.glb checked through and through -> (its bytes with only what belongs in it, names of its parts, its JSON)"""
    need(len(data) >= 28); magic, ver, total, n, kind = struct.unpack_from("<4sIIII", data)
    need(magic == b"glTF" and ver == 2 and total == len(data) and kind == 0x4E4F534A and n <= 16*MB and 28+n <= len(data))
    m, tag = struct.unpack_from("<II", data, 20+n); need(tag == 0x4E4942 and 28+n+m == len(data)); blob = memoryview(data)[28+n:]
    raw = parse(data[20:20+n], 16*MB); todo = [obj(raw)]
    while todo:                                              # no link to anything outside the file, anywhere
        v = todo.pop()
        if isinstance(v, dict): need("uri" not in v); todo += v.values()
        elif isinstance(v, list): todo += v
    g = {k: raw[k] for k in KEPT if k in raw}; g["asset"] = dict(version="2.0", generator="Car Launcher")
    x = raw.get("extras") if isinstance(raw.get("extras"), dict) else {}; car = x.get("vehicle") if isinstance(x.get("vehicle"), dict) else {}
    plain = lambda t: t if isinstance(t, str) and re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", t) else ""
    g["extras"] = dict(sourceModel=plain(x.get("sourceModel")), sourceLightingVersion=x.get("sourceLightingVersion") if type(x.get("sourceLightingVersion")) is int else 1,
        missingTextures=[t for t in map(plain, arr(x.get("missingTextures", []), 2000)) if t], vehicle={k: plain(car[k]) for k in ("type", "vehicleClass") if k in car})
    buffers, views, acc = arr(g["buffers"], 1), arr(g["bufferViews"]), arr(g["accessors"]); need(len(buffers) == 1); used = whole(obj(buffers[0])["byteLength"], 0, len(blob)); g["buffers"] = [dict(byteLength=used)]
    for v in views:
        need(whole(obj(v)["buffer"]) == 0 and whole(v.get("byteOffset", 0))+whole(v["byteLength"]) <= used)
        if "byteStride" in v: whole(v["byteStride"], 4, 252)
    elements = 0
    for a in acc:
        obj(a); need("sparse" not in a); v = views[whole(a["bufferView"], 0, len(views)-1)]; step = SIZE[a["componentType"]]*WIDE[a["type"]]; count = whole(a["count"], 1, 20_000_000); elements += count
        stride = v.get("byteStride") or step; need(stride >= step and whole(a.get("byteOffset", 0))+stride*(count-1)+step <= v["byteLength"])
    need(elements <= 60_000_000, "The 3D model in this car is too big.")
    def numbers(i):
        a = acc[i]; v = views[a["bufferView"]]; t = np.dtype({5121: "u1", 5123: "<u2", 5125: "<u4", 5126: "<f4"}[a["componentType"]]); w = WIDE[a["type"]]
        return np.ndarray((a["count"], w), t, blob, v.get("byteOffset", 0)+a.get("byteOffset", 0), (v.get("byteStride") or t.itemsize*w, t.itemsize))
    images, textures, materials = arr(g.get("images", []), 2000), arr(g.get("textures", []), 4000), arr(g.get("materials", []), 4000); seen = 0
    for im in images:
        v = views[whole(obj(im)["bufferView"], 0, len(views)-1)]; need(im.get("mimeType") in ("image/png", "image/jpeg")); at = v.get("byteOffset", 0)
        try:
            with Image.open(io.BytesIO(blob[at:at+v["byteLength"]]), formats=["PNG", "JPEG"]) as p:
                seen += p.width*p.height; need(p.width <= 8192 and p.height <= 8192 and seen <= 600_000_000, "A picture in this car is too big.")
        except (OSError, SyntaxError): raise steps.Problem("A picture in this car can't be read.")
    if "images" in g: g["images"] = [dict(bufferView=im["bufferView"], mimeType=im["mimeType"]) for im in images]
    for t in textures: need(images); whole(obj(t).get("source", 0), 0, len(images)-1)
    for mat in materials:
        name_in_file(obj(mat).get("name", "")); c = None
        if "extras" in mat:                                  # of the extras only the color the car had in the old game
            e = mat.pop("extras"); c = e["gta5"].get("color") if isinstance(e, dict) and isinstance(e.get("gta5"), dict) else None
        todo = [("", mat)]
        while todo:
            k, v = todo.pop()
            if isinstance(v, dict):
                if k.endswith("Texture"): whole(v["index"], 0, len(textures)-1)
                need("extras" not in v); todo += v.items()
            elif isinstance(v, list): todo += [(k, w) for w in v]
            elif isinstance(v, str): need(len(v) <= 200 and all(x >= " " for x in v) and (k == "name" or not private(v)))
        if isinstance(c, list): mat["extras"] = dict(gta5=dict(color=[num(v) for v in arr(c, 8)]))
    meshes, tris, checked, prims = arr(g["meshes"], 8000), [], set(), 0
    for mesh in meshes:
        name_in_file(obj(mesh).get("name", "")); mesh.pop("extras", None); count = 0
        for p in arr(mesh["primitives"], 4000):
            prims += 1; need(prims <= 30_000, "The 3D model in this car is too big."); att = obj(obj(p)["attributes"]); p.pop("targets", None); p.pop("extras", None); whole(p.get("mode", 4), 0, 6)
            if "material" in p: whole(p["material"], 0, len(materials)-1)
            for i in att.values(): whole(i, 0, len(acc)-1)
            pos = att["POSITION"]; need(acc[pos]["type"] == "VEC3" and acc[pos]["componentType"] == 5126 and all(acc[i]["count"] == acc[pos]["count"] for i in att.values()))
            for i in att.values():
                if i not in checked and acc[i]["componentType"] == 5126:
                    q = numbers(i); need(bool(np.isfinite(q).all()) and (i != pos or float(np.abs(q).max()) < 1e4)); checked.add(i)
            if "indices" in p:
                i = whole(p["indices"], 0, len(acc)-1); need(acc[i]["type"] == "SCALAR" and acc[i]["componentType"] != 5126 and int(numbers(i).max()) < acc[pos]["count"]); count += acc[i]["count"]//3
            else: count += acc[pos]["count"]//3
        tris.append(count)
    nodes = arr(g["nodes"], 5000); names = set(); parent = {}; shown = 0
    for i, node in enumerate(nodes):
        names.add(name_in_file(obj(node).get("name", ""))); node.pop("skin", None); node.pop("weights", None); node.pop("camera", None)
        for k, size in (("matrix", 16), ("rotation", 4), ("scale", 3), ("translation", 3)):
            if k in node: vec(node[k], size, 1e5)
        if "mesh" in node: shown += tris[whole(node["mesh"], 0, len(meshes)-1)]
        for c in arr(node.get("children", []), 5000): need(whole(c, 0, len(nodes)-1) not in parent); parent[c] = i
        if "extras" in node:
            e = obj(node["extras"]); node["extras"] = {**({"sourceJoint": whole(e["sourceJoint"], -1)} if "sourceJoint" in e else {}), **({"pivot": vec(e["pivot"], 3)} if "pivot" in e else {})}
    need(shown <= 6_000_000, "The 3D model in this car is too big.")
    scenes = arr(g["scenes"], 1); need(len(scenes) == 1 and whole(g.get("scene", 0)) == 0); roots = [whole(r, 0, len(nodes)-1) for r in arr(obj(scenes[0])["nodes"], 5000)]; need(len(set(roots)) == len(roots) and not any(r in parent for r in roots))
    for i in range(len(nodes)):                              # a tree, and no deeper than any car
        at, deep = i, 0
        while at in parent: at = parent[at]; deep += 1; need(deep <= 64)
    g["scenes"] = [dict(nodes=roots)]
    j = json.dumps(g, separators=(",", ":"), allow_nan=False).encode(); j += b" "*(-len(j) % 4)
    return b"".join((struct.pack("<4sIIII", b"glTF", 2, 28+len(j)+len(blob), len(j), 0x4E4F534A), j, struct.pack("<II", len(blob), 0x4E4942), blob)), names, g

# ---------- the car's four JSON files: only these keys ----------
CORNERS = ("lf", "rf", "lr", "rr")
ROLES = {*edits.NAME, *edits.MORE, *edits.LENS, *edits.LIGHT, *edits.USE, *edits.JOINTS, "engine", "roof", *(k["id"] for k in carparts.KINDS)}
def ranges(x):
    if x is None: return None
    out = []
    for r in arr(x, 200_000):
        need(len(arr(r, 2)) == 2); a, b = whole(r[0]), whole(r[1]); need(a <= b); out.append([a, b])
    return out
def parts(x): return [dict(node=name_in_file(obj(p)["node"]), mat=whole(p["mat"], -1, 100_000), tris=ranges(p.get("tris"))) for p in arr(x, 20_000)]
def an_edit(e):
    obj(e); do = token(e["do"], "hide|paint|color|area|glow|normal|use"); out = dict(node=name_in_file(e["node"]), mat=whole(e["mat"], -1, 100_000), tris=ranges(e.get("tris")), do=do)
    if do == "area": out["area"] = token(e["area"], "logo|edge|white|alt2")
    if do == "use": out["use"] = token(e["use"], r"off|(zone|light|lamp|inside|window) [a-z0-9]{1,20}")
    if do == "color":
        out["rgb"] = [whole(v, 0, 255) for v in arr(e["rgb"], 3)]; need(len(out["rgb"]) == 3)
    if "kind" in e: out["kind"] = token(e["kind"], "[0-9a-f]{8}")      # silver or chrome exhaust tips: the game's paint itself
    if "shine" in e: out["shine"] = num(e["shine"], 0, 1)
    if "soft" in e: out["soft"] = flag(e["soft"])
    if isinstance(e.get("part"), str) and e["part"] in ROLES: out["part"] = e["part"]      # which part of the page Parts it belongs to
    return out

def bounded(x, low, high):
    return min(max(num(x), low), high)

def page_settings(d, out, nodes=()):
    """what the pages Size, Handling, Destruction, Audio, Lights, Stance, Cockpit, Collisions, Materials and Part colors wrote: numbers within their limits and known names.
    Not here (LEFT_OUT): the parts and joints of "rig", which point into one PC's way of reading the model, and "upgrades"."""
    import audiodata, cockpitdata, collisiondata, destructiondata, gamecars, handlingdata, lightsdata, materialsdata, partcolordata, stancedata, zones
    if d.get("size"):                                        # settings.json has it too ("config"): every build writes that anew from here
        x = obj(d["size"]); g = dict(mode=token(x.get("mode") or "real", "real|custom|game|old"), percent=int(bounded(x.get("percent", 100), 80, 120)))
        if g["mode"] == "game" and x.get("length") is not None: g["length"] = bounded(x["length"], 2, 10)
        out["size"] = g
    h = obj(d.get("handling") or {}); g = {}
    values = {k: bounded(v, *(handlingdata.FIELDS[k][3:5] if k in handlingdata.FIELDS else (.5, 8))) for k, v in obj(h.get("values") or {}).items() if k in handlingdata.FIELDS or k == "reverse"}
    if values: g["values"] = values
    if h.get("gears"): g["gears"] = [bounded(v, .2, 8) for v in arr(h["gears"], 12)]
    if h.get("from"): g["from"] = token(h["from"], "[a-z0-9_]{1,40}")
    if g: out["handling"] = g
    x = obj(d.get("destruction") or {}); g = {}
    values = {k: bounded(v, 0, 4) for k, v in obj(x.get("values") or {}).items() if k in destructiondata.WHOLE}
    if values: g["values"] = values
    stay = [k for k, _, _ in destructiondata.PARTS if k in arr(x.get("stay") or [], 20)]
    if stay: g["stay"] = stay
    g.update({k: True for k, _ in destructiondata.SWITCHES if x.get(k)})
    if g: out["destruction"] = g
    sound = obj(d.get("audio") or {}).get("car")
    if sound: out["audio"] = dict(car=token(sound, "[a-z0-9_]{1,40}"))
    if lightsdata.glow(d) != 100: out["lights"] = dict(glow=lightsdata.glow(d))
    g = {k: x for k, x in stancedata.values(d).items() if x}
    if g: out["stance"] = g
    g = dict(cockpitdata.offsets(d))
    if cockpitdata.sitting(d): g["sit"] = cockpitdata.sitting(d)
    if g: out["cockpit"] = g
    g = {k: bounded(v, -collisiondata.LIMIT, collisiondata.LIMIT) for k, v in obj(d.get("collisions") or {}).items() if k in collisiondata.KEYS}
    if any(g.values()): out["collisions"] = g
    areas = {z: (dict(color=name) if name == materialsdata.NO_COLOR else dict(color=name, finish=finish)) for z, name, finish in materialsdata.chosen(d)}
    if areas: out["materials"] = dict(areas=areas)
    rows = []                                                # part colors: the second body color and the like, with the parts picked for them
    for z in arr(obj(d.get("partcolors") or {}).get("zones") or [], 24):
        obj(z); said = lambda k: z[k] if isinstance(z.get(k), str) else None
        name = said("name") or ""; listed = lambda k: [x for x in arr(z.get(k) or [], 40) if isinstance(x, str)]
        rows.append(dict(n=whole(z["n"], 1, len(partcolordata.NUMBERS)), name="" if PATHLIKE.search(name) else words(name, partcolordata.NAME_MAX), parts=listed("parts"), shop=listed("shop"), all=flag(bool(z.get("all"))),
            add=[p for p in parts(z.get("add") or []) if p["node"] in nodes], drop=[p for p in parts(z.get("drop") or []) if p["node"] in nodes], color=said("color"), finish=said("finish"), surface=said("surface")))
    rows = partcolordata.zones_of(dict(partcolors=dict(zones=rows)))     # the page's own rules: known colors, finishes, surfaces and parts
    if rows: out["partcolors"] = dict(zones=rows)

LEFT_OUT = dict(rig="the parts, hinges and joints you set (Model parts, Structure, Skeleton, Pivots)", upgrades="Upgrades")

def the_doc(d, nodes, lost, materials=()):
    """launcher.json as far as it is the car and the player's choices. lost: gets a sentence for what this PC can't keep; materials: the names in vehicle.glb"""
    obj(d); year = words(d.get("year"), 4); need(not year or re.fullmatch("[0-9]{4}", year))
    wheels = obj(d["wheels"]); out = dict(version=1, name=words(d.get("name")) or "Car", maker=words(d.get("maker"), 40), year=year, author=words(d.get("author"), 120), license=words(d.get("license"), 200),
        model=d["model"] if re.fullmatch("[a-z][a-z0-9_]{1,47}", str(d.get("model"))) else "car", paint=[whole(i, 0, 100_000) for i in arr(d.get("paint", []), 2000)], exclude=[n for n in map(name_in_file, arr(d.get("exclude", []), 5000)) if n in nodes],
        edits=[an_edit(e) for e in arr(d.get("edits", []), 20_000)], wheels={k: vec(wheels[k], 3, 100) for k in CORNERS})
    host = d.get("host"); c = None
    if host:
        c = gamecars.car(token(obj(host)["hash"], "[0-9a-f]{16}"))
        if not c or c["no"]: lost.append("The GTA 6 car it belonged to can't be used here. Choose one."); c = None
    out["host"] = gamecars.host(c) if c else None
    out["rims"] = token(d.get("rims") or "", "([0-9a-f]{8})?"); col = d.get("color"); out["color"] = None
    if "own_rims" in d: out["own_rims"] = flag(d["own_rims"])      # only the choice: the rims themselves are taken out of the model again on this PC
    if col: out["color"] = dict(item=token(obj(col)["item"], "[0-9a-f]{8}"), rgb=vec(col["rgb"], 3, 255))
    if d.get("fit") is not None:
        f = obj(d["fit"]); out["fit"] = dict(out_front=num(f["out_front"], -.5, .5), out_rear=num(f["out_rear"], -.5, .5), radius_front=num(f["radius_front"]), radius_rear=num(f["radius_rear"]), width=num(f["width"]))
        need(out["fit"]["radius_front"] in fit.RADII and out["fit"]["radius_rear"] in fit.RADII and out["fit"]["width"] in fit.WIDTHS)
    if d.get("measured") is not None:
        m = obj(d["measured"]); ax = obj(m.get("axles", {}))
        out["measured"] = dict(scale=num(m["scale"], .05, 20), axles={e: {k: num(v, -100, 100) for k, v in obj(ax[e]).items() if k in ("model_center", "model_radius", "model_width", "model_face", "lip", "room")} for e in ("front", "rear") if e in ax})
    if d.get("extras") is not None:
        out["extras"] = {token(n, r"(?i)extra_?(\d{1,2}|ten|eleven|twelve)"): dict(on=flag(obj(v)["on"]), by=token(v["by"], "auto|hand|old")) for n, v in obj(d["extras"]).items()}
    if "exclude_before" in d: out["exclude_before"] = [n for n in map(name_in_file, arr(d["exclude_before"], 5000)) if n in nodes]
    select = {}
    for role, v in obj(d.get("select") or {}).items():
        if role not in ROLES: continue
        e = dict(auto=flag(obj(v).get("auto", True)))
        if "parts" in v: e["parts"] = parts(v["parts"])
        if "sure" in v: e["sure"] = num(v["sure"], 0, 1)
        select[role] = e
    if select: out["select"] = select
    body = obj(d.get("body") or {}); body = {o["id"]: body[o["id"]] for o in steps.BODY_OPTIONS if body.get(o["id"]) in [v for v, _ in o["choices"]]}
    if body: out["body"] = body
    if d.get("engine"):
        e = obj(d["engine"]); g = dict(mode=token(e["mode"], "file|hide|other"))
        if e.get("id") is not None:
            i = token(e["id"], "[a-z0-9_-]{1,40}")
            if (Path(__file__).parent/"engines"/f"{i}.glb").is_file(): g["id"] = i
            elif g["mode"] == "other": g["mode"] = "file"; lost.append("The other engine of this car is not in your launcher. It has its own engine now.")
        for k in ("at", "home"):
            if e.get(k) is not None: g[k] = vec(e[k], 3, 100)
        if "away" in e: g["away"] = parts(e["away"])
        if "scale" in e: g["scale"] = num(e["scale"], .05, 5)
        if "turn" in e: g["turn"] = num(e["turn"], -360, 360)
        out["engine"] = g
    page_settings(d, out, nodes)
    if d.get("doors") in ("real", "old"): out["doors"] = d["doors"]      # rear doors of the game's own, or turned by the plugin as before
    if d.get("curated"):                                     # original paint is on: the model's sheets that show it leave the body at build
        names = [str(m).lower() for m in materials]; sheets = [x.lower() for x in arr(obj(d["curated"]).get("sheets") or [], 60) if isinstance(x, str) and re.fullmatch(r"[A-Za-z0-9_ .-]{1,80}", x)]
        sheets = [x for x in sheets if any(re.match(r"vehicle_decal\w* "+re.escape(x)+r"(?![a-z0-9_])", m) for m in names)]
        if sheets: out["curated"] = dict(sheets=sheets)
    if d.get("look"): out["look"] = {k: whole(v, 0, 1000) for k, v in obj(d["look"]).items() if k in (*startlook.PLACE, startlook.NONE)}
    notes = [t for t in (words(n, 400) for n in arr(d.get("notes", []), 100)) if t and not private(t)]
    if notes: out["notes"] = notes
    ok = [r for r in arr(obj(d.get("seen") or {}).get("ok", []), 500) if isinstance(r, str) and r in ROLES]
    if ok: out["seen"] = dict(ok=ok)
    said = d.get("file_says")
    if said is not None: out["file_says"] = dict(required=[token(w, "extra_[a-z0-9]{1,6}") for w in arr(obj(said).get("required", []), 40)])
    return out

def the_settings(s, doc, nodes):
    """what the build reads from settings.json of a car added with the launcher; the rest is written by steps.prepare() again"""
    obj(s); out = dict(model=doc["model"], name=doc["name"], manufacturer=doc["maker"] or "Car", year=doc["year"] or "2020", author=(doc["author"] or "unknown")+" (GTA V mod)",
        license=doc["license"] or "not stated; private use only", paint=[whole(i, 0, 100_000) for i in arr(s.get("paint", []), 2000)], exclude=[n for n in map(name_in_file, arr(s.get("exclude", []), 5000)) if n in nodes], glow=num(s.get("glow", 20), 0, 100))
    if s.get("hubcut") is not None: out["hubcut"] = num(s["hubcut"], 0, 1)
    for k in ("loose", "twins"):
        if k in s: out[k] = flag(s[k])
    if "area_kinds" in s: out["area_kinds"] = {token(n, "[a-z0-9_]{1,24}"): token(v, "[0-9a-f]{8}") for n, v in obj(s["area_kinds"]).items()}
    axle = obj(s.get("config") or {}).get("axle_out")
    if axle is not None: out["config"] = dict(axle_out=vec(axle, 2, .5))
    if "plates" in s: out["plates"] = {e: v if type(v) is bool else dict(y=num(obj(v)["y"], -100, 100)) for e, v in obj(s["plates"]).items() if e in ("front", "rear")}
    return out

def the_import(p, doc, nodes):
    """import.vehicle: what the build starts from. Names and words in it come from the doc, the source and template are fixed"""
    obj(p); c = obj(p["config"]); fitted = obj(p.get("fit") or {}); source = token(obj(p.get("gta5") or {}).get("sourceModel") or p.get("model") or "car", "[A-Za-z0-9_.-]{1,80}").lower()
    def wheel(w, full):
        out = dict(node=name_in_file(obj(w)["node"]), point=vec(w["point"], 3, 100))
        if "center" in w: out["center"] = vec(w["center"], 3, 100)
        if full: out.update(radius=num(w.get("radius", .34), .05, 2), width=num(w.get("width", .27), .02, 2))
        if "anchor_only" in w: out["anchor_only"] = flag(w["anchor_only"])
        return out
    config = dict(orientation=vec(c.get("orientation", [0, 0, 0, 1]), 4, 1), wheels={k: wheel(obj(c["wheels"])[k], False) for k in CORNERS}, wheel_source="native", material_overrides={},
        wheel_measurements={k: wheel(obj(c["wheel_measurements"])[k], True) for k in CORNERS}, anchor_only=[token(k, "lf|rf|lr|rr") for k in arr(c.get("anchor_only", []), 4)],
        ground_planes=[], uniform_fit=flag(c.get("uniform_fit", True)), wheel_meshes=[n for n in map(name_in_file, arr(c.get("wheel_meshes", []), 500)) if n in nodes])
    if "recovery_method" in c: config["recovery_method"] = token(c["recovery_method"], "[a-z_ -]{1,40}")
    if "seat_preview" in c:
        config["seat_preview"] = {side: dict(position=vec(obj(v)["position"], 3, 100), yaw=num(v.get("yaw", 0), -360, 360), confidence=words(v.get("confidence"), 60)) for side, v in obj(c["seat_preview"]).items() if side in ("left", "right")}
    good = dict(vehicle_class=token(fitted.get("vehicle_class", "SEDAN"), "[A-Z_]{1,30}"), brake_scale=num(fitted.get("brake_scale", .4), 0, 2), orient_right_wheels=flag(fitted.get("orient_right_wheels", True)),
        omit_visuals=[token(n, "[a-z0-9_]{1,60}") for n in arr(fitted.get("omit_visuals", []), 300)], private_handling_info=flag(fitted.get("private_handling_info", True)))
    if "handling_overrides" in fitted: good["handling_overrides"] = {token(k, "f[A-Za-z]{1,40}"): num(v) for k, v in obj(fitted["handling_overrides"]).items()}
    name, maker = doc["name"], doc["maker"]
    return dict(schema=1, source="vehicle.glb", name=name, manufacturer=maker, model=source, category=token(p.get("category", "Sports"), "[A-Za-z ]{1,30}"), author=doc["author"], license=doc["license"], version="1.0.0", description="",
        template="phoenix", config=config, fit=good, modelName=name, modelYear=doc["year"], variant="", gta5=dict(sourceModel=source, sourceLightingVersion=1, edition="Legacy"))

def a_layer(l, n):
    """one entry of liveries.json without its pictures"""
    obj(l); side = l.get("side"); need(side in liveries.SIDES)
    out = dict(id=token(str(l.get("id") or n), "[A-Za-z0-9_-]{1,32}"), side=side, center=vec(l["center"], 2, 100), width=num(l["width"], .0051, 30), rotate=num(l.get("rotate") or 0, -3600, 3600), both=flag(bool(l.get("both"))),
        on=token(l.get("on") or "doors", "[a-z]{1,16}"), color=None if l.get("color") is None else token(l["color"], "[a-z0-9_]{1,24}"), flip=flag(bool(l.get("flip"))), kind=token(l.get("kind") or "livery", "livery|logo"))
    need(liveries.wanted(out) in liveries.WANTED); design = words(l.get("design"), 40)
    if design and not PATHLIKE.search(str(l.get("design"))): out["design"] = design
    if "visible" in l: out["visible"] = l["visible"] is not False
    if l.get("cur"): out["cur"] = token(str(l["cur"]), "[0-9a-f]{1,6}")          # the layers of a curated design
    if isinstance(l.get("curated"), dict): import curated; out["curated"] = curated.clean(l["curated"])
    return out

# ---------- make the file ----------
def said_of(car, doc, source):
    """the only thing the build page needs from the download: which optional parts the car file always switches on"""
    try: old = steps.load(car/"view-optional.json", {}).get("said")
    except (ValueError, AttributeError): old = None
    if old is None and doc.get("extras") and doc.get("download") and source:
        d = steps.DOWN/Path(doc["download"]).name
        if d.is_dir():
            try: old = json.loads(steps.run(Path(extras.__file__), d, source, need=False, safe=True).strip().splitlines()[-1])
            except (ValueError, IndexError): old = None
    return {"required": [w for w in (old or {}).get("required", []) if re.fullmatch("extra_[a-z0-9]{1,6}", w)]}

def inside(car, at):
    """a picture that a layer names, only from the car's own folder"""
    f = (car/str(at)).resolve(); need(f.is_relative_to(car.resolve()) and f.is_file(), "A picture of a livery or logo is missing. Add it again or remove that layer."); need(f.stat().st_size <= 40*MB, "A picture in this car is too big."); return f.read_bytes()

def about(car, doc):
    """what to ask before a car is shared: dict(author, license: None = unknown, sentence)"""
    author, lic = words(doc.get("author"), 120) or None, words(doc.get("license"), 200) or None
    say = f"This model is by {author}. " if author else "Who made this model is unknown. "
    say += f"Its license: {lic}." if lic else "Its license is unknown."
    return dict(author=author, license=lic, sentence=say+" Share it only if you may pass it on.")

def export(car, doc, target, author=None, license=None, say=print):
    """writes the car with all choices into one file -> its path. author, license: what the user knows, else what the doc says"""
    car, target = Path(car), Path(target)
    if target.suffix.lower() != ENDING: target = target.with_name(target.name+ENDING)
    need((car/"launcher.json").is_file() and all((car/n).is_file() for n in ("vehicle.glb", "import.vehicle", "settings.json")), "Only cars that were added with the launcher can be shared.")
    part = target.with_name(target.name+".new")
    try:
        say("Reading the car"); need((car/"vehicle.glb").stat().st_size <= limit("vehicle.glb"), "The 3D model of this car is too big to share.")
        glb, nodes, g = car_model((car/"vehicle.glb").read_bytes()); doc = dict(doc)
        for k, v in (("author", author), ("license", license)):
            if v is not None: doc[k] = v
        doc.pop("file_says", None); lost = []; d = the_doc(doc, nodes, lost, [m.get("name", "") for m in g.get("materials", [])]); d["file_says"] = said_of(car, doc, g["extras"]["sourceModel"]); layers, files = [], {}; names = {}
        for n, l in enumerate(arr(steps.load(car/"liveries.json", []), 100)):
            say("Packing the pictures"); x = a_layer(l, n); need(l.get("image"), "A picture of a livery or logo is missing. Add it again or remove that layer.")
            for key, areas in (("image", False), ("areas", True)):
                at = l.get(key)
                if not at or areas and not (car/at).is_file(): continue
                if (at, areas) not in names:
                    names[at, areas] = f"livery/p{len(names)+1}{'_areas' if areas else ''}.png"; files[names[at, areas]] = picture(inside(car, at), areas, strict=False)
                x[key] = names[at, areas]
            layers.append(x)
        files.update({"vehicle.glb": glb, "launcher.json": dump(d), "liveries.json": dump(layers), "settings.json": dump(the_settings(steps.load(car/"settings.json"), d, nodes)), "import.vehicle": dump(the_import(steps.load(car/"import.vehicle"), d, nodes))})
        if (car/"thumb.png").is_file():
            try: files["thumb.png"] = picture((car/"thumb.png").read_bytes(), strict=False, pixels=THUMB_PIXELS)
            except steps.Problem: pass                       # only the small picture
        need(all(len(b) <= limit(n) for n, b in files.items()) and sum(map(len, files.values())) <= MOST_TOTAL, "This car is too big to share.")
        manifest = dict(format=FORMAT, version=VERSION, car=dict(name=d["name"], maker=d["maker"], year=d["year"]), author=d["author"] or None, license=d["license"] or None, date=datetime.date.today().isoformat(),
            files=[dict(name=n, size=len(b), sha256=hashlib.sha256(b).hexdigest()) for n, b in files.items()])
        say("Writing the file")
        with zipfile.ZipFile(part, "w") as z:
            for name, data in [("manifest.json", dump(manifest)), *files.items()]:
                i = zipfile.ZipInfo(name); squeeze = not name.endswith(".png"); i.compress_type = zipfile.ZIP_DEFLATED if squeeze else zipfile.ZIP_STORED; z.writestr(i, data, compresslevel=4 if squeeze else None); say("Writing the file")
        need(part.stat().st_size <= MOST_FILE, "This car is too big to share."); os.replace(part, target); return target
    except OSError: raise steps.Problem("The car file could not be written. Is there enough room, and may you write into this folder?")
    except BROKEN: raise steps.Problem("Something in this car can't be read, so it can't be shared.")
    finally:
        if part.is_file(): part.unlink()

# ---------- read the file ----------
def open_file(file):
    """the zip, after its own list of files was checked for size before anything reads it"""
    size = file.stat().st_size; need(size <= MOST_FILE, "This car file is too big."); need(size > 22, NOT_OURS)
    with open(file, "rb") as f:
        f.seek(max(size-42, 0)); tail = f.read()
    sig, disk, first, here, count, length, at, comment = struct.unpack("<4s4H2LH", tail[-22:])
    need(sig == b"PK\x05\x06" and not (disk or first or comment) and here == count, NOT_OURS)
    need(tail[-42:-38] != b"PK\x06\x07" and count <= MOST_FILES and length <= MOST_DIR and at+length+22 == size)
    return zipfile.ZipFile(file)

def member(z, info, most):
    """one file out of the zip, counted while it is read: what the header says is not trusted"""
    need(info.file_size <= most, "This car file is too big."); out = bytearray()
    with z.open(info) as f:
        while chunk := f.read(MB):
            out += chunk; need(len(out) <= most, "This car file is too big."); need(len(out) <= 4*MB or len(out) <= 200*max(info.compress_size, 1))
    need(len(out) == info.file_size); return bytes(out)

def label_of(z):
    """the manifest, checked -> (manifest, {name: (size, sha256)}, {name: its place in the zip})"""
    infos = z.infolist(); need(len(infos) <= MOST_FILES); by = {}
    for i in infos:
        need(i.orig_filename == i.filename and i.filename.lower() not in by and not i.flag_bits & 0x41 and i.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED) and not stat.S_ISLNK(i.external_attr >> 16) and not i.is_dir())
        by[i.filename.lower()] = i
    need("manifest.json" in by, NOT_OURS); m = parse(member(z, by["manifest.json"], limit("manifest.json")), limit("manifest.json"), 8)
    need(isinstance(m, dict) and m.get("format") == FORMAT, NOT_OURS); v = whole(m["version"], 1)
    need(v <= VERSION, "This car was shared with a newer version of THRAGG's Car Import Garage. Update your launcher, then try again.")
    need(all(NAMES.fullmatch(i.orig_filename) for i in infos), "This car file holds something that doesn't belong in a car, so it won't be used.")
    listed = {}
    for f in arr(m["files"], MOST_FILES):
        n = token(obj(f)["name"], NAMES.pattern); need(n not in listed and n != "manifest.json"); listed[n] = (whole(f["size"], 0, limit(n)), token(f["sha256"], "[0-9a-f]{64}"))
    need({*listed, "manifest.json"} == {i.filename for i in infos} and sum(s for s, _ in listed.values()) <= MOST_TOTAL and sum(i.file_size for i in infos) <= MOST_TOTAL+limit("manifest.json"))
    need({"vehicle.glb", "import.vehicle", "settings.json", "launcher.json", "liveries.json"} <= set(listed))
    return m, listed, {i.filename: i for i in infos}

def fetch(z, listed, infos, name):
    size, sha = listed[name]; data = member(z, infos[name], limit(name)); need(len(data) == size and hashlib.sha256(data).hexdigest() == sha); return data

def look(file):
    """the label of a car file, for "do you want this car?": name, maker, year, author, license (None = unknown), date, size (bytes), picture (PNG bytes or None)"""
    file = Path(file)
    try:
        with open_file(file) as z:
            m, listed, infos = label_of(z); c = obj(m["car"])
            pic = picture(fetch(z, listed, infos, "thumb.png"), pixels=THUMB_PIXELS) if "thumb.png" in listed else None
        date = m.get("date"); date = date if isinstance(date, str) and re.fullmatch(r"\d{4}-\d\d-\d\d", date) else ""
        return dict(name=words(c.get("name")) or "Car", maker=words(c.get("maker"), 40), year=words(c.get("year"), 4), author=words(m.get("author"), 120) or None, license=words(m.get("license"), 200) or None, date=date, size=file.stat().st_size, picture=pic)
    except OSError: raise steps.Problem("This car file can't be opened. Is it still there?")
    except BROKEN: raise steps.Problem(BAD)

def used_models():
    """model names that are taken: by a car in cars/, by an installed package; and the numbers of the cars in the game's list"""
    names = set()
    for f in [*steps.CARS.glob("*/launcher.json"), *steps.CARS.glob("*/settings.json"), *steps.CARS.glob("*/body.vehicle")]:
        try: names.add(str(steps.load(f).get("model", "")).lower())
        except (OSError, ValueError, AttributeError): pass
    try: names |= {n.lower() for n in steps.installed()}
    except OSError: pass
    try: hashes = {h for h, _, _ in steps.bodies()}
    except OSError: hashes = set()
    return names, hashes

def free_car(name):
    """(folder name, model name) that nobody has"""
    base = steps.slug(name)
    if re.fullmatch("con|prn|aux|nul|(com|lpt)[0-9]", base): base = "car-"+base
    names, hashes = used_models(); k = 1
    while True:
        folder = base if k == 1 else f"{base}-{k}"; model = "rcb_"+folder.replace("-", "_"); k += 1
        if not (steps.CARS/folder).exists() and model not in names and steps.model_hash(model) not in hashes: return folder, model

def take(file, name=None, say=print):
    """the car of a car file as a new car -> its folder. Never touches a car that is there; leaves nothing behind when it fails or is stopped"""
    file = Path(file); tmp = None
    try:
        with open_file(file) as z:
            say("Checking the car file"); m, listed, infos = label_of(z)
            read = lambda n: fetch(z, listed, infos, n)
            steps.CARS.mkdir(parents=True, exist_ok=True); need(shutil.disk_usage(steps.CARS).free > sum(s for s, _ in listed.values())+200*MB, "There is not enough room on the drive for this car.")
            tmp = Path(tempfile.mkdtemp(prefix=".taking-", dir=steps.CARS))
            say("Checking the 3D model"); glb, nodes, g = car_model(read("vehicle.glb")); (tmp/"vehicle.glb").write_bytes(glb); del glb
            say("Checking the choices"); lost = []; d = the_doc(parse(read("launcher.json")), nodes, lost, [m.get("name", "") for m in g.get("materials", [])])
            if name is not None: d["name"] = words(name) or d["name"]
            folder, d["model"] = free_car(d["name"])
            layers, pictures = [], {}
            for n, l in enumerate(arr(parse(read("liveries.json")), 100)):
                x = a_layer(l, n); need(x["id"] not in [y["id"] for y in layers]); need(l.get("image"))
                for key, areas in (("image", False), ("areas", True)):
                    at = l.get(key)
                    if not at: continue
                    token(at, r"livery/p[0-9]{1,3}_areas\.png" if areas else r"livery/p[0-9]{1,3}\.png"); need(at in listed); pictures[at] = areas; x[key] = at
                layers.append(x)
            need({n for n in listed if n.startswith("livery/")} == set(pictures))
            for at, areas in pictures.items():
                say("Unpacking the pictures"); (tmp/"livery").mkdir(exist_ok=True); (tmp/at).write_bytes(picture(read(at), areas))
            for l in layers:
                if "areas" in l:                              # as areas.py makes them: the shape of the picture, not larger
                    with Image.open(tmp/l["image"]) as a, Image.open(tmp/l["areas"]) as b: need(max(b.size) <= 4096 and abs(b.width*a.height-b.height*a.width) <= 2*max(a.size+b.size))
            if "thumb.png" in listed: (tmp/"thumb.png").write_bytes(picture(read("thumb.png"), pixels=THUMB_PIXELS))
            settings = the_settings(parse(read("settings.json")), d, nodes); project = the_import(parse(read("import.vehicle")), d, nodes)
        said = d.pop("file_says", {"required": []})
        d.update(download="shared-car", state="new")           # there is no download here; what the build page wants of it is in view-optional.json
        if lost: d["notes"] = [*d.get("notes", []), *lost]
        (tmp/"settings.json").write_bytes(dump(settings)); (tmp/"import.vehicle").write_bytes(dump(project)); (tmp/"liveries.json").write_bytes(dump(layers))
        (tmp/"view-optional.json").write_bytes(dump(dict(of=None, said=said, rows=[]))); (tmp/"launcher.json").write_bytes(dump(d))
        say("Adding the car"); car = steps.CARS/folder; os.rename(tmp, car); tmp = None; return car
    except OSError: raise steps.Problem("This car file could not be read or saved. Is there enough room on the drive?")
    except MemoryError: raise steps.Problem("There was not enough free memory. Close the game and big programs, then try again.")
    except BROKEN: raise steps.Problem(BAD)
    finally:
        if tmp: shutil.rmtree(tmp, ignore_errors=True)
