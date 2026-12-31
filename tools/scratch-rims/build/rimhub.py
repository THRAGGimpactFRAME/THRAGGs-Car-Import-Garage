"""rimhub.py: puts a model's rim into the size of rimfit.py and its middle in front of the hub of the game's brake disc (a flat face 22 mm outward of the wheel joint, radius .034 to .096, seen in the game 28 Dec 2026).
  python rimhub.py   prints for all cars how far the middle moves
Rule for points nearer than NEAR to the axle, o = outward distance, lo = the lowest visible place there seen from outside (near level, per axle): o' = max(o, FLOOR + KEEP*max(o-lo, 0)). A quarter of the relief stays.
Own additions: from NEAR to FADE the shift runs out, so there is no step in the spokes; what lies behind the visible surface goes up to BACK behind FLOOR, so that front and back do not lie in one plane; "lowest" leaves out the
deepest 2 % of what is seen (bolt holes), else one hole lifts the whole middle."""
import numpy as np
NEAR, FADE, FLOOR, KEEP, BACK, EDGE, DEEP = .105, .13, .028, .25, .003, .002, 2
turn = lambda a: np.c_[a[:, 0], -a[:, 2], a[:, 1]]            # gltf axes -> x right, y ahead, z up
def seen(P, T, o, step=.001):
    """outward distance of what is seen from outside, on a grid of 1 mm within NEAR (nan = nothing there)"""
    n = int(2*NEAR/step); top = np.full((n, n), -np.inf); Q = np.c_[(P[:, 1]+NEAR)/step, (P[:, 2]+NEAR)/step, o]; S = Q[T]; S = S[((S[:, :, :2].max(1) > 0) & (S[:, :, :2].min(1) < n)).all(1)]
    for t in S:
        (x0, y0), (x1, y1) = np.clip(np.floor(t[:, :2].min(0)), 0, n-1).astype(int), np.clip(np.ceil(t[:, :2].max(0)), 0, n-1).astype(int); a, b, c = t; d = (b[0]-a[0])*(c[1]-a[1])-(c[0]-a[0])*(b[1]-a[1])
        if abs(d) < 1e-9: continue
        X, Y = np.meshgrid(np.arange(x0, x1+1)+.5, np.arange(y0, y1+1)+.5, indexing="ij"); u = ((X-a[0])*(c[1]-a[1])-(c[0]-a[0])*(Y-a[1]))/d; v = ((b[0]-a[0])*(Y-a[1])-(X-a[0])*(b[1]-a[1]))/d
        h = np.where((u >= 0) & (v >= 0) & (u+v <= 1), a[2]+u*(b[2]-a[2])+v*(c[2]-a[2]), -np.inf); w = top[x0:x1+1, y0:y1+1]; np.maximum(w, h, out=w)
    g = (np.arange(n)+.5)*step-NEAR; top[np.hypot(*np.meshgrid(g, g, indexing="ij")) > NEAR] = -np.inf; return np.where(np.isfinite(top), top, np.nan)
def lift(o, r, lo):
    new = np.where(o >= lo, FLOOR+KEEP*(o-lo), FLOOR-np.minimum(BACK, .1*np.maximum(lo-o, 0))); s = np.clip((FADE-r)/(FADE-NEAR), 0, 1); return o+np.maximum(new-o, 0)*s*s*(3-2*s)
def smooth(P, T, key, count):
    """normals out of the triangles; points with the same place and the same old normal count as one"""
    n = np.cross(P[T[:, 1]]-P[T[:, 0]], P[T[:, 2]]-P[T[:, 0]]); s = np.zeros((count, 3)); [np.add.at(s, key[T[:, k]], n) for k in range(3)]; return s[key]
def place(z, size):
    """({(corner, level): (points, normals)} in the game's axes around the wheel's middle, [sentences])"""
    out, told, low = {}, [], {}; unit = lambda a: a/np.maximum(np.linalg.norm(a, axis=1), 1e-12)[:, None]
    for c in ("lf", "rf", "lr", "rr"):
        side = -1 if c[0] == "l" else 1; axle = "front" if c[1] == "f" else "rear"; f = size[axle]; scale = np.array([f["axial"], f["radial"], f["radial"]]); edge = f["tire"][1]/2-EDGE
        for l in ("near", "mid", "far"):
            k = f"{c}_{l}_"; P = turn(z[k+"points"].astype(float))*scale+[f["shift"]*side, 0, 0]; N = unit(turn(z[k+"normals"].astype(float))/scale); T = z[k+"triangles"].astype(np.int64); o = P[:, 0]*side; r = np.hypot(P[:, 1], P[:, 2])
            if axle not in low: h = seen(P, T, o); h = h[np.isfinite(h)]; low[axle] = float(np.percentile(h, DEEP)), float(h.min()), float(h.max())
            lo = low[axle][0]; new = lift(o, r, lo); moved = new-o; Q = P.copy(); Q[:, 0] = new*side
            hit = np.zeros(len(P), bool); hit[T[(moved[T] > 1e-6).any(1)]] = True
            if hit.any():                                      # new normals where a triangle changed its shape; which way is out: as before
                key = np.unique(np.c_[np.round(P*1e5), np.round(N*200)], axis=0, return_inverse=True)[1].ravel(); m = key.max()+1; old, now = smooth(P, T, key, m), smooth(Q, T, key, m)
                sign = np.where((old*N).sum(1) < 0, -1., 1.)[:, None]; good = hit & (np.linalg.norm(now, axis=1) > 1e-12) & (np.linalg.norm(old, axis=1) > 1e-12); N = N.copy(); N[good] = unit(now*sign)[good]
            out[c, l] = Q, N
            if l == "near" and c[0] == "l":
                past = float((new-edge)[moved > 1e-6].max(initial=-1)); inner = (r < NEAR); a, b = low[axle][1:]; top = float(lift(np.array([b]), np.array([0.]), lo)[0])
                told.append(f"{axle}: game tire {f['tire'][0]} x {f['tire'][1]}, radial {f['radial']:.4f}, axial {f['axial']:.4f}, rim radius {f['rim']:.4f}, outer edge {f['lip']:.4f} | middle seen from {1000*a:.0f} to {1000*b:.0f} mm (lowest used {1000*lo:.0f}), now {1000*float(lift(np.array([lo]), np.array([0.]), lo)[0]):.0f} to {1000*top:.0f}; most moved, seen parts {1000*max(FLOOR-lo, 0):.0f} mm, hidden parts {1000*moved.max():.0f} mm"+(f" | PAST THE TIRE'S OUTER FACE by {1000*past:.1f} mm" if past > 0 else ""))
    return out, told
if __name__ == "__main__":
    import json, rimfit
    for d in sorted((rimfit.ROOT/"tools/scratch-rims/cut").glob("*/rims.json")):
        s = rimfit.ROOT/"cars"/d.parent.name/"body.vehicle"; it = rimfit.items_of(json.loads(s.read_text(encoding="utf-8-sig"))["model"]) if s.is_file() else None
        if it is None: print(d.parent.name, "not in the game's list"); continue
        for x in place(np.load(d.parent/"rims.npz"), rimfit.fit(json.loads(d.read_text(encoding="utf-8"))["corners"], rimfit.game_tires(it)))[1]: print(f"{d.parent.name:19}", x)
