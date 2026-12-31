"""Make a body-only Forge project from a converted car.
usage: bodyonly.py <car folder> <settings.json>
settings: {"model","name","manufacturer","year","paint":[material numbers],"exclude":[node names]}
Leaves out source wheels and calipers, uses GTA VI's wheels, and gives the body paint the
neutral graphite colour that Forge connects to the game's own paint (repaintable)."""
import json, re, struct, sys
import numpy as np
from pathlib import Path
car = Path(sys.argv[1]); s = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
raw = (car/s.get("from", "vehicle.glb")).read_bytes()   # the launcher puts its changes into edit.glb first
n = struct.unpack_from("<I", raw, 12)[0]
g = json.loads(raw[20:20+n]); rest = raw[20+n:]
nodes = {x.get("name") for x in g["nodes"]}
missing = set(s["exclude"]) - nodes
assert not missing, f"no such parts: {missing}"
for x in g["nodes"]:
    if x.get("name") in s["exclude"]: x.pop("mesh", None)   # cut the part itself, not only its name
for nm, mi in s.get("drop", []):   # one layer (material number) of a part, "*" = of every part
    for x in g["nodes"]:
        if "mesh" in x and nm in ("*", x.get("name")):
            M = g["meshes"][x["mesh"]]; M["primitives"] = [q for q in M["primitives"] if q.get("material") != mi]
            if not M["primitives"]: x.pop("mesh")
if s.get("twins") or s.get("hubcut") or s.get("loose"):   # triangles that go: back side lying exactly on the paint; anything left around the wheel axles; loose: whole pieces in the space of a wheel (brakes), light pictures lying on the road
    import numpy as np
    src = Path(__file__).with_name("leftover.py").read_text(encoding="utf-8"); ns = dict(np=np, g=g, b=raw[28+n:]); exec(src[src.index("T={"):src.index("parts=[]")], ns)
    bin_ = bytearray(rest); L = []; R = [0.]; W = [np.array(w["center"], float) for w in json.loads((car/"import.vehicle").read_text(encoding="utf-8-sig"))["config"]["wheel_measurements"].values()]
    def walk(i, m, wheel=False):
        x = g["nodes"][i]; m = m @ ns["local"](x); wheel = wheel or x.get("name", "").startswith("wheel_")
        if "mesh" in x and wheel: v = np.concatenate([(np.c_[v, np.ones(len(v))] @ m.T)[:, 1] for q in g["meshes"][x["mesh"]]["primitives"] for v in [ns["acc"](q["attributes"]["POSITION"])]]); R.append(float(np.ptp(v))/2)
        if "mesh" in x and not x.get("name", "").startswith("wheel_"):
            for q in g["meshes"][x["mesh"]]["primitives"]:
                v = ns["acc"](q["attributes"]["POSITION"]); v = (np.c_[v, np.ones(len(v))] @ m.T)[:, :3]; f = ns["acc"](q["indices"]).reshape(-1, 3); L.append((x["name"], q, f, v[f]))
        for k in x.get("children", []): walk(k, m, wheel)
    for r in g["scenes"][g.get("scene", 0)]["nodes"]: walk(r, np.eye(4))
    key = lambda t: [tuple(sorted(map(tuple, np.round(k*2000).astype(int).tolist()))) for k in t]
    nor = lambda t: np.cross(t[:, 1]-t[:, 0], t[:, 2]-t[:, 0]); twin = {}
    for _, q, f, t in L:
        if q.get("material") in s.get("paint", []): twin.update(zip(key(t), nor(t)))
    seen = [q["indices"] for _, q, _, _ in L]; gone = {}; drop = {}
    if s.get("loose"):
        def pieces(t):                                       # number of the connected piece of every triangle
            _, k = np.unique(np.round(t.reshape(-1, 3), 4), axis=0, return_inverse=True); k = k.reshape(-1, 3); lab = np.arange(k.max()+1)
            while True:
                lo = lab[k].min(1); new = lab.copy(); np.minimum.at(new, k.ravel(), np.repeat(lo, 3)); new = new[new]
                if (new == lab).all(): return np.unique(lab[k[:, 0]], return_inverse=True)[1]
                lab = new
        H = W+[np.array(x["extras"]["pivot"], float) for x in g["nodes"] if re.fullmatch("wheel_[lr][fr]", x.get("name", "")) and (x.get("extras") or {}).get("pivot")]; road = float(np.median([w[1] for w in H[len(W):] or W]))-min(max(R), .5)
        for nm, q, f, t in L:
            if q.get("material") in s.get("paint", []) or not len(t): continue
            i = pieces(t); n = i.max()+1; lo, hi = np.full((n, 3), 9e9), np.full((n, 3), -9e9); np.minimum.at(lo, i, t.min(1)); np.maximum.at(hi, i, t.max(1)); bad = np.zeros(n, bool)
            for w in H: bad |= (abs((lo[:, 0]+hi[:, 0])/2-w[0]) < .24) & (hi[:, 0]-lo[:, 0] < .3) & (np.hypot(np.maximum(abs(lo[:, 1]-w[1]), abs(hi[:, 1]-w[1])), np.maximum(abs(lo[:, 2]-w[2]), abs(hi[:, 2]-w[2]))) < .29)
            m = g["materials"][q["material"]]["name"] if "material" in q else ""; high = hi[:, 1]-lo[:, 1]
            if re.search("lightsemissive|vehglass", m): bad |= (high < .015) & (hi[:, 1] < road+.09)        # the logo that a door lamp throws on the road
            if "badges" in m: bad |= (lo[:, 1] < road+.05) & ((high > .15) | (hi[:, 1] < road+.05)) & (np.maximum(hi[:, 0]-lo[:, 0], hi[:, 2]-lo[:, 2]) > .5)       # a painted shadow around the car
            drop[id(q)] = bad[i]
    for nm, q, f, t in L:
        cut = np.zeros(len(f), bool)
        if s.get("twins") and q.get("material") not in s.get("paint", []):
            nn = nor(t); cut |= np.array([k in twin and np.dot(twin[k], nn[i]) < 0 for i, k in enumerate(key(t))], bool)
        if s.get("hubcut"):
            c = t.mean(1)
            for w in W: cut |= (np.hypot(c[:, 1]-w[1], c[:, 2]-w[2]) < s["hubcut"]) & (abs(c[:, 0]-w[0]) < .22)
        if id(q) in drop: cut |= drop[id(q)]
        if not cut.any(): continue
        assert seen.count(q["indices"]) == 1, "shared index list"
        A = g["accessors"][q["indices"]]; V = g["bufferViews"][A["bufferView"]]; assert not V.get("byteStride")
        keep = f[~cut].astype({5121: "u1", 5123: "<u2", 5125: "<u4"}[A["componentType"]]).tobytes(); at = 8 + V.get("byteOffset", 0) + A.get("byteOffset", 0)
        bin_[at:at+len(keep)] = keep; A["count"] = int(3*(~cut).sum()); A.pop("min", None); A.pop("max", None); gone[nm] = gone.get(nm, 0) + int(cut.sum())
        if A["count"] == 0: q["_empty"] = True
    for x in g["nodes"]:
        if "mesh" in x:
            M = g["meshes"][x["mesh"]]; M["primitives"] = [q for q in M["primitives"] if not q.pop("_empty", 0)]
            if not M["primitives"]: x.pop("mesh")
    rest = bytes(bin_); print("triangles cut:", gone)
import io; from PIL import Image   # the game's texture tool refuses very small pictures: enlarge them
data = bytearray(rest[8:]); big = 0
for im in g.get("images", []):
    if "bufferView" not in im: continue
    V = g["bufferViews"][im["bufferView"]]; at = V.get("byteOffset", 0); q = Image.open(io.BytesIO(bytes(data[at:at+V["byteLength"]])))
    w, h = q.size; lo_, hi_ = min(w, h), max(w, h)
    tall = h > w and q.convert("RGBA").getchannel("A").getextrema()[0] < 255   # tall and see-through: refused too, made square
    if lo_ >= 16 and hi_ <= 4*lo_ and not tall: continue   # also very long narrow ones: at most 4 to 1
    if lo_ < 16: k = -(-32//lo_); w, h = w*k, h*k
    w, h = max(w, -(-h//4)), max(h, -(-w//4)); w = h if tall else w; o = io.BytesIO(); q.convert("RGBA").resize((w, h), Image.NEAREST if lo_ < 16 else Image.LANCZOS).save(o, "PNG"); o = o.getvalue()
    data += b"\0"*(-len(data) % 4); g["bufferViews"].append(dict(buffer=0, byteOffset=len(data), byteLength=len(o))); data += o; im.update(bufferView=len(g["bufferViews"])-1, mimeType="image/png"); big += 1
if big: data += b"\0"*(-len(data) % 4); g["buffers"][0]["byteLength"] = len(data); rest = struct.pack("<I", len(data)) + rest[4:8] + bytes(data); print("small, narrow or tall pictures reshaped:", big)
import re
G = ((38/255 + .055)/1.055)**2.4
done = []; nopic = []
for i, m in enumerate(g["materials"]):
    if i in s.get("paint", []):
        done.append(m["name"])
        m.clear()
        m.update(name="carpaint body %d" % len(done), pbrMetallicRoughness=dict(
            baseColorFactor=[G, G, G, 1.0], metallicFactor=0.0, roughnessFactor=0.3))
    elif str(i) in s.get("tint", {}):   # light leather that GTA V colors itself: made darker
        v = s["tint"][str(i)]; m.setdefault("pbrMetallicRoughness", {})["baseColorFactor"] = [v, v, v, 1.0]
    elif i in s.get("dark", []):   # painted parts that should stay dark grey (badges)
        m.clear(); m.update(name="carpaint dark %d" % i, pbrMetallicRoughness=dict(
            baseColorFactor=[G, G, G, 1.0], metallicFactor=0.0, roughnessFactor=0.3))
    elif "baseColorTexture" not in m.get("pbrMetallicRoughness", {}) and "baseColorFactor" not in m.get("pbrMetallicRoughness", {}) and not re.search("lightsemissive|dash_emissive|glass|licenseplate", m.get("name", "")):
        v = .02 if "vehicle_shuts" in m["name"] else .004   # the author's picture is one of GTA V's own (black, carbon): without it the game shows white
        m.setdefault("pbrMetallicRoughness", {}).update(baseColorFactor=[v, v, v, 1.0], metallicFactor=0.0, roughnessFactor=.4); nopic.append((m, v)); print("dark instead of white:", i, m["name"][:60])
    elif "lightsemissive" in m.get("name", "") and "script_rt" not in m["name"] and s.get("glow"):
        e = m.setdefault("extensions", {}).setdefault("KHR_materials_emissive_strength", {})   # same lamp glow on every car
        if e.get("emissiveStrength", 1) < s["glow"]: e["emissiveStrength"] = s["glow"]
        g["extensionsUsed"] = sorted({*g.get("extensionsUsed", []), "KHR_materials_emissive_strength"})
assert done or not s.get("paint"), "paint material not found"
for i, m in enumerate(g["materials"]):   # carbon has a clear coat: glossy, and never lighter than about 14 of 255 (matte and lighter it looks like grey plastic in the sun); "gloss" {material: roughness} for others
    pb = m.get("pbrMetallicRoughness", {}); r = s.get("gloss", {}).get(str(i), .3 if "carbon" in m.get("name", "") and "matt" not in m["name"] and "baseColorTexture" in pb else None)
    if r is None or i in s.get("paint", []): continue
    pb["roughnessFactor"] = r
    if "baseColorTexture" in pb and str(i) not in s.get("tint", {}):
        im = g["images"][g["textures"][pb["baseColorTexture"]["index"]]["source"]]; bv = g["bufferViews"][im["bufferView"]]; blob = rest[8:]; o0 = bv.get("byteOffset", 0); mean = np.asarray(Image.open(io.BytesIO(bytes(blob[o0:o0+bv["byteLength"]]))).convert("L")).mean()
        k = round(min(1., (14/max(mean, 1))**2.2), 3); pb["baseColorFactor"] = [k, k, k, 1.0]; print("glossy:", i, m["name"][:40], "roughness", r, "darkened to", k)
gloss = json.loads((car/"gloss.json").read_text("utf-8")) if (car/"gloss.json").is_file() else {}   # gta5gloss.py: how glossy the old game shows the part (cars converted before 28 Dec 2026)
for i, m in enumerate(g["materials"]):
    p = re.search(r" (\d+) launcher ", m.get("name", "")); k = int(p[1]) if p else i; r = gloss.get("roughness", {}).get(str(k)); pb = m.get("pbrMetallicRoughness", {})
    if r and pb.get("roughnessFactor") == .65 and m["name"].startswith(gloss["names"][k]): pb["roughnessFactor"] = r
if s.get("t_colors"):   # test only: each material its own bright color, to see in the game which part is which
    data = bytearray(rest[8:])
    for k, c in s["t_colors"].items():
        o = io.BytesIO(); Image.new("RGB", (64, 64), tuple(c)).save(o, "PNG"); o = o.getvalue(); data += b"\0"*(-len(data) % 4); g["bufferViews"].append(dict(buffer=0, byteOffset=len(data), byteLength=len(o))); data += o
        g["images"].append(dict(bufferView=len(g["bufferViews"])-1, mimeType="image/png")); g["textures"].append(dict(source=len(g["images"])-1)); m = g["materials"][int(k)]; m["pbrMetallicRoughness"].pop("baseColorFactor", None); m["pbrMetallicRoughness"]["baseColorTexture"] = dict(index=len(g["textures"])-1); nopic = [q for q in nopic if q[0] is not m]
    data += b"\0"*(-len(data) % 4); g["buffers"][0]["byteLength"] = len(data); rest = struct.pack("<I", len(data)) + rest[4:8] + bytes(data)
if nopic:   # a part with only a color: a real, slightly grainy dark picture
    data = bytearray(rest[8:]); tex = {}
    for m, v in nopic:
        if v not in tex:
            c = max(2, round(255*(1.055*v**(1/2.4)-.055))); A = np.full((64, 64, 3), c, "u1")
            if s.get("grain", 1): A = (A+np.random.default_rng(1).integers(-1, 2, (64, 64, 1))).astype("u1")
            o = io.BytesIO(); Image.fromarray(A).save(o, "PNG"); o = o.getvalue(); data += b"\0"*(-len(data) % 4)
            g["bufferViews"].append(dict(buffer=0, byteOffset=len(data), byteLength=len(o))); data += o
            g["images"].append(dict(bufferView=len(g["bufferViews"])-1, mimeType="image/png")); g["textures"].append(dict(source=len(g["images"])-1)); tex[v] = len(g["textures"])-1
        m["pbrMetallicRoughness"].pop("baseColorFactor"); m["pbrMetallicRoughness"]["baseColorTexture"] = dict(index=tex[v])
    data += b"\0"*(-len(data) % 4); g["buffers"][0]["byteLength"] = len(data); rest = struct.pack("<I", len(data)) + rest[4:8] + bytes(data); print("dark pictures added:", len(tex), "for", len(nopic), "materials")
if s.get("clear_glass"):   # the game lays its own glass picture (edge band, sticker) over the windscreen: all of it gets one clear spot of that picture
    B = bytearray(rest); n_ = 0
    for x in g["nodes"]:
        if "mesh" in x and x.get("name") == "windscreen":
            for q in g["meshes"][x["mesh"]]["primitives"]:
                if "glass" in g["materials"][q["material"]]["name"] and "TEXCOORD_0" in q["attributes"]:
                    k = g["accessors"][q["attributes"]["TEXCOORD_0"]]; w = g["bufferViews"][k["bufferView"]]; assert k["componentType"] == 5126
                    for i in range(k["count"]): struct.pack_into("<2f", B, 8+w.get("byteOffset", 0)+k.get("byteOffset", 0)+i*w.get("byteStride", 8), *s["clear_glass"])
                    n_ += k["count"]
    rest = bytes(B); print("windscreen points on a clear spot:", n_)
j = json.dumps(g, separators=(",", ":")).encode(); j += b" " * (-len(j) % 4)
(car/"body.glb.new").write_bytes(struct.pack("<4sIIII", b"glTF", 2, 20+len(j)+len(rest), len(j), 0x4E4F534A) + j + rest); (car/"body.glb.new").replace(car/"body.glb")
p = json.loads((car/"import.vehicle").read_text(encoding="utf-8-sig"))
p.update(source="body.glb", model=s["model"], name=s["name"], modelName=s["name"],
         manufacturer=s["manufacturer"], modelYear=s.get("year", ""),
         author=s.get("author", ""), license=s.get("license", ""))
c = p["config"]; c.update(wheel_source="native", import_mode="auto", exclude_nodes=s["exclude"])
for k, v in s.get("points", {}).items():   # measured wheel centres, where Forge guessed wrong
    for t in ("wheels", "wheel_measurements"):
        if k in c.get(t, {}): c[t][k].update({f: v for f in ("point", "center") if f in c[t][k]})
c.update(s.get("config", {})); p["fit"].update(s.get("fit", {}))
(car/"body.vehicle").write_text(json.dumps(p, indent=1), encoding="utf-8")
print("paint:", done, "| left out:", s["exclude"], "+ the four wheels")
