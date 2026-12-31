"""lodcar.py <out.png> <car> <view,...> [level,...] : the whole car (or a close-up) as the compiler makes it, each detail level next to the other, with shading and stripes in the paint that show every facet
views: front side rear hood door grille roof lamp tail, or x:y:z>x:y:z@fov (eye > target, metres; right front up).  levels: orig (nothing thinned) hi mid mid2 far.  build:<build> instead of <car> reads a finished build (flat shading)
LODDEV=<folder> takes the compiler files from there"""
import sys; sys.path[0].endswith("scripts") and sys.path.append(sys.path.pop(0))   # own folder last: a script here may be named like one of Python's own
import sys, zlib, json, os; import numpy as np; from PIL import Image, ImageDraw
VIEWS = dict(front="3.2:6.5:1.6>0:0:.25@34", side="-9:.0:1.2>0:0:.25@32", rear="-3.4:-7:1.7>0:0:.25@34", hood=".9:4.2:1.7>0:1.45:.45@38", door="-3:.3:.9>-.8:.15:.3@40", grille=".5:4.3:.6>0:2:.15@30", roof="-2.5:-3:2.6>0:-.6:.8@40", lamp="1.6:3.6:.8>.6:2:.3@26", tail="-1.3:-4.2:.9>-.4:-2:.35@32", inside="-1.9:1.2:1.3>.1:0:.4@45")
LEVELS = dict(orig=("_hi", None, 0), hi=("_hi", 0, 0), mid=("_mid", .025, 0), mid2=("_mid", .025, 1), far=("", .08, 0))
def load(car, level):
    s, grid, lod = LEVELS[level]
    if car.startswith("build:"):
        import lodread as L; out = [(n, p, None, t) for l, k, n, p, t in L.read(car[6:], s, lod)]
    else:
        import lodtry as T; d, raw = T.read_geometry_source(T.ROOT/f"cars/{car}/body.glb"); cfg = json.loads((T.ROOT/f"cars/{car}/body.vehicle").read_text(encoding="utf-8"))["config"]; ref = T.reference(cfg.get("donor", "phoenix")+s+".zft")[1]
        out = [(d["materials"][k]["name"], np.array(p), np.array(q), np.array(ix).reshape(-1, 3)) for p, q, _, ix, _, k in T.C.parts(d, raw, cfg, ref, grid, level=lod)]
    P, N, F, M, names, n = [], [], [], [], [], 0
    for name, p, q, t in out: P.append(p); N.append(q); F.append(t+n); M.append(np.full(len(t), len(names))); names.append(name); n += len(p)
    P, F, M = np.concatenate(P), np.concatenate(F), np.concatenate(M)
    if out[0][2] is None: f = np.cross(P[F[:, 1]]-P[F[:, 0]], P[F[:, 2]]-P[F[:, 0]]); f /= np.linalg.norm(f, axis=1)[:, None]+1e-20; P = P[F].reshape(-1, 3); N = np.repeat(f, 3, 0); F = np.arange(len(P)).reshape(-1, 3)
    else: N = np.concatenate(N)
    return P, N, F, M, names
def paint(name):   # color, kind (0 normal, 1 paint with stripes, 2 glass)
    n = name.lower(); z = zlib.crc32(name.encode())
    if "zone" in n: return dict(logo=(60, 120, 255), edge=(255, 200, 0), whit=(255, 255, 255), gril=(0, 200, 90), fill=(255, 90, 0)).get(n.split("zone ")[-1][:4], (255, 0, 255)), 0
    if "livery" in n: return (230, 40, 40), 0
    if "carpaint dark" in n: return (70, 70, 78), 0
    if "carpaint" in n: return (235, 235, 240), 1
    if "glass" in n: return (40, 60, 70), 2
    if "emissive" in n: return (200, 80, 60), 0
    return (35+z % 45, 35+z//45 % 45, 35+z//2025 % 45), 0
def render(car, view, W=1200, H=800):
    P, N, F, M, names = car; a, b = VIEWS.get(view, view).split(">"); b, fov = b.split("@"); eye, to = (np.array([float(x) for x in q.split(":")]) for q in (a, b)); f = to-eye; f /= np.linalg.norm(f); r = np.cross(f, [0, 0, 1]); r /= np.linalg.norm(r); R = np.stack([r, np.cross(r, f), f], 1); k = W/2/np.tan(np.radians(float(fov))/2)
    q = ((P-eye)@R).astype("f4"); N = N.astype("f4"); z = np.maximum(q[:, 2], .05); s = np.stack([W/2+q[:, 0]/z*k, H/2-q[:, 1]/z*k], 1); t = s[F]; ok = (q[F][:, :, 2] > .1).all(1) & (t[..., 0].max(1) > 0) & (t[..., 0].min(1) < W) & (t[..., 1].max(1) > 0) & (t[..., 1].min(1) < H); idx = np.flatnonzero(ok); t = t[idx]
    n = np.clip(np.ceil(np.maximum.reduce([np.linalg.norm(t[:, i]-t[:, i-1], axis=1) for i in range(3)])/1.1), 1, 1200).astype(int); n = np.where(n > 24, (n+7)//8*8, n); look = [paint(x) for x in names]; col = np.array([c for c, _ in look], "f4"); kind = np.array([c for _, c in look])
    dep = np.full(2*W*H, np.inf, "f4"); img = np.full((W*H, 3), (150., 175., 200.), "f4"); L = np.array([.35, .45, .82], "f4"); L = (L/np.linalg.norm(L))@R; L = L.astype("f4"); jobs = []
    for m in np.unique(n):
        x, y = np.nonzero(np.add.outer(np.arange(m), np.arange(m)) < m); u, v = (x+1/3)/m, (y+1/3)/m; x, y = np.nonzero(np.add.outer(np.arange(m), np.arange(m)) < m-1); u, v = np.r_[u, (x+2/3)/m], np.r_[v, (y+2/3)/m]; B = np.stack([1-u-v, u, v], 1).astype("f4"); each = max(1, 1500000//len(B)); all_ = idx[n == m]
        for i in range(0, len(all_), each): jobs.append((B, all_[i:i+each]))
    up = np.array([0, 0, 1.])@R
    for last in (False, True):
        for B, j in jobs:
            g = (B@q[F[j]]).reshape(-1, 3); X = (W/2+g[:, 0]/g[:, 2]*k).astype(np.int32); Y = (H/2-g[:, 1]/g[:, 2]*k).astype(np.int32); w = np.flatnonzero((X >= 0) & (X < W) & (Y >= 0) & (Y < H)); tri = np.repeat(j, len(B))[w]; px = Y[w]*W+X[w]+(kind[M[tri]] == 2)*W*H; d = g[w, 2]
            if not last: np.minimum.at(dep, px, d); continue
            e = np.flatnonzero((d <= dep[px]) & (px < W*H)); w, px, tri = w[e], px[e], tri[e]; nn = ((B[w % len(B)][:, :, None]*N[F[tri]]).sum(1))@R.astype("f4"); nn /= np.linalg.norm(nn, axis=1)[:, None]+1e-20; e_ = g[w]/np.linalg.norm(g[w], axis=1)[:, None]; nn *= -np.sign((nn*e_).sum(1))[:, None]; lum = .35+.65*np.maximum(0, nn@L); rf = (e_-2*(e_*nn).sum(1)[:, None]*nn)@up; mt = M[tri]
            img[px] = col[mt]*np.where(kind[mt] == 1, lum*(.8+.2*np.sign(np.sin(rf*22))), lum)[:, None]
    g = dep[W*H:] < dep[:W*H]; img[g] = img[g]*.55+np.array([40, 60, 70])*.35
    return Image.fromarray(img.reshape(H, W, 3).clip(0, 255).astype("u1"))
if __name__ == "__main__":
    out, car, views = sys.argv[1:4]; levels = (sys.argv[4] if len(sys.argv) > 4 else "hi,mid").split(","); cars = [load(car, l) for l in levels]; views = views.split(",")
    for v in views:
        im = Image.new("RGB", (1210*len(cars), 830), "white"); D = ImageDraw.Draw(im)
        for i, (l, c) in enumerate(zip(levels, cars)): im.paste(render(c, v), (i*1210, 30)); D.text((i*1210+8, 2), f"{car} {l}: {len(c[2])} triangles, {v}", fill="black", font_size=22)
        import time; name = out.replace(".png", f"-{v if v in VIEWS else views.index(v)}.png"); im.save(name); print(name, flush=True)
