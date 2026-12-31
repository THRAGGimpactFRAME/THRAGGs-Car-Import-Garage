"""darkplates.py <glb>... : the plates behind the grille mesh ("carpaint zone fill<n>") mirrored the lamps of the shop as a white patch (clear coat). Their surface direction now points down to the floor: nothing bright to mirror.
Shape, color zone and numbers stay. Runs once: a second run changes nothing. Backup first."""
import sys, json, re, struct
from pathlib import Path
import numpy as np
DOWN = np.array([0., -.8, -.6], "<f4")     # a car's nose looks to -z
for path in map(Path, sys.argv[1:]):
    b = path.read_bytes(); n = struct.unpack_from("<I", b, 12)[0]; g = json.loads(b[20:20+n]); data = bytearray(b[28+n:]); fill = {i for i, m in enumerate(g["materials"]) if re.fullmatch(r"carpaint zone fill\d", m["name"])}; done = 0; new = {}
    shown = {x["mesh"]: x for x in g["nodes"] if "mesh" in x}
    for k, mesh in enumerate(g["meshes"]):
        for p in mesh["primitives"]:
            if p.get("material") not in fill or k not in shown: continue
            old = g["accessors"][p["attributes"]["NORMAL"]]
            if old.get("name") == "down": continue
            x = shown[k]; assert not any(a in x for a in ("rotation", "matrix")), (path, x.get("name"), "is turned")
            key = old["count"]
            if key not in new:
                data.extend(bytes(-len(data) % 4)); a = np.tile(DOWN, (key, 1)).tobytes(); g["bufferViews"].append(dict(buffer=0, byteOffset=len(data), byteLength=len(a), target=34962)); data.extend(a)
                g["accessors"].append(dict(bufferView=len(g["bufferViews"])-1, componentType=5126, count=key, type="VEC3", name="down")); new[key] = len(g["accessors"])-1
            p["attributes"]["NORMAL"] = new[key]; p["attributes"].pop("TANGENT", None); done += 1
    if not done: print(path, "nothing to do"); continue
    data.extend(bytes(-len(data) % 4)); g["buffers"][0]["byteLength"] = len(data); j = json.dumps(g, separators=(",", ":")).encode(); j += b" "*(-len(j) % 4)
    path.write_bytes(struct.pack("<4sII", b"glTF", 2, 28+len(j)+len(data))+struct.pack("<I4s", len(j), b"JSON")+j+struct.pack("<I4s", len(data), b"BIN\0")+data); print(path, done, "plates")
