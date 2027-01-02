"""Livery pictures as thin real geometry in body.glb (the game's paint surface cannot show pictures). See DESIGN.md.

usage: python launcher/liveries.py <car folder>      puts the layers of liveries.json on the car and checks the result

For other programs (no window needed):
  project(side, points)            car space -> (u, v) metres on the projection plane of a side
  layer_quad(layer, image_size)    corners of the picture on that plane: top left, top right, bottom right, bottom left
  picture_uv(layer, size, uv)      plane -> place in the picture, 0..1, from its top left
  placements(layer)                the layer itself and, with "both", its twin on the other side
  Car(folder).covered(side, on)    which triangles a picture on that side covers (facing and outermost rules)
  apply(folder) / check(folder)    cut the layers into body.glb / test the result

How it works: triangles of the body that lie wholly inside the picture stay as they are; only those its see-through
edge runs through are cut, along the edge followed as a smooth line. All lie LIFT above the paint, each further layer
STEP higher where layers overlap."""
import io
import json
import math
import struct
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).parent))
import areas
FACING = .2                                 # normal against the view direction: less is not covered
PIXEL = .005                                # raster that finds the outermost surface (metres)
LIFT, STEP = .0015, .0004                   # height above the paint, and of each further layer (metres)
OVER_OLD = .001                             # more above a drawing the car already has (the hawk of the Trackhawk)
THIN, GRID, SMALL = 3e-5, 1e-5, 1e-10       # as livery.py: thinner triangles are refused; points sit on a fine grid
SIDE_MAX, SIDE_MIN, LONGEST = 2048, 64, 4   # picture size: pixels, and long side to short side
PICTURE, COLOR = "vehicle_mesh livery ", "carpaint zone "
MARK = "livery"                             # in the extras of everything made here
#        to the right (u)  up (v)       to the viewer
SIDES = {"left": ((0, 0, 1), (0, 1, 0), (-1, 0, 0)), "right": ((0, 0, -1), (0, 1, 0), (1, 0, 0)),
         "top": ((1, 0, 0), (0, 0, -1), (0, 1, 0)), "front": ((-1, 0, 0), (0, 1, 0), (0, 0, -1)),
         "rear": ((1, 0, 0), (0, 1, 0), (0, 0, 1))}
SIDES = {k: np.array(v, float) for k, v in SIDES.items()}
TYPES = {5120: "i1", 5121: "u1", 5122: "<i2", 5123: "<u2", 5125: "<u4", 5126: "<f4"}
WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}


# ---------- projection ----------
def project(side, points):
    return np.asarray(points, float) @ SIDES[side][:2].T


def placements(layer):
    """The layer, and with "both" its twin: same place mirrored at the car's middle, picture not flipped, readable."""
    first = dict(layer, both=False)
    side = layer["side"]
    if not layer.get("both") or side not in ("left", "right"):
        return [first]
    u, v = layer["center"]
    return [first, dict(first, side="right" if side == "left" else "left", center=[-u, v],
                        rotate=-float(layer.get("rotate") or 0))]


def _frame(layer, size):
    w = float(layer["width"])
    a = math.radians(float(layer.get("rotate") or 0))
    right = np.array([math.cos(a), -math.sin(a)])           # clockwise as the viewer sees it
    return np.array(layer["center"], float), right, np.array([-right[1], right[0]]), w, w*size[1]/size[0]


def layer_quad(layer, image_size):
    c, right, up, w, h = _frame(layer, image_size)
    return np.array([c+right*x*w/2+up*y*h/2 for x, y in ((-1, 1), (1, 1), (1, -1), (-1, -1))])


def picture_uv(layer, image_size, uv):
    c, right, up, w, h = _frame(layer, image_size)
    d = np.asarray(uv, float)-c
    x = d @ right/w+.5
    return np.stack([1-x if layer.get("flip") else x, .5-d @ up/h], -1)


# ---------- the car file ----------
def read_glb(path):
    d = Path(path).read_bytes()
    if d[:4] != b"glTF":
        raise ValueError(f"{path} is no GLB file")
    n = struct.unpack_from("<I", d, 12)[0]
    return json.loads(d[20:20+n]), bytearray(d[28+n:28+n+struct.unpack_from("<I", d, 20+n)[0]])


def write_glb(path, g, b):
    while len(b) % 4:
        b.append(0)
    g["buffers"][0]["byteLength"] = len(b)
    j = json.dumps(g, separators=(",", ":")).encode()
    j += b" "*(-len(j) % 4)
    path = Path(path)
    new = path.with_name(path.name+".new")                  # never a half-written car
    with open(new, "wb") as f:
        f.write(struct.pack("<4sIIII", b"glTF", 2, 28+len(j)+len(b), len(j), 0x4E4F534A)+j+struct.pack("<II", len(b), 0x4E4942))
        f.write(b)
    new.replace(path)


def accessor(g, b, i):
    a = g["accessors"][i]
    v = g["bufferViews"][a["bufferView"]]
    t, w = np.dtype(TYPES[a["componentType"]]), WIDTH[a["type"]]
    return np.ndarray((a["count"], w), t, b, v.get("byteOffset", 0)+a.get("byteOffset", 0),
                      (v.get("byteStride") or t.itemsize*w, t.itemsize)).copy()


def _put(g, b, a, kind, code, target):
    while len(b) % 4:
        b.append(0)
    g["bufferViews"].append(dict(buffer=0, byteOffset=len(b), byteLength=a.nbytes, target=target))
    b.extend(a.tobytes())
    x = dict(bufferView=len(g["bufferViews"])-1, componentType=code, count=a.size if kind == "SCALAR" else len(a), type=kind)
    if kind == "VEC3":
        x.update(min=a.min(0).tolist(), max=a.max(0).tolist())
    g["accessors"].append(x)
    return len(g["accessors"])-1


def _local(x):
    if "matrix" in x:
        return np.array(x["matrix"], float).reshape(4, 4).T
    X, Y, Z, w = x.get("rotation", [0, 0, 0, 1])
    m = np.eye(4)
    m[:3, :3] = [[1-2*(Y*Y+Z*Z), 2*(X*Y-Z*w), 2*(X*Z+Y*w)], [2*(X*Y+Z*w), 1-2*(X*X+Z*Z), 2*(Y*Z-X*w)],
                 [2*(X*Z-Y*w), 2*(Y*Z+X*w), 1-2*(X*X+Y*Y)]]
    m[:3, :3] *= np.array(x.get("scale", [1, 1, 1]), float)
    m[:3, 3] = x.get("translation", [0, 0, 0])
    return m


def scene(g):
    """(number, node, matrix) of every node with a mesh."""
    out = []
    todo = [(r, np.eye(4)) for r in reversed(g["scenes"][g.get("scene", 0)]["nodes"])]
    while todo:
        i, m = todo.pop()
        x = g["nodes"][i]
        m = m @ _local(x)
        if "mesh" in x:
            out.append((i, x, m))
        todo += [(k, m) for k in reversed(x.get("children", []))]
    return out


COUNTED = ("accessors", "bufferViews", "materials", "images", "textures", "meshes")


def remove(g, b):
    """Take out everything an earlier run added. Returns the number of triangles that went."""
    note = g["asset"].get("extras", {}).pop("liveries", None)
    gone = 0
    for mesh in g["meshes"]:
        keep = [p for p in mesh["primitives"] if MARK not in p.get("extras", {})]
        gone += sum(g["accessors"][p["indices"]]["count"]//3 for p in mesh["primitives"])
        gone -= sum(g["accessors"][p["indices"]]["count"]//3 for p in keep)
        mesh["primitives"] = keep
    if note:
        for x, mesh in note.get("shared", []):              # a part that had to get a mesh of its own
            g["nodes"][x]["mesh"] = mesh
        if all(len(g.get(k, [])) == note["after"][k] for k in COUNTED) and len(b) == note["after"]["bytes"]:
            for k in COUNTED:                               # nothing came after it: the file is exactly what it was
                if k in g:
                    del g[k][note["before"][k]:]
                    if not g[k]:
                        del g[k]
            del b[note["before"]["bytes"]:]
            return gone
    old = [i for i, m in enumerate(g["materials"]) if MARK in m.get("extras", {})]
    used = {p.get("material") for m in g["meshes"] for p in m["primitives"]}
    old = [i for i in old if i not in used]
    if old:                                                 # something was added later: only the materials go
        number = {k: n for n, k in enumerate(i for i in range(len(g["materials"])) if i not in old)}
        g["materials"] = [m for i, m in enumerate(g["materials"]) if i not in old]
        for m in g["meshes"]:
            for p in m["primitives"]:
                if "material" in p:
                    p["material"] = number[p["material"]]
    return gone


# ---------- which surfaces are covered ----------
def surface_kind(material):
    """"paint", "glass", "drawing" (color areas and drawings that lie on the paint), "clear" (lamps, plates: never covered), "rest"."""
    name = (material.get("name") or "").lower()
    if name.startswith("carpaint zone x") and MARK not in material.get("extras", {}):
        return "paint"                                      # a part with a color of its own (partcolordata.py) is still a painted part
    if MARK in material.get("extras", {}) or name.startswith((PICTURE, "carpaint zone ", "carpaint livery")):
        return "drawing"
    if name.startswith("carpaint"):
        return "paint"
    if any(w in name for w in ("light", "lamp", "licenseplate", "plate", "badge")):
        return "clear"
    if "glass" in name or material.get("alphaMode") == "BLEND":
        return "glass"
    return "rest"


# What a picture may cover. "doors" (the normal choice): on the sides the paint, the trims and the windows of the doors ("window", see
# Car.side_windows), on top the paint and the trims, at the front and the back the paint. Never the front, rear and roof glass.
# "logo" (a brand logo on front, back or top): the paint and trims such as a carbon hood; the car's own logo there counts as taken off.
WANTED = {"paint": ("paint",), "doors": ("paint", "rest", "window"), "logo": ("paint", "rest")}
OLDER = {"paint+glass": "doors", "all": "doors"}            # names in lists of earlier versions


def wanted(layer):
    if layer.get("kind") == "logo" and layer["side"] in ("front", "rear", "top"):
        return "logo"
    on = layer.get("on") or "doors"
    on = OLDER.get(on, on)
    return "paint" if on == "doors" and layer["side"] in ("front", "rear") else on


def raster(t, h, lo, shape, pixel):
    """Triangles t (k, 3, 2) in metres with height h (k, 3): yields (pixel number, triangle, height) of all pixel centres."""
    W, H = shape
    q = (t-lo)/pixel-.5
    a, u, v = q[:, 0], q[:, 1]-q[:, 0], q[:, 2]-q[:, 0]
    d = u[:, 0]*v[:, 1]-u[:, 1]*v[:, 0]
    x0, y0 = (np.clip(np.ceil(q[..., i].min(1)), 0, s).astype(np.int64) for i, s in ((0, W), (1, H)))
    x1, y1 = (np.clip(np.floor(q[..., i].max(1))+1, 0, s).astype(np.int64) for i, s in ((0, W), (1, H)))
    w, n = np.maximum(0, x1-x0), np.maximum(0, x1-x0)*np.maximum(0, y1-y0)
    idx = np.flatnonzero((n > 0) & (abs(d) > 1e-9))
    total = np.cumsum(n[idx])
    s = 0
    while s < len(idx):
        e = max(s+1, int(np.searchsorted(total, (total[s-1] if s else 0)+3_000_000)))
        I = idx[s:e]
        s = e
        r = np.repeat(I, n[I])
        o = np.arange(len(r))-np.repeat(np.cumsum(n[I])-n[I], n[I])
        px, py = x0[r]+o % w[r], y0[r]+o//w[r]
        X, Y = px-a[r, 0], py-a[r, 1]
        k1, k2 = (X*v[r, 1]-Y*v[r, 0])/d[r], (u[r, 0]*Y-u[r, 1]*X)/d[r]
        ok = (k1 >= -1e-9) & (k2 >= -1e-9) & (k1+k2 <= 1+1e-9)
        r, k1, k2 = r[ok], k1[ok], k2[ok]
        yield (py*W+px)[ok], r, h[r, 0]+k1*(h[r, 1]-h[r, 0])+k2*(h[r, 2]-h[r, 0])


def joined(n, faces):
    """Number of the connected piece of each triangle (or pair); n points."""
    lab = np.arange(n)
    while True:
        at = lab[faces]                                     # the names of the pieces, not the points: few rounds
        at = at[(at != at[:, :1]).any(1)]
        new = lab.copy()
        np.minimum.at(new, at.ravel(), np.repeat(at.min(1), faces.shape[1]))
        while not (new[new] == new).all():
            new = new[new]
        if (new == lab).all():
            return lab[faces[:, 0]]
        lab = new


def weld(points, size=2e-4):
    """Number of the place of each point; points closer than half of `size` are always one."""
    if not len(points):
        return np.zeros(0, int)
    n = len(points)
    pairs = []
    for shift in (0., .5):
        q = np.floor(points/size+shift).astype(np.int64)
        q -= q.min(0)
        span = q.max(0)+1
        _, first, at = np.unique((q[:, 0]*span[1]+q[:, 1])*span[2]+q[:, 2], return_index=True, return_inverse=True)
        pairs.append(np.c_[np.arange(n), first[at.ravel()]])
    return np.unique(joined(n, np.concatenate(pairs))[:n], return_inverse=True)[1].ravel()


def lone(corners, area, piece, on, small=.008, box=.06, share=.3):
    """True for triangles of pieces smaller than `small` (m2) with mostly free paint around them in the car's space.
    on: triangles that would be covered; the others are the paint around."""
    n = np.minimum(np.ceil(area/.0009).astype(int), 4000)+1  # points spread over each triangle
    r = np.repeat(np.arange(len(area)), n)
    u, v = np.random.default_rng(2).random((2, len(r)))
    turn = u+v > 1
    u[turn], v[turn] = 1-u[turn], 1-v[turn]
    a = corners[r, 0]
    q = np.floor((a+(corners[r, 1]-a)*u[:, None]+(corners[r, 2]-a)*v[:, None])/box).astype(int)
    q -= q.min(0)-1
    span = q.max(0)+2
    cell = (q[:, 0]*span[1]+q[:, 1])*span[2]+q[:, 2]
    around = []
    for w in (area/n, area*on/n):
        a = np.bincount(cell, w[r], minlength=span.prod()).reshape(span)
        for axis in range(3):
            a = a+np.roll(a, 1, axis)+np.roll(a, -1, axis)
        around.append(a.ravel()[cell])
    size = np.bincount(piece[on], area[on], minlength=piece.max()+1)
    full = np.bincount(piece[r[on[r]]], (around[1]/around[0])[on[r]], minlength=piece.max()+1)
    full /= np.maximum(np.bincount(piece[r[on[r]]], minlength=piece.max()+1), 1)
    return on & (size[piece] < small) & (full[piece] < share)


def wheel_space(config):
    """A drum in place of each wheel (the game's own come there), and a shield behind it: nothing in the wheel well."""
    out = []
    a = np.linspace(0, 2*np.pi, 33)
    ring = np.c_[np.sin(a), np.cos(a)]
    for key, w in (config.get("wheel_measurements") or {}).items():
        c = np.array(w.get("center") or w["point"], float)
        r, half = float(w.get("radius", .34)), min(float(w.get("width", .27)), .34)/2
        s = 1 if key.startswith("r") else -1
        for x, k in ((c[0]+s*half, 1.), (c[0]+s*(half-.05), 1.22)):
            p = np.c_[np.full(33, x), c[1]+ring[:, 0]*r*k, c[2]+ring[:, 1]*r*k]
            out.append(np.stack([np.tile([x, c[1], c[2]], (32, 1)), p[:-1], p[1:]], 1))
        p, q = (np.c_[np.full(33, x), c[1]+ring[:, 0]*r, c[2]+ring[:, 1]*r] for x in (c[0]-half, c[0]+half))
        out += [np.stack([p[:-1], q[:-1], q[1:]], 1), np.stack([p[:-1], q[1:], p[1:]], 1)]
    return np.concatenate(out) if out else np.zeros((0, 3, 3))


class Car:
    """The body as one list of triangles in car space."""

    def __init__(self, folder, body="body.glb", data=None):
        folder = Path(folder)
        self.g, self.b = g, b = data or read_glb(folder/body)
        veh = next((folder/n for n in ("body.vehicle", "import.vehicle") if (folder/n).exists()), None)
        c = json.loads(veh.read_text(encoding="utf-8-sig")) if veh else {}
        self.config = c = c.get("config", c)
        skip = set(c.get("exclude_nodes") or []) | set(c.get("wheel_meshes") or [])
        skip |= {w["node"] for k, w in (c.get("wheels") or {}).items() if k not in (c.get("anchor_only") or [])}
        from pieces import badge
        emblem = badge(g, b)[0]                             # the car's own logos
        P, N, F, own, off = [], [], [], [], []
        self.parts = []                                     # node number, node, matrix, material
        count = 0
        for i, x, m in scene(g):
            if x.get("name") in skip or str(x.get("name", "")).startswith("wheel_"):
                continue
            back = np.linalg.inv(m[:3, :3])
            for k, p in enumerate(g["meshes"][x["mesh"]]["primitives"]):
                if p.get("mode", 4) != 4 or MARK in p.get("extras", {}):
                    continue
                v = accessor(g, b, p["attributes"]["POSITION"]).astype(float)
                f = accessor(g, b, p["indices"]).reshape(-1, 3).astype(np.int64)
                off.append(np.full(len(f), (x["mesh"], k) in emblem))
                if not len(f):
                    continue
                w = v @ m[:3, :3].T+m[:3, 3]
                if "NORMAL" in p["attributes"]:
                    n = accessor(g, b, p["attributes"]["NORMAL"]).astype(float) @ back
                else:
                    n = np.zeros_like(w)
                    face = np.cross(w[f[:, 1]]-w[f[:, 0]], w[f[:, 2]]-w[f[:, 0]])
                    for c3 in range(3):
                        np.add.at(n, f[:, c3], face)
                n /= np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None]
                P.append(w)
                N.append(n)
                F.append(f+count)
                own.append(np.full(len(f), len(self.parts), np.int32))
                self.parts.append((i, x, m, p.get("material")))
                count += len(v)
        self.P, self.N, self.F, self.own, self.emblem = map(np.concatenate, (P, N, F, own, off))
        kinds = [surface_kind(m) for m in g["materials"]]
        self.kind = np.array([kinds[p[3]] if p[3] is not None else "rest" for p in self.parts])[self.own]
        a, u, v = (self.P[self.F[:, k]] for k in range(3))
        face = np.cross(u-a, v-a)
        self.area = np.linalg.norm(face, axis=1)/2
        face /= np.maximum(2*self.area, 1e-30)[:, None]
        mean = self.N[self.F].sum(1)
        self.face = face*np.where((face*mean).sum(1) < 0, -1, 1)[:, None]      # looks where the shading looks
        self.side_windows()
        self.wheels = wheel_space(c)
        self._found, self._top = {}, {}

    def side_windows(self):
        """Glass that looks to the side as a whole becomes "window"; front, rear and roof glass stay "glass"."""
        I = np.flatnonzero(self.kind == "glass")
        if not len(I):
            return
        self.kind = self.kind.astype("<U8")
        used, f = np.unique(self.F[I], return_inverse=True)
        piece = joined(len(used), weld(self.P[used])[f.reshape(-1, 3)])
        n = np.stack([np.bincount(piece, self.area[I]*abs(self.face[I, k])) for k in range(3)], 1)      # sizes only: one pane can have two sides
        aside = n[:, 0] > .75*np.maximum(np.linalg.norm(n, axis=1), 1e-12)         # a door window: .92, a lamp's cover: .64, a windshield: .2
        self.kind[I[aside[piece]]] = "window"

    def tops(self, side, bare=False):
        """Height of the outermost surface per pixel (drawings that lie on the paint left out), and of the drawings. bare: without the car's own logos."""
        if (side, bare) not in self._top:
            q = project(side, self.P)
            lo = q.min(0)-.05
            shape = np.ceil((q.max(0)+.05-lo)/PIXEL).astype(int)
            top, drawn = (np.full(shape[0]*shape[1], -9., np.float32) for _ in range(2))
            away = self.P @ SIDES[side][2]
            lines = self.kind == "drawing"
            there = ~self.emblem if bare else np.ones(len(self.F), bool)
            for out, faces in ((top, self.F[~lines & there]), (drawn, self.F[lines & there])):
                for cell, _, h in raster(q[faces], away[faces], lo, shape, PIXEL):
                    np.maximum.at(out, cell, h)
            if len(self.wheels):
                for cell, _, h in raster(project(side, self.wheels), self.wheels @ SIDES[side][2], lo, shape, PIXEL):
                    np.maximum.at(top, cell, h)
            self._top[side, bare] = q, away, lo, shape, top, drawn
        return self._top[side, bare]

    def reach(self, used, place, f, seen):
        """Way along the surface from each triangle to the nearest one that is seen (metres, up to about .15)."""
        far = np.full(place.max()+1 if len(place) else 0, 9.)
        far[place[f[seen]]] = 0
        P = self.P[used]
        a, b = (np.concatenate([f[:, i] for i in k]) for k in ((0, 1, 2), (1, 2, 0)))
        size = np.linalg.norm(P[a]-P[b], axis=1)
        a, b = place[a], place[b]
        for _ in range(60):
            new = far.copy()
            np.minimum.at(new, a, far[b]+size)
            np.minimum.at(new, b, far[a]+size)
            new[new > .15] = 9.
            if (new == far).all():
                break
            far = new
        return far[place[f]].min(1)

    def calm(self, used, place, f, area, value, size=.03, rounds=12):
        """Values per place evened out over about 5 cm: where a panel turns away slowly the cut is one line, not dashes."""
        P = self.P[used]
        a, b = (np.concatenate([f[:, i] for i in k]) for k in ((0, 1, 2), (1, 2, 0)))
        w = np.tile(area, 3)*np.exp(-((P[a]-P[b])**2).sum(1)/size**2)      # small triangles of a rounded rim count little
        a, b = place[a], place[b]
        n = len(value)
        first = value
        own = np.bincount(a, np.tile(area, 3), minlength=n)+1e-12
        total = own+np.bincount(a, w, minlength=n)+np.bincount(b, w, minlength=n)
        for _ in range(rounds):
            value = (own*value+np.bincount(a, w*value[b], minlength=n)+np.bincount(b, w*value[a], minlength=n))/total
        return np.clip(value, first-.1, first+.06)

    def covered(self, side, on_="paint"):
        """Triangles of the body a picture on this side may cover, and more for lay():
        numbers of their points, even normals (shared where points touch), triangles in these points, how much each
        point faces the viewer, and per triangle whether a drawing of the model lies on it.
        Facing: normal towards the viewer over FACING (the cut runs along that line, see clip_facing).
        Outermost: seen from that side. A panel that is seen for the most part is covered as a whole, so a mirror
        or a wing leaves no hole in the picture behind it; what lies closely under another part is left out."""
        if (side, on_) in self._found:
            return self._found[side, on_]
        q, away, lo, shape, top, drawn = self.tops(side, on_ == "logo")
        view = SIDES[side][2]
        I = np.flatnonzero(np.isin(self.kind, WANTED[on_]) & ~(self.emblem & (on_ == "logo")) & (self.face @ view > .08) & (self.area > 1e-10))
        F = self.F[I]
        I = I[(self.N[F] @ view).max(1) > .05]
        if side != "top":                                   # never the far half of the car
            I = I[away[self.F[I]].mean(1) > .1]
        F = self.F[I]
        used, f = np.unique(F, return_inverse=True)
        f = f.reshape(-1, 3)
        place = weld(self.P[used])
        even = np.zeros((place.max()+1 if len(place) else 0, 3))
        for k in range(3):
            np.add.at(even, place[f[:, k]], self.N[F[:, k]]*self.area[I][:, None])
        even /= np.maximum(np.linalg.norm(even, axis=1), 1e-30)[:, None]
        piece = joined(len(even), place[f]) if len(f) else np.zeros(0, int)
        # how much of each triangle is seen, and how far in front of it lies what hides it
        n, seen, gap, line = (np.zeros(len(I)) for _ in range(4))
        for cell, r, h in raster(q[F], away[F], lo, shape, PIXEL):
            d = top[cell]-h
            np.add.at(n, r, 1)
            np.add.at(seen, r, d < .0005)
            np.add.at(gap, r, np.maximum(d, 0))
            np.add.at(line, r, (drawn[cell] > h-.0005) & (drawn[cell] < h+.004))
        few = np.flatnonzero(n == 0)                        # smaller than a pixel
        c = np.clip(((q[F[few]].mean(1)-lo)/PIXEL).astype(int), 0, shape-1)
        slope = np.maximum(self.face[I[few]] @ view, .08)
        d = top[c[:, 1]*shape[0]+c[:, 0]]-away[F[few]].mean(1)
        seen[few], gap[few], n[few] = d < .001+PIXEL/slope, np.maximum(d, 0), 1
        big = np.bincount(piece, seen, minlength=len(even))/np.maximum(np.bincount(piece, n, minlength=len(even)), 1)
        good = big[piece] >= .5
        part, gap = seen/n, gap/np.maximum(n-seen, 1)
        close = self.reach(used, place, f, part >= .5) < .12  # the shadow of a mirror, not a second skin below
        keep = np.where(good, (part >= .05) | ((gap > .08) & (gap < .6) & close), part >= .5)
        used_even = even[place]
        facing = self.calm(used, place, f[keep], self.area[I[keep]], even @ view)[place]
        # small bits far from the rest (walls of a vent, a bolt) stay free: strokes of the picture there look like dirt
        on = keep & (facing[f].mean(1) > FACING)
        if on.any():
            all_ = np.flatnonzero(np.isin(self.kind, WANTED[on_]) & (self.face @ view > -.5) & (self.area > 1e-10))
            bits = np.full(len(I), len(even))
            bits[on] = joined(len(even), place[f[on]])
            other = np.setdiff1d(all_, I[on])
            who = np.r_[np.flatnonzero(on), np.full(len(other), -1)]
            tri = np.r_[I[on], other]
            bad = lone(self.P[self.F[tri]], self.area[tri], np.where(who >= 0, bits[who], len(even)), who >= 0)
            keep[who[bad]] = False
            near = np.zeros(len(even), bool)
            near[place[f[on & keep]]] = True
            keep &= on | near[place[f]].any(1)              # and the slivers at their rims
        out = I[keep], used, used_even, f[keep], facing, line[keep]/n[keep] > .1
        self._found[side, on_] = out
        return out


# ---------- the picture ----------
def _calm(a, times=1):
    for _ in range(times):
        for axis in (0, 1):
            p = np.pad(a, [(1, 1) if k == axis else (0, 0) for k in (0, 1)], mode="edge")
            a = (p[:-2]+2*p[1:-1]+p[2:])/4 if axis == 0 else (p[:, :-2]+2*p[:, 1:-1]+p[:, 2:])/4
    return a


def _follow():
    path = str(ROOT/"tools/scripts")
    if path not in sys.path:
        sys.path.append(path)
    import outline
    return outline


def _area(o):
    x, y = o.T
    return float((x*np.roll(y, -1)-np.roll(x, -1)*y).sum()/2)


class Picture:
    """Outline (closed lines in the picture, 0..1 of its width and height) and the colors for the game."""

    def __init__(self, path):
        with Image.open(path) as im:
            im = im.convert("RGBA")
        self.size = im.size                                 # shape as placed; the pixels below may be fewer
        if max(im.size) > SIDE_MAX:
            k = SIDE_MAX/max(im.size)
            im = im.convert("RGBa").resize([max(1, round(s*k)) for s in im.size], Image.Resampling.LANCZOS).convert("RGBA")
        self.pixels = np.asarray(im).copy()
        self.alpha = self.pixels[..., 3]/255.
        if not (self.alpha > .5).any():
            raise ValueError(f"{Path(path).name}: the picture is empty (everything is see-through)")
        self._lines = {}
        half = (self.alpha > .05) & (self.alpha < .95)
        edge = self.alpha > .5
        length = (edge[1:] != edge[:-1]).sum()+(edge[:, 1:] != edge[:, :-1]).sum()
        self.soft = bool(half.sum() > 4*length+20)          # wider than an ordinary smoothed edge
        self.hard = bool(half.sum() < .25*length)           # stair steps: smoothed before the edge is followed

    def lines(self, width, most=6000):
        """Outline for a picture `width` metres wide: metres from its middle, y up, the inside on the left."""
        key = round(width, 4)
        if key in self._lines:
            return self._lines[key]
        O = _follow()
        A = self.alpha
        H, W = A.shape
        up = 1
        if self.hard:
            A = _calm(np.pad(A, 4), 2)[4:-4, 4:-4] if A.min() < .5 else A
        if max(W, H) < 800 and self.alpha.min() < .5:       # small picture: finer steps between its pixels
            up = min(8, math.ceil(1000/max(W, H)))
            im = Image.fromarray(np.pad(A, 2, mode="edge").astype("f4"))
            A = np.asarray(im.resize((im.width*up, im.height*up), Image.Resampling.BICUBIC))[2*up:-2*up, 2*up:-2*up]
        A = np.clip(A, 0, 1)
        m = width/(W*up)                                    # metres per pixel
        loops = [(o+.5)*m for o in O.follow(A)]
        loops = [o for o in loops if abs(_area(o)) > max(9e-6, 6*(m*up)**2) or len(loops) == 1]
        if not loops:
            raise ValueError("the picture has no part larger than 3 mm on the car")
        tol = max(.0002, .3*m*up)
        while True:
            thin = [q for q in (O.thin(o, tol) for o in loops) if len(q) > 2]
            if sum(map(len, thin)) <= most or tol > .002:
                break
            tol *= 1.35
        h = width*self.size[1]/self.size[0]
        flat = [np.c_[q[:, 0]-width/2, h/2-q[:, 1]*h/(H*up*m)] for q in thin]
        if _area(max(flat, key=lambda q: abs(_area(q)))) < 0:
            flat = [q[::-1] for q in flat]
        self._lines[key] = flat
        return flat

    def texture(self):
        """Opaque picture for the game (PNG) and the part of the whole it shows: x0, y0, x1, y1 -> its uv."""
        a = self.alpha
        ys, xs = np.nonzero(a > .05)
        y0, y1, x0, x1 = max(0, ys.min()-1), min(a.shape[0], ys.max()+2), max(0, xs.min()-1), min(a.shape[1], xs.max()+2)
        rgb, a = self.pixels[y0:y1, x0:x1, :3].astype(float), a[y0:y1, x0:x1]
        # colors of the edge and of the see-through part come from the nearest solid pixels: no rim shows
        solid = a >= .98
        near = solid.copy()
        for _ in range(4):
            p = np.pad(near, 1)
            near = p[1:-1, 1:-1] | p[:-2, 1:-1] | p[2:, 1:-1] | p[1:-1, :-2] | p[1:-1, 2:]
        solid |= (a > .5) & ~near                           # evenly half clear areas keep their own color
        if not solid.any():
            solid = a > .5
        rgb = _bleed(rgb, solid)
        h, w = a.shape
        ideal = [min(SIDE_MAX, max(SIDE_MIN, 2**math.ceil(math.log2(s*.8)))) for s in (w, h)]
        W, H = (max(s, max(ideal)//LONGEST) for s in ideal)  # stretched to fit, the uv take it back
        mx, my = max(2, W//128), max(2, H//128)             # rim of repeated pixels: the far side must not shine in
        im = Image.fromarray(np.clip(rgb+.5, 0, 255).astype("u1")).resize((W-2*mx, H-2*my), Image.Resampling.LANCZOS)
        im = Image.fromarray(np.pad(np.asarray(im), ((my, my), (mx, mx), (0, 0)), mode="edge"))
        out = io.BytesIO()
        im.save(out, "PNG", compress_level=6)
        full = self.alpha.shape
        box = np.array([x0/full[1], y0/full[0], x1/full[1], y1/full[0]])
        return out.getvalue(), im.size, box, np.array([mx/W, my/H, 1-mx/W, 1-my/H])


def _bleed(rgb, solid):
    """Empty pixels filled from the solid ones around them, nearest first (picture halved again and again)."""
    if solid.all():
        return rgb
    levels = [(rgb*solid[..., None], solid.astype(float))]
    while max(levels[-1][1].shape) > 1:
        c, w = levels[-1]
        pad = [(0, s % 2) for s in w.shape]
        c, w = np.pad(c, pad+[(0, 0)]), np.pad(w, pad)
        four = lambda x: x[::2, ::2]+x[1::2, ::2]+x[::2, 1::2]+x[1::2, 1::2]
        levels.append((four(c), four(w)))
    c, w = levels[-1]
    full = c/np.maximum(w, 1e-9)[..., None]
    for c, w in reversed(levels[:-1]):
        up = np.repeat(np.repeat(full, 2, 0), 2, 1)[:w.shape[0], :w.shape[1]]
        full = np.where((w > 0)[..., None], c/np.maximum(w, 1e-9)[..., None], up)
    return full


# ---------- cutting ----------
class Outline:
    """Closed lines with a grid over them, to find quickly what lies near and what is inside."""

    def __init__(self, loops):
        rng = np.random.default_rng(5)                      # a hair of noise: no line runs exactly through a point
        loops = [o+rng.uniform(-2e-8, 2e-8, o.shape) for o in loops]
        self.A = np.concatenate(loops)
        self.next = np.concatenate([np.roll(np.arange(len(o)), -1)+s for o, s in
                                    zip(loops, np.cumsum([0]+[len(o) for o in loops]))])
        self.B = self.A[self.next]
        self.lo, hi = self.A.min(0), self.A.max(0)
        self.cell = max(float((hi-self.lo).max())/256, 1e-5)
        self.n = np.floor((hi-self.lo)/self.cell).astype(int)+1
        size = np.linalg.norm(self.B-self.A, axis=1)
        k = np.ceil(size/self.cell).astype(int)+1           # long lines in short steps
        s = np.repeat(np.arange(len(size)), k)
        o = np.arange(len(s))-np.repeat(np.cumsum(k)-k, k)
        D = (self.B-self.A)[s]/k[s][:, None]
        p, q = self.A[s]+D*o[:, None], self.A[s]+D*(o+1)[:, None]
        a, z = (np.clip(np.floor((f(p, q)-self.lo)/self.cell).astype(int), 0, self.n-1) for f in (np.minimum, np.maximum))
        W = self.n[0]
        codes = np.concatenate([(y[:, 1]*W+x[:, 0]) for x in (a, z) for y in (a, z)])
        pairs = np.unique(np.c_[codes, np.tile(s, 4)], axis=0)
        self.start = np.searchsorted(pairs[:, 0], np.arange(W*self.n[1]+1))
        self.items = pairs[:, 1]
        full = (np.diff(self.start) > 0).reshape(self.n[1], W)
        self.sum = np.pad(np.cumsum(np.cumsum(full, 0), 1), ((1, 0), (1, 0)))
        # inside or outside for the middle of each cell
        self.state = np.zeros((self.n[1], W), bool)
        mid = self.lo[0]+(np.arange(W)+.5)*self.cell
        for r in range(self.n[1]):
            self.state[r] = np.searchsorted(self.crossings(self.lo[1]+(r+.5)*self.cell), mid) % 2

    def crossings(self, y):
        k = np.flatnonzero((self.A[:, 1] > y) != (self.B[:, 1] > y))
        a, b = self.A[k], self.B[k]
        return np.sort(a[:, 0]+(y-a[:, 1])*(b[:, 0]-a[:, 0])/(b[:, 1]-a[:, 1]))

    def inside(self, p):
        return bool(np.searchsorted(self.crossings(p[1]), p[0]) % 2)

    def sort(self, t):
        """Per triangle: 1 inside, 0 outside, 2 = lines are near."""
        a, z = (np.floor((f-self.lo)/self.cell).astype(int) for f in (t.min(1), t.max(1)))
        out = ((z < 0) | (a >= self.n)).any(1)
        a, z = np.clip(a, 0, self.n-1), np.clip(z, 0, self.n-1)
        S = self.sum
        near = S[z[:, 1]+1, z[:, 0]+1]-S[a[:, 1], z[:, 0]+1]-S[z[:, 1]+1, a[:, 0]]+S[a[:, 1], a[:, 0]] > 0
        c = np.clip(np.floor((t.mean(1)-self.lo)/self.cell).astype(int), 0, self.n-1)
        return np.where(out, 0, np.where(near, 2, self.state[c[:, 1], c[:, 0]]))

    def near(self, t):
        a, z = (np.clip(np.floor((f-self.lo)/self.cell).astype(int), 0, self.n-1) for f in (t.min(0), t.max(0)))
        if (z-a+1).prod() > 600:
            return np.flatnonzero(((np.maximum(self.A, self.B) >= t.min(0)) & (np.minimum(self.A, self.B) <= t.max(0))).all(1))
        W = self.n[0]
        rows = [self.items[self.start[r*W+a[0]]:self.start[r*W+z[0]+1]] for r in range(a[1], z[1]+1)]
        return np.unique(np.concatenate(rows))

    def cut(self, t):
        """The part of a triangle (counterclockwise) that lies inside, as triangles: None = all, [] = nothing,
        otherwise (points, triangles)."""
        s = self.near(t)
        A, D = self.A[s], self.B[s]-self.A[s]
        t0, t1 = np.zeros(len(s)), np.ones(len(s))
        e0, e1 = np.full(len(s), -1), np.full(len(s), -1)
        for k in range(3):
            e = t[(k+1) % 3]-t[k]
            f = e[0]*(A[:, 1]-t[k, 1])-e[1]*(A[:, 0]-t[k, 0])
            g = e[0]*D[:, 1]-e[1]*D[:, 0]
            with np.errstate(divide="ignore", invalid="ignore"):
                x = -f/g
            m = (g > 0) & (x > t0)
            t0[m], e0[m] = x[m], k
            m = (g < 0) & (x < t1)
            t1[m], e1[m] = x[m], k
            t1[(g == 0) & (f < 0)] = -1
        hit = t0 < t1
        if not hit.any():
            return None if self.inside(t.mean(0)) else []
        s, A, D, t0, t1, e0, e1 = (x[hit] for x in (s, A, D, t0, t1, e0, e1))
        at = {int(k): i for i, k in enumerate(s)}

        def rim(i, end):
            k = int((e1 if end else e0)[i])
            p = A[i]+D[i]*(t1 if end else t0)[i]
            e = t[(k+1) % 3]-t[k]
            x = min(1., max(0., float((p-t[k]) @ e/(e @ e))))
            return k+x, tuple(t[k]+e*x)
        chains, rings, left = [], [], set(range(len(s)))
        for i in np.flatnonzero(e0 >= 0).tolist():          # lines that come in over the triangle's rim
            pos, p = rim(i, 0)
            pts = [p]
            while True:
                left.discard(i)
                if e1[i] >= 0:
                    end, p = rim(i, 1)
                    pts.append(p)
                    break
                pts.append(tuple(A[i]+D[i]))
                i = at[int(self.next[s[i]])]
            chains.append((pos, end, pts))
        while left:                                         # lines that lie inside as a whole
            i = left.pop()
            first, pts = i, [tuple(A[i])]
            while (i := at[int(self.next[s[i]])]) != first:
                left.discard(i)
                pts.append(tuple(A[i]))
            rings.append(pts)
        if chains:                                          # inside is on the left: from each end on along the rim
            starts = sorted((c[0], n) for n, c in enumerate(chains))
            todo = set(range(len(chains)))
            while todo:
                n = first = min(todo)
                pts = []
                while True:
                    todo.discard(n)
                    pts += chains[n][2]
                    end = chains[n][1]
                    pos, n = next((x for x in starts if x[0] >= end), starts[0])
                    if pos < end:
                        pos += 3
                    pts += [tuple(t[k % 3]) for k in range(math.floor(end)+1, math.ceil(pos))]
                    if n == first:
                        break
                    if n not in todo:
                        raise ValueError("lines cross each other")
                rings.append(pts)
        elif self.inside(t[0]):
            rings.append([tuple(p) for p in t])
        return fill(rings)


def fill(rings, close=1.5e-5):
    """Triangles between closed rings (outer ones counterclockwise, holes clockwise)."""
    clean = []
    for o in rings:
        o = np.array(o)
        while len(o) > 2:                                   # points on one spot
            d = np.abs(o-np.roll(o, 1, 0)).max(1) > close
            if d.all():
                break
            o = o[d]
        if len(o) > 2 and abs(_area(o)) > 1e-10:
            clean.append(o)
    if not any(_area(o) > 0 for o in clean):
        return []
    P = np.concatenate(clean)
    if len(clean) == 1:
        if len(P) == 3:
            return P, np.array([[0, 1, 2]])
        if len(P) == 4:
            d = [min(_flat(P[[0, 1, 2]]), _flat(P[[0, 2, 3]])), min(_flat(P[[1, 2, 3]]), _flat(P[[1, 3, 0]]))]
            if max(d) > 0:
                return P, np.array([[0, 1, 2], [0, 2, 3]] if d[0] >= d[1] else [[1, 2, 3], [1, 3, 0]])
    E, i = [], 0
    for o in clean:
        E += [(i+k, i+(k+1) % len(o)) for k in range(len(o))]
        i += len(o)
    c, k = (P.min(0)+P.max(0))/2, np.ptp(P, axis=0).max()/2
    T = net((P-c)/k, E)
    m = P[T].mean(1)
    odd = np.zeros(len(T), bool)
    for o in clean:
        a, b = o, np.roll(o, -1, 0)
        h = (a[:, 1] > m[:, 1:]) != (b[:, 1] > m[:, 1:])
        with np.errstate(divide="ignore", invalid="ignore"):
            x = a[:, 0]+(m[:, 1:]-a[:, 1])*(b[:, 0]-a[:, 0])/(b[:, 1]-a[:, 1])
        odd ^= ((h & (m[:, :1] < x)).sum(1) % 2).astype(bool)
    return P, T[odd]


def _flat(t):
    """Height of a triangle over its longest edge; negative when it is turned over."""
    a = (t[1, 0]-t[0, 0])*(t[2, 1]-t[0, 1])-(t[1, 1]-t[0, 1])*(t[2, 0]-t[0, 0])
    return a/max(np.linalg.norm(t[(k+1) % 3]-t[k]) for k in range(3))


def net(P, E):
    """Even net of triangles over the points in which every edge of E occurs (after roundel.py, quicker for many points)."""
    rng = np.random.default_rng(3)
    n = len(P)
    X, Y = (P+rng.uniform(-1e-8, 1e-8, P.shape)).T.tolist()
    X += [-40., 41., .5]
    Y += [-30., -31., 45.]
    edge = {}                                               # edge with a direction -> the point opposite

    def area(a, b, c):
        return (X[b]-X[a])*(Y[c]-Y[a])-(Y[b]-Y[a])*(X[c]-X[a])

    def inside(a, b, c, d):
        x, y = X[d], Y[d]
        ax, ay, bx, by, cx, cy = X[a]-x, Y[a]-y, X[b]-x, Y[b]-y, X[c]-x, Y[c]-y
        return (ax*ax+ay*ay)*(bx*cy-cx*by)-(bx*bx+by*by)*(ax*cy-cx*ay)+(cx*cx+cy*cy)*(ax*by-bx*ay) > 1e-13

    def add(a, b, c):
        edge[a, b], edge[b, c], edge[c, a] = c, a, b

    def cut(a, b, c):
        del edge[a, b], edge[b, c], edge[c, a]
    fixed = set()

    def legal(todo):
        while todo:
            a, b = todo.pop()
            if (a, b) in fixed or (b, a) in fixed or (a, b) not in edge or (b, a) not in edge:
                continue
            c, d = edge[a, b], edge[b, a]
            if inside(a, b, c, d) and area(c, d, b) > 0 and area(d, c, a) > 0:
                cut(a, b, c)
                cut(b, a, d)
                add(c, d, b)
                add(d, c, a)
                todo += [(a, d), (d, b), (b, c), (c, a)]
    add(n, n+1, n+2)
    last = (n, n+1)
    for p in range(n):                                      # neighbours in a ring follow each other: short ways
        a, b = last if last in edge else next(reversed(edge))
        c = edge[a, b]
        for _ in range(9999):
            for u, v in ((a, b), (b, c), (c, a)):
                if area(u, v, p) < 0:
                    a, b = v, u
                    c = edge[a, b]
                    break
            else:
                break
        cut(a, b, c)
        add(a, b, p)
        add(b, c, p)
        add(c, a, p)
        legal([(a, b), (b, c), (c, a)])
        last = next(reversed(edge))

    def cross(a, b, c, d):
        return len({a, b, c, d}) == 4 and area(a, b, c)*area(a, b, d) < 0 and area(c, d, a)*area(c, d, b) < 0
    for a, b in E:
        if (a, b) not in edge and (b, a) not in edge:
            todo, new = [e for e in edge if e[0] < e[1] and cross(a, b, *e)], []
            for _ in range(200000):
                if not todo:
                    break
                c, d = todo.pop(0)
                u, v = edge[c, d], edge[d, c]
                if area(u, v, d) > 0 and area(v, u, c) > 0:
                    cut(c, d, u)
                    cut(d, c, v)
                    add(u, v, d)
                    add(v, u, c)
                    (todo if cross(a, b, u, v) else new).append((u, v))
                else:
                    todo.append((c, d))
            if (a, b) not in edge and (b, a) not in edge:
                raise ValueError("line not in the net")
            fixed.add((a, b))
            legal([e for e in new if e != (a, b) and e != (b, a)])
        else:
            fixed.add((a, b))
    return np.array([(a, b, c) for (a, b), c in edge.items() if a < b and a < c and max(a, b, c) < n])


def clip_facing(value, faces):
    """Triangles cut along the line where value (one per point) is 0. Returns (triangle, weights of its corners (3, 3))."""
    v = value[faces]
    up = v > 0
    k = up.sum(1)
    whole = np.flatnonzero(k == 3)
    who, W = [whole], [np.tile(np.eye(3), (len(whole), 1, 1))]
    E = np.eye(3)
    for count in (1, 2):
        i = np.flatnonzero(k == count)
        if not len(i):
            continue
        a = (up[i] if count == 1 else ~up[i]).argmax(1)     # the corner that is alone on its side
        b, c = (a+1) % 3, (a+2) % 3
        r = np.arange(len(i))
        va, vb, vc = v[i][r, a], v[i][r, b], v[i][r, c]
        ab = E[a]+(E[b]-E[a])*(va/(va-vb))[:, None]
        ac = E[a]+(E[c]-E[a])*(va/(va-vc))[:, None]
        if count == 1:
            who.append(i)
            W.append(np.stack([E[a], ab, ac], 1))
        else:
            who += [i, i]
            W += [np.stack([ab, E[b], E[c]], 1), np.stack([ab, E[c], ac], 1)]
    return np.concatenate(who), np.concatenate(W)


def lay(car, layer, picture):
    """One layer on one side: (triangles of the body, their weights (k, 3, 3), picture uv (k, 3, 2)) and what it lies on."""
    I, used, even, f, facing, line = car.covered(layer["side"], wanted(layer))
    c, right, up, w, h = _frame(layer, picture.size)
    none = np.zeros(0, int), np.zeros((0, 3, 3)), np.zeros((0, 3, 2)), 0
    if not len(I):
        return none
    q = project(layer["side"], car.P[used])-c               # metres from the middle of the picture, not turned
    q = np.c_[q @ right, q @ up]
    if layer.get("flip"):
        q[:, 0] *= -1
    t = q[f]
    box = np.array([w, h])/2+1e-6
    some = np.flatnonzero(((t.max(1) > -box) & (t.min(1) < box)).all(1))
    if not len(some):
        return none
    who, W = clip_facing(facing-FACING, f[some])
    who = some[who]
    t = W @ q[f[who]]
    turned = (t[:, 1, 0]-t[:, 0, 0])*(t[:, 2, 1]-t[:, 0, 1])-(t[:, 1, 1]-t[:, 0, 1])*(t[:, 2, 0]-t[:, 0, 0])
    t[turned < 0], W[turned < 0] = t[turned < 0][:, ::-1], W[turned < 0][:, ::-1]
    ok = abs(turned) > 1e-13
    who, W, t = who[ok], W[ok], t[ok]
    lines = Outline(picture.lines(w))
    state = lines.sort(t)
    out = [(who[state == 1], W[state == 1], t[state == 1])]
    lost = 0
    for i in np.flatnonzero(state == 2):
        try:
            r = lines.cut(t[i])
        except (ValueError, KeyError, StopIteration):
            lost += 1
            r = None if lines.inside(t[i].mean(0)) else []
        if r is None:
            out.append((who[i:i+1], W[i:i+1], t[i:i+1]))
        elif len(r):
            p, T = r
            if len(T):
                M = np.linalg.inv(np.c_[t[i], np.ones(3)])
                b = np.clip(np.c_[p, np.ones(len(p))] @ M, 0, 1)
                b /= b.sum(1)[:, None]
                out.append((np.full(len(T), who[i]), (b @ W[i])[T], p[T]))
    who, W, t = (np.concatenate(x) for x in zip(*out))
    uv = t/[w, h]*[1, -1]+.5
    return who, W, uv, lost


# ---------- the whole step ----------
def load_layers(folder):
    p = Path(folder)/"liveries.json"
    return json.loads(p.read_text(encoding="utf-8-sig")) if p.exists() else []


def _tidy(layer, n):
    layer = dict(layer)
    layer["id"] = "".join(c for c in str(layer.get("id") or n) if c.isalnum() or c in "_-") or str(n)
    if layer.get("side") not in SIDES:
        raise ValueError(f"layer {layer['id']}: unknown side {layer.get('side')!r}")
    if not float(layer.get("width") or 0) > .005:
        raise ValueError(f"layer {layer['id']}: the width must be more than 5 mm")
    if wanted(layer) not in WANTED:
        raise ValueError(f"layer {layer['id']}: unknown surface {layer['on']!r}")
    return layer


def _all(folder, layers):
    """The list with every layer that has color areas split into one layer for each area (areas.py)."""
    layers = [_tidy(x, n) for n, x in enumerate(load_layers(folder) if layers is None else layers) if x.get("visible") is not False]
    return areas.expand(folder, layers)


def apply(car_folder, layers=None, body="body.glb", out="body.glb", say=lambda text: None):
    """Put the layers on the car (first those of an earlier run come off). Returns numbers and notes for the user."""
    began = time.time()
    folder = Path(car_folder)
    g, b = read_glb(folder/body)
    result = dict(removed=remove(g, b), layers=[], notes=[], triangles=0)
    layers = _all(folder, layers)
    if len({x["id"] for x in layers}) != len(layers):
        raise ValueError("two layers have the same id")
    if not layers:
        write_glb(folder/out, g, b)
        return dict(result, seconds=round(time.time()-began, 1))
    before = {k: len(g.get(k, [])) for k in COUNTED} | {"bytes": len(b)}
    car = Car(folder, data=(g, b))
    pictures, shared = {}, []
    height = np.zeros(len(car.F))                           # of the layers already lying on each triangle of the body
    users = {}
    for x in g["nodes"]:
        if "mesh" in x:
            users[x["mesh"]] = users.get(x["mesh"], 0)+1
    for layer in layers:
        name = str(layer["image"])
        if name not in pictures:
            pictures[name] = Picture(folder/name)
        pic = pictures[name]
        note = []
        if pic.soft:
            note.append("Soft edges (glow, fades) get a hard edge in the game.")
        found = []
        for one in placements(layer):
            who, W, uv, lost = lay(car, one, pic)
            if len(who):
                found.append((one, who, W, uv))
            if lost:
                note.append(f"{lost} spots could not be cut exactly.")
        if not found:
            note.append("This picture does not touch the car.")
            result["layers"].append(dict(id=layer["id"], triangles=0, notes=note))
            continue
        color = layer.get("color")
        if color:
            material = _color_material(g, str(color))
            size = None
        else:
            material, size, box, rim = _picture_material(g, b, layer["id"], pic)
        touched = np.unique(np.concatenate([car.covered(o["side"], wanted(o))[0][w] for o, w, _, _ in found]))
        old = any(car.covered(o["side"], wanted(o))[5][w].any() for o, w, _, _ in found)
        lift = max(LIFT+OVER_OLD*old, height[touched].max()+STEP)
        height[touched] = lift
        count, area = 0, 0.
        for one, who, W, uv in found:
            I, used, even, f, facing, line = car.covered(one["side"], wanted(one))
            c3, corner = f[who], car.F[I[who]]
            P = W @ car.P[corner]
            N = W @ car.N[corner]
            N /= np.maximum(np.linalg.norm(N, axis=2), 1e-9)[..., None]
            E = even[c3]                                    # at a crease a little more, so the height is the same
            E = E/np.clip((E*car.face[I[who]][:, None]).sum(2), .75, 1)[..., None]
            P = P+(W @ E)*lift
            if not color:
                uv = rim[:2]+(uv-box[:2])/(box[2:]-box[:2])*(rim[2:]-rim[:2])
            own = car.own[I[who]]
            nodes = np.array([p[0] for p in car.parts])[own]
            glass = np.isin(car.kind[I[who]], ("window", "glass"))      # on glass: pieces of their own, they break with the window
            for i, on in sorted(set(zip(nodes.tolist(), glass.tolist()))):
                k = (nodes == i) & (glass == on)
                node, m = g["nodes"][i], next(p[2] for p in car.parts if p[0] == i)
                if users.get(node["mesh"], 1) > 1:          # the mesh hangs on other parts too: its own copy
                    users[node["mesh"]] -= 1
                    shared.append([int(i), node["mesh"]])
                    old = g["meshes"][node["mesh"]]
                    g["meshes"].append(dict(old, primitives=[dict(p) for p in old["primitives"]]))
                    node["mesh"] = len(g["meshes"])-1
                p, a = _primitive(g, b, P[k], N[k], uv[k], car.face[I[who]][k], m, material, layer["id"])
                if p:
                    g["meshes"][node["mesh"]]["primitives"].append(p)
                    count += g["accessors"][p["indices"]]["count"]//3
                    area += a
        result["layers"].append(dict(id=layer["id"], triangles=count, area=round(area, 4), picture=size, notes=note,
                                     height_mm=round(lift*1000, 2)))
        result["triangles"] += count
        say(f"{layer['id']}: {count} triangles")
    result["notes"] = [f"{x['id']}: {n}" for x in result["layers"] for n in x["notes"]]
    while len(b) % 4:
        b.append(0)
    g["asset"].setdefault("extras", {})["liveries"] = dict(
        before=before, after={k: len(g.get(k, [])) for k in COUNTED} | {"bytes": len(b)}, shared=shared)
    write_glb(folder/out, g, b)
    return dict(result, seconds=round(time.time()-began, 1))


def _color_material(g, area):
    name = area if area.startswith(COLOR) else COLOR+area
    for i, m in enumerate(g["materials"]):
        if m.get("name") == name:
            return i
    gray = ((38/255+.055)/1.055)**2.4                       # the gray that the game's own colors replace
    g["materials"].append(dict(name=name, doubleSided=True, extras={MARK: area}, pbrMetallicRoughness=dict(
        baseColorFactor=[gray, gray, gray, 1.], metallicFactor=0., roughnessFactor=.3)))
    return len(g["materials"])-1


def _picture_material(g, b, name, pic):
    data, size, box, rim = pic.texture()
    while len(b) % 4:
        b.append(0)
    g["bufferViews"].append(dict(buffer=0, byteOffset=len(b), byteLength=len(data)))
    b.extend(data)
    g.setdefault("images", []).append(dict(bufferView=len(g["bufferViews"])-1, mimeType="image/png"))
    g.setdefault("textures", []).append(dict(source=len(g["images"])-1))
    g["materials"].append(dict(name=PICTURE+name, doubleSided=True, extras={MARK: name}, pbrMetallicRoughness=dict(
        baseColorTexture=dict(index=len(g["textures"])-1), metallicFactor=0., roughnessFactor=.3)))
    return len(g["materials"])-1, size, box, rim


def thin(t):
    """True for triangles the builder would refuse or that are thinner than a hair."""
    e = t[:, 1]-t[:, 0], t[:, 2]-t[:, 0], t[:, 2]-t[:, 1]
    long = np.sqrt(np.maximum.reduce([(x*x).sum(1) for x in e]))
    size = np.linalg.norm(np.cross(e[0], e[1]), axis=1)
    return (size <= long*THIN) | (size <= SMALL)


def _primitive(g, b, P, N, uv, face, m, material, name):
    turn = (np.cross(P[:, 1]-P[:, 0], P[:, 2]-P[:, 0])*face).sum(1) < 0
    P, N, uv = (np.where(turn[:, None, None], x[:, ::-1], x) for x in (P, N, uv))
    back = np.linalg.inv(m)
    if np.linalg.det(m[:3, :3]) < 0:                        # a mirrored part turns them over once more
        P, N, uv = P[:, ::-1], N[:, ::-1], uv[:, ::-1]
    V = np.round((P @ back[:3, :3].T+back[:3, 3])/GRID)*GRID
    N = N @ m[:3, :3]
    N /= np.maximum(np.linalg.norm(N, axis=2), 1e-12)[..., None]
    ok = ~thin(V.astype("<f4").astype(float))
    if not ok.any():
        return None, 0.
    V, N, uv = V[ok].reshape(-1, 3), N[ok].reshape(-1, 3), uv[ok].reshape(-1, 2)
    key = np.c_[np.round(V/GRID), np.round(N*1000), np.round(uv*1e5)].astype(np.int64)
    _, first, ix = np.unique(key, axis=0, return_index=True, return_inverse=True)
    V, N, uv = V[first].astype("<f4"), N[first].astype("<f4"), uv[first].astype("<f4")
    t = V[ix.reshape(-1, 3)].astype(float)
    area = np.linalg.norm(np.cross(t[:, 1]-t[:, 0], t[:, 2]-t[:, 0]), axis=1).sum()/2
    return dict(attributes=dict(POSITION=_put(g, b, V, "VEC3", 5126, 34962), NORMAL=_put(g, b, N, "VEC3", 5126, 34962),
                                TEXCOORD_0=_put(g, b, uv, "VEC2", 5126, 34962)),
                indices=_put(g, b, ix.ravel().astype("<u4"), "SCALAR", 5125, 34963),
                material=material, extras={MARK: name}), float(area)


# ---------- the test ----------
def check(car_folder, body="body.glb", layers=None):
    """Reads the finished file with the builder's own reader and tests what was added. "ok" and a list of problems."""
    folder = Path(car_folder)
    path = str(ROOT/"src/vehicle-forge/compiler")
    if path not in sys.path:
        sys.path.append(path)
    from glb_geometry import primitive_streams, read_geometry_source
    doc, data = read_geometry_source((folder/body).resolve())
    layers = _all(folder, layers)
    bad, report, mine = [], [], {}
    for i, x, m in scene(doc):
        for p in doc["meshes"][x["mesh"]]["primitives"]:
            name = p.get("extras", {}).get(MARK)
            if name is None:
                continue
            pos, nor, _, uv, ix = primitive_streams(doc, data, p)     # raises on wrong numbers
            pos, nor, f = np.array(pos, float), np.array(nor, float), np.array(ix, np.int64).reshape(-1, 3)
            pos = np.c_[pos[:, 0], pos[:, 2], -pos[:, 1]]                 # the reader turns them to z up
            t = pos[f]
            if f.max() >= len(pos) or not np.isfinite(pos).all() or not np.isfinite(np.array(uv["TEXCOORD_0"])).all():
                bad.append(f"{name}: wrong numbers in {x.get('name')}")
            if thin(t).any():
                bad.append(f"{name}: {int(thin(t).sum())} hair-thin triangles in {x.get('name')}")
            if (f[:, 0] == f[:, 1]).any() or (f[:, 1] == f[:, 2]).any() or (f[:, 0] == f[:, 2]).any():
                bad.append(f"{name}: triangles without a surface in {x.get('name')}")
            w = t @ m[:3, :3].T+m[:3, 3]
            n = nor[f].sum(1) @ np.linalg.inv(m[:3, :3])
            face = np.cross(w[:, 1]-w[:, 0], w[:, 2]-w[:, 0])
            back = (face*n).sum(1) < 0
            size = np.linalg.norm(face, axis=1)
            if size[back].sum() > .01*size.sum()+2e-5:
                bad.append(f"{name}: {int(back.sum())} triangles look inward in {x.get('name')}")
            mine.setdefault(name, []).append((w, n))
    if not mine:
        return dict(ok=not any(layers), problems=[] if not layers else ["no livery in the file"], layers=[])
    car = Car(folder, body)
    for layer in layers:
        if layer["id"] not in mine:
            bad.append(f"{layer['id']}: not on the car")
            continue
        T = np.concatenate([w for w, _ in mine[layer["id"]]])
        N = np.concatenate([n for _, n in mine[layer["id"]]])
        pic = Picture(folder/layer["image"])
        for one in placements(layer):
            view = SIDES[one["side"]][2]
            t = T[(N @ view > 0) & ((T @ view).mean(1) > 0 if one["side"] != "top" else True)]
            q, away, lo, shape, top, drawn = car.tops(one["side"], wanted(one) == "logo")
            flat = project(one["side"], t)
            own = np.zeros(shape[0]*shape[1], np.int32)
            hidden = deep = total = 0
            for cell, _, h in raster(flat, t @ view, lo, shape, PIXEL):
                np.add.at(own, cell, 1)
                d = top[cell]-h
                total += len(d)
                hidden += int((d > .002).sum())
                deep += int((d > .6).sum())
            # what should be covered: pixels inside the outline whose outermost surface is wanted and faces the viewer
            I = np.flatnonzero(np.isin(car.kind, WANTED[wanted(one)]))
            seen = np.zeros(shape[0]*shape[1], bool)
            for cell, r, h in raster(q[car.F[I]], away[car.F[I]], lo, shape, PIXEL):
                up = (h > top[cell]-.0005) & (car.face[I[r]] @ view > FACING+.06)
                if one["side"] != "top":
                    up &= h > .1
                seen[cell[up]] = True
            cells = np.flatnonzero(seen)
            middle = np.c_[cells % shape[0]+.5, cells//shape[0]+.5]*PIXEL+lo
            place = picture_uv(one, pic.size, middle)
            size = np.array(pic.alpha.shape[::-1])
            k = ((place > 0) & (place < 1)).all(1)
            px = (place[k]*size).astype(int)
            want = np.zeros(len(seen), bool)
            want[cells[k][pic.alpha[px[:, 1], px[:, 0]] > .5]] = True
            if not len(t):
                if want.sum()*PIXEL**2 > 2e-4:
                    bad.append(f"{layer['id']}: nothing on the {one['side']} side")
                continue
            near = (own > 0).reshape(shape[1], shape[0])     # a line thinner than a pixel may miss its middle
            near = np.pad(near, 1)
            near = near[1:-1, 1:-1] | near[:-2, 1:-1] | near[2:, 1:-1] | near[1:-1, :-2] | near[1:-1, 2:]
            missing = int((want & ~near.ravel()).sum())/max(1, int(want.sum()))
            double = int((own > 1).sum())/max(1, int((own > 0).sum()))
            e, f = flat[:, 1]-flat[:, 0], flat[:, 2]-flat[:, 0]
            surface = float(np.abs(e[:, 0]*f[:, 1]-e[:, 1]*f[:, 0]).sum()/2)
            w = float(one["width"])
            whole = float((pic.alpha > .5).mean())*w*w*pic.size[1]/pic.size[0]
            row = dict(id=layer["id"], side=one["side"], triangles=len(t), flat_area=round(surface, 4), picture_area=round(whole, 4),
                       on_car=round(surface/whole, 3), missing=round(missing, 4), double=round(double, 4),
                       hidden=round(hidden/max(1, total), 4))
            report.append(row)
            if missing > .05:
                bad.append(f"{layer['id']} {one['side']}: {missing:.1%} of the picture is missing on surfaces that can be seen")
            if surface > whole*1.05+1e-4 and double < .02:
                bad.append(f"{layer['id']} {one['side']}: larger than the picture")
            if deep:
                bad.append(f"{layer['id']} {one['side']}: {deep*PIXEL**2:.4f} m2 deep inside the car")
    return dict(ok=not bad, problems=bad, layers=report)


def main(folder):
    r = apply(folder, say=print)
    print(f"{r['triangles']} triangles in {r['seconds']} s, {r['removed']} old ones removed")
    for n in r["notes"]:
        print("note:", n)
    c = check(folder)
    for x in c["layers"]:
        print(x)
    print("fine" if c["ok"] else "PROBLEMS:\n"+"\n".join(c["problems"]))
    return 0 if c["ok"] else 1


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1]))
