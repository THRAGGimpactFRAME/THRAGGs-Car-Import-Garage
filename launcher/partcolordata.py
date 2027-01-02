"""partcolordata.py: named color zones on parts of the body (the secondary body color is the first one). The build side of the page "Part colors"; no window code.

Saved in launcher.json / handcar.json:
  "partcolors": {"zones": [{"n": 1..12, "name": "Secondary Color", "parts": [ids of PARTS], "add": [parts], "drop": [parts], "all": false,
                            "color": a name of materialsdata, "finish": "Standard"|..., "surface": a key of SURFACES, "shop": [more surfaces for the mod shop]}]}
Build (buildhooks.py):
  more_edits(car, doc)   the chosen triangles become the material "carpaint body pc x<n>": every build step treats it as body paint, as before
  body(car, doc, say)    after prepare(): that material is renamed "carpaint zone x<n>" (a color area of the game), and each further surface gets a copy of the
                         triangles with a material of its own; settings.json learns the zone's part number and start paint
  lines(car, doc, hash, folder)   zonename| and zonemat| for the plugin (tools/notes/round-2027.md)
Zone x<n> = bit 31+n in modded_bodies.txt (zones.NAMES) and part number NUMBERS[n-1]. The plugin carries MAX zones on one car."""
import io
import json
import re
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image

import materialsdata
import zones

KEY = "partcolors"
MAX = 8                                                     # the plugin: one color page and one material page per zone
NUMBERS = [7, 9, 18, 20, 24, 29, 30, 31, 35, 36, 41, 43]    # part numbers of x1..x12: free ones that show a paint cleanly (history.md)
SECONDARY = "Secondary Color"
NAME_MAX = 24
# (id, shown name, kinds of carparts.py, takes black plastic and trim too)
PARTS = [("hood", "Hood", ("hood",), False), ("trunk", "Trunk lid", ("trunk",), False), ("roof", "Roof", ("roof",), False),
         ("bumper_front", "Front bumper", ("bumper_front",), False), ("bumper_rear", "Rear bumper", ("bumper_rear",), False),
         ("fenders", "Front fenders", ("fender_left", "fender_right"), False), ("doors", "Doors", ("door_left", "door_right", "door_left_rear", "door_right_rear"), False),
         ("mirrors", "Mirrors", ("mirror_left", "mirror_right"), False), ("spoiler", "Spoiler", ("spoiler",), True),
         ("splitter", "Front splitter", ("splitter",), True), ("canards", "Canards", ("canard_left", "canard_right"), True),
         ("skirts", "Side skirts", ("skirt_left", "skirt_right"), True), ("diffuser", "Diffuser", ("diffuser",), True),
         ("flares", "Wide arches", ("flare_left", "flare_right"), True), ("scoop", "Hood scoop and vents", ("hood_scoop",), True),
         ("handles", "Door handles", ("handle_left", "handle_right"), True), ("rails", "Roof rails", ("roof_rails",), True), ("trim", "Trim outside", ("trim_outside",), True)]
PART_NAMES = {i: n for i, n, _, _ in PARTS}
# (key, label in the mod shop = the one of the zonemat| line, material name tag or "")
SURFACES = [("paint", "Painted", ""), ("carbon", "Carbon Fibre", "w1"), ("forged", "Forged Carbon", "w2"), ("brushed", "Brushed", "w3"), ("plastic", "Textured Plastic", "plastic")]
LABEL = {k: l for k, l, _ in SURFACES}
TAG = {k: t for k, _, t in SURFACES}
# A weave is a see-through layer over the zone's own paint (the game's paint surface shows no pictures): its material begins with WEAVE. The builder leaves these out of the
# far level, and everything that treats livery drawings (liveries.py, closeholes.py, shape_kind) keeps them in shape and does not take them for the car's surface
WEAVE = "vehicle_mesh livery weave "
WOVEN = ("carbon", "forged", "brushed")
LIFT = .001                                                 # metres above the paint; liveries lie at .0015, so they stay on top
TILE = dict(carbon=.056, forged=.16, brushed=.25, plastic=.08)     # metres one picture covers (carbon: 4 repeats of the twill, 14 mm each)
# the color a surface usually starts with
USUAL = dict(paint="Black", carbon="Black", forged="Black", brushed="Silver", plastic="Black")
PAINT_NAME = re.compile(r"carpaint zone (x\d+)$")
# materials that no part color takes: they are something else
NOT = re.compile(r"glass|emissive|light|lamp|licen[cs]e|badge|logo|emblem|interior|seat|dash|tire|tyre|brake|disc|caliper|livery|inner side|carpaint zone|script_rt", re.I)
# found parts that stay what they are, also inside a part that takes everything
KEEP_OUT = ("glass_front", "glass_rear", "light_front", "light_rear", "plate_front", "plate_rear", "color_logo_front", "color_logo_rear", "exhaust_left", "exhaust_right",
            "color_mesh", "color_grille", "fog_front", "fog_rear", "indicator_front", "indicator_rear", "indicator_side", "indicator_mirror", "window_left", "window_right", "windscreen", "window_rear")


def name_of(zone):
    return f"x{zone['n']}"


def bit_of(zone):
    return zones.NAMES.index(name_of(zone))


def clean_name(t):
    return re.sub(r"[|\r\n\t]+", " ", str(t or "")).strip()[:NAME_MAX].strip()


def surfaces_of(zone):
    """the surfaces this zone is built with, in the order of SURFACES: the paint, the start one, the ones offered in the mod shop"""
    want = {"paint", zone["surface"], *zone["shop"]}
    return [k for k, _, _ in SURFACES if k in want]


def zones_of(doc):
    """doc["partcolors"] with nothing missing and nothing unknown, in the order of the numbers"""
    out, numbers, names = [], set(), set()
    for z in ((doc or {}).get(KEY) or {}).get("zones") or []:
        if not isinstance(z, dict) or not isinstance(z.get("n"), int) or not 1 <= z["n"] <= len(NUMBERS) or z["n"] in numbers:
            continue
        name = clean_name(z.get("name")) or f"Part color {z['n']}"
        while name.lower() in names:
            name = f"{name[:NAME_MAX-2]} {z['n']}"
        surface = z.get("surface") if z.get("surface") in LABEL else "paint"
        color = z.get("color") if materialsdata.color(z.get("color")) else USUAL[surface]
        finish = z.get("finish") if z.get("finish") in materialsdata.finishes_of(color) else "Standard"
        numbers.add(z["n"])
        names.add(name.lower())
        out.append(dict(n=z["n"], name=name, parts=[p for p in z.get("parts") or [] if p in PART_NAMES], add=list(z.get("add") or []), drop=list(z.get("drop") or []),
                        all=bool(z.get("all")), color=color, finish=finish, surface=surface, shop=[s for s in z.get("shop") or [] if s in LABEL]))
    return sorted(out, key=lambda z: z["n"])[:MAX]


def free_number(doc):
    """the number of the next zone, None when no more are free"""
    taken = [z["n"] for z in zones_of(doc)]
    if len(taken) >= MAX:
        return None
    return next(n for n in range(1, len(NUMBERS)+1) if n not in taken)


# ---------- which triangles ----------
def numbered(f):
    """[(node name, material, numbers of the triangles, corners (n, 3, 3), is a wheel)] of an opened GLB, counted as the 3D view counts: through all pieces of one node name and material"""
    at, out = {}, []
    for x, m, wheel in f.walk():
        if "mesh" not in x:
            continue
        for q in f.g["meshes"][x["mesh"]]["primitives"]:
            if q.get("mode", 4) != 4:
                continue
            k = x.get("name"), q.get("material", -1)
            P = f.points(q, m)                              # counted as edits.numbers() does, also without indices
            t = P[f.acc(q["indices"]).reshape(-1, 3)] if "indices" in q else P[:len(P)//3*3].reshape(-1, 3, 3)
            a = at.get(k, 0)
            at[k] = a+len(t)
            out.append((k[0], k[1], np.arange(a, a+len(t)), t, wheel))
    return out


def ids_of(parts, total):
    """parts [{node, mat, tris}] -> {(node, mat): numbers}; total: {(node, mat): how many triangles}"""
    out = {}
    for p in parts or []:
        k = p.get("node"), p.get("mat")
        n = total.get(k, 0)
        if not n:
            continue
        if p.get("tris") is None:
            ids = np.arange(n)
        else:
            ids = np.concatenate([np.arange(max(0, a), min(n-1, b)+1) for a, b in p["tris"]] or [np.zeros(0, int)])
        out[k] = np.union1d(out.get(k, np.zeros(0, int)), ids).astype(int)
    return out


def ranges(ids):
    ids = np.unique(ids)
    if not len(ids):
        return []
    cut = np.flatnonzero(np.diff(ids) != 1)+1
    return [[int(r[0]), int(r[-1])] for r in np.split(ids, cut)]


def listed(ids):
    """{(node, mat): numbers} -> parts"""
    return [dict(node=n, mat=m, tris=ranges(v)) for (n, m), v in sorted(ids.items(), key=lambda x: (str(x[0][0]), x[0][1])) if len(v)]


class Car:
    """what choosing parts needs to know about one car: its triangles, its paint, the parts found on it"""

    def __init__(self, car, doc):
        import edits
        import steps
        self.car = Path(car)
        self.file = steps.car_file(self.car, doc)
        f = edits.Glb(self.file)
        M = f.g.get("materials", [])
        self.rows = numbered(f)
        self.total = {}
        for n, m, ids, _, _ in self.rows:
            self.total[n, m] = self.total.get((n, m), 0)+len(ids)
        self.wheels = {(n, m) for n, m, _, _, wheel in self.rows if wheel}
        gone = set(doc.get("exclude") or ())
        name = lambda i: M[i].get("name", "") if 0 <= i < len(M) else ""
        see = lambda i: 0 <= i < len(M) and (M[i].get("alphaMode") == "BLEND" or (M[i].get("extensions") or {}).get("KHR_materials_transmission", {}).get("transmissionFactor"))
        # "carpaint zone" materials are the car's own color areas (grille, logos): they stay theirs
        self.bad = {k for k in self.total if NOT.search(name(k[1])) or see(k[1]) or k in self.wheels or k[0] in gone}
        if doc.get("hand"):
            self.paint = {m for _, m in self.total if name(m).startswith("carpaint body")}
        else:
            self.paint = {int(i) for i in doc.get("paint") or []}
        self.painted = ids_of([e for e in doc.get("edits") or [] if e.get("do") == "paint" and e.get("node") != "*"], self.total)     # the player painted it
        for e in doc.get("edits") or []:
            if e.get("do") == "paint" and e.get("node") == "*":
                self.paint.add(e.get("mat"))
        self.found = self._find(doc, steps)

    def _find(self, doc, steps):
        """{kind of carparts: {(node, mat): numbers}}; what the player picked by hand on the page Parts counts instead of what was found"""
        auto = steps.find_parts(self.car, dict(doc, body={}))
        picks = doc.get("select") or {}
        out = {}
        for kind in {k for _, _, kinds, _ in PARTS for k in kinds} | set(KEEP_OUT):
            mine = picks.get(kind) or {}
            parts = mine.get("parts") if mine.get("auto", True) is False else (auto.get(kind) or {}).get("parts")
            got = ids_of(parts, self.total)
            if got:
                out[kind] = got
        if "roof" not in out:
            got = self._roof(out)
            if got:
                out["roof"] = got
        return out

    def _roof(self, found):
        """the painted top of a car whose roof does not open: paint that looks up, close under the highest point, on no other lid"""
        tops = [t[..., 1].max() for n, m, _, t, wheel in self.rows if m in self.paint and not wheel and len(t)]
        if not tops:
            return {}
        top = max(tops)
        taken = {}
        for kind in ("hood", "trunk", "spoiler", "roof_rails", "door_left", "door_right", "door_left_rear", "door_right_rear"):
            for k, v in found.get(kind, {}).items():
                taken[k] = np.union1d(taken.get(k, np.zeros(0, int)), v)
        # seeds: paint that looks up. Then over shared corners into the rounded edge of the roof, or the border would follow single facets
        T, up, high, where = [], [], [], []
        for n, m, ids, t, wheel in self.rows:
            if wheel or m not in self.paint or not len(t):
                continue
            nr = np.cross(t[:, 1]-t[:, 0], t[:, 2]-t[:, 0])
            flat = np.abs(nr[:, 1])/np.maximum(np.linalg.norm(nr, axis=1), 1e-12)
            mid = t.mean(1)[:, 1]
            ok = ~np.isin(ids, taken.get((n, m), []))
            T.append(t[ok]); up.append(flat[ok]); high.append(mid[ok]); where += [((n, m), i) for i in ids[ok]]
        if not T:
            return {}
        T, up, high = np.concatenate(T), np.concatenate(up), np.concatenate(high)
        on = (up > .75) & (high > top-.2)
        may = (up > .6) & (high > top-.24)
        corner = np.unique(np.round(T.reshape(-1, 3)*1000).astype(np.int64), axis=0, return_inverse=True)[1].reshape(-1, 3)
        for _ in range(8):
            reached = np.zeros(corner.max()+1, bool)
            reached[corner[on]] = True
            more = may & ~on & (reached[corner].sum(1) >= 2)     # two corners = an edge in common
            if not more.any():
                break
            on |= more
        out = {}
        for (key, i), yes in zip(where, on):
            if yes:
                out.setdefault(key, []).append(i)
        return {k: np.unique(v).astype(int) for k, v in out.items()}

    def kinds(self):
        """the ids of PARTS that this car has"""
        return [i for i, _, kinds, _ in PARTS if any(self.usable(k, self.found.get(x, {}).get(k), True) is not None for x in kinds for k in self.found.get(x, {}))]

    def usable(self, key, ids, everything):
        """the triangles of a found part that a color can take, None when none"""
        if ids is None or key in self.bad:
            return None
        if not everything and key[1] not in self.paint:
            ids = np.intersect1d(ids, self.painted.get(key, []))
        return ids.astype(int) if len(ids) else None

    def taken_by(self, zone):
        """-> (from the zone's parts, picked by hand) as {(node, mat): numbers}, the dropped ones left out"""
        out = {}
        skip = {}
        for kind in KEEP_OUT:
            for k, v in self.found.get(kind, {}).items():
                skip[k] = np.union1d(skip.get(k, np.zeros(0, int)), v)
        for pid, _, kinds, black in PARTS:
            if pid not in zone["parts"]:
                continue
            for kind in kinds:
                for key, ids in self.found.get(kind, {}).items():
                    got = self.usable(key, ids, black or zone["all"])
                    if got is None:
                        continue
                    got = np.setdiff1d(got, skip.get(key, []))
                    out[key] = np.union1d(out.get(key, np.zeros(0, int)), got).astype(int)
        add = ids_of(zone["add"], self.total)
        drop = ids_of(zone["drop"], self.total)
        for d in (out, add):
            for k in list(d):
                d[k] = np.setdiff1d(d[k], drop.get(k, [])).astype(int)
        return out, add

    def choose(self, zones_):
        """{zone number: (from its parts, picked by hand)}. No triangle is in two zones: what was picked by hand goes before a part, then the later zone"""
        raw = {z["n"]: self.taken_by(z) for z in zones_}
        gone = {}
        out = {z["n"]: [{}, {}] for z in zones_}
        for which in (1, 0):
            for z in reversed(zones_):
                for k, v in raw[z["n"]][which].items():
                    v = np.setdiff1d(v, gone.get(k, [])).astype(int)
                    if len(v):
                        out[z["n"]][which][k] = v
                        gone[k] = np.union1d(gone.get(k, np.zeros(0, int)), v)
        return {n: tuple(v) for n, v in out.items()}


def edit_list(c, chosen):
    """the edits that turn the chosen triangles of a car (Car) into the zones' materials"""
    out = []
    got = c.choose(chosen)
    for z in chosen:
        parts, add = got[z["n"]]
        use = "partcolor "+name_of(z)
        # "under": a part must not take what is something else already (mesh, exhaust, inside); what was picked by hand may
        out += [dict(p, do="use", use=use, soft=True, under=["normal", "paint", "color"]) for p in listed(parts)]
        out += [dict(p, do="use", use=use, soft=True) for p in listed(add)]
    return out


def more_edits(car, doc, *_):
    """build stage "more_edits": what steps.prepare (and handcar.change_body) add to the player's edits"""
    chosen = zones_of(doc)
    return edit_list(Car(car, doc), chosen) if chosen else []


def preview(c, doc, out):
    """the car file with each zone in a material "partcolor x<n>" that shows its start surface, for the page's picture of the car. A weave is drawn into the zone's color. -> out"""
    import edits as E
    chosen = zones_of(doc)
    f = E.Glb(c.file)
    E.change(f, [*(doc.get("edits") or []), *edit_list(c, chosen)], None, doc.get("exclude") or (), shared=bool(doc.get("hand")))
    g = f.g
    for z in chosen:
        tag = f"carpaint body pc {name_of(z)}"
        for i, m in enumerate(g["materials"]):
            if m.get("name") != tag:
                continue
            m["name"] = f"partcolor {name_of(z)}"
            if z["surface"] == "paint":
                continue
            data = picture("plastic") if z["surface"] == "plastic" else over(picture(z["surface"]), materialsdata.shade(z["color"], z["finish"]))
            m["pbrMetallicRoughness"]["baseColorTexture"] = dict(index=f.add_picture(data))
            m["pbrMetallicRoughness"]["baseColorFactor"] = [1., 1., 1., 1.]
            for mesh in g["meshes"]:
                mesh["primitives"] = [dict(laid(f, q, z["surface"]), material=i) if q.get("material") == i else q for q in mesh["primitives"]]
    g["buffers"][0]["byteLength"] = len(f.b)
    f.save(out)
    return out


# ---------- the pictures of the surfaces ----------
def _noise(rng, w, h, sx, sy):
    """smooth noise that repeats: w x h, cells of sx x sy pixels"""
    a = rng.random((max(1, h//sy), max(1, w//sx))).astype("f4")
    a = np.concatenate([np.concatenate([a, a[:, :1]], 1), np.concatenate([a[:1], a[:1, :1]], 1)], 0)
    y, x = np.arange(h)/h*(a.shape[0]-1), np.arange(w)/w*(a.shape[1]-1)
    i, j = y.astype(int), x.astype(int)
    fy, fx = (y-i)[:, None], (x-j)[None]
    return (a[i][:, j]*(1-fy)*(1-fx)+a[i+1][:, j]*fy*(1-fx)+a[i][:, j+1]*(1-fy)*fx+a[i+1][:, j+1]*fy*fx)


def _png(a):
    out = io.BytesIO()
    Image.fromarray(a).save(out, "PNG")
    return out.getvalue()


@lru_cache
def picture(kind):
    """PNG of one repeat. Plastic: its own color. A weave: RGBA, laid over the zone's paint. The strong threads are nearly black, the weak ones a light gray that lets the
    chosen color through (black under it: classic carbon; red under it: red carbon). Even if the game only cut by alpha instead of blending, strong and weak stay apart"""
    rng = np.random.default_rng(7)
    n = 256
    y, x = np.mgrid[0:n, 0:n]
    if kind == "carbon":                                    # 2 x 2 twill, 16 tows a picture (3.5 mm each on the car)
        t = 16
        i, j = x//t, y//t
        warp = ((i+j) % 4) < 2
        across = np.where(warp, (x % t+.5)/t, (y % t+.5)/t)
        round_ = np.sin(np.pi*across)**.6                   # a tow is round: dark at its two edges
        fine = np.where(warp, _noise(rng, n, n, 2, 16), _noise(rng, n, n, 16, 2))
        along = np.where(warp, (y+((i % 4)*t)) % (2*t), (x+((j % 4)*t)) % (2*t))/(2*t)
        dip = .75+.25*np.sin(np.pi*along)                   # it dives under at the ends
        s = round_*dip*(.8+.4*fine)
        gray = np.where(warp, 40+95*s, 22*s)
        alpha = np.where(warp, .58+.24*(1-round_), .86+.1*(1-round_))
    elif kind == "forged":                                  # chopped strands in every direction
        seeds = rng.random((110, 2))*n
        turn = rng.random(110)*np.pi
        light = rng.random(110)**1.4
        best = np.full((n, n), 1e9)
        who = np.zeros((n, n), int)
        for k, ((sx, sy), a) in enumerate(zip(seeds, turn)):
            dx, dy = (x-sx+n/2) % n-n/2, (y-sy+n/2) % n-n/2
            u, v = dx*np.cos(a)+dy*np.sin(a), -dx*np.sin(a)+dy*np.cos(a)
            d = np.maximum(np.abs(u)*.55, np.abs(v)*1.6)    # long shards
            on = d < best
            best[on] = d[on]
            who[on] = k
        fine = _noise(rng, n, n, 2, 2)
        s = light[who]*(.75+.5*fine)
        gray = 4+135*s
        alpha = .9-.34*np.clip(light[who], 0, 1)
    elif kind == "brushed":                                 # fine streaks along the car (the picture's y)
        a = .6*_noise(rng, n, n, 1, 64)+.4*_noise(rng, n, n, 2, 16)
        a = (a-a.mean())/max(a.std(), 1e-6)
        gray = np.where(a < 0, 40, 215)+0*x
        alpha = np.clip(np.where(a < 0, -a*.34, a*.11), 0, .65)
    else:                                                   # grained black plastic, its own color
        grain = .5*_noise(rng, n, n, 3, 3)+.5*_noise(rng, n, n, 7, 7)
        v = np.clip(14+34*grain, 0, 255).astype("u1")
        return _png(np.repeat(v[..., None], 3, 2))
    v = np.clip(np.round(gray), 0, 255).astype("u1")
    return _png(np.dstack([v, v, v, np.clip(np.round(alpha*255), 0, 255).astype("u1")]))


def over(layer, shade_):
    """a weave picture (PNG, RGBA) laid over a color (rrggbb), mixed in linear light as the game does: an opaque PNG for the page's picture of the car"""
    a = np.asarray(Image.open(io.BytesIO(layer)).convert("RGBA"), "f8")/255
    lin = lambda v: np.where(v <= .04045, v/12.92, ((v+.055)/1.055)**2.4)
    base = lin(np.array([int(shade_[i:i+2], 16)/255 for i in (0, 2, 4)]))
    mixed = lin(a[..., :3])*a[..., 3:]+base*(1-a[..., 3:])
    v = np.where(mixed <= .0031308, 12.92*mixed, 1.055*np.clip(mixed, 0, None)**(1/2.4)-.055)
    return _png(np.clip(np.round(v*255), 0, 255).astype("u1"))


def material(f, kind, tex, name):
    """a material of an opened GLB that shows a surface"""
    f.g["materials"].append(dict(name=name, doubleSided=True, pbrMetallicRoughness=dict(
        baseColorTexture=dict(index=tex), baseColorFactor=[1., 1., 1., 1.], metallicFactor=0., roughnessFactor=.75 if kind == "plastic" else .28)))
    return len(f.g["materials"])-1


def laid(f, prim, kind, lift=0.):
    """a copy of a primitive whose picture lies flat on the surface, the same size on every car: metres along the two axes the triangle looks least along,
    the picture's y along the car where that is one of them. lift: how far the copy stands out along its normals (in the units of its points)"""
    faces = f.acc(prim["indices"]).reshape(-1, 3).astype(np.int64)
    P = f.acc(prim["attributes"]["POSITION"]).astype(float)
    t = P[faces]
    nr = np.cross(t[:, 1]-t[:, 0], t[:, 2]-t[:, 0])
    axis = np.abs(nr).argmax(1)
    pairs = np.array([[1, 2], [0, 2], [0, 1]])[axis]        # looking along x: (y, z); along y: (x, z); along z: (x, y)
    uv = np.take_along_axis(t, pairs[:, None, :].repeat(3, 1), 2)/TILE[kind]
    uv -= np.floor(uv.min(1, keepdims=True))                # whole repeats do not show, and small numbers stay exact
    key = np.concatenate([faces.reshape(-1, 1), np.round(uv.reshape(-1, 2)*4096).astype(np.int64)], 1)
    _, first, again = np.unique(key, axis=0, return_index=True, return_inverse=True)
    used = faces.reshape(-1)[first]
    new_uv = uv.reshape(-1, 2)[first].astype("<f4")
    q = dict(prim, attributes={})
    for k, i in prim["attributes"].items():
        if k.startswith("TEXCOORD_"):
            continue
        a = f.g["accessors"][i]
        v = f.acc(i)[used]
        if k == "POSITION" and lift and "NORMAL" in prim["attributes"]:
            n = f.acc(prim["attributes"]["NORMAL"])[used].astype(float)
            v = (v+n/np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)*lift).astype(v.dtype)
        step = v.dtype.itemsize*v.shape[1]
        pad = -step % 4
        raw = np.ascontiguousarray(v).view("u1").reshape(len(v), -1)
        view = f.add_bytes(np.pad(raw, ((0, 0), (0, pad))).tobytes(), 34962)
        if pad:
            f.g["bufferViews"][view]["byteStride"] = step+pad
        b = {k_: x for k_, x in a.items() if k_ not in ("bufferView", "byteOffset", "count", "min", "max", "sparse")}
        b.update(bufferView=view, count=len(v))
        if k == "POSITION":
            b.update(min=v.min(0).tolist(), max=v.max(0).tolist())
        f.g["accessors"].append(b)
        q["attributes"][k] = len(f.g["accessors"])-1
    f.g["accessors"].append(dict(bufferView=f.add_bytes(new_uv.tobytes(), 34962), componentType=5126, count=len(new_uv), type="VEC2"))
    q["attributes"]["TEXCOORD_0"] = len(f.g["accessors"])-1
    q["indices"] = f.add_index(again.reshape(-1, 3))
    return q


def zone_paint(zone):
    """the paint record a zone starts with (hex)"""
    return materialsdata.paint_of(zone["color"], zone["finish"])


def material_name(zone, surface):
    if surface == "paint":
        return f"carpaint zone {name_of(zone)}"
    if surface == "plastic":                                # its own color: not a paint of the game
        return f"vehicle_mesh zoneplastic {name_of(zone)}"
    return f"{WEAVE}{name_of(zone)} {TAG[surface]}"       # the see-through layer over the paint


def named(zone, surface, rows):
    """places of the materials of one surface of a zone among the material names; a piece of a livery keeps its number behind the name"""
    want = re.compile(re.escape(material_name(zone, surface))+r"( piece \d+)*$")
    return [i for i, n in enumerate(rows) if want.match(n)]


def shown(surface):
    """the surfaces whose materials are on while this one is chosen: a weave lies over the paint"""
    return ("paint", surface) if surface in WOVEN else (surface,)


def body(car, doc, say=print):
    """build stage "body": body.glb and settings.json of the car that is about to be compiled"""
    chosen = zones_of(doc)
    if not chosen:
        return []
    import edits as E
    car = Path(car)
    f = E.Glb(car/"body.glb")
    g = f.g
    M = g["materials"]
    notes = []
    textures = {}
    built = []
    scale = {}                                              # mesh -> metres one unit of its points is in the car
    for x, m, _ in f.walk():
        if "mesh" in x:
            scale.setdefault(x["mesh"], float(np.linalg.norm(np.asarray(m, float)[:3, :3], axis=0).mean()) or 1.)
    for z in chosen:
        tag = re.compile(f"carpaint body pc {name_of(z)}"+r"(( piece \d+)*)$")
        mine = {i: tag.match(m.get("name", "")).group(1) for i, m in enumerate(M) if tag.match(m.get("name", ""))}
        mine = {i: v for i, v in mine.items() if any(p.get("material") == i for mesh in g["meshes"] for p in mesh["primitives"])}
        if not mine:
            notes.append(f"{z['name']}: no part of this car takes this color.")
            continue
        built.append(z)
        for i, rest in mine.items():
            M[i]["name"] = material_name(z, "paint")+rest
            for s in surfaces_of(z):
                if s == "paint":
                    continue
                if s not in textures:
                    textures[s] = f.add_picture(picture(s))
                new = material(f, s, textures[s], material_name(z, s)+rest)
                for k, mesh in enumerate(g["meshes"]):
                    mesh["primitives"] += [dict(laid(f, p, s, LIFT/scale.get(k, 1.) if s in WOVEN else 0.), material=new) for p in list(mesh["primitives"]) if p.get("material") == i]
    if not built:
        return notes
    g["buffers"][0]["byteLength"] = len(f.b)
    f.save(car/"body.glb")
    p = car/"settings.json"
    s = json.loads(p.read_text(encoding="utf-8-sig")) if p.exists() else {}
    s["own_zones"] = {name_of(z): NUMBERS[z["n"]-1] for z in built}
    s["area_kinds"] = {**s.get("area_kinds", {}), **{name_of(z): zone_paint(z) for z in built}}
    p.write_text(json.dumps(s, indent=1), encoding="utf-8")
    return notes


def lines(car, doc, hash, folder):
    """zonename|<hash>|<bit>|<name>, finish|.., and for a zone with more than one surface zonemat|<hash>|<bit>|<label>|<materials, counted from the end>|<1 = as built>"""
    chosen = zones_of(doc)
    if not chosen:
        return []
    there = zones.names(Path(car)/"body.glb")
    try:
        rows = [x["name"] for x in json.loads((Path(folder)/"package.json").read_text(encoding="utf-8")).get("materials", [])]
    except (OSError, ValueError, KeyError):
        rows = []
    out = []
    for z in chosen:
        if name_of(z) not in there:
            continue
        bit = bit_of(z)
        out.append(f"zonename|{hash}|{bit}|{z['name']}")
        if z["finish"] != "Standard":
            out.append(f"finish|{hash}|{bit}|{z['finish']}")
        have = [(s, [len(rows)-1-i for t in shown(s) for i in named(z, t, rows)]) for s in surfaces_of(z) if named(z, s, rows)]
        if len(have) > 1:
            out += [f"zonemat|{hash}|{bit}|{LABEL[s]}|{','.join(map(str, n))}|{int(s == z['surface'])}" for s, n in have]
    return out
