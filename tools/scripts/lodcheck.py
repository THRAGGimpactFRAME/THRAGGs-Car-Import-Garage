"""lodcheck.py <car>... : looks at each detail level from 11 sides and compares it with the untouched car: pixels of 15 mm with a hole (surface gone or 3 cm deeper), and with another material on top.
Prints the share of each and where the worst spots are (right, front, up in metres).  LODDEV=<folder> takes the compiler files from there"""
import sys; sys.path[0].endswith("scripts") and sys.path.append(sys.path.pop(0))   # own folder last: a script here may be named like one of Python's own
import numpy as np, lodtry, lodcar as K; import mesh_levels as X
STEPS = (0, -1, 1, -800, 800, -801, -799, 799, 801)
def look(car, level):
    P, N, F, M, names = K.load(car, level); clear = np.array(["glass" in n.lower() for n in names])[M]; F, M = F[~clear], M[~clear]
    return P, F, M, names, [(a.astype(np.int32), b.astype(np.int16)) for *_, a, b in X.pictures(P, F, M)]
def places(i, name, code, cell):   # back from picture to car
    up, count, k = [(u, c, k) for u, c in X.SIDES for k in range(c)][i]; t = 2*np.pi*k/count; d = np.array((np.cos(up)*np.cos(t), np.cos(up)*np.sin(t), np.sin(up))); x = np.cross([0, 0, 1], d); x /= np.linalg.norm(x); y = np.cross(d, x)
    return ((cell//800-399.5)*.015)[:, None]*x+((cell % 800-399.5)*.015)[:, None]*y+(code/1e4-20)[:, None]*d
for car in sys.argv[1:]:
    P, F, M, names, real = look(car, "orig")
    for level in ("hi", "mid", "mid2", "far"):
        _, f, m, _, now = look(car, level); holes = wrong = total = 0; H, W = [], []
        for i, ((z0, m0), (z1, m1)) in enumerate(zip(real, now)):
            on = np.flatnonzero(z0 > 0); on = on[(on > 801) & (on < 800*800-802)]; total += len(on)
            near = np.zeros(len(on), bool); same = near.copy()
            for s in STEPS: near |= z1[on+s] > z0[on]-300; same |= m1[on+s] == m0[on]
            h, w = on[~near], on[near & ~same]; holes += len(h); wrong += len(w); H.append(places(i, 0, z0[h], h)); W += [(names[m0[c]], names[m1[c]], p) for c, p in zip(w, places(i, 0, z0[w], w))]
        H = np.concatenate(H); q, c = np.unique(np.round(H*5)/5, axis=0, return_counts=True); o = np.argsort(-c)[:5]
        kinds = {}
        for a, b, p in W: kinds.setdefault((a[-22:], b[-22:]), []).append(p)
        print(f"{car} {level:5} {len(f):7} triangles  holes {holes/total*100:.3f} %  other material {wrong/total*100:.3f} %   holes at", [(q[i].round(1).tolist(), int(c[i])) for i in o], flush=True)
        for k, p in sorted(kinds.items(), key=lambda x: -len(x[1]))[:4]: print("      ", k[0], "->", k[1] or "nothing", len(p), np.median(p, 0).round(2).tolist())
