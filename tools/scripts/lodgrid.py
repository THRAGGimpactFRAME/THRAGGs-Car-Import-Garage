"""lodgrid.py <model>...: triangles left of each color zone and badge part when its points are snapped to a grid of 1/n of its size (from the closest detail level of the newest build)"""
import sys; sys.path[0].endswith("scripts") and sys.path.append(sys.path.pop(0))   # own folder last: a script here may be named like one of Python's own
import sys; import numpy as np; import lodread as L
def left(pts, tri, g):
    k = np.unique(np.round(pts/g).astype(int), axis=0, return_inverse=True)[1].ravel()[tri]
    return int(((k[:, 0] != k[:, 1]) & (k[:, 1] != k[:, 2]) & (k[:, 0] != k[:, 2])).sum())
N = (40, 60, 80, 100, 150, 200, 20, 12); G = (.0005, .001, .002, .003, .004, .006, .01, .025)
for c in sys.argv[1:]:
    P = {}
    for l, k, name, pts, tri in L.read(L.newest(c), "_hi"):
        if "carpaint zone" in name or "livery" in name or "badge" in name or "licenseplate" in name:
            q = P.setdefault((k, name), [[], [], 0]); q[0].append(pts); q[1].append(tri+q[2]); q[2] += len(pts)
    print(c, "size | full |", *[f"1/{n}" for n in N], "|", *[f"{g*1000:g}mm" for g in G])
    for (k, name), (p, t, _) in sorted(P.items()):
        p, t = np.concatenate(p), np.concatenate(t); s = (p.max(0)-p.min(0)).max()
        print(f"{k:3} {name[-28:]:28} {s:6.3f} {len(t):6} |", *[f"{left(p, t, s/n):5}" for n in N], "|", *[f"{left(p, t, g):5}" for g in G])
