"""hoodpaint.py <car> <material> : gives a dark plain material of a car (whole material, by number) the paint surface of the game, which stays smooth in the rain. One even near-black color (part number 98, forge.py). Not for carbon: the paint surface does not show pictures (the part turns white).
Changes cars/<car>/body.glb; the version before is kept in backups/bodies. Run it again after bodyonly.py/livery.py."""
import json, struct, sys, shutil
from pathlib import Path
R = Path(__file__).resolve().parents[2]; car, k = sys.argv[1], int(sys.argv[2])
p = R/f"cars/{car}/body.glb"; b = p.read_bytes(); n = struct.unpack_from("<I", b, 12)[0]; d = json.loads(b[20:20+n]); m = d["materials"][k]
if m["name"].startswith("carpaint"): sys.exit(f"{car} {k}: already {m['name']}")
keep = R/f"backups/bodies/{car}_before-hood.glb"
if not keep.exists(): shutil.copyfile(p, keep)
old = m["name"]; g = ((38/255+.055)/1.055)**2.4; pbr = dict(m.get("pbrMetallicRoughness", {}), metallicFactor=0, roughnessFactor=.3); pbr.pop("metallicRoughnessTexture", None)
name = "carpaint hood %d" % k; pbr.pop("baseColorTexture", None); pbr["baseColorFactor"] = [g, g, g, 1]
d["materials"][k] = dict(name=name, extensions={"KHR_materials_clearcoat": {"clearcoatFactor": 1}}, pbrMetallicRoughness=pbr, **({"doubleSided": True} if m.get("doubleSided") else {}))
j = json.dumps(d, separators=(",", ":")).encode(); j += b" "*(-len(j) % 4); rest = b[20+n:]
p.write_bytes(struct.pack("<4sIIII", b"glTF", 2, 20+len(j)+len(rest), len(j), 0x4E4F534A)+j+rest); print(f"{car} {k}: {old} -> {name}")
