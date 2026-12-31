"""Merge a tuning part (its own .yft in the download) into a car's vehicle.glb: meshes, materials and pictures.
For cars whose painted outer shell, bumper or hood is a separate part, so that the main model shows bare inner metal there.
usage: addpart.py <car folder> <part folder or .glb>[@bone] ... [--move x,y,z] [--skip material,...] [--check]
  1. forge.py gta5-convert <download folder> <scratch folder> <part>.yft      (each part in a scratch folder of its own)
  2. addpart.py cars/<car> <scratch folder>
  3. put the new paint numbers (printed) into "paint" of settings.json, then bodyonly.py and livery.py as usual
@bone: the bone of the car the part hangs on (<bone> or <collisionBone> of the part in the download's carcols.meta; default chassis).
GTA V puts the part's zero point on that bone, so the part moves by the bone's pivot. @bone~0: the part is already in place (some makers do that).
The untouched car is kept as vehicle-base.glb and every run starts from it: running twice adds nothing twice. Material and part
numbers of the car stay the same, new ones come after them; materials that are exactly equal to one of the car's are shared.
--crumbs mm:part,part[;mm:part]: also cuts loose bits smaller than that many millimetres from these parts (specks of a badly thinned badge).
--backs mm:part,part: sheets modelled twice, front and back in exactly the same place (doors, splitters): the side that faces the
  inside of the car is moved that many millimetres along its own normals, so the two never fight for the same pixels.
Prints how well the part meets the car's own paint (--check: only that, writes nothing)."""
import argparse, copy, hashlib, json, struct
from pathlib import Path
import numpy as np
T = {5120: "i1", 5121: "u1", 5122: "<i2", 5123: "<u2", 5125: "<u4", 5126: "<f4"}; W = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}
def load(p):
    d = Path(p).read_bytes(); assert d[:4] == b"glTF", p; n = struct.unpack_from("<I", d, 12)[0]; m = struct.unpack_from("<I", d, 20+n)[0]
    return json.loads(d[20:20+n]), bytearray(d[28+n:28+n+m])
def save(p, g, b):
    b += b"\0"*(-len(b) % 4); g["buffers"] = [dict(byteLength=len(b))]; j = json.dumps(g, separators=(",", ":")).encode(); j += b" "*(-len(j) % 4)
    Path(p).write_bytes(struct.pack("<4sIIII", b"glTF", 2, 28+len(j)+len(b), len(j), 0x4E4F534A)+j+struct.pack("<II", len(b), 0x4E4942)+b)
def acc(g, b, i):
    a = g["accessors"][i]; v = g["bufferViews"][a["bufferView"]]; t = np.dtype(T[a["componentType"]]); w = W[a["type"]]
    return np.ndarray((a["count"], w), t, b, v.get("byteOffset", 0)+a.get("byteOffset", 0), (v.get("byteStride") or t.itemsize*w, t.itemsize)).copy()
def local(x):
    if "matrix" in x: return np.array(x["matrix"], float).reshape(4, 4).T
    X, Y, Z, w = x.get("rotation", [0, 0, 0, 1]); m = np.eye(4)
    m[:3, :3] = [[1-2*(Y*Y+Z*Z), 2*(X*Y-Z*w), 2*(X*Z+Y*w)], [2*(X*Y+Z*w), 1-2*(X*X+Z*Z), 2*(Y*Z-X*w)], [2*(X*Z-Y*w), 2*(Y*Z+X*w), 1-2*(X*X+Y*Y)]]
    m[:3, :3] *= np.array(x.get("scale", [1, 1, 1])); m[:3, 3] = x.get("translation", [0, 0, 0]); return m
def meshes(g):
    out = []
    def walk(i, m):
        x = g["nodes"][i]; m = m @ local(x)
        if "mesh" in x: out.append((x, m))
        for k in x.get("children", []): walk(k, m)
    for r in g["scenes"][g.get("scene", 0)]["nodes"]: walk(r, np.eye(4))
    return out
def sort_of(m): return "paint" if m["name"].startswith("vehicle_paint") and "baseColorTexture" not in m.get("pbrMetallicRoughness", {}) else "other"
def print_of(g, b, m):
    """a material's content without its numbers: equal prints = the same look"""
    def go(o):
        if isinstance(o, dict): return {k: (pic(v) if k == "index" else go(v)) for k, v in o.items()}
        return [go(v) for v in o] if isinstance(o, list) else o
    def pic(i):
        t = g["textures"][i]; v = g["bufferViews"][g["images"][t["source"]]["bufferView"]]; o = v.get("byteOffset", 0)
        return hashlib.sha256(bytes(b[o:o+v["byteLength"]])).hexdigest()+json.dumps(g["samplers"][t["sampler"]] if "sampler" in t else 0)
    return json.dumps(go(m), sort_keys=True)
def crumbs(g, b, mm, wanted):
    """cuts pieces that touch nothing else of the same part and are smaller than mm in every direction"""
    for x, m in meshes(g):
        if x["name"] not in wanted: continue
        pr = g["meshes"][x["mesh"]]["primitives"]; V, F, at = [], [], 0
        for p in pr: v = acc(g, b, p["attributes"]["POSITION"]).astype(float); V.append((np.c_[v, np.ones(len(v))] @ m.T)[:, :3]); F.append(acc(g, b, p["indices"]).reshape(-1, 3).astype(int)+at); at += len(v)
        v, f = np.concatenate(V), np.concatenate(F); _, w = np.unique(np.round(v, 4), axis=0, return_inverse=True); q = w.ravel()[f]; lab = np.arange(q.max()+1)
        while True:
            lo = lab[q].min(1); new = lab.copy(); np.minimum.at(new, q.ravel(), np.repeat(lo, 3)); new = new[new]
            if (new == lab).all(): break
            lab = new
        l = lab[q[:, 0]]; lo, hi = np.full((len(lab), 3), 9e9), np.full((len(lab), 3), -9e9); t = v[f]; np.minimum.at(lo, l, t.min(1)); np.maximum.at(hi, l, t.max(1)); cut = ((hi-lo).max(1) < mm/1000)[l]; i = 0
        for p, k in zip(pr, F):
            c = cut[i:i+len(k)]; i += len(k)
            if not c.any(): continue
            a = dict(g["accessors"][p["indices"]]); old = acc(g, b, p["indices"]).reshape(-1, 3)[~c]; b += b"\0"*(-len(b) % 4); g["bufferViews"].append(dict(buffer=0, byteOffset=len(b), byteLength=old.nbytes, target=34963)); b += old.tobytes()
            for z in ("min", "max", "byteOffset"): a.pop(z, None)
            a.update(bufferView=len(g["bufferViews"])-1, count=old.size); g["accessors"].append(a); p["indices"] = len(g["accessors"])-1
        g["meshes"][x["mesh"]]["primitives"] = [p for p in pr if g["accessors"][p["indices"]]["count"]]; print("crumbs cut from", x["name"], int(cut.sum()), "triangles in", len(np.unique(l[cut])), "bits")
def backs(g, b, mm, wanted):
    for x, m in meshes(g):
        if x["name"] not in wanted: continue
        assert np.allclose(m[:3, :3], np.eye(3)), "turned part"; pr = g["meshes"][x["mesh"]]["primitives"]; V, R, F, own, at = [], [], [], [], 0
        for i, p in enumerate(pr): v = acc(g, b, p["attributes"]["POSITION"]).astype(float); f = acc(g, b, p["indices"]).reshape(-1, 3).astype(int); V.append(v+m[:3, 3]); R.append(acc(g, b, p["attributes"]["NORMAL"]).astype(float)); F.append(f+at); own.append(np.full(len(v), i)); at += len(v)
        v, r, f, own = map(np.concatenate, (V, R, F, own)); _, w = np.unique(np.round(v, 4), axis=0, return_inverse=True); q = w.ravel()[f]; n = np.cross(v[f[:, 1]]-v[f[:, 0]], v[f[:, 2]]-v[f[:, 0]]); same, twin = {}, {}
        for i, k in enumerate(np.sort(q, 1).tolist()): same.setdefault(tuple(k), []).append(i)
        for k in same.values():
            for i in k:
                j = [o for o in k if n[o] @ n[i] < 0]
                if j: twin[i] = j
        up = {i: i for i in twin}; way = {}
        def top(i):
            while up[i] != i: up[i] = up[up[i]]; i = up[i]
            return i
        for i in twin:
            for a, c in ((0, 1), (1, 2), (2, 0)): way.setdefault((q[i, a], q[i, c]), []).append(i)
        for i in twin:   # neighbours that run on over an edge in the same sense belong to the same sheet
            for a, c in ((0, 1), (1, 2), (2, 0)):
                for j in way.get((q[i, c], q[i, a]), ()):
                    if j not in twin[i] and n[i] @ n[j] > -.2*np.linalg.norm(n[i])*np.linalg.norm(n[j]): up[top(i)] = top(j)
        out = {}; c0 = np.array([0, .1, 0])
        for i in twin: out[top(i)] = out.get(top(i), 0)+n[i] @ ((v[f[i]].mean(0)-c0)*[1, 1, .3])
        inner = [i for i in twin if out[top(i)] < max(out[top(j)] for j in twin[i])]; u = np.unique(f[inner]) if inner else np.zeros(0, int); at = 0
        for i, p in enumerate(pr):
            k = u[own[u] == i]-at; at += len(V[i])
            if not len(k): continue
            z = acc(g, b, p["attributes"]["POSITION"]); e = R[i][k]; z[k] += (e/(np.linalg.norm(e, axis=1)[:, None]+1e-9)*mm/1000).astype(z.dtype); b += b"\0"*(-len(b) % 4); g["bufferViews"].append(dict(buffer=0, byteOffset=len(b), byteLength=z.nbytes, target=34962)); b += z.tobytes()
            g["accessors"].append(dict(bufferView=len(g["bufferViews"])-1, componentType=5126, count=len(z), type="VEC3", min=z.min(0).tolist(), max=z.max(0).tolist())); p["attributes"] = dict(p["attributes"], POSITION=len(g["accessors"])-1)
        print("double sheets of", x["name"], len(twin), "triangles in", len({top(i) for i in twin}), "sheets; moved apart", len(inner))
def fit(g, b, first):
    """open edges of the new paint next to the car's own paint: how far apart, and is there a step"""
    old, new, on = [], [], []
    for i, (x, m) in enumerate(meshes(g)):
        if x["name"].lower().startswith(("wheel_", "hub_", "extra_")): continue
        for p in g["meshes"][x["mesh"]]["primitives"]:
            if sort_of(g["materials"][p["material"]]) != "paint": continue
            v = acc(g, b, p["attributes"]["POSITION"]).astype(float); v = (np.c_[v, np.ones(len(v))] @ m.T)[:, :3]; f = acc(g, b, p["indices"]).reshape(-1, 3).astype(int)
            (new if x["mesh"] >= first else old).append(v[f]); on += [x["name"]]*len(f) if x["mesh"] < first else []
    if not new or not old: print("fit: no paint on both sides, look at a picture"); return
    old, new, on = np.concatenate(old), np.concatenate(new), np.array(on)
    _, k = np.unique(np.round(new.reshape(-1, 3), 4), axis=0, return_inverse=True); k = k.ravel().reshape(-1, 3)
    e = np.sort(np.concatenate([k[:, [0, 1]], k[:, [1, 2]], k[:, [2, 0]]]), 1); P = np.concatenate([new[:, [0, 1]], new[:, [1, 2]], new[:, [2, 0]]]); _, at, n = np.unique(e, axis=0, return_index=True, return_counts=True)
    q = P[at[n == 1]].mean(1); lo, hi = old.min(1), old.max(1); c = np.concatenate([old[:, 0], old[:, 1], old[:, 2], old.mean(1), (old[:, 0]+old[:, 1])/2, (old[:, 1]+old[:, 2])/2, (old[:, 0]+old[:, 2])/2]); w = np.tile(on, 7)
    cell = {}; s = .02
    for i, h in enumerate(map(tuple, np.floor(c/s).astype(int).tolist())): cell.setdefault(h, []).append(i)
    rows = {}
    for r in q:
        h = np.floor(r/s).astype(int); i = [j for a in (-1, 0, 1) for d in (-1, 0, 1) for f in (-1, 0, 1) for j in cell.get((h[0]+a, h[1]+d, h[2]+f), ())]
        if i: d = np.linalg.norm(c[i]-r, axis=1); j = int(d.argmin()); rows.setdefault(str(w[i[j]]), []).append(d[j])
    print("fit: open edges of the new paint within 2 cm of the car's own paint, distance in mm (panel gaps are 2 to 8):")
    for a, d in sorted(rows.items(), key=lambda r: -len(r[1])): print(f"  {a:<16} {len(d):>5} edges, middle {1000*np.median(d):.1f}, nearest {1000*min(d):.1f}")
    a, d = (u.reshape(-1, 3) for u in (new, old)); print("  new paint from", a.min(0).round(3).tolist(), "to", a.max(0).round(3).tolist(), "| the car's own from", d.min(0).round(3).tolist(), "to", d.max(0).round(3).tolist())
if __name__ == "__main__":
    A = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); A.add_argument("car", type=Path); A.add_argument("part", nargs="+"); A.add_argument("--move", default="0,0,0"); A.add_argument("--skip", default=""); A.add_argument("--crumbs"); A.add_argument("--backs"); A.add_argument("--check", action="store_true"); a = A.parse_args()
    base, out = a.car/"vehicle-base.glb", a.car/"vehicle.glb"
    if not base.exists():
        if a.check: base = out
        else: base.write_bytes(out.read_bytes()); print("untouched car kept as", base)
    g, b = load(base); first = len(g["meshes"]); names = {x.get("name") for x in g["nodes"]}; pivots = {x.get("name"): x.get("extras", {}).get("pivot", [0, 0, 0]) for x in reversed(g["nodes"])}
    root = g["nodes"][g["scenes"][g.get("scene", 0)]["nodes"][0]]; same = {print_of(g, b, m): i for i, m in reversed(list(enumerate(g["materials"])))}; skip = {int(v) for v in a.skip.split(",") if v}
    assert np.allclose(local(root), np.eye(4)), "the car's first part is turned or moved: not handled"
    for spec in a.part:
        f, _, bone = spec.partition("@"); f = Path(f); f = f/"vehicle.glb" if f.is_dir() else f; bone, _, still = (bone or "chassis").partition("~"); assert bone in pivots, f"the car has no bone {bone}: {sorted(n for n in pivots if n)}"
        h, c = load(f); move = np.array(pivots[bone], float)*(not still)+np.array([float(v) for v in a.move.split(",")])
        b += b"\0"*(-len(b) % 4); at = len(b); b += c; nv, na, nt, ni, ns = (len(g.setdefault(k, [])) for k in ("bufferViews", "accessors", "textures", "images", "samplers"))
        g["bufferViews"] += [dict(v, buffer=0, byteOffset=v.get("byteOffset", 0)+at) for v in h["bufferViews"]]; g["accessors"] += [dict(v, bufferView=v["bufferView"]+nv) for v in h["accessors"]]
        g["images"] += [dict(v, bufferView=v["bufferView"]+nv) for v in h.get("images", [])]; g["samplers"] += h.get("samplers", [])
        g["textures"] += [dict(v, source=v["source"]+ni, **({"sampler": v["sampler"]+ns} if "sampler" in v else {})) for v in h.get("textures", [])]
        if not g["samplers"]: del g["samplers"]
        mats = {}
        def tex(o):
            if isinstance(o, dict): return {k: (v+nt if k == "index" else tex(v)) for k, v in o.items()}
            return [tex(v) for v in o] if isinstance(o, list) else o
        for i, m in enumerate(h["materials"]):
            k = print_of(h, c, m); shared = k in same
            if i in skip: print("skipped", i, m["name"]); continue
            if not shared: g["materials"].append(tex(copy.deepcopy(m))); same[k] = len(g["materials"])-1
            mats[i] = same[k]; print(f"material {i} -> {same[k]}{' (shared with the car)' if shared else ''} {m['name']} [{sort_of(m)}]")
        for x, m in meshes(h):
            m = m.copy(); m[:3, 3] += move; pr = [dict(q, material=mats[q["material"]], attributes={k: v+na for k, v in q["attributes"].items()}, indices=q["indices"]+na) for q in h["meshes"][x["mesh"]]["primitives"] if q["material"] in mats]
            if not pr: continue
            assert not any("targets" in q for q in pr); nm = x.get("name", f.parent.name)
            while nm in names: nm += "_part"
            names.add(nm); g["meshes"].append(dict(primitives=pr)); node = dict(name=nm, mesh=len(g["meshes"])-1, extras=dict(x.get("extras", {}), sourceJoint=root.get("extras", {}).get("sourceJoint", 0), pivot=move.tolist()))
            if not np.allclose(m, np.eye(4)): node["matrix"] = m.T.ravel().tolist()
            g["nodes"].append(node); root.setdefault("children", []).append(len(g["nodes"])-1); print("part", nm, "on", bone, "moved by", np.round(move, 4).tolist(), "triangles", sum(g["accessors"][q["indices"]]["count"]//3 for q in pr))
        for k in ("extensionsUsed", "extensionsRequired"):
            if h.get(k): g[k] = sorted({*g.get(k, []), *h[k]})
    fit(g, b, first)
    if a.backs: mm, _, w = a.backs.partition(":"); assert set(w.split(",")) <= names, "no such part"; backs(g, b, float(mm), w.split(","))
    for one in (a.crumbs or "").split(";") if a.crumbs else []: mm, _, w = one.partition(":"); assert set(w.split(",")) <= names, "no such part"; crumbs(g, b, float(mm), w.split(","))
    if not a.check: save(out, g, b); print("written", out, len(g["nodes"]), "parts,", len(g["materials"]), "materials")
