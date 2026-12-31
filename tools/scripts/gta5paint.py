"""gta5paint.py: the colors a GTA V model gets from its paint numbers, for the parts our steps do not make repaintable (dashboard, trim, second color, tinted pictures, mirrors).
A GTA V shader has matDiffuseColor: x = 2 means "the car's own color number y" (1 primary, 2 secondary, 3 pearl, 4 wheels, 6 interior trim, 7 dashboard; 5 = the picture as it is), 0..1 = the picture times that color.
New cars: forge.py gta5-convert gives painter(download, model) to gta5_convert.convert(..., colorize=...); every material of vehicle.glb gets its color and a note extras.gta5.
Finished cars: apply(car folder, write=False) -> report, a list of dict(material, name, source, layer, before, after, area, nodes). Works on body.glb; write=True changes it. Once per body.glb (asset.extras.gta5paint).
  gta5paint.py <car>...            look only                  gta5paint.py --write <car folder>...   changes body.glb
  gta5paint.py --source <car>...   reads the shaders of the model again: tools/logs/gta5-paint/<car>.json (needed once for cars converted before 2026-12-26 12:00)
Plain parts in the primary color that are not car paint yet (door frames, inner side of the hood) become car paint (carpaint body N), so they follow a new color.
Untouched: car paint (carpaint ...), lamps, glass, liveries, number plates, wheels."""
import sys, json, re, struct, io, copy
from pathlib import Path
import numpy as np
R = Path(__file__).resolve().parents[2]; NOTES = R/"tools/logs/gta5-paint"
LAYER = {1: 0, 2: 1, 3: 2, 4: 3, 6: 4, 7: 5}; WORD = {1: "primary", 2: "secondary", 3: "pearl", 4: "wheels", 5: "picture", 6: "trim", 7: "dashboard"}
SKIP = re.compile(r"^carpaint|^picture |livery|lightsemissive|dash_emissive|vehglass|licenseplate|script_rt|^vehicle_tire", re.I)      # script_rt: the old game draws needles there
MIRROR = re.compile(r"mirror", re.I); NOMIRROR = re.compile(r"mirror ?(frame|case|cap|cover|shell|housing|body|arm)|carbon|paint", re.I)
GLASS = dict(baseColorFactor=[.30, .30, .31, 1.], metallicFactor=1., roughnessFactor=.04)      # side mirrors and the one inside: neutral, reflects the sky
lin = lambda x: np.where(np.asarray(x, float) <= .04045, np.asarray(x, float)/12.92, ((np.asarray(x, float)+.055)/1.055)**2.4)
srgb = lambda x: np.where(np.asarray(x, float) <= .0031308, np.asarray(x, float)*12.92, 1.055*np.clip(x, 0, None)**(1/2.4)-.055)
PAINT = ((38/255+.055)/1.055)**2.4      # the gray that forge.py takes for body paint
hexa = lambda c: "%02x%02x%02x" % tuple(int(round(255*min(1., max(0., float(x))))) for x in srgb(c))

# ---------- what the model says ----------
def shader_color(shader):
    """[x, y, z] of matDiffuseColor of a shader (XML of the reader), or None"""
    p = shader.find("Parameters/Item[@name='matDiffuseColor']")
    if p is None: return None
    try: v = [float(p.get(k, "0")) for k in "xyz"]
    except ValueError: return None
    return v if np.isfinite(v).all() else None
def layer_of(v):
    """number of the car color, or 0 for a plain multiplier"""
    return int(round(v[1])) if v and abs(v[0]-2) < .01 and 1 <= round(v[1]) <= 7 and abs(v[1]-round(v[1])) < .01 else 0
def factor_of(v, colors):
    """linear color to multiply the picture with; None = the picture as it is"""
    n = layer_of(v)
    if n: return None if n == 5 or not colors else lin(np.array(colors[LAYER[n]])/255.).tolist()
    if not v or min(v) < 0 or max(v) > 1 or min(v) > .995 or max(v) == 0: return None       # all 0: left at its zero value by the author's tool, the game would show black for everything
    return lin(v).tolist()
def car_colors(download, model):
    """the six colors of the car (sRGB 0..255) from carvariations.meta and its palette; [] when the file does not say"""
    import gta5color
    try: return gta5color.color_of(download, model).get("colors") or []
    except Exception as e: print("gta5paint: no colors:", e); return []
def neutral(c):   # forge.py takes a plain part of exactly this gray for body paint (automotive.graphite_profile)
    return c if max(abs(255*float(x)-38) for x in srgb(c)) > 4 else [float(x) for x in lin([.13]*3)]
def known_plain(name, v):
    """a material without a picture: is it one color? Paint is. Of another one the picture is missing in the file; only a car color says enough then"""
    return name.startswith("vehicle_paint") or bool(layer_of(v))
def is_mirror(name): return bool(MIRROR.search(name)) and not NOMIRROR.search(name) and not SKIP.search(name)
def colorize(m, v, colors):
    """gives a new material (glTF) the color of the model; True when something changed"""
    name = m.get("name", ""); b = m.setdefault("pbrMetallicRoughness", {})
    if SKIP.search(name): return False
    if is_mirror(name): b.pop("baseColorTexture", None); b.update(copy.deepcopy(GLASS)); m.pop("normalTexture", None); return True
    f = factor_of(v, colors)
    if f is None or "baseColorTexture" not in b and not known_plain(name, v): return False
    b["baseColorFactor"] = [*(f if "baseColorTexture" in b else neutral(f)), 1.]; return True
def painter(download, model):
    """for gta5_convert.convert(files, key, glb, painter(download, model)); never stops the conversion"""
    colors = car_colors(download, Path(str(model)).stem.removesuffix("_hi")) or [[8, 8, 8]]*6
    def paint(material, shader):
        v = shader_color(shader)
        if v is None and not is_mirror(material.get("name", "")): return
        f = factor_of(v, colors); material["extras"] = dict(gta5=dict(color=v, **(dict(factor=[round(x, 6) for x in f]) if f else {}))); colorize(material, v, colors)
    paint.colors = colors; return paint

# ---------- cars converted without the notes: read the model again ----------
PARTS = {"challenger": [f"hellcat_arch_1{c}" for c in "abcdefg"], "durango-170": ["mz2_bshell_1"]}      # tuning parts merged by addpart.py
def base(name): return name.rsplit(" ~", 1)[0]
def glb(path):
    """description and data of a .glb"""
    b = Path(path).read_bytes(); n, = struct.unpack_from("<I", b, 12); return json.loads(b[20:20+n]), bytearray(b[28+n:])
def where(car): return car if isinstance(car, Path) else Path(car) if Path(car).is_dir() else R/"cars"/car
def triangles(c, only=None):
    """{material: corners of its triangles, n x 3 x 3} of a lightglass.Car, in the axes of the car"""
    out = {}
    for mi, M in enumerate(c.j["meshes"]):
        if mi not in c.where: continue
        w = c.where[mi]
        for p in M["primitives"]:
            i = p.get("material")
            if i is None or p.get("mode", 4) != 4 or (only is not None and i not in only): continue
            v = c.raw(p["attributes"]["POSITION"]).astype(float)@w[:3, :3].T+w[:3, 3]; ix = (c.raw(p["indices"]) if "indices" in p else np.arange(len(v))).reshape(-1, 3).astype(np.int64); out.setdefault(i, []).append(v[ix])
    return {i: np.concatenate(L) for i, L in out.items()}
def codes(t, shape=False):
    """one number per triangle: its place (.5 mm) or, wherever it stands, its shape (.1 mm)"""
    q = np.sort(np.linalg.norm(t-np.roll(t, 1, 1), axis=2), 1)/1e-4 if shape else t.mean(1)/5e-4
    q = np.round(q).astype(np.int64)+(1 << 20); return (q[:, 0] << 42)+(q[:, 1] << 21)+q[:, 2]
PICKED = re.compile(r" (\d+) launcher (off|inside |window )")      # a copy that launcher/edits.py made of material <number>
def pair(new, old, names_new, names_old, note, wanted):
    """{number of a material in the new file: number in the old one}: same name, and where several have it and note[] differs, the one with most triangles in common"""
    out = {}; by = {}
    for i, n in enumerate(names_old): by.setdefault(n, []).append(i)
    T = {}; O = {}
    def tri(c, i, store):
        if i not in store: store[i] = triangles(c, {i}).get(i, np.zeros((0, 3, 3)))
        return store[i]
    for j in wanted:
        p = PICKED.search(names_new[j])
        if p and int(p[1]) < len(names_old): out[j] = int(p[1]); continue
        L = by.get(names_new[j], [])
        if not L: continue
        if len({json.dumps(note[i]) for i in L}) == 1: out[j] = j if j in L else L[0]; continue
        t = tri(new, j, T); best = (0, 0)
        for shape in (False, True):
            k = codes(t, shape); best = max((int(np.isin(k, codes(tri(old, i, O), shape)).sum()), i == j, i) for i in L if len(tri(old, i, O))) if len(k) and any(len(tri(old, i, O)) for i in L) else (0, 0)
            if best[0] > .3*len(k): break
        if best[0]: out[j] = best[-1]
        elif j in L: out[j] = j
    return out
def shaders_of(root):
    """the same list from the tree of the built-in reader"""
    rows = []
    for x in root.find("Drawable/ShaderGroup/Shaders"):
        tex = {q.get("name", "").lower(): q.findtext("Name", "").lower() for q in x.findall("Parameters/Item") if q.get("type") == "Texture"}; rows.append((x.findtext("Name", "").lower()+" "+tex.get("diffusesampler", ""), shader_color(x)))
    near = set()
    for D in ([root.find("Drawable")], [d for d in root.findall("Physics/LOD1/Children/Item/Drawable")]):
        near |= next((u for t in ("High", "Medium", "Low", "VeryLow") for u in [{int(e.get("value")) for d in D for e in d.findall(f"DrawableModels{t}/Item/Geometries/Item/ShaderIndex")}] if u), set())
    return [(*r, i in near) for i, r in enumerate(rows)]
def shaders(data, tmp):
    """[(material name as gta5_convert.py gives it, matDiffuseColor or None, used by the nearest detail level)] of a .yft; reads piece by piece, so it needs little memory"""
    import subprocess, xml.etree.ElementTree as ET, gta5_convert
    if gta5_convert.built_in(): return shaders_of(gta5_convert.read_source({"model.yft": data}, Path(tmp)))
    F = R/"src/vehicle-forge/tools/gta5/bin/Release/net8.0/Read.dll"; tmp = Path(tmp); (tmp/"model.yft").write_bytes(data)
    p = subprocess.run(["dotnet", str(F), "model.yft"], cwd=tmp, capture_output=True, timeout=240, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if p.returncode: raise ValueError("reader: "+p.stderr.decode(errors="replace")[:300])
    rows, used, path = [], {}, []
    class Clean(io.RawIOBase):   # without control characters
        def __init__(s, f): s.f = f
        def readable(s): return True
        def readinto(s, b): d = s.f.read(len(b)).translate(BLANK); b[:len(d)] = d; return len(d)
    with open(tmp/"model.yft.xml", "rb") as f:
        for ev, e in ET.iterparse(io.BufferedReader(Clean(f), 1 << 20), events=("start", "end")):
            if ev == "start": path.append(e.tag); continue
            path.pop()
            if e.tag == "Shaders" and path == ["Fragment", "Drawable", "ShaderGroup"]:
                for x in e:
                    tex = {q.get("name", "").lower(): q.findtext("Name", "").lower() for q in x.findall("Parameters/Item") if q.get("type") == "Texture"}; rows.append((x.findtext("Name", "").lower()+" "+tex.get("diffusesampler", ""), shader_color(x)))
            elif e.tag == "ShaderIndex":
                tier = next((q for q in path if q.startswith("DrawableModels")), ""); main = path[1:2] == ["Drawable"]; lod = "Physics" not in path or "LOD1" in path
                if lod and tier: used.setdefault((main, tier), set()).add(int(e.get("value")))
            if e.tag in ("Data", "Item", "Geometries", "VertexBuffer", "IndexBuffer") and "ShaderGroup" not in path: e.clear()
    near = set()
    for main in (True, False): near |= next((used[main, "DrawableModels"+t] for t in ("High", "Medium", "Low", "VeryLow") if (main, "DrawableModels"+t) in used), set())
    return [(*r, i in near) for i, r in enumerate(rows)]
BLANK = bytes(32 if i < 32 and i not in (9, 10, 13) else i for i in range(256))
def align(names, rows):
    """number of the shader of each material: the converter keeps the order and leaves out shaders that nothing uses"""
    import difflib
    full = [r[0] for r in rows]; keep = [i for i, r in enumerate(rows) if r[2]]; role = re.compile(r" (headlight|daytime|taillight|indicator|brakelight|reverse|\w+) \d+$")
    if [full[i] for i in keep] == names[:len(keep)]: return {k: i for k, i in enumerate(keep)}, "same list"
    out = {}
    for a, b, n in difflib.SequenceMatcher(None, names, [full[i] for i in keep], False).get_matching_blocks(): out.update({a+k: keep[b+k] for k in range(n)})
    return out, "compared"
def source(car, download=None, say=print):
    """writes tools/logs/gta5-paint/<car>.json: the color setting of every material of vehicle.glb"""
    F = R/"src/vehicle-forge"; sys.path[:0] = [str(p) for p in (F, F/"studio", F/"compiler", F/"research", R/"tools/scripts") if str(p) not in sys.path]
    import gta5_convert, tempfile; from gta5_archive import discover
    folder = where(car); name = folder.name; model = json.loads((folder/"import.vehicle").read_text("utf-8-sig"))["model"]; known = json.loads((R/"tools/logs/model-colors.json").read_text("utf-8")).get(name, {})
    own = json.loads((folder/"launcher.json").read_text("utf-8")).get("download") if (folder/"launcher.json").is_file() else None; d = R/"downloads"/(download or own or known.get("download") or name)
    names = [m.get("name", "") for m in glb(folder/"vehicle.glb")[0]["materials"]]; row = [None]*len(names); files = discover(next((x for x in (d/"unpacked", d/"x") if x.is_dir() and any(x.rglob("*.rpf"))), d)); pick = {}      # an archive that tar can not read whole was unpacked by hand
    for want in [model, *PARTS.get(name, [])]:
        key = next(k for k, _ in gta5_convert.models(files) if Path(k).stem.removesuffix("_hi") == want.lower()); stem = key[:-4].removesuffix("_hi"); pick[want] = files.get(stem+"_hi.yft", files[key])
    del files
    for want, data in pick.items():
        with tempfile.TemporaryDirectory(dir=R/"tools/scratch-inside") as tmp: S = shaders(data, tmp)
        if want == model:
            at, how = align(names, S)
            for i, k in at.items(): row[i] = dict(color=S[k][1], model=want, shader=k)
        else:   # merged parts come after the car's own materials; the same name with another setting stays open
            how = "by name"
            for i, n in enumerate(names):
                c = {json.dumps(r[1]) for r in S if r[0] == n}
                if row[i] is None and c: row[i] = dict(color=json.loads(c.pop()), model=want, sure=not c)
        say(name, want, len(S), "shaders,", how, sum(r is not None for r in row), "of", len(row), "materials known", flush=True)
    colors = car_colors(d, model); NOTES.mkdir(exist_ok=True); lost = [f"{i} {n}" for i, (n, r) in enumerate(zip(names, row)) if r is None and not SKIP.search(n)]; doubt = [f"{i} {names[i]}" for i, r in enumerate(row) if r and not r.get("sure", True)]
    (NOTES/(name+".json")).write_text(json.dumps(dict(model=model, download=d.name, colors=colors, lost=lost, doubt=doubt, names=names, materials=row)), encoding="utf-8"); say(name, "colors", colors, "| not found:", lost, "| more than one setting:", doubt, flush=True); return row

# ---------- finished cars ----------
TAG = re.compile(r"( ~(?:is|id|it))[0-9a-f]{6}$")
def settings(car, v, say=print):
    """per material of vehicle.glb its matDiffuseColor (None: unknown) and the color that means on this car (None: the picture as it is)"""
    name = car.name; f = NOTES/(name+".json"); names = [m.get("name", "") for m in v.M]; d = json.loads(f.read_text("utf-8")) if f.is_file() else None
    E = [m.get("extras", {}).get("gta5", {}) for m in v.M]
    if any(E): return [e.get("color") for e in E], [e.get("factor") for e in E]      # converted with painter()
    if not d or d["names"] != names: d = next((x for x in (json.loads(g.read_text("utf-8")) for g in sorted(NOTES.glob("*.json"))) if x["names"] == names), None)      # the same model under another name (Trackhawk variants)
    if not d: source(car, say=say); d = json.loads(f.read_text("utf-8"))
    if d["names"] != names: raise ValueError("vehicle.glb is not the file these notes were made from")
    N = [r and r["color"] for r in d["materials"]]; return N, [factor_of(x, d["colors"]) for x in N]
def average(c, parts):
    """average color (linear, area-weighted) and area of these parts [(mesh, primitive)] as the picture of their material shows it, without baseColorFactor"""
    S = np.zeros(3); W = 0.
    for mi, p in parts:
        w = c.where[mi]; v = c.raw(p["attributes"]["POSITION"]).astype(float)@w[:3, :3].T; ix = (c.raw(p["indices"]) if "indices" in p else np.arange(len(v))).reshape(-1, 3).astype(np.int64); t = v[ix]
        a = np.linalg.norm(np.cross(t[:, 1]-t[:, 0], t[:, 2]-t[:, 0]), axis=1)/2+1e-12; ref = c.M[p["material"]].get("pbrMetallicRoughness", {}).get("baseColorTexture"); W += a.sum()
        if not ref: S += a.sum(); continue
        im = lin(c.picture(ref)/255.); key = f"TEXCOORD_{ref.get('texCoord', 0)}"
        if key not in p["attributes"]: S += im.mean((0, 1))*a.sum(); continue
        u = c.raw(p["attributes"][key]).astype(float)[ix]; u = np.nan_to_num(np.concatenate([u.mean(1), *(u[:, k]*.6+u[:, (k+1) % 3]*.2+u[:, (k+2) % 3]*.2 for k in range(3))]))%1
        S += (im[(u[:, 1]*im.shape[0]).astype(int) % im.shape[0], (u[:, 0]*im.shape[1]).astype(int) % im.shape[1]]*np.tile(a, 4)[:, None]).sum(0)/4
    return S/max(W, 1e-12), W
def flat(c, i, parts):
    """does this material show one white all over? (many authors use a white picture and let the car color do the rest)"""
    ref = c.M[i].get("pbrMetallicRoughness", {}).get("baseColorTexture"); return not ref or bool(np.percentile(c.picture(ref), 2) > 225)
def offered(v):
    """paint materials that newcar.py proposes as body color: one of them that is not body color now was left out by hand"""
    n = {}
    for mi, M in enumerate(v.j["meshes"]):
        if mi in v.where and not re.match(r"^(wheel|hub|suspension_|brake_?(disc|disk|cal)|cal+iper|rim|tyre|tire|rotor|disc)", v.node.get(mi, ""), re.I):
            for p in M["primitives"]:
                i = p.get("material"); m = v.M[i] if i is not None else {}
                if m.get("name", "").startswith("vehicle_paint") and "baseColorTexture" not in m.get("pbrMetallicRoughness", {}): n[i] = n.get(i, 0)+v.A[p["indices"]]["count"]
    return {i for i, k in n.items() if k > .15*max(n.values())}
def plain(c, color):
    """number of a new texture of one color with a little grain, like the dark ones of bodyonly.py"""
    from PIL import Image
    A = np.clip(np.round(255*srgb(color)).astype(int)+np.random.default_rng(1).integers(-1, 2, (64, 64, 1)), 1, 255).astype("u1"); o = io.BytesIO(); Image.fromarray(A).save(o, "PNG"); d = o.getvalue(); j = c.j
    c.B += bytes(-len(c.B) % 4); c.V.append(dict(buffer=0, byteOffset=len(c.B), byteLength=len(d))); c.B += d; j.setdefault("images", []).append(dict(bufferView=len(c.V)-1, mimeType="image/png")); j.setdefault("textures", []).append(dict(source=len(j["images"])-1)); return len(j["textures"])-1
def apply(car, write=False, out=None, say=print):
    """gives the parts of a finished car the color of the model -> list of changes. Changes body.glb (or writes to out) only with write=True, once per file"""
    import lightglass
    car = where(car).resolve(); c = lightglass.Car(str(car/"body.glb")); X = c.j["asset"].setdefault("extras", {})
    if X.get("gta5paint"): return []
    if not (car/"vehicle.glb").is_file(): say(f"{car.name}: no vehicle.glb, colors stay as they are"); return []
    v = lightglass.Car(str(car/"vehicle.glb")); use = {}; new_pic = {}; rows = []
    try: note, factor = settings(car, v, say)
    except Exception as e: say(f"{car.name}: the colors of the model can't be read, they stay as they are ({type(e).__name__}: {e})"); return []
    glossy = json.loads((car/"settings.json").read_text("utf-8")).get("gloss", {}) if (car/"settings.json").is_file() else {}
    for mi, M in enumerate(c.j["meshes"]):
        if mi not in c.where: continue
        for p in M["primitives"]:
            if "material" in p and p.get("mode", 4) == 4 and mi not in c.shared and (c.A[p["indices"]] if "indices" in p else c.A[p["attributes"]["POSITION"]])["count"] >= 3: use.setdefault(p["material"], []).append((mi, p))
    was = [m.get("name", "") for m in v.M]; now = [base(m.get("name", "")) for m in c.M]; todo = [i for i in sorted(use) if not SKIP.search(now[i])]
    hand = offered(v); bodies = sum(m.get("name", "").startswith("carpaint body") for m in c.M)
    for i, k in pair(c, v, now, was, note, todo).items():
        m = c.M[i]; b = m.setdefault("pbrMetallicRoughness", {}); old = copy.deepcopy(b); f = factor[k]; mirror = is_mirror(now[i])
        if f is None and not mirror or not mirror and "baseColorTexture" not in v.M[k].get("pbrMetallicRoughness", {}) and not known_plain(now[i], note[k]): continue
        pic0, area = average(c, use[i]); before = pic0*np.array(b.get("baseColorFactor", [1]*4)[:3])
        blank = "baseColorTexture" not in v.M[k].get("pbrMetallicRoughness", {})
        if not mirror and layer_of(note[k]) == 1 and k not in hand and not PICKED.search(now[i]) and bodies and (blank or flat(c, i, use[i])):      # door frames, inner side of hood and doors: they follow the paint of the car, so they become car paint
            tag = m["name"]; bodies += 1; m.clear(); m.update(name=f"carpaint body {bodies}", pbrMetallicRoughness=dict(baseColorFactor=[PAINT]*3+[1.], metallicFactor=0., roughnessFactor=.3))
            rows.append(dict(material=i, name=m["name"]+" <- "+tag, source=k, layer="car paint", before=hexa(before), after=hexa(f), area=round(area, 3), nodes=sorted({c.node[mi] for mi, _ in use[i]})[:6])); continue
        if mirror: b.pop("baseColorTexture", None); b.update(copy.deepcopy(GLASS)); m.pop("normalTexture", None); after = np.array(GLASS["baseColorFactor"][:3])
        elif blank:      # a paint without a picture: bodyonly.py gave it a dark one instead of white
            key = hexa(f); after = np.array(f); b.pop("baseColorFactor", None); b.pop("baseColorTexture", None)
            if all("TEXCOORD_0" in p["attributes"] for _, p in use[i]):
                if key not in new_pic: new_pic[key] = plain(c, f)
                b["baseColorTexture"] = dict(index=new_pic[key])
            else: b["baseColorFactor"] = [*neutral(f), 1.]
        else:
            g = np.array(b.get("baseColorFactor", [1]*4)[:3])
            if "carbon" in now[i] and np.ptp(srgb(f)) < .06: continue      # carbon: bodyonly.py has set its darkness
            g = g if ("carbon" in now[i] or str(k) in glossy) and np.ptp(g) < 1e-6 else np.ones(3)      # carbon was made darker by bodyonly.py: stays so
            b["baseColorFactor"] = [*(g*np.array(f)).tolist(), 1.]; after = pic0*b["baseColorFactor"][:3]
        if b == old or hexa(before) == hexa(after) and not mirror: m["pbrMetallicRoughness"] = old; continue
        if TAG.search(m["name"]): m["name"] = TAG.sub(lambda q: q[1]+hexa(after), m["name"])      # the shop's color of the part (lightglass.py)
        n = layer_of(note[k]); rows.append(dict(material=i, name=m["name"], source=k, layer="mirror" if mirror else WORD.get(n, "multiplier"), before=hexa(before), after=hexa(after), area=round(area, 3), nodes=sorted({c.node[mi] for mi, _ in use[i]})[:6]))
    if write:
        X["gta5paint"] = 1; c.save(str(out or car/"body.glb"))
    return rows
def table(car, rows): return "\n".join([f"{car}: {len(rows)} materials"]+[f"  {r['material']:>3} {r['layer']:<10} {r['before']} -> {r['after']}  {r['area']:6.3f} m2  {r['name'][:62]}  {','.join(r['nodes'])[:80]}" for r in rows])

if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if x[:2] != "--"]
    if "--source" in sys.argv:
        for c in a:
            try: source(c)
            except Exception as e: print(c, "FAILED", type(e).__name__, e, flush=True)
    else:
        for c in a:
            try: print(table(c, apply(c, "--write" in sys.argv)), flush=True)
            except Exception as e: print(c, "FAILED", type(e).__name__, e, flush=True)
