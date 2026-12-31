"""Picture of a body-only car on GTA VI's wheel positions. usage: preview.py <file.vehicle> <out.png>"""
import sys, os
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[2]; F = ROOT/"src/vehicle-forge"
sys.path[:0] = [str(F), str(F/"studio"), str(F/"compiler"), str(F/"research")]
import project
from PIL import Image
from complex_drawable import scene_instances
from reference_data import reference
from automotive import plan
src = Path(sys.argv[1]).resolve(); os.chdir(src.parent)
p = project.load(src); cfg = p["config"]
doc, blob = project.read_geometry_source(Path(p["source"]).resolve())
ref = reference("phoenix_hi.zft")[1]
M = scene_instances(doc, cfg, ref, placement_only=True)
print("scale", np.round(np.array(M, float).reshape(-1)[:12], 4))
for m in ref["wheel_mounts"]: print({k: (v if not isinstance(v, (list, tuple)) else [round(float(x), 3) for x in v]) for k, v in m.items()})
rows = plan(doc, cfg["material_overrides"])
print("paint slots", [i for i, r in enumerate(rows) if r["role"] in ("paint", "metallic_paint", "clearcoat")], {r["role"] for r in rows})
CT = {5120: "i1", 5121: "u1", 5122: "<i2", 5123: "<u2", 5125: "<u4", 5126: "<f4"}; NC = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}
def acc(i):
    a = doc["accessors"][i]; b = doc["bufferViews"][a["bufferView"]]; n = NC[a["type"]]; t = np.dtype(CT[a["componentType"]])
    o = b.get("byteOffset", 0) + a.get("byteOffset", 0); st = b.get("byteStride") or t.itemsize*n
    return np.ndarray((a["count"], n), t, blob, o, (st, t.itemsize)).astype(float if t.kind == "f" else int)
COL = dict(paint=(200, 40, 40), metallic_paint=(200, 40, 40), clearcoat=(200, 40, 40), glass=(120, 160, 200), light=(255, 230, 120), chrome=(210, 210, 215), metal=(150, 150, 155), carbon=(40, 40, 45), rubber=(25, 25, 25), gloss=(60, 60, 65), matte=(75, 75, 80), interior=(110, 80, 60), accent=(90, 90, 200))
rng = np.random.default_rng(1); pts, cols, nor = [], [], []
def add(v, f, c):
    a, b, d = v[f[:, 0]], v[f[:, 1]], v[f[:, 2]]; n = np.cross(b-a, d-a); area = np.linalg.norm(n, axis=1)/2
    ok = area > 1e-12; a, b, d, n, area = a[ok], b[ok], d[ok], n[ok], area[ok]
    k = np.maximum(1, np.ceil(area*90000).astype(int)); k = np.minimum(k, 40000); i = np.repeat(np.arange(len(a)), k)
    r = rng.random((len(i), 2)); s = r.sum(1) > 1; r[s] = 1-r[s]
    pts.append(a[i]+(b-a)[i]*r[:, :1]+(d-a)[i]*r[:, 1:]); nor.append((n/(2*area)[:, None])[i]); cols.append(np.tile(np.array(c, float), (len(i), 1)))
lo, hi = np.full(3, 9e9), np.full(3, -9e9)
for mesh, T, corner in scene_instances(doc, cfg, ref):
    T = np.array(T, float).reshape(-1)
    T = T.reshape(4, 4) if len(T) == 16 else np.vstack([T.reshape(3, 4), [0, 0, 0, 1]])
    if abs(T[3, :3]).sum() > 1e-9: T = T.T
    if corner: continue
    for q in doc["meshes"][mesh]["primitives"]:
        v = acc(q["attributes"]["POSITION"]); v = v @ T[:3, :3].T + T[:3, 3]; lo = np.minimum(lo, v.min(0)); hi = np.maximum(hi, v.max(0))
        add(v, acc(q["indices"]).reshape(-1, 3), COL[rows[q["material"]]["role"]])
print("body size (w,h,l) m", np.round(hi-lo, 3), "bottom", round(lo[1], 3))
R = float(os.environ.get("WHEEL_R", ".34"))
for m in ref["wheel_mounts"]:
    x, y, z = m["centre"]; c = np.array([x, z, -y]); t = np.linspace(0, 2*np.pi, 41)
    for w in (-.12, .12):
        ring = np.c_[np.full(41, w), np.sin(t)*R, np.cos(t)*R]+c; v = np.vstack([ring, c+[w, 0, 0]])
        add(v, np.array([[i, i+1, 41] for i in range(40)]), (30, 170, 60))
P, N, C = map(np.vstack, (pts, nor, cols))
def view(az, el, W=900, H=520, s=170):
    a, e = np.radians([az, el]); f = np.array([np.sin(a)*np.cos(e), np.sin(e), np.cos(a)*np.cos(e)]); r = np.array([np.cos(a), 0, -np.sin(a)]); u = np.cross(f, r)
    q = P-(lo+hi)/2; X = (W/2+q@r*s).astype(int); Y = (H/2-q@u*s).astype(int); Z = q@f
    ok = (X >= 0)&(X < W)&(Y >= 0)&(Y < H); o = np.argsort(Z[ok]); im = np.full((H, W, 3), 245, np.uint8)
    L = np.array([.4, .8, .45]); sh = .35+.65*np.abs(N[ok]@(L/np.linalg.norm(L)))
    im[Y[ok][o], X[ok][o]] = (C[ok]*sh[:, None])[o].clip(0, 255); return im
im = np.vstack([np.hstack([view(90, 4), view(215, 18)]), np.hstack([view(180, 4), view(35, 18)])])
Image.fromarray(im).save(sys.argv[2])
