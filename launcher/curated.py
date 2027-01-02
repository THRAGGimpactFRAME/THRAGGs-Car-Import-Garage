"""curated.py: a curated livery, made in the launcher (page Curated Liveries, liverymaker.py). Drawing and data, no window.

A design is a plain dict and lives inside its own layers of liveries.json (so saving, undo and copies of a car keep it):
  {"v": 1, "id": "3fa2c1", "name": "Ember", "colors": [[color, finish] x 4], "edge": [color, finish] or None, "used": [area numbers],
   "layers": [{"type", "on": sides|left|right|top|front|rear, "x", "y", "size", "stretch", "turn", "a", "b", "line", "edge", ...}]}
Places are parts of the car's own box (x: front 0 to back 1; y: bottom 0 to top 1, on the roof view left 0 to right 1) and
sizes are parts of its length, so a design fits every car.

render() draws it into one picture per view and color area (the ordinary layers of liveries.json: the build needs nothing new).
An outline is an area of its own that lies on top; the colors below it are drawn whole, so it can be switched off in the game.
lines() tells the plugin: curated|<hash>|<number>|<name>|<zone bit>=<paint>,..   and area|<hash>|<zone bit>|<material numbers>"""
import copy
import hashlib
import io
import json
import math
import random
import re
import uuid
from pathlib import Path

import numpy as np
from PIL import Image
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPainterPath, QPainterPathStroker, QTransform

import areas
import liveries
import materialsdata
import originalpaint
import zones

SIDE = areas.SIDE                                                       # longest side of a picture, pixels
NUMBERS = (areas.MAIN, areas.ALT1, areas.ALT2, areas.ALT3)              # the areas of color 1 to 4
VIEWS = ("left", "right", "top", "front", "rear")
LETTER = dict(left="l", right="r", top="t", front="f", rear="b")
PLACES = dict(sides="Both sides", left="Left side", right="Right side", top="Top (hood, roof, trunk)", front="Front", rear="Back")
OUTLINE_BITS = ("edge_f", "edge_r", "edge_hawk", "livery_edge")

# ---------- what a layer of a design can be ----------
TYPES = [("stripes", "Racing stripes"), ("sweep", "Side stripe"), ("checker", "Checkers"), ("flames", "Flames"), ("splash", "Paint splash"),
         ("fade", "Speed fade"), ("shape", "Shape"), ("number", "Start number"), ("text", "Text"), ("picture", "Your own picture")]
SHAPES = [("circle", "Circle"), ("ring", "Ring"), ("square", "Square"), ("triangle", "Triangle"), ("hexagon", "Hexagon"), ("star", "Star"),
          ("bolt", "Lightning"), ("chevrons", "Chevrons"), ("arrow", "Arrow"), ("slashes", "Slashes")]
BASE = dict(on="sides", x=.5, y=.4, size=.5, stretch=1., turn=0., a=0, b=-1, line=False, edge=.015)
EACH = dict(stripes=dict(on="top", y=.5, size=1.15, n=2, gap=.35), sweep=dict(y=.3, size=.75), checker=dict(x=.78, y=.35, size=.4, n=10, fade=True),
            flames=dict(x=.25, y=.4, size=.42, n=4, seed=3), splash=dict(size=.36, n=18, seed=7), fade=dict(x=.75, y=.3, size=.4, n=12, dots=False),
            shape=dict(size=.18, shape="star", n=3), number=dict(x=.52, y=.42, size=.14, text="7", plate="circle", font="Arial", b=1),
            text=dict(y=.22, size=.34, text="YOUR TEXT", font="Arial", bold=True, italic=True), picture=dict(size=.25, image="", keep=True))
RATIO = dict(stripes=.09, sweep=.13, checker=.22, flames=.3, splash=.65, fade=.22, shape=1., number=1., text=.25, picture=1.)


def new_layer(kind, **more):
    return {**BASE, **EACH.get(kind, {}), "type": kind, **more}


def new_design(name, layers=(), colors=None, edge=("White", "Standard")):
    colors = colors or [["Red", "Standard"], ["Black", "Standard"], ["White", "Standard"], ["Gold", "Standard"]]
    return dict(v=1, id=uuid.uuid4().hex[:6], name=name, colors=[list(c) for c in colors], edge=list(edge) if edge else None, used=[], layers=list(layers))


def _d(name, colors, edge, *layers):
    pad = [["Red", "Standard"], ["Black", "Standard"], ["White", "Standard"], ["Gold", "Standard"]]
    return name, [[c, "Standard"] for c in colors]+pad[len(colors):], edge and [edge, "Standard"], [new_layer(k, **m) for k, m in layers]


# ready-made designs of our own to start from
READY = [
    _d("Twin Stripes", ["White", "Red"], None, ("stripes", dict(n=2, stretch=1.9, b=1)), ("stripes", dict(on="sides", y=.1, size=.55, n=1, stretch=.45))),
    _d("Side Sweep", ["Red", "Black"], "White", ("sweep", dict(b=1, line=True)), ("sweep", dict(on="top", x=.2, y=.2, size=.3, stretch=.6, line=True))),
    _d("Track Day", ["White", "Black", "Red"], "Red", ("checker", dict(x=.8, b=1)), ("number", dict(a=1, b=0, line=True, text="24")), ("number", dict(on="top", x=.58, y=.5, a=1, b=0, text="24", size=.17)), ("stripes", dict(on="sides", y=.09, n=1, stretch=.45, a=2, size=.95))),
    _d("Ember", ["Orange", "Yellow"], "Dark red", ("flames", dict(b=1, line=True, size=.5, x=.29)), ("flames", dict(on="top", x=.18, y=.5, size=.3, stretch=1.5, b=1, line=True, n=5, seed=11))),
    _d("Paint Burst", ["Turquoise", "Pink"], "Black", ("splash", dict(x=.55, b=1, line=True)), ("splash", dict(on="top", x=.6, y=.55, size=.22, seed=21, a=1, b=0))),
    _d("Speed Fade", ["Black", "Lime green"], None, ("fade", dict(x=.72, size=.48)), ("stripes", dict(on="top", n=1, stretch=1.1, a=1)), ("stripes", dict(on="sides", y=.14, n=1, stretch=.4, size=.62, a=1))),
    _d("Night Bolt", ["Yellow", "Blue"], "Dark blue", ("shape", dict(shape="bolt", size=.13, stretch=3., turn=-78, line=True, x=.56, y=.42)), ("stripes", dict(on="sides", y=.14, n=2, stretch=.6, size=.8, a=1))),
    _d("Chevron Charge", ["Orange", "Black"], "White", ("shape", dict(shape="chevrons", n=4, x=.72, y=.38, size=.34, stretch=.5, b=1, line=True)), ("shape", dict(on="top", shape="chevrons", n=3, x=.2, y=.5, size=.22, stretch=.8, turn=180, b=1))),
    _d("Gold Pinstripe", ["Gold", "Gold"], None, ("stripes", dict(on="sides", y=.45, n=1, stretch=.12, size=.95, b=1)), ("stripes", dict(on="top", n=2, stretch=.35, gap=2.5))),
    _d("Club Racer", ["Blue", "White", "Red"], "White", ("stripes", dict(n=1, stretch=2.4)), ("number", dict(a=0, b=1, text="8", line=True, y=.45, size=.13)), ("text", dict(x=.52, y=.11, size=.26, text="CLUB RACER", a=2, line=True, edge=.008, turn=0))),
]


def ready(name):
    n, colors, edge, layers = next(x for x in READY if x[0] == name)
    d = new_design(n, copy.deepcopy(layers), colors, edge)
    return d


def clean(d):
    """a design from a file of somebody else: only what is known, within limits. ValueError when it is none"""
    num = lambda v, lo, hi: min(max(float(v), lo), hi) if math.isfinite(float(v)) else lo
    word = lambda v, n: re.sub(r"[|\r\n\x00-\x1f]+", " ", str(v)).strip()[:n]
    pair = lambda p: [p[0] if materialsdata.color(p[0]) else "White", p[1] if materialsdata.color(p[0]) and p[1] in materialsdata.finishes_of(p[0]) else "Standard"]
    if not isinstance(d, dict) or d.get("v") != 1 or not isinstance(d.get("layers"), list):
        raise ValueError("This is not a livery design.")
    out = dict(v=1, id=re.sub(r"[^0-9a-f]", "", str(d.get("id")))[:6] or uuid.uuid4().hex[:6], name=word(d.get("name"), 40) or "My livery",
               colors=[pair(p) for p in (list(d.get("colors") or [])+[["White", "Standard"]]*4)[:4]], edge=pair(d["edge"]) if d.get("edge") else None,
               used=[int(n) for n in d.get("used", []) if int(n) in (1, 2, 3, 4, 5)], layers=[])
    for l in d["layers"][:40]:
        kind = l.get("type")
        if kind not in dict(TYPES):
            continue
        x = new_layer(kind)
        x.update(on=l.get("on") if l.get("on") in PLACES else x["on"], x=num(l.get("x", x["x"]), -.3, 1.3), y=num(l.get("y", x["y"]), -.3, 1.3), size=num(l.get("size", x["size"]), .02, 1.6),
                 stretch=num(l.get("stretch", 1), .05, 8), turn=num(l.get("turn", 0), -180, 180), a=int(num(l.get("a", 0), 0, 3)), b=int(num(l.get("b", -1), -1, 3)), line=bool(l.get("line")), edge=num(l.get("edge", .015), .004, .08))
        for k, lo, hi in (("n", 1, 40), ("seed", 0, 9999), ("gap", 0, 6)):
            if k in x:
                x[k] = num(l.get(k, x[k]), lo, hi)
                x[k] = x[k] if k == "gap" else int(x[k])
        for k in ("fade", "dots", "bold", "italic", "keep"):
            if k in x:
                x[k] = bool(l.get(k, x[k]))
        for k, n in (("text", 30), ("font", 60)):
            if k in x:
                x[k] = word(l.get(k, x[k]), n)
        if "shape" in x:
            x["shape"] = l.get("shape") if l.get("shape") in dict(SHAPES) else "star"
        if "plate" in x:
            x["plate"] = l.get("plate") if l.get("plate") in ("circle", "square", "none") else "circle"
        if "image" in x:
            x["image"] = str(l.get("image") or "") if re.fullmatch(r"livery/[A-Za-z0-9 _.()-]{1,80}\.(png|jpg|jpeg|bmp|webp)", str(l.get("image") or ""), re.I) else ""
        out["layers"].append(x)
    return out


# ---------- shapes, in metres on the car: s toward the back, t up (on the top view: toward the car's right) ----------
def _poly(path, points):
    path.moveTo(*points[0])
    for p in points[1:]:
        path.lineTo(*p)
    path.closeSubpath()


def _shape(path, name, w, h, n=3):
    P = lambda pts: _poly(path, [(x*w, y*h) for x, y in pts])
    if name in ("circle", "ring"):
        path.addEllipse(QRectF(-w/2, -h/2, w, h))
        if name == "ring":
            path.addEllipse(QRectF(-w*.36, -h*.36, w*.72, h*.72))
    elif name == "square":
        path.addRect(QRectF(-w/2, -h/2, w, h))
    elif name == "triangle":
        P([(-.5, -.5), (.5, -.5), (0, .5)])
    elif name == "hexagon":
        P([(.5*math.cos(k*math.pi/3), .5*math.sin(k*math.pi/3)) for k in range(6)])
    elif name == "star":
        P([((.5 if k % 2 == 0 else .21)*math.cos(math.pi/2+k*math.pi/5), (.5 if k % 2 == 0 else .21)*math.sin(math.pi/2+k*math.pi/5)) for k in range(10)])
    elif name == "bolt":
        P([(.12, .5), (-.3, -.06), (-.02, -.06), (-.14, -.5), (.3, .09), (.02, .09)])
    elif name == "arrow":
        P([(-.5, .18), (.1, .18), (.1, .5), (.5, 0), (.1, -.5), (.1, -.18), (-.5, -.18)])
    else:                                       # chevrons and slashes: n of them along the car
        step = 1/(n+.6)
        for i in range(n):
            x = -.5+i*step
            if name == "chevrons":
                P([(x, .5), (x+step*.6, .5), (x+step*1.5, 0), (x+step*.6, -.5), (x, -.5), (x+step*.9, 0)])
            else:
                P([(x, -.5), (x+step*.55, -.5), (x+step*1.45, .5), (x+step*.9, .5)])


def _flames(path, rng, w, h, n, length=1., thick=1.):
    x0 = -w/2
    for k in range(n):
        t0 = -h/2+(k+.5)*h/n
        L = w*(.6+.4*rng.random())*length
        th = h/n*1.25*thick
        path.moveTo(x0, t0+th/2)
        path.cubicTo(x0+L*.35, t0+th*.62, x0+L*.55, t0-th*.28, x0+L, t0+th*.2)
        path.cubicTo(x0+L*.62, t0-th*.55, x0+L*.3, t0-th*.05, x0, t0-th/2)
        path.closeSubpath()


def _blob(path, rng, w, h, at=(0., 0.), scale=1.):
    n = 26
    pts = []
    for k in range(n):
        r = (.52+.2*rng.random() if k % 3 else .7+.3*rng.random())*.42*scale
        a = 2*math.pi*(k+.35*rng.random())/n
        pts.append((at[0]+r*w*math.cos(a), at[1]+r*h*math.sin(a)))
    mid = lambda a, b: ((a[0]+b[0])/2, (a[1]+b[1])/2)
    path.moveTo(*mid(pts[-1], pts[0]))
    for k in range(n):
        path.quadTo(*pts[k], *mid(pts[k], pts[(k+1) % n]))
    path.closeSubpath()


def shapes(d, w, h):
    """(first color, second color) of a drawn layer (not text, number or picture) as paths in metres"""
    a, b = QPainterPath(), QPainterPath()
    a.setFillRule(Qt.WindingFill)
    b.setFillRule(Qt.WindingFill)
    kind, two = d["type"], d["b"] >= 0
    rng = random.Random(int(d.get("seed", 1)))
    if kind == "stripes":
        n, gap = max(1, int(d["n"])), float(d["gap"])
        th = h/(n+(n-1)*gap)
        for i in range(n):
            a.addRect(QRectF(-w/2, -h/2+i*th*(1+gap), w, th))
        if two:
            pin, away = th*.2, th*.28
            b.addRect(QRectF(-w/2, -h/2-away-pin, w, pin))
            b.addRect(QRectF(-w/2, h/2+away, w, pin))
    elif kind == "sweep":
        a.moveTo(-w/2, -.34*h)
        a.cubicTo(-w*.12, -.26*h, w*.08, .5*h, w/2, .5*h)
        a.lineTo(w/2, -.08*h)
        a.cubicTo(w*.14, -.12*h, -w*.08, -.5*h, -w/2, -.5*h)
        a.closeSubpath()
        if two:
            for i in range(3):
                x = w*(.16+.085*i)
                _poly(b, [(x, -.55*h), (x+w*.035, -.55*h), (x+w*.11, .7*h), (x+w*.075, .7*h)])
    elif kind == "checker":
        cols = max(2, int(d["n"]))
        sq = w/cols
        rows = max(1, round(h/sq))
        for i in range(cols):
            k = 1-.82*i/cols if d["fade"] else 1.
            for j in range(rows):
                p = a if (i+j) % 2 == 0 else b
                if p is a or two:
                    p.addRect(QRectF(-w/2+i*sq+sq*(1-k)/2, -rows*sq/2+j*sq+sq*(1-k)/2, sq*k, sq*k))
    elif kind == "flames":
        n = max(2, int(d["n"]))
        _flames(a, rng, w, h, n)
        if two:
            _flames(b, random.Random(int(d.get("seed", 1))), w, h, n, .55, .5)
    elif kind == "splash":
        _blob(a, rng, w, h)
        for _ in range(int(d["n"])):
            ang, far = rng.random()*2*math.pi, .3+.2*rng.random()
            r = w*(.008+.032*rng.random()**2)
            a.addEllipse(QPointF(far*w*math.cos(ang), far*h*math.sin(ang)), r, r)
        if two:
            _blob(b, rng, w, h, (w*.02, -h*.02), .52)
    elif kind == "fade":
        n = max(3, int(d["n"]))
        pitch = w/n
        if d["dots"]:
            cols = n*2
            step = w/cols
            rows = max(2, round(h/step))
            for i in range(cols):
                r = step*.62*(1-i/cols)
                for j in range(rows):
                    if r > step*.07:
                        a.addEllipse(QPointF(-w/2+(i+.5)*step, -h/2+(j+.5+(.5 if i % 2 else 0))*h/rows), r, r)
        else:
            skew = h*.6
            for i in range(n):
                wide = pitch*(.96-.9*i/n)
                x = -w/2+i*pitch-skew/2
                _poly(a, [(x, -h/2), (x+wide, -h/2), (x+wide+skew, h/2), (x+skew, h/2)])
    elif kind == "shape":
        name = d["shape"]
        many = max(1, int(d.get("n", 3)))
        a.setFillRule(Qt.OddEvenFill if name == "ring" else Qt.WindingFill)
        _shape(a, name, w, h, many)
        if two:
            if name in ("chevrons", "slashes"):
                _shape(b, name, w*.999, h*.45, many)
            elif name != "ring":
                _shape(b, name, w*.55, h*.55, many)
            else:
                b.addEllipse(QRectF(-w*.18, -h*.18, w*.36, h*.36))
    return a, b


# ---------- drawing ----------
_boxes = {}


def box(car):
    """the box of the car's body (lowest and highest corner, metres)"""
    car = Path(car)
    f = next((car/n for n in ("body-own.glb", "body.glb", "vehicle.glb") if (car/n).is_file()), None)
    if f is None:
        raise ValueError("The 3D file of this car is gone.")
    key = (str(f), f.stat().st_mtime_ns, f.stat().st_size)
    if key not in _boxes:
        g, b = liveries.read_glb(f)
        veh = next((car/n for n in ("body.vehicle", "import.vehicle") if (car/n).exists()), None)
        c = json.loads(veh.read_text(encoding="utf-8-sig")) if veh else {}
        c = c.get("config", c)
        skip = set(c.get("exclude_nodes") or []) | set(c.get("wheel_meshes") or []) | {w["node"] for w in (c.get("wheels") or {}).values() if "node" in w}
        lo, hi = np.full(3, 1e9), np.full(3, -1e9)
        for _, x, m in liveries.scene(g):
            if x.get("name") in skip or str(x.get("name", "")).startswith("wheel_"):
                continue
            for p in g["meshes"][x["mesh"]]["primitives"]:
                if liveries.MARK in p.get("extras", {}):
                    continue
                v = liveries.accessor(g, b, p["attributes"]["POSITION"]).astype(float)
                if len(v):
                    v = v @ m[:3, :3].T+m[:3, 3]
                    lo, hi = np.minimum(lo, v.min(0)), np.maximum(hi, v.max(0))
        _boxes[key] = lo, hi
    return _boxes[key]


class View:
    """one side of the car's box as a picture"""

    def __init__(self, side, lo, hi):
        self.side, self.lo, self.hi = side, lo, hi
        corners = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
        q = liveries.project(side, corners)
        self.q0, self.q1 = q.min(0), q.max(0)
        size = self.q1-self.q0
        self.ppm = SIDE/size.max()
        self.W, self.H = (max(8, int(round(v*self.ppm))) for v in size)
        self.center, self.width = [round(float(v), 4) for v in (self.q0+self.q1)/2], round(float(size[0]), 4)

    def pixel(self, point):
        u, v = liveries.project(self.side, np.asarray(point, float)[None])[0]
        return (u-self.q0[0])*self.ppm, (self.q1[1]-v)*self.ppm

    def frame(self, d):
        """local metres of a layer -> pixels of this picture (mirrored by itself on the other side)"""
        lo, hi = self.lo, self.hi
        W, H, L = hi-lo
        x, y = float(d["x"]), float(d["y"])
        s, t = np.array([0., 0, 1]), np.array([0., 1, 0])
        if self.side in ("left", "right"):
            at = np.array([lo[0] if self.side == "left" else hi[0], lo[1]+y*H, lo[2]+x*L])
        elif self.side == "top":
            at, t = np.array([lo[0]+y*W, hi[1], lo[2]+x*L]), np.array([1., 0, 0])
        else:
            at, s = np.array([lo[0]+x*W, lo[1]+y*H, lo[2] if self.side == "front" else hi[2]]), np.array([1., 0, 0])
        a = math.radians(float(d["turn"]))
        s, t = s*math.cos(a)+t*math.sin(a), t*math.cos(a)-s*math.sin(a)
        p0, ps, pt = (np.array(self.pixel(p)) for p in (at, at+s, at+t))
        u, v = ps-p0, pt-p0
        return QTransform(u[0], u[1], v[0], v[1], p0[0], p0[1])

    def upright(self, T):
        """the angle (degrees) a text takes on this picture: along the layer, never mirrored, never on its head"""
        a, b = T.map(QPointF(0, 0)), T.map(QPointF(1, 0))
        dx, dy = b.x()-a.x(), b.y()-a.y()
        if dx < -1e-6 or abs(dx) <= 1e-6 and dy < 0:
            dx, dy = -dx, -dy
        return math.degrees(math.atan2(dy, dx))


def _mask(view, path):
    img = QImage(view.W, view.H, QImage.Format_Grayscale8)
    img.fill(0)
    q = QPainter(img)
    q.setRenderHint(QPainter.Antialiasing)
    q.fillPath(path, QColor(255, 255, 255))
    q.end()
    a = np.frombuffer(img.constBits(), np.uint8, img.sizeInBytes()).reshape(view.H, img.bytesPerLine())
    return a[:, :view.W].astype(np.float32)/255


def _words(view, T, text, font, width, height=None):
    """a text as a path in pixels: as wide as `width` metres (and not higher than `height`)"""
    f = QFont(font.get("font") or "Arial")
    f.setPixelSize(200)
    f.setBold(bool(font.get("bold", True)))
    f.setItalic(bool(font.get("italic", False)))
    p = QPainterPath()
    p.setFillRule(Qt.WindingFill)
    p.addText(0, 0, f, text or " ")
    r = p.boundingRect()
    if r.width() <= 0 or r.height() <= 0:
        return QPainterPath()
    k = width*view.ppm/r.width()
    if height:
        k = min(k, height*view.ppm/r.height())
    at = T.map(QPointF(0, 0))
    M = QTransform().translate(at.x(), at.y()).rotate(view.upright(T)).scale(k, k).translate(-r.center().x(), -r.center().y())
    return M.map(p)


def _own(view, T, car, d, width):
    """the player's own picture, upright, as premultiplied-free RGBA on a sheet of the view; None when the file is gone"""
    f = Path(car)/d["image"] if d.get("image") else None
    if not f or not f.is_file():
        return None
    with Image.open(f) as im:
        im = im.convert("RGBA")
        k = min(1., 1400/max(im.size))
        if k < 1:
            im = im.resize([max(1, round(v*k)) for v in im.size], Image.Resampling.LANCZOS)
        data = im.tobytes()
        iw, ih = im.size
    src = QImage(data, iw, ih, iw*4, QImage.Format_RGBA8888)
    sheet = QImage(view.W, view.H, QImage.Format_RGBA8888)
    sheet.fill(0)
    q = QPainter(sheet)
    q.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
    at = T.map(QPointF(0, 0))
    q.translate(at)
    q.rotate(view.upright(T))
    w = width*view.ppm
    h = w*ih/iw*float(d["stretch"])
    q.drawImage(QRectF(-w/2, -h/2, w, h), src)
    q.end()
    return np.frombuffer(sheet.constBits(), np.uint8, sheet.sizeInBytes()).reshape(view.H, view.W, 4).copy()


def draw_view(car, design, view):
    """one view of a design: {area number: coverage 0..1} and the pictures that keep their own colors (premultiplied), or None"""
    cov = {}                                                            # color 1..4 -> coverage
    edge = np.zeros((view.H, view.W), np.float32)
    keep = None
    L = float(view.hi[2]-view.lo[2])
    for d in design["layers"]:
        if not (d["on"] == view.side or d["on"] == "sides" and view.side in ("left", "right")):
            continue
        T = view.frame(d)
        kind = d["type"]
        w = float(d["size"])*L
        h = w*RATIO[kind]*float(d["stretch"])
        a, b = QPainterPath(), QPainterPath()
        ma = mb = pic = None
        if kind == "text":
            a = _words(view, T, d["text"], d, w)
        elif kind == "number":
            if d["b"] >= 0 and d["plate"] != "none":
                p = QPainterPath()
                (p.addEllipse if d["plate"] == "circle" else p.addRect)(QRectF(-w/2, -w/2, w, w))
                b = T.map(p)
            a = _words(view, T, d["text"], d, w*(.66 if d["plate"] != "none" else 1.), w*(.56 if d["plate"] != "none" else .8))
        elif kind == "picture":
            rgba = _own(view, T, car, d, w)
            if rgba is None:
                continue
            al = rgba[..., 3].astype(np.float32)/255
            if d["keep"]:
                pic = rgba, al
            else:
                ma = al
        else:
            pa, pb = shapes(d, w, h)
            a, b = T.map(pa), T.map(pb)
        if pic is None:
            ma = _mask(view, a) if ma is None else ma
            mb = _mask(view, b) if not b.isEmpty() else np.zeros_like(ma)
            if kind == "number":                                        # the digits lie on the plate
                mb = mb*(1-ma)
            else:
                ma = ma*(1-mb)
            m = np.clip(ma+mb, 0, 1)
        else:
            m = pic[1]
        edge *= 1-m
        for k in cov:
            cov[k] = cov[k]*(1-m)
        if keep is not None:
            keep *= (1-m)[..., None]
        if pic is None:
            for slot, mask in ((d["a"], ma), (d["b"], mb)):
                if slot >= 0 and mask.max() > 0:
                    cov[slot] = np.clip(cov.get(slot, 0)+mask, 0, 1)
        else:
            rgba, al = pic
            new = np.zeros((view.H, view.W, 4), np.float32)
            new[..., :3] = rgba[..., :3]*al[..., None]
            new[..., 3] = al*255
            keep = new if keep is None else keep+new
        if d["line"] and m.max() > 0:
            px = max(1.5, float(d["edge"])*view.ppm)
            if kind == "picture":
                ring = areas.grown(m > .5, int(round(px))).astype(np.float32)*(1-m)
            else:
                if kind == "number" and not b.isEmpty():
                    outer = b
                elif kind in ("text", "number"):
                    outer = a
                else:
                    outer = QPainterPath(a)
                    outer.addPath(b)
                s = QPainterPathStroker()
                s.setWidth(2*px)
                s.setJoinStyle(Qt.RoundJoin)
                s.setCapStyle(Qt.RoundCap)
                ring = _mask(view, s.createStroke(outer))*(1-m)
            edge = np.clip(edge+ring*(1-edge), 0, 1)
    out = {NUMBERS[k]: v for k, v in cov.items() if (v > .5).sum() > 12}
    if (edge > .5).sum() > 12:
        out[areas.EDGE] = edge
    if keep is not None and (keep[..., 3] <= 127).all():
        keep = None
    return out, keep


def rgb(design, number):
    """the color of an area number of a design, as three bytes"""
    pair = design["edge"] or ["White", "Standard"] if number == areas.EDGE else design["colors"][NUMBERS.index(number)]
    h = materialsdata.shade(*pair)
    return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))


def _save(car, image, stem):
    """a picture under a name made of what is in it: an older picture is never written over (undo needs it)"""
    b = io.BytesIO()
    image.save(b, "PNG", compress_level=1)
    data = b.getvalue()
    rel = f"livery/cur_{stem or hashlib.sha1(data).hexdigest()[:14]}.png"
    f = Path(car)/rel
    if not f.is_file():
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(data)
    return rel


def render(car, design):
    """the layers of liveries.json of one design (pictures written into the car's folder)"""
    lo, hi = box(car)
    design = dict(design, name=design["name"].replace("|", " ").strip() or "My livery")
    out, used = [], set()
    sides = {s for d in design["layers"] for s in (("left", "right") if d["on"] == "sides" else (d["on"],))}
    for side in (s for s in VIEWS if s in sides):
        view = View(side, lo, hi)
        cov, keep = draw_view(car, design, view)
        base = dict(side=side, center=view.center, width=view.width, rotate=0, both=False, on="doors", color=None, flip=False, kind="livery", design=design["name"], cur=design["id"])
        if keep is not None:
            a = keep[..., 3:]
            px = np.concatenate([keep[..., :3]/np.maximum(a/255, 1e-3), a], -1)
            out.append(dict(base, id=f"c{design['id']}{LETTER[side]}0", image=_save(car, Image.fromarray(np.clip(px+.5, 0, 255).astype(np.uint8)), "")))
        for n in areas.ORDER[1:]:
            if n not in cov:
                continue
            px = np.zeros((view.H, view.W, 4), np.uint8)
            px[..., :3] = rgb(design, n)
            px[..., 3] = np.round(cov[n]*255)
            out.append(dict(base, id=f"c{design['id']}{LETTER[side]}{n}", image=_save(car, Image.fromarray(px), ""),
                            areas=_save(car, Image.new("L", (view.W, view.H), n), f"a{view.W}x{view.H}_{n}")))
            used.add(n)
    design["used"] = sorted(used)
    if out:
        out[0]["curated"] = design
    return out


# ---------- the designs of a car ----------
def designs(layers):
    """the curated designs of a car, in the order of the list (copies that can be changed)"""
    return [copy.deepcopy(l["curated"]) for l in layers if isinstance(l.get("curated"), dict)]


def free_name(layers, name, but=None):
    taken = {(l.get("design") or "").strip().lower() for l in layers if l.get("cur") != but or not but}
    n, k = name, 2
    while n.strip().lower() in taken:
        n, k = f"{name} {k}", k+1
    return n


def put(car, layers, design):
    """the list of layers with this design drawn anew, at its old place. Returns (list, design as saved)"""
    design = copy.deepcopy(design)
    design["name"] = free_name(layers, design["name"], design["id"])
    new = render(car, design)
    at = next((i for i, l in enumerate(layers) if l.get("cur") == design["id"]), len(layers))
    rest = [l for l in layers if l.get("cur") != design["id"]]
    return rest[:at]+new+rest[at:], new[0]["curated"] if new else design


def remove(layers, id_):
    return [l for l in layers if l.get("cur") != id_]


def tidy(car, layers):
    """pictures of earlier changes that nothing points to any more (only when no undo can ask for them)"""
    used = {l.get(k) for l in layers for k in ("image", "areas")}
    used |= {x.get("image") for d in designs(layers) for x in d["layers"]}       # own pictures of a design
    for f in (Path(car)/"livery").glob("cur_*.png"):
        if f"livery/{f.name}" not in used:
            f.unlink(missing_ok=True)


# ---------- what the plugin is told ----------
def start_lines(layers, doc, hash, drawn=()):
    """The design that is on when the car is new is the first one. Its start paints are the standard ones: a finish of its own
    or an outline without color has to be said (finish| lines). What the page Materials says about an area comes first.
    drawn: the areas of a one-color drawing the car has built in (the hand-made Trackhawk): off when the car starts with its original paint."""
    first = next((l for l in layers if l.get("kind", "livery") == "livery" and l.get("visible") is not False), None)
    if first and originalpaint.is_original(first) and not (doc or {}).get("look", {}).get("no_livery"):
        return [f"finish|{hash}|{zones.NAMES.index(z)}|{materialsdata.NO_COLOR}" for z in drawn]
    d = first and next((x for x in designs(layers) if x["id"] == first.get("cur")), None)
    if not d:
        return []
    said = ((doc or {}).get("materials") or {}).get("areas") or {}
    out = []
    for n in d.get("used", []):
        zone, pair = areas.LIVERY[n], d["edge"] if n == areas.EDGE else d["colors"][NUMBERS.index(n)]
        if zone in said or pair and pair[1] == "Standard":
            continue
        out.append(f"finish|{hash}|{zones.NAMES.index(zone)}|{pair[1] if pair else materialsdata.NO_COLOR}")
    return out


def lines(car, doc, hash, folder=None):
    """(buildhooks) curated| lines of the car's designs, and area| lines of its outline areas. folder = the package of the finished car"""
    build = Path(folder).parent if folder else None
    layers = liveries.load_layers(car)
    out = []
    for i, d in enumerate(designs(layers), 1):
        pairs = []
        for n in d.get("used", []):
            bit = zones.NAMES.index(areas.LIVERY[n])
            if n == areas.EDGE:
                paint = materialsdata.paint_of(*d["edge"]) if d["edge"] else "0"
            else:
                paint = materialsdata.paint_of(*d["colors"][NUMBERS.index(n)])
            pairs.append(f"{bit}={paint}")
        name = d["name"].replace("|", " ")
        out.append(f"curated|{hash}|{i}|{name}|{','.join(sorted(pairs, key=lambda p: int(p.split('=')[0])))}")
    names = []
    if build:
        import pieces
        try:
            names = pieces._names(build)
        except (OSError, ValueError, KeyError):          # a finished build without that file: no outline can be switched off
            names = []

    def numbers(full):
        return sorted(len(names)-1-k for k, n in enumerate(names) if n == full or n.startswith(full+" "))
    # the car file's own painting(s): one more row each, no color of its own. It takes a one-color drawing of the same picture off (Trackhawk)
    own = originalpaint.names_on(layers)
    drawn = [(z, numbers(full)) for z, full in (("hawk", "carpaint livery"), ("edge_hawk", "carpaint zone edge_hawk"))] if own else []
    drawn = [(z, n) for z, n in drawn if n]
    off = ",".join(f"{b}=0" for b in sorted(zones.NAMES.index(z) for z, _ in drawn))
    out += [f"curated|{hash}|{i}|{name.replace('|', ' ')}|{off}" for i, name in enumerate(own, len(out)+1)]
    out += start_lines(layers, doc, hash, [z for z, _ in drawn])
    out += [f"area|{hash}|{zones.NAMES.index(z)}|{','.join(map(str, n))}" for z, n in drawn if z not in OUTLINE_BITS]
    for zone in OUTLINE_BITS:
        nums = numbers("carpaint zone "+zone)
        if nums:
            out.append(f"area|{hash}|{zones.NAMES.index(zone)}|{','.join(map(str, nums))}")
    return out


# ---------- the build ----------
def body(car, doc, say=print):
    """(buildhooks) with the original paint offered, the sheets of the model that show the same picture leave the body: they are part of it
    (drawn into its pictures), so "None" or another livery shows the plain car."""
    signs = [str(x).lower() for x in ((doc.get("curated") or {}).get("sheets") or [])]
    f = Path(car)/"body.glb"
    if not signs or not f.is_file() or not originalpaint.names_on(liveries.load_layers(car)):
        return None
    g, b = liveries.read_glb(f)
    gone = {i for i, m in enumerate(g.get("materials", [])) if any(re.match(r"vehicle_decal\w* "+re.escape(s)+r"(?![a-z0-9_])", str(m.get("name", "")).lower()) for s in signs)}
    empty, changed = set(), False
    for i, mesh in enumerate(g["meshes"]):
        keep = [p for p in mesh["primitives"] if p.get("material") not in gone or liveries.MARK in p.get("extras", {})]
        if len(keep) == len(mesh["primitives"]):
            continue
        changed = True
        if keep:
            mesh["primitives"] = keep
        else:
            empty.add(i)                                  # a part that is nothing but such a sheet: it loses its mesh (one without a surface is refused)
    for x in g["nodes"]:
        if x.get("mesh") in empty:
            del x["mesh"]
    if changed:
        liveries.write_glb(f, g, b)
    return None
