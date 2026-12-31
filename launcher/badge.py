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

def find(scene, side, skip_nodes=()):
    """(x on the picture, height, width) of the car's own emblem at the front or rear; None when nothing looks like one. An emblem: on the middle line, compact, 5 to 26 cm, on the outside, and finely made (many triangles on a small place)"""
    u, v, out = liveries.SIDES[side]; lay = dict(side=side, center=[0, 0], width=.1); best = None
    names = NEVER+("reflector", "exhaust", "tow", "sensor", "camera", "wiper", "antenna", "grille", "grill", "mesh")
    end = max(float((np.asarray(scene.triangles(p.node, p.material), float) @ out).max()) for p in scene.pieces if p.count and p.node not in skip_nodes)
    for i, p in enumerate(scene.pieces):
        m = scene.materials[p.material].name.lower().split(" ", 1)[-1]      # without the kind of shader in front
        if p.node in skip_nodes or p.wheel or any(w in m for w in names): continue
        T = np.asarray(scene.triangles(p.node, p.material), float); a = np.stack([T @ u, T @ v], -1); named = any(w in m or w in p.node.lower() for w in NAMED)
        if not (np.abs(a[..., 0]) < .15).any(): continue
        lab = scene._island_labels(i); n = lab.max()+1; lo = np.full((n, 2), 9.); hi = -lo; far = np.full(n, -9.)
        for k in range(3): np.minimum.at(lo, lab, a[:, k]); np.maximum.at(hi, lab, a[:, k]); np.maximum.at(far, lab, T[:, k] @ out)
        w = hi-lo; c = (lo+hi)/2; num = np.bincount(lab, minlength=n)
        for j in np.flatnonzero((np.abs(c[:, 0]) < .012) & (w[:, 0] > .05) & (w[:, 0] < .26) & (w[:, 1] > .02) & (w[:, 1] < .2) & (w[:, 0] < 5*w[:, 1]) & (w[:, 1] < 1.6*w[:, 0]) & (num > 60) & (far > end-.45)):
            round_ = 1-abs(np.log(w[j, 0]/w[j, 1]))/1.7; score = np.log(num[j])*(.5+round_)*(2.5 if named else 1); hit = (score, c[j], w[j, 0], far[j], p.node, p.material); best = max([best, hit], key=lambda h: h[0]) if best else hit
    return None if best is None else (float(best[1][0]), float(best[1][1]), float(best[2]))

if __name__ == "__main__":
    import json, view3d; from PIL import Image
    for c in sys.argv[1:]:
        c = Path(c); s = view3d.Scene.from_glb(c/"vehicle.glb"); d = json.loads((c/"launcher.json").read_text("utf-8")) if (c/"launcher.json").is_file() else {}
        for l in [l for l in json.loads((c/"liveries.json").read_text("utf-8")) if l.get("kind") == "logo"] if (c/"liveries.json").is_file() else [dict(side=x, center=[0, y], width=.12) for x, y in (("front", float(sys.argv[2])), ("rear", float(sys.argv[3])))]:
            print(c.name, l["side"]); [print("  ", n, s.materials[m].name, sum(b-a+1 for a, b in t), "triangles", f"{x:.0%}") for n, m, t, x in under(s, l, Image.open(c/l["image"]).size if "image" in l else (100, 100), d.get("exclude", ()))]
        break
