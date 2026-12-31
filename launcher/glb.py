"""glb.py: read and write GLB files (numpy only). Positions come with every node's own place applied."""
import json, os, struct
from pathlib import Path
import numpy as np
T = {5121: "u1", 5123: "<u2", 5125: "<u4", 5126: "<f4"}
W = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}

class Glb:
    def __init__(self, path):
        d = Path(path).read_bytes()
        if d[:4] != b"glTF": raise ValueError("This is not a readable 3D file.")
        n = struct.unpack_from("<I", d, 12)[0]
        self.g = json.loads(d[20:20+n]); at = 20+n
        self.b = bytearray(d[at+8:at+8+struct.unpack_from("<I", d, at)[0]])
    def acc(self, i):
        a = self.g["accessors"][i]; v = self.g["bufferViews"][a["bufferView"]]
        o = v.get("byteOffset", 0)+a.get("byteOffset", 0); t = np.dtype(T[a["componentType"]]); w = W[a["type"]]
        return np.ndarray((a["count"], w), t, self.b, o, (v.get("byteStride") or t.itemsize*w, t.itemsize)).copy()
    def add_bytes(self, data, target=None):
        while len(self.b) % 4: self.b.append(0)
        v = dict(buffer=0, byteOffset=len(self.b), byteLength=len(data))
        if target: v["target"] = target
        self.g["bufferViews"].append(v); self.b.extend(data); return len(self.g["bufferViews"])-1
    def add_index(self, faces):
        a = np.asarray(faces, "<u4").reshape(-1)
        self.g["accessors"].append(dict(bufferView=self.add_bytes(a.tobytes(), 34963), componentType=5125, count=int(a.size), type="SCALAR"))
        return len(self.g["accessors"])-1
    def add_picture(self, png):
        g = self.g; g.setdefault("images", []).append(dict(bufferView=self.add_bytes(png), mimeType="image/png"))
        g.setdefault("textures", []).append(dict(source=len(g["images"])-1)); return len(g["textures"])-1
    def place(self, x):
        if "matrix" in x: return np.array(x["matrix"], float).reshape(4, 4).T
        m = np.eye(4); q = x.get("rotation")
        if q:
            a, b, c, w = q
            m[:3, :3] = [[1-2*(b*b+c*c), 2*(a*b-c*w), 2*(a*c+b*w)], [2*(a*b+c*w), 1-2*(a*a+c*c), 2*(b*c-a*w)], [2*(a*c-b*w), 2*(b*c+a*w), 1-2*(a*a+b*b)]]
        if x.get("scale"): m[:3, :3] = m[:3, :3]*np.array(x["scale"], float)
        if x.get("translation"): m[:3, 3] = x["translation"]
        return m
    def walk(self):
        """(node, its whole matrix, name of the wheel_ node it hangs on or None) for every node of the scene"""
        g = self.g
        def go(i, m, wheel):
            x = g["nodes"][i]; m = m@self.place(x); nm = x.get("name", "")
            wheel = nm if nm.startswith("wheel_") else wheel
            yield x, m, wheel
            for k in x.get("children", []): yield from go(k, m, wheel)
        for r in g["scenes"][g.get("scene", 0)]["nodes"]: yield from go(r, np.eye(4), None)
    def points(self, prim, m):
        v = self.acc(prim["attributes"]["POSITION"]).astype(float); return v@m[:3, :3].T+m[:3, 3]
    def save(self, path):
        while len(self.b) % 4: self.b.append(0)
        self.g["buffers"][0]["byteLength"] = len(self.b)
        j = json.dumps(self.g, separators=(",", ":")).encode(); j += b" "*(-len(j) % 4)
        with open(f"{path}.new", "wb") as f:
            f.write(struct.pack("<4sIIII", b"glTF", 2, 28+len(j)+len(self.b), len(j), 0x4E4F534A)); f.write(j)
            f.write(struct.pack("<II", len(self.b), 0x4E4942)); f.write(self.b)
        os.replace(f"{path}.new", path)               # a stop half-way leaves the old file
