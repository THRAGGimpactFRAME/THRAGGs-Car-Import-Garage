"""trunkview.py <out.png> [hood] <car or folder>...: looks into the open trunk (or under the open hood) from behind low and high, from the
left, the right and above, as the game draws it (one side only). Only inside the opening (where the shut lid is seen from that eye). Counted as
see-through (pink): the sky or ground, a wheel, the underside of the car, or anything behind a surface that is seen from behind (the skin from
inside). Only lines of sight into the trunk's own room count (closeholes.in_opening). Second number (deep):
share that shows something more than 35 cm past the lid's inner edge (cabin, back seat: normal on an SUV, often a trunk's own front wall). Reads only."""
import sys, json, numpy as np; from PIL import Image, ImageDraw; sys.path.insert(0, "tools/scripts"); import holes as H, closeholes as CH
from pathlib import Path
VIEWS = (("behind high", 0, 1.0, 1.1), ("behind low", 0, .22, 1.45), ("left", -1.0, .65, .75), ("right", 1.0, .65, .75), ("above", 0, 1.5, .3))

def unique(body):
    """part names as the builder gives them (compiler/glb_geometry.py): the second of a name is <name>__vf_<node>"""
    nodes = body.glb.g["nodes"]; at = {id(x): i for i, x in enumerate(nodes)}; reserved = {x.get("name") for x in nodes}; seen, new = set(), {}
    for i, x in enumerate(nodes):
        n = x.get("name", "")
        if not n.strip() or n in seen:
            k = f"{n or 'node'}__vf_{i}"
            while k in reserved: k += "_"
            reserved.add(k); n = k
        seen.add(n); new[i] = n
    parts = list(body.parts)
    for q, m, a, c, nm, x in body.rows:
        if c: parts[body.N[a]] = new[at[id(x)]]
    return parts

def look_in(card, f, which, size=600):
    """[(view name, see-through % of the opening, deep %, picture)]"""
    f = Path(f); b = H.Body(f/"body.glb"); cfg = json.loads((f/"body.vehicle").read_text(encoding="utf-8-sig"))["config"]; P = cfg.get("panels", {}); names = unique(b)
    part = lambda r: np.isin(b.N, [i for i, p in enumerate(names) if p in {x["node"] for x in P.get(r, [])}]); lid = part(which)
    if not (lid & ~b.glass).any(): return []
    Q = b.P[b.F[lid & ~b.glass]].reshape(-1, 3); lo, hi = np.percentile(Q, 1, 0), np.percentile(Q, 99, 0); mid = (lo+hi)/2
    other = b.P[b.F[part({"hood": "trunk", "trunk": "hood"}[which]) & ~b.glass]].reshape(-1, 3); way = np.sign(mid[2]-(other[:, 2].mean() if len(other) else b.middle[:, 2].mean()))
    inner = (lo if way > 0 else hi)[2]; floor = np.percentile(b.P[:, 1], .3)
    wheels = cfg.get("wheel_measurements", {}); D = H.drum_mesh(card, wheels, (0, 0)); C = H.colors(b)
    shut = card.mesh(b.P, b.F, np.where(lid, 1, 0)); dark = np.isin(b.N, [i for i, p in enumerate(b.parts) if p in ("tub_sheet", "tub_skirt")])
    opened = card.mesh(b.P, b.F, np.where(lid, -1, np.where(dark, 1, 0))); old = card.size; card.resize(size); out = []
    rim = [(D, [0], True)] if D else []; n = len(b.F)
    for name, x, up, back in VIEWS:
        to = np.array([0., lo[1]+.25*(hi[1]-lo[1])-.1, mid[2]]); eye = to+[x, up+.35*(hi[1]-lo[1]), way*(back+.5*(hi[2]-lo[2]))]; L = H.turned(eye, to, .62)
        n0, _, _ = card.draw(L, [(shut, [0, 1], False)]+rim); inside = (n0 >= 0) & (n0 < n); inside[inside] = lid[n0[inside]]
        n1, _, z1 = card.draw(L, [(opened, [0, 1], False)]+rim); n2, back_, z2 = card.draw(L, [(opened, [0], True)]+rim)   # a tub panel seen from behind is nothing new: no hole
        k = (np.arange(size)+.5)/size*2-1; X, Y = np.meshgrid(k*L[2], k*L[2]); ray = np.stack([X, Y, -np.ones_like(X)], -1)@L[1]; at = L[0]+ray*z1[..., None]
        on = (n1 >= 0) & (n1 < n)
        through = inside & ((n1 < 0) | (n1 >= n) | (back_ & (n2 >= 0) & (n2 < n) & (z1-z2 > .03)) | (on & (at[..., 1] < floor+.16)))
        sky = n1 < 0; im_ = Image.fromarray(np.pad(sky, 1, constant_values=True).astype("u1")*255); ImageDraw.floodfill(im_, (0, 0), 128); outer = np.asarray(im_)[1:-1, 1:-1] == 128
        through &= ~outer                                   # the sky past the car's outline (the lid stood in front of it) is no hole
        through &= CH.in_opening(L, size, z2, lo, hi, way)     # not a spoiler's outline or a fender top beside the opening
        deep = inside & ~through & on & ((at[..., 2]-inner)*way < -.35)
        ray /= np.linalg.norm(ray, axis=-1)[..., None]; N = np.r_[b.normal, np.zeros((1, 3))]; q = np.where(on, n1, n)
        lum = .5+.5*np.abs((N[q]*ray).sum(-1)); im = np.r_[C[:n], [(60, 95, 60)]][q]*lum[..., None]; im[~on & (n1 >= n)] = (60, 95, 60); im[n1 < 0] = (200, 200, 205); im[~inside] = im[~inside]*.45
        im[through] = (255, 40, 220)
        total = max(inside.sum(), 1); out.append((name, 100*through.sum()/total, 100*deep.sum()/total, im.clip(0, 255).astype("u1")[::-1]))
    card.resize(old); [card.free(m) for m in (shut, opened, D) if m]; return out

if __name__ == "__main__":
    a = sys.argv[1:]; which = "hood" if "hood" in a else "trunk"; card = H.Card(); tiles = []
    for c in [x for x in a[1:] if x != "hood"]:
        f = Path(c) if "/" in c or "\\" in c else Path("cars")/c; got = look_in(card, f, which)
        if not got: print(f"{f.name:22} no {which}"); continue
        tiles += [(f"{f.name} {v}: {t:.1f} % (deep {k:.1f})", im) for v, t, k, im in got]
        print(f"{f.name:22} see-through "+" ".join(f"{t:5.1f}" for _, t, _, _ in got)+f"  sum {sum(t for _, t, _, _ in got):6.1f}   deep "+" ".join(f"{k:5.1f}" for _, _, k, _ in got), flush=True)
    if tiles: H.sheet(tiles, a[0], cols=5, w=380)
