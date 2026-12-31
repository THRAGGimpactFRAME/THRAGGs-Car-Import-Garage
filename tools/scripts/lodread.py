"""lodread.py <build>... : what each detail level of a finished car holds: file size, triangles, triangles per zone and per material, level distances.
Other scripts import read(build, suffix) -> list of parts (material index, material name, points, triangles, uv or None)."""
import sys; sys.path[0].endswith("scripts") and sys.path.append(sys.path.pop(0))   # own folder last: a script here may be named like one of Python's own
import sys, struct, json, glob, os
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[2]
sys.path.append(str(ROOT/"src/vehicle-forge/compiler"))
from position_buffer import decode_positions
BUILDS = Path(os.environ.get("LODBUILDS") or ROOT/"appdata/Local/VehicleForge/Builds")
def newest(model):
    return max((p for p in BUILDS.glob(model+"-????????")), key=os.path.getmtime).name
def triangles(P, at):
    g, n, e = struct.unpack_from("<III", P, at); g &= 0x7fffffff; out = np.empty((n, 3), int)
    words = at+12+16*g; ids = words+4*n; k = 0
    for i in range(g):
        c, v0, t0, _, _ = struct.unpack_from("<IHHII", P, at+12+16*i); nt = ((c >> 7) & 127)+1; nv = (c & 127)+1
        idx = np.frombuffer(P, "<u2", nv, ids+2*(v0*1) if False else ids+2*OFF(P, at, i))
        w = np.frombuffer(P, "<u4", nt, words+4*t0); out[k:k+nt] = np.stack([idx[w & 127], idx[(w >> 7) & 127], idx[(w >> 14) & 127]], 1); k += nt
    return out
def OFF(P, at, i):   # start of meshlet i in the list of point numbers (stored value is halved bytes = entries)
    return struct.unpack_from("<H", P, at+12+16*i+4)[0]
def load(build, suffix):
    R = BUILDS/build; model = build[:-9]; D = (R/"native"/f"{model}{suffix}.zft").read_bytes()
    vs, ps = (x & ~15 for x in struct.unpack_from("<II", D, 8)); return D, D[16:16+vs], D[16+vs:], json.loads((R/"resources/import.json").read_text(encoding="utf-8"))["sourceAppearance"]["materials"]
def read(build, suffix, lod=None):
    D, V, P, mats = load(build, suffix); u = lambda o: struct.unpack_from("<Q", V, o)[0]; p = lambda o: u(o)-0x50000000
    draw = p(24); base = struct.unpack_from("<H", V, p(draw+16)+24)[0]-len(mats); out = []
    for l in range(4):
        if not u(draw+80+8*l) or lod not in (None, l): continue
        m = p(p(p(draw+80+8*l))); n = struct.unpack_from("<H", V, m+16)[0]; slots = struct.unpack_from(f"<{n}H", V, p(m+32))
        for i, s in enumerate(slots):
            g = p(p(m+8)+8*i); vb = p(g+8); st = u(vb+24)-0x60000000; decl = p(vb+64); cnt = u(decl+312) >> 10; ib = p(p(g+64)); length = struct.unpack_from("<I", V, vb+8)[0]*4
            pts = decode_positions(P, st, length, cnt); tri = triangles(P, u(ib+24)-0x60000000)
            out.append((l, s-base, mats[s-base]["name"] if 0 <= s-base < len(mats) else "donor", pts, tri))
    return out
def distances(build, suffix):
    D, V, P, m = load(build, suffix); draw = struct.unpack_from("<Q", V, 24)[0]-0x50000000
    return struct.unpack_from("<24f", V, draw+80), V[draw+80:draw+192].hex()
if __name__ == "__main__":
    for b in (a for a in sys.argv[1:] if a != "-q"):
        b = b if (BUILDS/b).is_dir() else newest(b); rows = {}
        for s in ("_hi", "_mid", ""):
            parts = read(b, s); size = (BUILDS/b/"native"/f"{b[:-9]}{s}.zft").stat().st_size
            print(f"{b} {s or 'far':5} {size/1e6:7.2f} MB  levels inside {sorted({q[0] for q in parts})}  parts {len(parts)}  triangles {sum(len(q[4]) for q in parts)}")
            for l, k, name, pts, tri in parts: rows.setdefault((k, name), {}).setdefault(s, 0); rows[k, name][s] += len(tri)
        if "-q" not in sys.argv:
            for (k, name), r in sorted(rows.items()): print(f"   {k:3} {name[-40:]:40} {r.get('_hi',0):7} {r.get('_mid',0):7} {r.get('',0):6}")
