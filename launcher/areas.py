"""areas.py: which parts of a livery or logo picture take a color of the game (main, outline, alternate 1-3), and what the build makes of it.

A layer of liveries.json may have "areas": "livery/<id>_areas.png", an 8 bit picture of area numbers (AREAS below), at most SIDE pixels long.
No window code here; the window is areaview.py.

  Areas(picture)               the picture, its flat colors, and the numbers chosen so far
    .pick(x, y, like, spot)    what a click at (x, y) selects: the same color everywhere, or only this spot
    .suggest()                 a first proposal: the largest color is main, a thin one around it the outline, others alternates
  split(folder, layer)         one layer -> the layers the build cuts: the rest of the picture, and one plain layer for each area
  zone(layer, number)          the name of the color area in the game files"""
import math
from pathlib import Path

import numpy as np
from PIL import Image

SIDE = 1400
KEEP, MAIN, EDGE, ALT1, ALT2, ALT3, OUT = 0, 1, 2, 3, 4, 5, 9
AREAS = {KEEP: "Keep the picture", MAIN: "Main color", EDGE: "Outline", ALT1: "Alternate 1", ALT2: "Alternate 2", ALT3: "Alternate 3", OUT: "Leave out"}
ORDER = (KEEP, MAIN, ALT1, ALT2, ALT3, EDGE)                # from the lowest to the highest: a lower one reaches a little under the higher ones
UNDER = 3                                                   # pixels it reaches under them: no gap at the border
LIVERY = {MAIN: "livery_main", EDGE: "livery_edge", ALT1: "livery_alt1", ALT2: "livery_alt2", ALT3: "livery_alt3"}
LOGO = {MAIN: "logo", EDGE: "edge", ALT1: "white", ALT2: "alt2"}          # + _f or _r: front and rear


def zone(layer, number):
    if layer.get("kind") != "logo":
        return LIVERY[number]
    return f"{LOGO.get(number, 'alt2')}_{'r' if layer['side'] == 'rear' else 'f'}"


def _lab(rgb):
    c = np.asarray(rgb, float)/255
    c = np.where(c > .04045, ((c+.055)/1.055)**2.4, c/12.92)
    x = c @ np.array([[.4124, .2126, .0193], [.3576, .7152, .1192], [.1805, .0722, .9505]])/[.9505, 1, 1.089]
    x = np.where(x > .008856, np.cbrt(np.maximum(x, 0)), 7.787*x+16/116)
    return np.stack([116*x[..., 1]-16, 500*(x[..., 0]-x[..., 1]), 200*(x[..., 1]-x[..., 2])], -1).astype("f4")


def grown(m, steps=1):
    for k in range(steps):
        p = np.pad(m, 1)
        m = p[1:-1, 1:-1] | p[:-2, 1:-1] | p[2:, 1:-1] | p[1:-1, :-2] | p[1:-1, 2:]
        if k % 2:                                           # every second step also the corners: rounder
            p = np.pad(m, 1)
            m = m | p[:-2, :-2] | p[2:, 2:] | p[:-2, 2:] | p[2:, :-2]
    return m


def soft(m, rounds=2):
    """0..1, the edge of a mask evened out"""
    a = m.astype("f4")
    for _ in range(rounds):
        for axis in (0, 1):
            p = np.pad(a, [(1, 1) if k == axis else (0, 0) for k in range(2)], mode="edge")
            n = a.shape[axis]
            a = (np.take(p, range(n), axis)+2*np.take(p, range(1, n+1), axis)+np.take(p, range(2, n+2), axis))/4
    return a


def spots(label, on):
    """Number of the connected spot of equal label for each pixel (0: not on), by runs per row joined from row to row."""
    H, W = label.shape
    v = np.where(on, label.astype(np.int64)+1, 0)
    start = np.ones((H, W), bool)
    start[:, 1:] = v[:, 1:] != v[:, :-1]
    run = np.cumsum(start.ravel()).reshape(H, W)-1          # number of the run
    n = run[-1, -1]+1
    same = (v[1:] == v[:-1]) & (v[1:] > 0)
    pairs = np.unique(np.c_[run[:-1][same], run[1:][same]], axis=0)
    name = np.arange(n)
    while len(pairs):
        a, b = name[pairs[:, 0]], name[pairs[:, 1]]
        low = np.minimum(a, b)
        new = name.copy()
        np.minimum.at(new, a, low)
        np.minimum.at(new, b, low)
        while not (new[new] == new).all():
            new = new[new]
        if (new == name).all():
            break
        name = new
    return np.where(v > 0, name[run]+1, 0)


class Areas:
    _known = {}                                             # the last pictures, sorted by color already: opening one again takes no time

    def __init__(self, picture, numbers=None):
        st = Path(picture).stat()
        key = str(Path(picture).resolve()), st.st_mtime_ns, st.st_size
        if key in self._known:
            self.pixels, self.on, self.lab, self.flat, self.colors = self._known[key]
        else:
            self._read(picture)
            self._known[key] = self.pixels, self.on, self.lab, self.flat, self.colors
            while len(self._known) > 3:
                self._known.pop(next(iter(self._known)), None)
        self.number = np.zeros(self.on.shape, "u1")
        size = self.on.shape[1], self.on.shape[0]
        if numbers is not None and Path(numbers).is_file():
            with Image.open(numbers) as m:
                m = m.convert("L")
                self.number = np.asarray(m if m.size == size else m.resize(size, Image.Resampling.NEAREST)).copy()
        self._same, self._spots = None, None

    def _read(self, picture):
        with Image.open(picture) as im:
            im = im.convert("RGBA")
        k = SIDE/max(im.size)
        if k < 1:
            im = im.convert("RGBa").resize([max(1, round(s*k)) for s in im.size], Image.Resampling.LANCZOS).convert("RGBA")
        self.pixels = np.asarray(im).copy()
        self.on = self.pixels[..., 3] > 127                 # the picture; the rest is see-through
        self.lab = _lab(self.pixels[..., :3])
        self.flat, self.colors = self._flat()

    def _flat(self, most=12, near=13.):
        """A plain color number for each pixel. Blurred borders between two colors belong to one of the two, never to a color of their own."""
        L, on = self.lab, self.on
        step = np.zeros(on.shape, "f4")                     # how much the color changes to the next pixels
        for axis in (0, 1):
            d = np.linalg.norm(np.diff(L, axis=axis), axis=-1)
            both = (on[1:] & on[:-1]) if axis == 0 else (on[:, 1:] & on[:, :-1])
            d = d*both
            pad = lambda a, b: np.pad(d, [(a, b), (0, 0)] if axis == 0 else [(0, 0), (a, b)])
            step = np.maximum(step, np.maximum(pad(0, 1), pad(1, 0)))
        calm = on & (step < 4)
        if calm.sum() < .02*max(1, on.sum()):               # a photo, or very fine lines
            calm = on
        q = np.round(L[calm]/6).astype(int)
        cells, count = np.unique(q, axis=0, return_counts=True)
        order = np.argsort(-count)
        centers = []
        for i in order[:4000]:
            c = cells[i]*6.
            if all(np.linalg.norm(c-x) > near for x in centers):
                centers.append(c)
            if len(centers) == most:
                break
        centers = np.array(centers, "f4") if centers else np.zeros((1, 3), "f4")
        pts = L[calm][:: max(1, calm.sum()//60000)]
        for _ in range(6):
            who = np.linalg.norm(pts[:, None]-centers[None], axis=-1).argmin(1)
            centers = np.array([pts[who == k].mean(0) if (who == k).any() else centers[k] for k in range(len(centers))])
        near_ = np.zeros(on.shape, np.int16)
        far = np.full(on.shape, np.inf, "f4")
        for k, c in enumerate(centers):
            d = np.linalg.norm(L-c, axis=-1)
            near_ = np.where(d < far, k, near_)
            far = np.minimum(far, d)
        label = np.where(calm, near_, -1)
        share = np.bincount(near_[calm], minlength=len(centers))/max(1, calm.sum())
        label[calm & (share[near_] < .0008)] = -1
        for _ in range(24):                                 # the borders: from the calm pixels outwards, to the nearer color
            open_ = on & (label < 0)
            if not open_.any():
                break
            best, dist = np.full(on.shape, -1), np.full(on.shape, np.inf, "f4")
            p = np.pad(label, 1, constant_values=-1)
            for n in (p[:-2, 1:-1], p[2:, 1:-1], p[1:-1, :-2], p[1:-1, 2:]):
                ok = open_ & (n >= 0)
                if ok.any():
                    d = np.full(on.shape, np.inf, "f4")
                    d[ok] = np.linalg.norm(L[ok]-centers[n[ok]], axis=-1)
                    take = d < dist
                    best, dist = np.where(take, n, best), np.minimum(dist, d)
            if not (best >= 0).any():
                break
            label = np.where(open_ & (best >= 0), best, label)
        label = np.where(on & (label < 0), near_, label)
        used, label2 = np.unique(np.where(on, label, -1), return_inverse=True)
        label2 = label2.reshape(on.shape)-(1 if used[0] < 0 else 0)
        used = used[used >= 0]
        rgb = self.pixels[..., :3]
        colors = np.array([np.median(rgb[(label2 == k) & on], axis=0) for k in range(len(used))]) if len(used) else np.zeros((0, 3))
        return label2, colors

    def key(self, x, y, like=0, spot=False):
        """What a click at pixel (x, y) means, as a short key: the same key = the same mask. None = beside the picture."""
        H, W = self.on.shape
        x, y = int(x), int(y)
        if not (0 <= x < W and 0 <= y < H) or not self.on[y, x]:
            return None
        k = int(self.flat[y, x])
        if self._same is None or self._same[0] != (k, like):
            lab = _lab(self.colors)
            same = np.linalg.norm(lab-lab[k], axis=1) <= like*.8+1e-6
            same[k] = True
            self._same, self._spots = ((k, like), self.on & same[self.flat]), None
        if not spot:
            return k, like
        if self._spots is None:
            self._spots = spots(np.zeros_like(self.flat), self._same[1])
        return k, like, int(self._spots[y, x])

    def pick(self, x, y, like=0, spot=False):
        """Mask of what a click at pixel (x, y) means. like: 0..100, further colors that count as the same."""
        k = self.key(x, y, like, spot)
        if k is None:
            return np.zeros(self.on.shape, bool)
        return self._spots == k[2] if spot else self._same[1]

    def reshape(self, number, how):
        """One group a little larger ("grow"), smaller ("shrink") or with an even edge ("smooth"). True = something changed."""
        m = (self.number == number) & self.on
        steps = max(1, round(max(self.on.shape)/500))
        if how == "grow":
            new = grown(m, steps) & self.on
        elif how == "shrink":
            new = m & ~grown(~m & self.on, steps)
        else:
            new = (soft(np.where(self.on, m, grown(m, 4)), 5) > .5) & self.on
        if (new == m).all():
            return False
        self.number[m & ~new] = KEEP
        self.number[new] = number
        return True

    def set(self, mask, number):
        self.number[mask & self.on] = number

    def suggest(self):
        """main: the largest color; outline: the color that is thin and lies around it; then the others by size."""
        n = np.zeros(self.on.shape, "u1")
        size = np.array([((self.flat == k) & self.on).sum() for k in range(len(self.colors))])
        if not len(size):
            return n
        thick = np.zeros(len(size))
        for k in range(len(size)):                          # how much of it is left without its rim: near 0 = only lines
            m = (self.flat == k) & self.on
            r = max(2, round(max(self.on.shape)/160))
            thick[k] = (~grown(~m, r) & m).sum()/max(1, size[k])
        order = [k for k in np.argsort(-size) if size[k] > .004*size.sum()]
        thin = [k for k in order if thick[k] < .35]
        main = next((k for k in order if k not in thin), order[0])
        edge = next((k for k in thin if k != main), None)
        if edge is None and len(order) > 1 and self._around(order, main) is not None:
            edge = self._around(order, main)
        n[(self.flat == main) & self.on] = MAIN
        if edge is not None:
            n[(self.flat == edge) & self.on] = EDGE
        rest = [k for k in order if k not in (main, edge)]
        for number, k in zip((ALT1, ALT2, ALT3), rest):
            n[(self.flat == k) & self.on] = number
        left = [k for k in range(len(size)) if k not in (main, edge, *rest[:3])]
        lab = _lab(self.colors)
        for k in left:                                      # what is too small or too much joins the nearest color
            near = min((q for q in (main, edge, *rest[:3]) if q is not None), key=lambda q: np.linalg.norm(lab[q]-lab[k]))
            m = (self.flat == k) & self.on
            n[m] = n[(self.flat == near) & self.on][0]
        return n

    def _around(self, order, main):
        """The color most of the outer rim has, if it is not the main one."""
        rim = self.on & grown(~np.pad(self.on, 1), 2)[1:-1, 1:-1]
        c = np.bincount(self.flat[rim], minlength=len(self.colors)) if rim.any() else np.zeros(len(self.colors))
        k = int(c.argmax())
        return k if k != main and c[k] > .6*c.sum() else None

    def color_of(self, number):
        """The picture's own color there: what "Original Color" is in the shop."""
        m = (self.number == number) & self.on
        return [int(v) for v in np.median(self.pixels[m][:, :3], axis=0)] if m.any() else None

    def save(self, path):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(self.number).save(path, "PNG")


def split(folder, layer):
    """The layers the build cuts for one layer of the list. A layer without areas stays as it is."""
    folder = Path(folder)
    if not layer.get("areas") or not (folder/layer["areas"]).is_file():
        return [layer]
    a = Areas(folder/layer["image"], folder/layer["areas"])
    used = [n for n in ORDER if ((a.number == n) & a.on).sum() > 12]
    if used == [KEEP]:
        return [layer]
    out = []
    alpha = a.pixels[..., 3].astype("f4")/255
    base = folder/"livery/parts"
    base.mkdir(parents=True, exist_ok=True)
    reach = max(UNDER, math.ceil(max(a.on.shape)*.002))
    for k, n in enumerate(used):
        m = (a.number == n) & (a.pixels[..., 3] > 0)
        higher = np.isin(a.number, used[k+1:]) & a.on
        m |= grown(m & a.on, reach) & higher
        cover = np.minimum(alpha, np.where(grown(~m, 1) & ~higher, soft(m), m))    # its own smooth edge; under a higher one the full reach
        if not (cover > .5).any():
            continue
        px = a.pixels.copy()
        px[..., 3] = np.round(cover*255)
        rel = f"livery/parts/{layer['id']}_{n}.png"
        Image.fromarray(px).save(folder/rel, "PNG", compress_level=3)
        out.append(dict(layer, id=f"{layer['id']}_{n}", image=rel, areas=None, color=zone(layer, n) if n != KEEP else None))
    return out or [layer]


def groups(numbers):
    """Which groups a saved file of numbers has."""
    with Image.open(numbers) as m:
        return {int(k) for k in np.unique(np.asarray(m.convert("L"))[::2, ::2])}


def expand(folder, layers):
    return [y for x in layers for y in split(folder, x)]


def own_colors(folder, layers):
    """{zone name: [r, g, b]} of all layers: the colors the areas have in the pictures."""
    out = {}
    for x in layers:
        if x.get("areas") and (Path(folder)/x["areas"]).is_file():
            a = Areas(Path(folder)/x["image"], Path(folder)/x["areas"])
            for n in ORDER[1:]:
                c = a.color_of(n)
                if c:
                    out.setdefault(zone(x, n), c)
    return out
