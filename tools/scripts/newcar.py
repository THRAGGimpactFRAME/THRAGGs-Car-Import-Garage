"""One step from a scanned download to a body-only car with a first draft of settings.json, a wheel check and a picture.
usage: newcar.py <download folder> <car folder> <maker> <name> <year> <author> <libertycity id> [model name in the archive]"""
import json, re, struct, subprocess, sys
from pathlib import Path
R = Path(__file__).resolve().parents[2]; PY = sys.executable; T = R/"tools/scripts"
dl, car = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(); maker, name, year, author, lc = sys.argv[3:8]; want = sys.argv[8:9]
def run(*a, need=True):
    p = subprocess.run([PY, "-I" if a[0] in ("parts.py", "bodyonly.py", "leftover.py") else "-B", str(T/a[0]), *map(str, a[1:])], cwd=R, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if need and p.returncode: sys.exit(f"{a[0]} failed: {(p.stdout + p.stderr)[-900:]}")
    return p.stdout + p.stderr
for f in dl.rglob("*"):
    if f.suffix.lower() in {".exe", ".dll", ".asi", ".bat", ".cmd", ".ps1", ".vbs", ".js", ".lnk", ".msi", ".scr"}: sys.exit(f"a program is in the download, look first: {f}")
car.mkdir(parents=True, exist_ok=True)
if not want:   # the archive can hold add-on parts too: take the biggest car model outside the parts folders
    text = run("forge.py", "gta5-list", dl); rows = [(int(m[1]), m[2]) for m in re.finditer(r"^\s*(\d+) (.+\.yft)\s*$", text, re.M) if not m[2].endswith("_hi.yft") and "vehiclemods" not in m[2] and "_mods.rpf" not in m[2]]
    for n, f in sorted(rows, reverse=True): print("model", n, f.rsplit("/", 1)[-1])
    big = {}
    for m in re.finditer(r"^\s*(\d+) (.+?)(_hi)?\.yft\s*$", text, re.M): big[m[2]] = max(big.get(m[2], 0), int(m[1]))
    want = [max(rows, key=lambda r: big[r[1][:-4]])[1].rsplit("/", 1)[-1]] if rows else []
print("taking", want); run("forge.py", "gta5-convert", dl, car, *want)
if want: out = run("kitparts.py", dl, car, Path(want[0]).stem, need=False); print(out)      # a painted body that the maker kept as a tuning part
d = (car/"vehicle.glb").read_bytes(); g = json.loads(d[20:20+struct.unpack_from("<I", d, 12)[0]]); use, tri = {}, {}
for x in g["nodes"]:
    if "mesh" not in x: continue
    for p in g["meshes"][x["mesh"]]["primitives"]:
        n = g["accessors"][p["indices"]]["count"]//3; u = use.setdefault(p.get("material", -1), {}); u[x["name"]] = u.get(x["name"], 0) + n; tri[x["name"]] = tri.get(x["name"], 0) + n
rim = re.compile(r"^(wheel|hub|suspension_|brake_?(disc|disk|cal)|cal+iper|rims?(?![a-z])|rim_|tyre|tire|rotor|disc|roda|felge|llanta|jante|pneu|reifen|disco|pin[cz]a|bremss|brembo|kolo|koleso|shina|supp?ort_[lr][fr])", re.I); rims = lambda n: bool(rim.match(n)) and not n.lower().startswith(("brakelight", "wheel_arch", "wheelarch"))
low = re.compile(r"_lowlod|_lod\d|_l[1-4]$|wheelmesh", re.I); gear = re.compile(r"^([1-9]|[NRPDS])$"); dials = {i for i, m in enumerate(g["materials"]) if re.search("script_rt|dials|emissive", m["name"])}      # simple copies for far away; digits of the gear that the old game shows one at a time
import sys as _s; _s.path.insert(0, str(R/"launcher")); from glb import Glb; import numpy as np
F = Glb(car/"vehicle.glb"); box = {}; W = {x["name"][-2:]: np.array(x["extras"]["pivot"], float) for x in g["nodes"] if re.fullmatch("wheel_[lr][fr]", x.get("name", "")) and (x.get("extras") or {}).get("pivot")}
for x, m, wheel in F.walk():
    if "mesh" in x and not wheel:
        v = np.concatenate([F.points(p, m) for p in g["meshes"][x["mesh"]]["primitives"]]); a = box.setdefault(x["name"], [v.min(0), v.max(0)]); a[0], a[1] = np.minimum(a[0], v.min(0)), np.maximum(a[1], v.max(0))
def at_wheel(n):
    """wholly inside the space of one wheel: brakes, hubs and rims under any name"""
    if n not in box: return False
    a, b = box[n]; return any((abs((a+b)/2-w)[0] < .2) and b[0]-a[0] < .34 and np.hypot(max(abs(a[1]-w[1]), abs(b[1]-w[1])), max(abs(a[2]-w[2]), abs(b[2]-w[2]))) < .36 for w in W.values())
cut = {n for n in tri if (rims(n) or low.search(n) or at_wheel(n)) and not re.match("wheel_[lr]", n.lower())} | {n for n in tri if gear.match(n) and all(p.get("material") in dials for x in g["nodes"] if x.get("name") == n and "mesh" in x for p in g["meshes"][x["mesh"]]["primitives"])}
extras = sorted((n for n in tri if n.lower().startswith("extra_") and n not in cut), key=lambda n: (len(n), n)); kept = []
for n in extras:   # two extras at the same place are two versions of one part: the first one stays
    a, b = box.get(n, (np.zeros(3), np.zeros(3))); size = lambda a, b: float(np.prod(np.maximum(b-a, .01)))
    two = next((k for k in kept if size(np.maximum(a, box[k][0]), np.maximum(np.minimum(b, box[k][1]), np.maximum(a, box[k][0]))) > .6*(size(a, b)+size(*box[k]))/1.6 and (np.minimum(b, box[k][1]) > np.maximum(a, box[k][0])-.005).all()), None) if n in box else None
    if two: cut.add(n); print(f"two versions of one optional part: {two} stays, {n} goes")
    elif n in box: kept.append(n)
cut = sorted(cut)
if kept: print("optional parts:", *kept)      # no @note: the launcher shows them on its page Parts
def meshlike(m):
    """a grille that the maker drew on window glass: a picture with clear holes and a solid net"""
    t = m.get("pbrMetallicRoughness", {}).get("baseColorTexture")
    if "vehglass" not in m["name"] or not t or not re.search(r"gri+l|mesh|honeycomb|rejilla|calandre|grade|gitter|reshet|ventil|\bnet\b", m["name"].split(" ", 1)[-1], re.I): return None
    import io; from PIL import Image
    v = g["bufferViews"][g["images"][g["textures"][t["index"]]["source"]]["bufferView"]]; o = v.get("byteOffset", 0); a = np.asarray(Image.open(io.BytesIO(bytes(F.b[o:o+v["byteLength"]]))).convert("RGBA")).copy(); h = a[..., 3]
    if (h < 30).mean() < .3 or (h > 225).mean() < .1: return None
    a[..., :3] = np.minimum(a[..., :3], 34); f = io.BytesIO(); Image.fromarray(a).save(f, "PNG"); return f.getvalue()
grilles = 0
for m in F.g["materials"]:
    p = meshlike(m)
    if p: print("grille, not glass:", m["name"]); m["name"] = m["name"].replace("vehicle_vehglass", "vehicle_mesh"); m.pop("alphaMode", None); m["pbrMetallicRoughness"] = dict(baseColorTexture=dict(index=F.add_picture(p)), metallicFactor=0., roughnessFactor=.65); grilles += 1
if grilles: F.save(car/"vehicle.glb"); g = F.g
paint = []; slots = {i: int(c[1]) if int(c[0]) == 2 else 0 for i, m in enumerate(g["materials"]) for c in [((m.get("extras") or {}).get("gta5") or {}).get("color")] if c and len(c) > 1}; first = any(slots.get(i) == 1 for i in use)      # which color of the old game a paint takes: 1 = the car's own
for i, m in enumerate(g["materials"]):
    if m["name"].startswith("vehicle_paint") and "baseColorTexture" not in m.get("pbrMetallicRoughness", {}):
        body = sum(n for k, n in use.get(i, {}).items() if not rims(k)); print("paint?", i, m["name"], body, dict(sorted(use.get(i, {}).items(), key=lambda k: -k[1])[:6]))
        paint.append((body, i))
if first and sum(n for n, i in paint if slots.get(i) == 1) > .3*max(paint)[0] if paint else False: top = max(paint)[0]; fixed = [(n, i) for n, i in paint if not slots.get(i) and n > .15*top]; paint = [(n, i) for n, i in paint if slots.get(i) == 1 and n > 20]+fixed; share = 0.; print("@note Some large painted parts have a color of their own in the car file. They take the body color too. You can change that on the page Colors.") if fixed else None      # all of the first color, however small, and large panels with a fixed color
else: share = .15
top = max(paint)[0] if paint else 0
s = dict(model="rcb_" + car.name.replace("-", "_"), name=name, manufacturer=maker, year=year, author=f"{author} (GTA V mod, libertycity {lc})", license="not stated; private use only",
         paint=sorted(i for n, i in paint if n > top*share), exclude=cut, glow=20, hubcut=.2, loose=True)
f = car/"settings.json"
if f.exists(): print("settings.json kept as it is")
else: f.write_text(json.dumps(s, indent=1), encoding="utf-8")
import os
if os.environ.get("FAST"): sys.exit()   # the launcher shows the car itself
print("paint", s["paint"], "cut", cut, "extras to look at", {e: tri[e] for e in extras}); print(run("bodyonly.py", car, f)[-500:]); print(run("leftover.py", car, need=False)[-2500:]); print(run("preview.py", car/"body.vehicle", car/"preview.png", need=False)[-300:])
