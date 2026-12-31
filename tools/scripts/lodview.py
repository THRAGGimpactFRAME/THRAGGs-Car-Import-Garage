"""lodview.py <out.png> <build or model or try:car> <front|rear|side>[:half width m] : the zones of a finished car seen straight on, each detail level next to the other, one color per zone; other materials gray, with depth"""
import sys; sys.path[0].endswith("scripts") and sys.path.append(sys.path.pop(0))   # own folder last: a script here may be named like one of Python's own
import sys, zlib; import numpy as np; from PIL import Image, ImageDraw; import lodread as L
COL = dict(logo=(40, 110, 255), edge=(20, 20, 20), white=(255, 255, 255), livery=(230, 40, 40), fill=(255, 170, 0), grille=(0, 190, 90), edge_hawk=(255, 220, 0))
def color(name):
    z = name.replace("carpaint livery", "carpaint zone livery").split("carpaint zone ")[-1] if "zone" in name or "livery" in name else None
    if z: return next((c for k, c in sorted(COL.items(), key=lambda q: -len(q[0])) if z.startswith(k)), (255, 0, 255)), True
    h = zlib.crc32(name.encode()); return (np.array([150, 150, 150]) if "carpaint" in name else np.array([90+h % 50, 90+h//50 % 50, 90+h//2500 % 50])), False
def draw(parts, c, R, half, W, H):
    img = np.full((H, W, 3), 235, "u1"); dep = np.full((H, W), -1e9); k = W/2/half; n = 0
    for name, pts, tri in parts:
        q = (pts-c)@R; q = np.c_[W/2+q[:, 0]*k, H/2-q[:, 1]*k, q[:, 2]]; t = q[tri]; lo, hi = t.min(1), t.max(1)
        t = t[(hi[:, 0] > 0) & (lo[:, 0] < W) & (hi[:, 1] > 0) & (lo[:, 1] < H) & (hi[:, 2] > -.15)]; col, zone = color(name); n += len(t)*zone
        w = pts[tri] if False else None
        for a, b, d in t:
            x0, x1 = max(0, int(min(a[0], b[0], d[0]))), min(W, int(max(a[0], b[0], d[0]))+2); y0, y1 = max(0, int(min(a[1], b[1], d[1]))), min(H, int(max(a[1], b[1], d[1]))+2)
            ar = (b[0]-a[0])*(d[1]-a[1])-(b[1]-a[1])*(d[0]-a[0])
            if abs(ar) < 1e-9 or x0 >= x1 or y0 >= y1: continue
            X, Y = np.meshgrid(np.arange(x0, x1)+.5, np.arange(y0, y1)+.5); u = ((X-a[0])*(d[1]-a[1])-(Y-a[1])*(d[0]-a[0]))/ar; v = ((b[0]-a[0])*(Y-a[1])-(b[1]-a[1])*(X-a[0]))/ar
            z = a[2]+u*(b[2]-a[2])+v*(d[2]-a[2]); s = dep[y0:y1, x0:x1]; m = (u >= -1e-6) & (v >= -1e-6) & (u+v <= 1.000001) & (z > s); s[m] = z[m]
            nz = np.cross((b-a)/[k, k, 1], (d-a)/[k, k, 1]); f = .55+.45*abs(nz[2])/(np.linalg.norm(nz)+1e-15); img[y0:y1, x0:x1][m] = np.array(col)*(f if not zone else 1)
    return img, n
def collect(b, s):
    if b.startswith("try:"):   # straight from cars/<car>/body.glb through parts(), without a build
        import lodtry as T, json
        car = b[4:]; d, raw = T.read_geometry_source(T.ROOT/f"cars/{car}/body.glb"); cfg = json.loads((T.ROOT/f"cars/{car}/body.vehicle").read_text(encoding="utf-8"))["config"]
        return [(n, np.array(p), np.array(ix).reshape(-1, 3)) for p, _, _, ix, _, k in T.C.parts(d, raw, cfg, T.reference(cfg.get("donor", "phoenix")+s+".zft")[1], {"_hi": 0, "_mid": .025, "": .08}[s]) for n in [d["materials"][k]["name"]] if "glass" not in n.lower()]
    p = L.read(b, s); first = min(q[0] for q in p); return [(q[2], q[3], q[4]) for q in p if q[0] == first and "glass" not in q[2].lower()]
def view(parts, side):
    want = lambda n: ("zone" in n and n[-2:] == dict(front="_f", rear="_r").get(side)) or side == "side" and ("livery" in n or "edge_hawk" in n) or side == "grille" and "grille" in n
    P = [(p, t) for n, p, t in parts if want(n)]; T = np.concatenate([p[t] for p, t in P])
    if side == "side": T = T[T[:, :, 0].mean(1) > .3]
    n = np.cross(T[:, 1]-T[:, 0], T[:, 2]-T[:, 0]); out = dict(front=1, grille=1, rear=-1, side=0)[side]; sg = np.array([1., 0, 0]) if side == "side" else np.array([0, float(np.sign(T[..., 1].mean())), 0])
    n = (n*np.sign(n@sg)[:, None]).sum(0); n /= np.linalg.norm(n); x = np.cross([0, 0, 1], n); x /= np.linalg.norm(x); a = T.reshape(-1, 3); return (a.min(0)+a.max(0))/2, np.stack([x, np.cross(n, x), n], 1), max((a.max(0)-a.min(0)))/2*1.25
if __name__ == "__main__":
    out, b, what = sys.argv[1:4]; what, _, h = what.partition(":"); b = b if b.startswith("try:") or (L.BUILDS/b).is_dir() else L.newest(b); hi = collect(b, "_hi"); c, R, half = view(hi, what); half = float(h or half); W = 1000; H = int(sys.argv[4]) if len(sys.argv) > 4 else 800; im = Image.new("RGB", (3*W+20, H+40), "white"); D = ImageDraw.Draw(im)
    for i, s in enumerate(("_hi", "_mid", "")):
        a, n = draw(hi if s == "_hi" else collect(b, s), c, R, half, W, H); im.paste(Image.fromarray(a), (i*(W+10), 40)); D.text((i*(W+10)+10, 12), f"{b} {what} {s or 'far'}: {n} zone triangles, view {2*half*100:.0f} cm wide", fill="black", font_size=20)
    im.save(out); print(out)
