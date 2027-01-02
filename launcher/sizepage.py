"""sizepage.py: the page "Size": how big the car is next to the car of the game it belongs to, as its file has it and as it will be built,
and the choice of the size. In the place of the 3D view: the outlines of the cars on top of each other and a table. Only doc["size"] is written
(fit.size_of and the builder read it); sizedata.py measures, gamesizes.json holds the game's cars."""
import copy, json, traceback
from pathlib import Path
import numpy as np
from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QImage, QPainter, QPen
from PySide6.QtWidgets import QCheckBox, QComboBox, QSizePolicy, QVBoxLayout, QWidget
import fit, gamecars, sizedata as S, steps, ui
from toolpages import ToolPage
from ui import ACCENT, Choices, DIM, LINE, PANEL, Slide, TEXT, UNSURE, button, inner, label, row

ui.GLYPHS.setdefault("size", [("p", 3, 15.5, 15.5, 3, 21, 8.5, 8.5, 21), ("l", 7, 11.5, 9.3, 13.8), ("l", 10, 8.5, 13.5, 12), ("l", 13, 5.5, 15.3, 7.8)])
GAME, OURS, FILE = "#9cc4e4", ACCENT, "#c9cbc7"
MARK = UNSURE


def metres(v): return "–" if v is None else f"{v:.2f} m"
def cm(v): return "–" if v is None else f"{v*100:.0f} cm"
def signed(v): return f"{'+' if v > .0049 else '−' if v < -.0049 else '±'}{abs(v)*100:.0f} cm"

# label, key, how it is written, from how many percent away from the game's car it is clearly off
ROWS = [("Length", "length", metres, 7), ("Width, with mirrors", "width", metres, 7), ("Height", "height", metres, 7), ("Wheelbase", "wheelbase", metres, 7),
        ("Track, front", "track_front", metres, 8), ("Track, rear", "track_rear", metres, 8), ("Wheel size, front", "wheel_front", cm, 9), ("Wheel size, rear", "wheel_rear", cm, 9),
        ("Tire width, front", "tyre_front", cm, 15), ("Tire width, rear", "tyre_rear", cm, 15), ("Under the body", "clearance", cm, None)]

def percent(b, g): return 0. if not g else (b-g)/g*100
def off(key, b, g, limit):
    """is the built car clearly off from the game's car in this line?"""
    if b is None or g is None: return False
    return abs(b-g) > .08 if limit is None else abs(percent(b, g)) > limit
def not_own(b, m): return b is not None and m is not None and m > 0 and abs(b-m)/m > .03


def collect(car, doc, other, cache):
    """everything the page shows, worked out beside the window. cache: the model as measured last time"""
    car = Path(car); path, _ = S.body_file(car, doc); out = dict(car=str(car), model=None, built=None, game=None, error="")
    host = (doc.get("host") or {}).get("hash"); out["host"] = host; out["host_length"] = None
    h = S.game(host) if host else None
    if h: out["host_length"] = h["n"]["length"]
    chosen = other or host
    if chosen and S.game(chosen):
        g = S.game(chosen); c = gamecars.car(chosen); box = S.game_cars()[chosen]["box"]
        w = g["wheels"]; g.update(name=gamecars.host(c)["name"] if c else g["model"], hash=chosen, k=1., lo=box[0], hi=box[1], origin=origin(w)); out["game"] = g
    if len(doc.get("wheels") or {}) < 4:
        out["error"] = "The places of the four wheels are not known yet, so only the game's car is shown."; return out
    try:
        st = path.stat(); key = (str(path), st.st_size, st.st_mtime_ns, tuple(doc.get("exclude") or ()), json.dumps(doc.get("wheels"), sort_keys=True))
        if cache.get("key") != key:
            m = S.model(car, doc); m.pop("T"); cache.clear(); cache.update(key=key, m=m)
        m = cache["m"]; out["model"] = dict(wheels=m["wheels"], outline=m["outline"], k=1., lo=m["lo"].tolist(), hi=m["hi"].tolist(), origin=origin(m["wheels"]), n=S.numbers(m["lo"], m["hi"], m["wheels"], m["clear"]))
        b = S.built(car, doc, m)
        if b: out["built"] = dict(b, outline=m["outline"], lo=(m["lo"]*b["k"]).tolist(), hi=(m["hi"]*b["k"]).tolist(), origin=origin(b["wheels"]))
    except FileNotFoundError: out["error"] = "The 3D file of this car is missing, so only the game's car is shown."
    except Exception:
        traceback.print_exc(); out["error"] = "This car could not be measured."
        try: steps.LOGS.mkdir(parents=True, exist_ok=True); (steps.LOGS/f"size-{car.name}.log").write_text(traceback.format_exc(), encoding="utf-8")
        except OSError: pass
    return out

def origin(w):
    """(y of the middle between the axles, height of the ground) of a car: the two things all cars are laid on"""
    return float(np.mean([w[k][1] for k in S.WHEELS])), float(np.mean([w[k][2]-w[k][3] for k in S.WHEELS]))


def sentences(r, mode):
    """[(clearly off?, sentence)] about the car as it will be built"""
    b, m, g = r["built"], r["model"], r["game"]; out = []
    if not b: return out
    n = b["n"]
    if g:
        gn, name = g["n"], g["name"]
        for key, less, more in (("length", "shorter", "longer"), ("height", "lower", "taller"), ("width", "narrower", "wider")):
            p = percent(n[key], gn[key])
            if key == "length" and abs(p) < 2: out.append((False, f"As built it is about as long as the {name}."))
            elif abs(p) >= (2 if key == "length" else 5): out.append((abs(p) > 7, f"{abs(n[key]-gn[key])*100:.0f} cm {less if p < 0 else more} than the {name} ({abs(p):.0f} %)."))
    k = b["k"]
    if abs(k-1) > .005:
        why = f" to have the real car's wheelbase of {b['real']:.2f} m" if b.get("real") and abs(n["wheelbase"]-b["real"]) < .01 else ""
        out.append((k < .95 and mode in ("real", "old"), f"Built at {k*100:.0f} % of the size in the car file{why}."))
    if b["limited"]: out.append((True, f"The size is held back: the wheelbase has to stay between {fit.real_size.LIMITS[0]:.2f} and {fit.real_size.LIMITS[1]:.2f} m."))
    want, got = m["n"]["wheel_front"]*k, n["wheel_front"]
    if abs(got-want)/want > .05:
        largest = got >= 2*max(fit.RADII)-.001
        out.append((True, f"The wheels are {cm(got)} high, the model's would be {cm(want)}." + (" The game has no larger tire." if largest and got < want else " The game has only a few tire sizes.")))
    if n["clearance"] is not None and n["clearance"] < .08: out.append((True, f"Very low: only {max(n['clearance'], 0)*100:.0f} cm under the body."))
    return out


# ---------- the picture ----------
def filled(m):
    """the outline without its see-through spots: only what can be reached from outside stays open"""
    free = ~np.pad(m, 1); out = np.zeros_like(free); out[0] = out[-1] = out[:, 0] = out[:, -1] = True
    while True:
        grown = out.copy(); grown[1:] |= out[:-1]; grown[:-1] |= out[1:]; grown[:, 1:] |= out[:, :-1]; grown[:, :-1] |= out[:, 1:]; grown &= free
        if (grown == out).all(): return ~out[1:-1, 1:-1]
        out = grown

def picture(o, view, color, fill, turned):
    """one stored outline as an image: a faint fill and a solid edge"""
    m = filled(S.bits(o))
    if turned: m = np.rot90(m, -1)
    p = np.pad(m, 1); core = p[1:-1, 1:-1] & p[:-2, 1:-1] & p[2:, 1:-1] & p[1:-1, :-2] & p[1:-1, 2:]
    c = QColor(color); a = np.zeros((*m.shape, 4), np.uint8); a[m] = (c.blue(), c.green(), c.red(), fill); a[m & ~core] = (c.blue(), c.green(), c.red(), 240)
    a = np.ascontiguousarray(a); return QImage(a.data, a.shape[1], a.shape[0], 4*a.shape[1], QImage.Format_ARGB32).copy()


class Picture(QWidget):
    """the cars on top of each other, on the same ground and with the middle between their axles in the same place"""
    def __init__(self):
        super().__init__(); self.cars = []; self.view = None; self.message = "Measuring…"; self.images = {}; self.setMinimumSize(320, 170); self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
    def show_cars(self, cars, message=""):
        """cars: [(who: "game" | "built" | "model", data, name)]"""
        self.cars, self.message = cars, message; self.images = {}; self.setAccessibleDescription(", ".join(f"{n}: {c['n']['length']:.2f} m long, {c['n']['width']:.2f} m wide, {c['n']['height']:.2f} m high" for _, c, n in cars)); self.update()
    def shown_view(self): return self.view or ("all" if self.height() >= 400 and self.width() >= 600 else "side")
    def image(self, who, car, view, turned):
        key = (who, view, turned)
        if key not in self.images: self.images[key] = picture(car["outline"][view], view, dict(game=GAME, built=OURS, model=FILE)[who], dict(game=62, built=52, model=0)[who], turned)
        return self.images[key]

    def paintEvent(self, _):
        q = QPainter(self); q.setRenderHint(QPainter.Antialiasing); q.setRenderHint(QPainter.SmoothPixmapTransform)
        q.setPen(QColor(LINE)); q.setBrush(QColor(PANEL)); q.drawRoundedRect(QRectF(self.rect()).adjusted(.5, .5, -.5, -.5), 3, 3)
        f = QFont(self.font()); f.setPixelSize(12); q.setFont(f)
        if self.message or not self.cars: q.setPen(QColor(DIM)); q.drawText(QRectF(self.rect()).adjusted(16, 16, -16, -16), Qt.AlignCenter | Qt.TextWordWrap, self.message or "Nothing to show."); return
        size = lambda i: max(c["hi"][i]-c["lo"][i] for _, c, _ in self.cars)
        long, wide = size(1)+.15, max(size(0), 1.)+.1; high = max(c["hi"][2]-c["origin"][1] for _, c, _ in self.cars)+.05
        W, H, view = self.width(), self.height(), self.shown_view(); marked = [x for x in self.cars if x[0] != "model"]; lines = len(marked)
        below, beside, head = 15*lines+10, 66, 20                          # room for the measure lines under and right of a car, and for a title
        if view == "side":
            s = min((W-24-beside)/long, (H-16-head-below)/high); x = (W-beside-long*s)/2; y = (H-(head+high*s+below))/2
            self.side(q, QRectF(x, y+head, long*s, high*s), s, marked)
        elif view == "front":
            s = min((W-24-beside)/wide, (H-16-head-below)/high); x = (W-beside-wide*s)/2; y = (H-(head+high*s+below))/2
            self.front(q, QRectF(x, y+head, wide*s, high*s), s, marked)
        elif view == "top":
            s = min((W-24-beside)/long, (H-16-head-below)/wide); x = (W-beside-long*s)/2; y = (H-(head+wide*s+below))/2
            self.top(q, QRectF(x, y+head, long*s, wide*s), s, marked)
        else:
            s = min((W-30-2*beside)/(long+wide), (H-20-2*head-2*below)/(high+wide))
            x = (W-(long+wide)*s-2*beside)/2; y = (H-(2*head+2*below+(high+wide)*s))/2
            self.side(q, QRectF(x, y+head, long*s, high*s), s, marked)
            self.top(q, QRectF(x, y+2*head+below+high*s, long*s, wide*s), s, marked)
            self.front(q, QRectF(x+long*s+beside+6, y+head, wide*s, high*s), s, marked)

    def title(self, q, box, text):
        f = QFont(self.font()); f.setPixelSize(12); q.setFont(f); q.setPen(QColor(DIM)); q.drawText(QRectF(box.x(), box.y()-19, box.width()+60, 16), Qt.AlignLeft | Qt.AlignVCenter, text)
    def across(self, q, x0, x1, y, text, color):
        """a measure line from x0 to x1 with its number in the middle"""
        c = QColor(color); q.setPen(QPen(c, 1.2)); m = QFontMetrics(q.font()); w = m.horizontalAdvance(text)+10; mid = (x0+x1)/2
        for a, b in ((x0, min(mid-w/2, x1)), (max(mid+w/2, x0), x1)):
            if b > a: q.drawLine(QPointF(a, y), QPointF(b, y))
        for x in (x0, x1): q.drawLine(QPointF(x, y-4), QPointF(x, y+4))
        q.drawText(QRectF(mid-w/2-20, y-8, w+40, 16), Qt.AlignCenter, text)
    def up(self, q, x, y0, y1, text, color, at):
        """a measure line from y0 down to y1 with its number beside it"""
        c = QColor(color); q.setPen(QPen(c, 1.2)); q.drawLine(QPointF(x, y0), QPointF(x, y1))
        for y in (y0, y1): q.drawLine(QPointF(x-4, y), QPointF(x+4, y))
        q.drawText(QRectF(x+6, (y0+y1)/2-16+at*15, 60, 16), Qt.AlignLeft | Qt.AlignVCenter, text)
    def ground(self, q, box, y):
        q.setPen(QPen(QColor("#5a5d5b"), 1)); q.drawLine(QPointF(box.x()-6, y), QPointF(box.right()+6, y))
    def put(self, q, who, car, view, left, top, w, h, turned=False):
        q.drawImage(QRectF(left, top, w, h), self.image(who, car, view, turned))
    def wheel_pen(self, who):
        pen = QPen(QColor(dict(game=GAME, built=OURS, model=FILE)[who]), 1.6)
        if who == "model": pen.setStyle(Qt.DashLine)
        return pen

    def side(self, q, box, s, marked):
        self.title(q, box, "From the side, front to the right")
        lo = min(c["lo"][1]-c["origin"][0] for _, c, _ in self.cars); hi = max(c["hi"][1]-c["origin"][0] for _, c, _ in self.cars)
        cx = box.center().x()-(lo+hi)/2*s; base = box.bottom(); X = lambda v: cx+v*s; Y = lambda v: base-v*s
        self.ground(q, box, base)
        for who, c, _ in self.cars:
            o = c["outline"]["side"]; k = c["k"]; oy, g = c["origin"]
            self.put(q, who, c, "side", X(k*o["u"]-oy), Y(k*o["v"]-g), o["w"]*S.CELL*k*s, o["h"]*S.CELL*k*s)
            q.setPen(self.wheel_pen(who)); q.setBrush(Qt.NoBrush)
            for n in ("lf", "lr"):
                x, y, z, r, _ = c["wheels"][n]; at = QPointF(X(y-oy), Y(z-g)); q.drawEllipse(at, r*s, r*s); q.drawEllipse(at, r*s*.62, r*s*.62); q.drawEllipse(at, 2, 2)
        for i, (who, c, name) in enumerate(marked):
            color = GAME if who == "game" else OURS; oy, g = c["origin"]
            self.across(q, X(c["lo"][1]-oy), X(c["hi"][1]-oy), base+11+15*i, f"{c['n']['length']:.2f} m long", color)
            self.up(q, box.right()+8+5*i, Y(c["hi"][2]-g), base, f"{c['n']['height']:.2f} m", color, i)

    def front(self, q, box, s, marked):
        self.title(q, box, "From behind")
        cx = box.center().x(); base = box.bottom(); X = lambda v: cx+v*s; Y = lambda v: base-v*s
        self.ground(q, box, base)
        for who, c, _ in self.cars:
            o = c["outline"]["front"]; k = c["k"]; _, g = c["origin"]
            self.put(q, who, c, "front", X(k*o["u"]), Y(k*o["v"]-g), o["w"]*S.CELL*k*s, o["h"]*S.CELL*k*s)
            q.setPen(self.wheel_pen(who)); q.setBrush(Qt.NoBrush)
            for n in ("lr", "rr"):
                x, y, z, r, w = c["wheels"][n]; q.drawRoundedRect(QRectF(X(x-w/2), Y(z-g+r), w*s, 2*r*s), 3, 3)
        for i, (who, c, name) in enumerate(marked):
            color = GAME if who == "game" else OURS; _, g = c["origin"]
            self.across(q, X(c["lo"][0]), X(c["hi"][0]), base+11+15*i, f"{c['n']['width']:.2f} m", color)
            self.up(q, box.right()+8+5*i, Y(c["hi"][2]-g), base, f"{c['n']['height']:.2f} m", color, i)

    def top(self, q, box, s, marked):
        self.title(q, box, "From above, front to the right")
        lo = min(c["lo"][1]-c["origin"][0] for _, c, _ in self.cars); hi = max(c["hi"][1]-c["origin"][0] for _, c, _ in self.cars)
        cx = box.center().x()-(lo+hi)/2*s; cy = box.center().y(); X = lambda v: cx+v*s; Y = lambda v: cy+v*s
        q.setPen(QPen(QColor("#5a5d5b"), 1, Qt.DashDotLine)); q.drawLine(QPointF(box.x()-6, cy), QPointF(box.right()+6, cy))
        for who, c, _ in self.cars:
            o = c["outline"]["top"]; k = c["k"]; oy, _ = c["origin"]
            self.put(q, who, c, "top", X(k*(o["v"]-o["h"]*S.CELL)-oy), Y(k*o["u"]), o["h"]*S.CELL*k*s, o["w"]*S.CELL*k*s, True)
            q.setPen(self.wheel_pen(who)); q.setBrush(Qt.NoBrush)
            for n in S.WHEELS:
                x, y, z, r, w = c["wheels"][n]; q.drawRoundedRect(QRectF(X(y-oy-r), Y(x-w/2), 2*r*s, w*s), 3, 3)
        for i, (who, c, name) in enumerate(marked):
            color = GAME if who == "game" else OURS; oy, _ = c["origin"]
            self.across(q, X(c["lo"][1]-oy), X(c["hi"][1]-oy), box.bottom()+11+15*i, f"{c['n']['length']:.2f} m long", color)
            self.up(q, box.right()+8+5*i, Y(c["lo"][0]), Y(c["hi"][0]), f"{c['n']['width']:.2f} m", color, i)


# ---------- the table ----------
class Table(QWidget):
    """the measures of the three cars, and how far the built car is from the game's"""
    LINE_H = 20
    def __init__(self):
        super().__init__(); self.g = self.m = self.b = None; self.name = "Game's car"; self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed); self.setFixedHeight(self.LINE_H*(len(ROWS)+1)+14); self.setMinimumWidth(320)
    def show_numbers(self, g, m, b, name):
        self.g, self.m, self.b, self.name = g, m, b, name or "Game's car"; self.setAccessibleDescription("; ".join(" ".join(c for c, _ in cells) for cells in self.cells())); self.update()
    def cells(self):
        """one list per line: [(text, color)]"""
        out = []
        for text, key, how, limit in ROWS:
            g, m, b = (x.get(key) if x else None for x in (self.g, self.m, self.b))
            if b is None or g is None: diff, tone = "–", DIM
            else:
                bad = off(key, b, g, limit); tone = MARK if bad else TEXT
                diff = signed(b-g) + ("" if limit is None else f"  {percent(b, g):+.0f} %".replace("-", "−").replace("+0 %", "±0 %").replace("−0 %", "±0 %"))
            out.append([(text, DIM), (how(g), TEXT if g is not None else DIM), (how(m), TEXT if m is not None else DIM), (how(b), MARK if not_own(b, m) and key != "clearance" else TEXT), (diff, tone)])
        return out
    def paintEvent(self, _):
        q = QPainter(self); q.setRenderHint(QPainter.Antialiasing); W, h = self.width(), self.LINE_H
        q.setPen(QColor(LINE)); q.setBrush(QColor(PANEL)); q.drawRoundedRect(QRectF(self.rect()).adjusted(.5, .5, -.5, -.5), 3, 3)
        tight = W < 560; first = 118 if tight else min(200, W*.24); last = 112 if tight else min(190, W*.24); each = (W-first-last-20)/3
        cols = [(10, first, Qt.AlignLeft), *[(10+first+i*each, each-6, Qt.AlignRight) for i in range(3)], (10+first+3*each+6, last-6, Qt.AlignRight)]
        f = QFont(self.font()); f.setPixelSize(12); bold = QFont(f); bold.setBold(True)
        def put(col, y, s, color, font=f):
            x, w, side = cols[col]; q.setFont(font); q.setPen(QColor(color)); q.drawText(QRectF(x, y, w, h), side | Qt.AlignVCenter, QFontMetrics(font).elidedText(s, Qt.ElideRight, int(w)))
        name = self.name
        if QFontMetrics(bold).horizontalAdvance(name) > cols[1][1]: name = name.split(" ", 1)[-1]           # without the maker
        for i, (s, c) in enumerate((("", DIM), (name, GAME), ("Model file", FILE), ("As built", OURS), ("Built − game", TEXT))): put(i, 2, s, c, bold)
        q.setPen(QColor(LINE)); q.drawLine(QPointF(8, h+4), QPointF(W-8, h+4))
        for n, cells in enumerate(self.cells()):
            y = h+7+n*h
            if n % 2: q.setPen(Qt.NoPen); q.setBrush(QColor(255, 255, 255, 8)); q.drawRect(QRectF(6, y, W-12, h))
            for i, (s, c) in enumerate(cells): put(i, y, s, c)


class Stage(QWidget):
    """what stands where the 3D view was"""
    def __init__(self):
        super().__init__(); v = QVBoxLayout(self); v.setContentsMargins(10, 8, 10, 8); v.setSpacing(6); self.picture = Picture(); self.table = Table()
        self.game = label("", "", False); self.game.setStyleSheet(f"color: {GAME}; font-weight: 600"); self.mine = label("■ Yours, as built", "", False); self.mine.setStyleSheet(f"color: {OURS}; font-weight: 600")
        self.file = QCheckBox("Model file"); self.file.setToolTip("Also draw the car in the size its file has (gray, dashed wheels)")
        self.views = Choices([("all", "All"), ("side", "Side"), ("front", "Back"), ("top", "Above")], 4); self.views.setMaximumWidth(260); self.views.picked.connect(self.pick)
        for w in (self.game, self.mine): w.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        v.addLayout(row(self.game, self.mine, self.file, None, self.views, gap=10)); v.addWidget(self.picture, 1); v.addWidget(self.table)
    def pick(self, name): self.picture.view = name; self.picture.update()
    def resizeEvent(self, e):
        super().resizeEvent(e); narrow = self.width() < 620; self.mine.setText("■ Yours" if narrow else "■ Yours, as built"); self.views.setMaximumWidth(200 if narrow else 260); self.views.choose(self.picture.shown_view())
    def showEvent(self, e): super().showEvent(e); self.views.choose(self.picture.shown_view())


# ---------- the page ----------
class Size(ToolPage):
    ID = "size"; TITLE = "Size"; ICON = "size"; ORDER = 5; HAND = True
    HINT = "How big your car is next to the car of the game."
    WORDS = ("dimensions", "length", "width", "height", "wheelbase", "track", "scale", "small", "big", "bigger", "smaller", "real size", "measure", "compare")

    def __init__(self, win):
        super().__init__(win); self.other = None; self.of = None; self.result = None; self.work = ui.Latest(); self.cache = {}; self.filling = False
        v = QVBoxLayout(self); v.setContentsMargins(0, 0, 0, 0); v.setSpacing(8)
        self.set_box, box = inner(6); v.addWidget(self.set_box)
        box.addWidget(label("Size in the game", "h2"))
        self.modes = Choices([("real", "Real size"), ("game", "As long as the game's car"), ("custom", "Own size"), ("old", "Small, as in earlier versions")], 1); self.modes.picked.connect(self.choose); box.addWidget(self.modes)
        self.slide = Slide("Size, of the car file", 80, 120, " %", 1, 100, 0, "100 % is the size the car file has"); self.slide.slider.valueChanged.connect(self.slid); self.slide.exact.connect(self.slid); box.addWidget(self.slide)
        self.say = label("", "dim"); box.addWidget(self.say)
        self.stale_box, stale = inner(4); self.stale_text = label("", "warn"); self.stale_button = button("", lambda: self.choose("game"), "view"); stale.addWidget(self.stale_text); stale.addLayout(row(self.stale_button, None)); box.addWidget(self.stale_box)
        v.addWidget(label("What stands out", "h2")); self.found_box, self.found = inner(5); v.addWidget(self.found_box)
        v.addWidget(label("Compare with", "h2")); self.cars = QComboBox(); self.cars.setMaxVisibleItems(18); self.cars.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon); self.cars.setMinimumContentsLength(18); self.cars.setFocusPolicy(Qt.StrongFocus); self.cars.installEventFilter(self)
        self.cars.currentIndexChanged.connect(self.compare); v.addWidget(self.cars)
        v.addWidget(label("The game's cars are measured from the game's own files, yours from its 3D file. Standing height can differ by a few centimeters while driving. A new size shows in the game after the next build.", "small"))
        v.addStretch(1)
        self.board = Stage(); self.board.file.toggled.connect(lambda _: self.paint())

    def eventFilter(self, w, e):
        if w is self.cars and e.type() == e.Type.Wheel: e.ignore(); return True      # the page scrolls, the list must not change under the mouse
        return False
    def stage(self): return self.board

    # ----- filling -----
    def show_car(self):
        car, doc = self.win.car, self.win.doc
        if car != self.of: self.of = car; self.other = None; self.result = None; self.clear()
        if not car or not doc: self.set_box.setEnabled(False); self.board.picture.show_cars([], "Choose a car on the left."); self.board.table.show_numbers(None, None, None, ""); return
        self.set_box.setEnabled(True); self.fill_cars(); self.show_choice(); self.ask()
    def enter(self): self.show_car()
    def clear(self):
        ui.emptied(self.found); self.board.picture.show_cars([], "Measuring…"); self.board.table.show_numbers(None, None, None, ""); self.say.setText(""); self.stale_box.hide()
    def host(self): return ((self.win.doc or {}).get("host") or {}).get("hash")
    def fill_cars(self):
        host = self.host(); want = self.other or host
        if self.cars.property("host") != host or not self.cars.count():
            have = S.game_cars(); rows = [(gamecars.host(c)["name"], c["hash"]) for c in gamecars.cars() if c["hash"] in have]
            self.filling = True; self.cars.clear()
            if host not in have: self.cars.addItem("Choose a car of the game" if not host else "Its car has no measures", "")
            else: self.cars.addItem(next(n for n, h in rows if h == host)+" (its car)", host)
            for name, h in rows:
                if h != host: self.cars.addItem(name, h)
            self.cars.setProperty("host", host); self.filling = False
        self.filling = True; self.cars.setCurrentIndex(max(self.cars.findData(want or ""), 0)); self.filling = False
    def compare(self, _):
        if self.filling or not self.win.doc: return
        h = self.cars.currentData(); self.other = h if h and h != self.host() else None; self.ask()

    def size(self):
        d = (self.win.doc or {}).get("size") or fit.SIZE
        return d.get("mode") or "real", d.get("percent", 100)
    def show_choice(self):
        mode, p = self.size(); host = self.host(); g = S.game(host) if host else None; c = gamecars.car(host) if g else None
        self.modes.choose(mode); name = gamecars.host(c)["name"] if c else ""
        game = self.modes.of["game"]; game.setText(f"As long as the {name}" if name else "As long as the game's car"); game.setEnabled(bool(g)); game.setToolTip("" if g else "First choose the car of the game this car becomes (page Car).")
        self.slide.setVisible(mode == "custom")
        if mode == "custom": self.slide.show_exact(int(round(p)))
        real = fit.real_wheelbase(self.win.doc)
        self.say.setText({"real": (f"The size of the real car: wheelbase {real:.2f} m." if real else "The size the car file has. Most files are made in real size."),
                          "game": f"Your car gets the length of the {name}." if name else "Your car gets the length of the game's car.",
                          "custom": "Any size from 80 to 120 % of the car file.",
                          "old": "As earlier versions built cars: every wheelbase made 2.73 m, so most cars come out small."}.get(mode, ""))
        length = (self.win.doc.get("size") or {}).get("length")
        stale = mode == "game" and bool(g) and (not length or abs(length-g["n"]["length"]) > .02)
        self.stale_box.setVisible(stale)
        if stale: self.stale_text.setText("This size still is the length of another car."); self.stale_button.setText(f"Use the length of the {name}")

    # ----- changing -----
    def put(self, mode, percent=100):
        doc = self.win.doc
        if mode == "real": new = None
        else:
            new = dict(mode=mode, percent=int(percent))
            if mode == "game":
                g = S.game(self.host())
                if not g: return
                new["length"] = round(g["n"]["length"], 3)
        if doc.get("size") == new: return
        if new is None: doc.pop("size", None)
        else: doc["size"] = new
        self.win.touched("size"); self.show_choice(); self.ask()
    def choose(self, mode):
        if not self.win.doc: return
        p = 100
        if mode == "custom":                                    # it starts at the size the car has now, so nothing jumps
            now, p = self.size()
            if now != "custom": b = (self.result or {}).get("built"); p = min(max(int(round(b["k"]*100)), 80), 120) if b else 100
        self.put(mode, p)
    def slid(self, x):
        if self.win.doc and self.size()[0] == "custom": self.put("custom", min(max(round(self.slide.box.value()), 80), 120))

    # ----- measuring -----
    def ask(self):
        car, doc, other = self.win.car, copy.deepcopy(self.win.doc), self.other
        self.work.ask(lambda: collect(car, doc, other, self.cache), self.answer)
    def answer(self, r):
        if not r or not self.win.car or r["car"] != str(self.win.car): return
        self.result = r; self.paint()
    def paint(self):
        r = self.result
        if not r: return
        g, m, b = r["game"], r["model"], r["built"]; board = self.board
        cars = ([("game", g, g["name"])] if g else []) + ([("model", m, "Model file")] if m and board.file.isChecked() else []) + ([("built", b, "Yours")] if b else [])
        board.game.setText(f"■ {g['name']}" if g else "No car of the game chosen"); board.mine.setVisible(bool(b))
        board.picture.show_cars(cars, "" if cars else r["error"] or "Nothing to compare yet.")
        board.table.show_numbers(g["n"] if g else None, m["n"] if m else None, b["n"] if b else None, g["name"] if g else "")
        ui.emptied(self.found); lines = sentences(r, self.size()[0])
        if r["error"]: lines = [(True, r["error"])]+lines
        if not g and m: lines = [(False, "Choose the car of the game it becomes (page Car) to compare.")]+lines
        for bad, text in sorted(lines, key=lambda x: not x[0]):
            w = label(("▲ " if bad else "")+text, "warn" if bad else "dim"); self.found.addWidget(w)
        if not any(bad for bad, _ in lines) and b and g: self.found.addWidget(label("Nothing is clearly off.", "dim"))
        self.set_box.setEnabled(bool(b))
        if b and self.size()[0] == "custom": self.slide.show_exact(int(round(self.size()[1])))
