"""badge.py: finds the car's own emblem under a new logo: small separate pieces at that place, on the outside of the car. Nothing is changed here; the launcher makes "Remove" edits of the answer.
usage: python launcher/badge.py <car folder>     what would go for each logo in liveries.json"""
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).parent))
import edits, liveries
NAMED = ("badge", "logo", "emblem", "symbol", "sign"); NEVER = ("light", "lamp", "plate", "glass", "carpaint", "vehicle_paint", "livery", "tire", "tyre")

def under(scene, layer, size, skip_nodes=()):
    """[(node, material, [[first, last], ...], share of the piece)]; size: pixels of the picture"""
    u, v, out = liveries.SIDES[layer["side"]]; q = liveries.layer_quad(layer, size); mid = q.mean(0); half = np.maximum(np.abs(q-mid).max(0), .05)+.015; found = []; top = -9.
    for i, p in enumerate(scene.pieces):
        m = scene.materials[p.material].name.lower()
        if p.node in skip_nodes or p.wheel or any(w in m for w in NEVER): continue
        T = np.asarray(scene.triangles(p.node, p.material), float); a = np.stack([T @ u, T @ v], -1)
        if not (np.abs(a.reshape(-1, 2)-mid) < half).all(1).any(): continue
        lab = scene._island_labels(i); lo = np.full((lab.max()+1, 2), 9.); hi = -lo; far = np.full(lab.max()+1, -9.)
        for k in range(3): np.minimum.at(lo, lab, a[:, k]); np.maximum.at(hi, lab, a[:, k]); np.maximum.at(far, lab, T[:, k] @ out)
        c = (lo+hi)/2; s = (hi-lo).max(1); named = any(w in m or w in p.node.lower() for w in NAMED)
        ok = (np.abs(c-mid) < (half if named else half*.8)).all(1) & (s < (.25 if named else .16)) & (np.bincount(lab, minlength=len(s)) > 0)
        for n in np.flatnonzero(ok): found.append((p, i, n, far[n], named)); top = max(top, far[n])
    keep = {}
    for p, i, n, far, named in found:
        if far > top-.05: keep.setdefault((p.node, p.material, i), []).append(n)
    return [(node, mat, edits.ranges(np.flatnonzero(np.isin(scene._island_labels(i), n))), float(np.isin(scene._island_labels(i), n).mean())) for (node, mat, i), n in keep.items()]

NOT_ONE = ("reflector", "exhaust", "tow", "sensor", "camera", "wiper", "antenna", "grille", "grill", "mesh", "radar", "czujnik", "parktronic")
SURE, GUESS = .85, .4

def _rows(lo, hi, num, front):
    """islands that stand side by side as letters do (and rings that lie on each other) as one: [(low, high, triangles, how many)]"""
    size, mid = hi-lo, (hi+lo)/2; small = np.flatnonzero((size[:, 0] < .12) & (size[:, 1] < .12) & (size[:, 0]+size[:, 1] > .008) & (np.abs(mid[:, 0]) < .22) & (hi[:, 2] > front))
    if len(small) < 2 or len(small) > 600: return []
    a, b = lo[small], hi[small]; h = (b-a)[:, 1]
    gap = np.maximum(a[:, None, :2]-b[None, :, :2], a[None, :, :2]-b[:, None, :2])
    join = (gap[..., 0] < np.minimum(.03, 1.2*np.maximum(h[:, None], h[None]))) & (gap[..., 1] < 0) & (np.abs(a[:, None, 2]-a[None, :, 2]) < .05)
    up = np.arange(len(small))
    while True:
        new = np.where(join, up[None, :], len(small)).min(1)
        if (new == up).all(): break
        up = new
    return [(a[up == k].min(0), b[up == k].max(0), int(num[small][up == k].sum()), int((up == k).sum())) for k in np.unique(up) if (up == k).sum() > 1]

def _end(scene, side, skip_nodes):
    """candidates for the emblem at one end: compact things on the middle line, and how much of each one sees"""
    u, v, out = liveries.SIDES[side]
    use = [(i, p) for i, p in enumerate(scene.pieces) if p.count and p.node not in skip_nodes and not p.wheel]
    T = {i: np.asarray(scene.triangles(p.node, p.material), float) for i, p in use}
    end = max(float((t @ out).max()) for t in T.values()); rng = np.random.default_rng(1); pts = {}
    cell = .008; grid = np.full((100, 500), -99.)                       # what is outermost: u -0.4..0.4, every height
    ylo = float(min((t @ v).min() for t in T.values()))
    def place(P): return np.clip(((P @ u+.4)/cell).astype(int), 0, 99), np.clip(((P @ v-ylo)/cell).astype(int), 0, 499)
    for i, p in use:
        t = T[i][((T[i] @ out).max(1) > end-1.) & (np.abs(T[i] @ u).min(1) < .45)]
        if not len(t) or "glass" in scene.materials[p.material].name.lower(): continue
        a = np.linalg.norm(np.cross(t[:, 1]-t[:, 0], t[:, 2]-t[:, 0]), axis=1)/2; k = np.clip(np.ceil(a/(cell*cell/3)), 1, 20000).astype(int); j = np.repeat(np.arange(len(t)), k)
        r = rng.random((len(j), 2)); over = r.sum(1) > 1; r[over] = 1-r[over]; t = t[j]; P = t[:, 0]+(t[:, 1]-t[:, 0])*r[:, :1]+(t[:, 2]-t[:, 0])*r[:, 1:]
        P = P[np.abs(P @ u) < .4]; pts[i] = P; gu, gv = place(P); np.maximum.at(grid, (gu, gv), P @ out)
    got = []
    for i, p in use:
        if i not in pts or p.material < 0: continue
        m = scene.materials[p.material]; name = m.name.lower().split(" ", 1)[-1]; node = p.node.lower()
        named = any(w in m.name.lower() or w in node for w in NAMED)
        if any(w in name for w in NEVER) or not named and (any(w in name for w in NOT_ONE) or any(w in node for w in ("exhaust", "wiper", "antenna", "camera", "sensor", "radar", "czujnik", "parktronic"))): continue
        t = T[i]; q = np.stack([t @ u, t @ v, t @ out], -1)
        if not (np.abs(q[..., 0]) < .15).any(): continue
        lab = scene._island_labels(i); n = lab.max()+1; lo = np.full((n, 3), 9.); hi = -lo
        for k in range(3): np.minimum.at(lo, lab, q[:, k]); np.maximum.at(hi, lab, q[:, k])
        num = np.bincount(lab, minlength=n)
        rows = _rows(lo, hi, num, end-.55); La = np.concatenate([lo, np.array([r[0] for r in rows]).reshape(-1, 3)]); Lb = np.concatenate([hi, np.array([r[1] for r in rows]).reshape(-1, 3)]); s, mid = Lb-La, (La+Lb)/2
        fit = (np.abs(mid[:, 0]) < .018) & (s[:, 0] > .04) & (s[:, 0] < .34) & (s[:, 1] > .016) & (s[:, 1] < .18) & (s[:, 1] < 1.6*s[:, 0]) & (s[:, 0] < 9*s[:, 1]) & (Lb[:, 2] > end-.5)
        for j in np.flatnonzero(fit):      # thousands of islands: only those of an emblem's size and place
            a, b, tris, parts = (lo[j], hi[j], int(num[j]), 1) if j < n else rows[j-n]; w, h, _ = b-a; c = (a+b)/2
            if w > .22 and h > .085 and 1.5 < w/h < 2.8: continue            # a license plate
            P = pts[i]; P = P[(P @ u > a[0]) & (P @ u < b[0]) & (P @ v > a[1]) & (P @ v < b[1]) & (P @ out > a[2]-.002) & (P @ out < b[2]+.002)]
            if not len(P): continue
            gu, gv = place(P); seen = float((P @ out > grid[gu, gv]-.015).mean())
            if seen < .35: continue
            got.append(dict(x=float(c[0]), y=float(c[1]), w=float(w), h=float(h), n=tris, parts=parts, mat=p.material, named=named, picture=m.tex is not None and m.tex >= 0, seen=seen))
    return got, ylo

def _once(scene, side, skip_nodes):
    """_end(), kept on the scene: find() looks at both ends, and is asked for both"""
    key = side, tuple(sorted(map(str, skip_nodes))), tuple((p.node, p.material, p.start, p.count) for p in scene.pieces), float(scene.pos.sum()); kept = scene.__dict__.setdefault("_badge_ends", {})
    if key not in kept: kept[key] = _end(scene, side, skip_nodes)
    return kept[key]

def find(scene, side, skip_nodes=()):
    """(x on the picture, height, width, how sure) of the car's own emblem at the front or rear; None when nothing looks like one.
    An emblem: on the middle line, compact, on the outside, up near the edge of the hood or trunk (what sits low is a sensor or a camera),
    finely made or named, or a picture on a flat part. Sure only when more than its shape says so: its name, the same picture at the other end or on the wheels, or letters in a row"""
    found, ylo = _once(scene, side, skip_nodes)
    if not found: return None
    other, _ = _once(scene, "rear" if side == "front" else "front", skip_nodes)
    top = float(np.percentile(scene.pos[:, 1], 99.5)); tall = max(top-ylo, .5)
    twice = {c["mat"] for c in other if c["named"] and .04 < c["w"] < .16} | {p.material for p in scene.pieces if p.wheel}
    best = None
    for c in found:
        rel = (c["y"]-ylo)/tall; round_ = .7 < c["w"]/c["h"] < 1.45 and .045 < c["w"] < .15 and c["h"] < .14; letters = c["parts"] >= 3 and c["w"] > 2*c["h"]
        if rel < .38 or rel > .9: continue                          # low on the bumper, or up on the roof
        again = c["mat"] in twice and (c["named"] or c["picture"]); fine = c["n"] >= 60 or c["n"] >= 40 and round_
        if not (fine or c["named"] or letters or c["picture"] and round_): continue
        proof = c["named"] or again and round_
        score = 2.5*c["named"]+1.5*again+1.2*round_+.8*letters+.4*c["picture"]+.25*np.log(max(c["n"], 2))+2*c["seen"]+5*min(rel, .75)
        sure = SURE if proof or letters and c["n"] > 150 else GUESS
        if best is None or score > best[0]: best = (score, c, sure)
    return None if best is None else (best[1]["x"], best[1]["y"], best[1]["w"], best[2])

if __name__ == "__main__":
    import json, view3d; from PIL import Image
    for c in sys.argv[1:]:
        c = Path(c); s = view3d.Scene.from_glb(c/"vehicle.glb"); d = json.loads((c/"launcher.json").read_text("utf-8")) if (c/"launcher.json").is_file() else {}
        for l in [l for l in json.loads((c/"liveries.json").read_text("utf-8")) if l.get("kind") == "logo"] if (c/"liveries.json").is_file() else [dict(side=x, center=[0, y], width=.12) for x, y in (("front", float(sys.argv[2])), ("rear", float(sys.argv[3])))]:
            print(c.name, l["side"]); [print("  ", n, s.materials[m].name, sum(b-a+1 for a, b in t), "triangles", f"{x:.0%}") for n, m, t, x in under(s, l, Image.open(c/l["image"]).size if "image" in l else (100, 100), d.get("exclude", ()))]
        break
