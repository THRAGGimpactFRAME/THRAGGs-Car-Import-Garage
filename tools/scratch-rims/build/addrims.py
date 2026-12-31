"""addrims.py <car folder (a copy, never cars/)> <folder with rims.npz and rims.json, see cut/FORMAT.md> <new model name> [turnright] [high=swap] [keepname]
Puts the rim's materials at the end of the car's body.glb (numbers of the body's own materials stay), writes rims-game.npz beside it and names it in body.vehicle.
Size: rimfit.py, from the game's tire of the car this is a copy of (its line in plugin/modded_bodies.txt); the size item to use is printed and kept in settings.json as "rim_item".
Middle: rimhub.py, lies in front of the hub of the game's brake disc.
high=swap: wheel_rf gets a low joint number (compiler/rims.py) instead of a second joint in the list.
keepname: the car keeps its name (else "Rim Test").
turnright: right rims turned half round (only if the game shows them with the face inward).
A material becomes zone "rim" (part 163; the one with most triangles) or "rim2" (167; the next) when it is one plain color, or as its "zone" says; all others keep their picture or color."""
import sys, json, struct, hashlib
from pathlib import Path
import numpy as np
import usecopy, rimfit, rimhub
ROOT = usecopy.ROOT; sys.path[:0] = [str(usecopy.NEW/k) for k in ("compiler", "studio", "research", "")]; sys.path.append(str(ROOT/"launcher"))
srgb = lambda x: np.where(np.asarray(x) <= .0031308, np.asarray(x)*12.92, 1.055*np.maximum(x, 1e-9)**(1/2.4)-.055)
lin = lambda x: np.where(np.asarray(x) <= .04045, np.asarray(x)/12.92, ((np.asarray(x)+.055)/1.055)**2.4)
def color(m): return [int(round(255*float(min(1, c)))) for c in srgb(np.array(m["base_color"][:3], float)*lin(np.array(m.get("texture_mean_srgb") or [1, 1, 1], float)))]
def add(car, src, model, turnright=False, high="list", keepname=False):
    import zones
    if car.resolve().is_relative_to(ROOT/"cars"): raise SystemExit("only copies")
    spec = json.loads((src/"rims.json").read_text(encoding="utf-8")); glb = car/"body.glb"; clean = car/"body-norims.glb"
    if not clean.exists(): clean.write_bytes(glb.read_bytes())
    p = json.loads((car/"body.vehicle").read_text(encoding="utf-8-sig")); z = np.load(src/"rims.npz")
    q = json.loads((car/"settings.json").read_text(encoding="utf-8")); own = q.setdefault("rim_of", p["model"]); it = rimfit.items_of(own)
    if it is None: raise SystemExit(own+" has no line in the game's list, so its tires are not known")
    size = rimfit.fit(spec["corners"], rimfit.game_tires(it))
    d = clean.read_bytes(); n, = struct.unpack_from("<I", d, 12); g = json.loads(d[20:20+n]); b = bytearray(d[28+n:]); first = len(g["materials"]); kinds = {}; free = ["rim", "rim2"]; rows = spec["materials"]
    for m in rows:      # the picture is not in the car's file, so it would come out white; the bodies show such a "black" as 0d0d0d
        if not m.get("texture_mean_srgb") and not (m.get("textures") or {}).get("base") and "black" in m["name"].lower(): m["base_color"] = [.004, .004, .004]; print(m["name"]+": picture missing, black by its name")
    order = sorted(range(len(rows)), key=lambda i: -int(sum((z[c+"_near_material"] == i).sum() for c in ("lf", "lr")))); zone = {i: rows[i].get("zone") for i in order if rows[i].get("zone")}
    for i in order:
        left = [q for q in free if q not in zone.values()]
        if left and "zone" not in rows[i] and (rows[i].get("texture_spread") or 0) < .035: zone[i] = left[0]
    for i, m in enumerate(rows):
        if i in zone:
            g["materials"].append({"name": "carpaint zone "+zone[i], "pbrMetallicRoughness": {"baseColorFactor": [0.019382360956935723]*3+[1.], "metallicFactor": 0., "roughnessFactor": .3}})
            kinds[zone[i]] = zones.nearest(color(m))[0].replace("f39c13cb", "2a13d29a");   # 0,0,0 gives no light back, the rim looks like a hole
            print(f"material {first+i} {m['name']}: zone {zone[i]}, color {color(m)}, paint {kinds[zone[i]]}"); continue
        pbr = {"baseColorFactor": [*m["base_color"][:3], 1.], "metallicFactor": float(m["metallic"]), "roughnessFactor": float(m["roughness"])}; f = (m.get("textures") or {}).get("base")
        if f:
            raw = (src/f["file"]).read_bytes(); b += bytes(-len(b) % 4); g["bufferViews"].append({"buffer": 0, "byteOffset": len(b), "byteLength": len(raw)}); b += raw
            g["images"].append({"bufferView": len(g["bufferViews"])-1, "mimeType": "image/png" if raw[:4] == b"\x89PNG" else "image/jpeg"}); g["textures"].append({"source": len(g["images"])-1}); pbr["baseColorTexture"] = {"index": len(g["textures"])-1}
        g["materials"].append({"name": "vehicle_mesh rim "+m["name"], "pbrMetallicRoughness": pbr}); print(f"material {first+i} {m['name']}: stays as it is")
    b += bytes(-len(b) % 4); g["buffers"][0]["byteLength"] = len(b); j = json.dumps(g, separators=(",", ":")).encode(); j += b" "*(-len(j) % 4)
    glb.write_bytes(struct.pack("<4sII", b"glTF", 2, 28+len(j)+len(b))+struct.pack("<I4s", len(j), b"JSON")+j+struct.pack("<I4s", len(b), b"BIN\0")+b)
    placed, told = rimhub.place(z, size); [print(x) for x in told]; out = {}
    for (c, l), (P, N) in placed.items():
        k = f"{c}_{l}_"; half = np.array([-1, -1, 1]) if turnright and c[0] == "r" else 1
        out |= {k+"points": (P*half).astype("f4"), k+"normals": (N*half).astype("f4"), k+"uvs": z[k+"uvs"], k+"triangles": z[k+"triangles"], k+"material": z[k+"material"].astype("i4")+first}
    print(f"rim size item {size['item']}: tire opening {size['front']['opening']:.4f} front, {size['rear']['opening']:.4f} rear")
    np.savez(car/"rims-game.npz", **out)
    p.update(model=model, **({} if keepname else dict(name="Rim Test", modelName="Rim Test"))); p["config"]["rims"] = {"file": "rims-game.npz", "sha256": hashlib.sha256((car/"rims-game.npz").read_bytes()).hexdigest(), "high": high}
    (car/"body.vehicle").write_text(json.dumps(p, indent=1), encoding="utf-8"); f = car/"settings.json"; q["model"] = model; q["rim_item"] = size["item"]; q.pop("rim_split", None); q["area_kinds"] = {k: v for k, v in q.get("area_kinds", {}).items() if k not in free} | kinds; f.write_text(json.dumps(q, indent=1), encoding="utf-8")
if __name__ == "__main__":
    add(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], "turnright" in sys.argv, "swap" if "high=swap" in sys.argv else "list", "keepname" in sys.argv)
