"""handlingpage.py: the page "Handling": how this car drives. Sliders in groups, and in the place of the 3D view a rating card of our own.
Only doc["handling"] is written; handlingdata.py knows the numbers, handling_fields.py (builder) puts them into the game."""
import json
from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPolygonF
from PySide6.QtWidgets import QComboBox, QDialog, QLineEdit, QListWidget, QListWidgetItem, QSizePolicy, QVBoxLayout, QWidget
import handlingdata as H
from toolpages import ToolPage
from ui import ACCENT, Choices, DIM, LINE, PANEL, Slide, TEXT, button, inner, label, memory, remember, row

GROUPS = [("engine", "Engine and gearbox"), ("brakes", "Brakes and steering"), ("grip", "Grip and mass"), ("front", "Front suspension"), ("rear", "Rear suspension"), ("gears", "Gears")]
UNPROVEN = "Effect not proven: the number is in the game's data, nobody has measured it in the game yet."
# id, name, unit, shown = stored * factor, lowest, highest, step, decimals, proven, what it does
P, N = True, False
FIELDS = {
    "engine": [
        ("torque", "Engine torque", " Nm", 1, 50, 2000, 5, 0, P, "The pull of the engine."),
        ("top_speed", "Top speed", " km/h", 1, 60, 450, 1, 0, P, "Measured in the game: the car reaches this."),
        ("inertia", "Engine inertia", "", 1, .02, 1, .005, 3, P, "Small: the engine revs up fast."),
        ("shift_up", "Pause when shifting up", " s", 1, 0, 1, .01, 2, P, ""),
        ("shift_down", "Pause when shifting down", " s", 1, 0, 1, .01, 2, P, ""),
        ("drive_front", "Drive on the front wheels", " %", 100, 0, 100, 1, 0, N, "0: rear wheel drive. 100: front wheel drive. Between: all wheels."),
        ("final_drive", "Final drive", "", 1, 1, 6, .05, 2, N, "Large: more pull in every gear."),
        ("max_rpm", "Highest revs", " rpm", 1, 1000, 18000, 100, 0, N, ""),
        ("clutch_slow", "Clutch speed, gentle", "", 1, .5, 10, .05, 2, N, ""),
        ("clutch_fast", "Clutch speed, hard", "", 1, .5, 10, .05, 2, N, "")],
    "brakes": [
        ("brake", "Brake strength", "", 1, .05, 2, .01, 2, P, ""),
        ("brake_bias", "Brakes on the front wheels", " %", 100, 20, 80, 1, 0, P, "The rest of the braking is on the rear wheels."),
        ("handbrake", "Handbrake strength", "", 1, 0, 2, .01, 2, P, ""),
        ("steer_lock", "Steering angle", "°", 1, 15, 60, .5, 1, P, "How far the front wheels turn."),
        ("abs", "Anti-lock brakes", "", 1, 0, 1.2, .05, 2, N, "")],
    "grip": [
        ("mass", "Weight", " kg", 1, 500, 6000, 10, 0, P, ""),
        ("drag", "Air drag", "", 10000, 0, 25, .1, 1, P, "Large: the car gains speed more slowly near the top."),
        ("grip_front", "Grip, front tyres", "", 1, .6, 4, .02, 2, P, ""),
        ("grip_rear", "Grip, rear tyres", "", 1, .6, 4, .02, 2, P, "Less than in front: the tail slides."),
        ("grip_slide_front", "Grip while sliding, front", "", 1, .4, 3, .02, 2, P, ""),
        ("grip_slide_rear", "Grip while sliding, rear", "", 1, .4, 3, .02, 2, P, ""),
        ("traction_bias", "Grip balance to the front", " %", 100, 30, 70, .5, 1, N, ""),
        ("launch_loss", "Wheelspin when starting", "", 1, 0, 4, .05, 2, P, "Large: the wheels spin more at low speed.")],
    **{g: [(f"spring_{e}", "Spring strength", "", 1, .2, 5, .01, 2, N, ""),
           (f"susp_comp_{e}", "Damping when pressed in", "", 1, .05, 2, .01, 2, P, ""),
           (f"susp_rebound_{e}", "Damping when coming back", "", 1, .05, 3, .01, 2, P, ""),
           (f"travel_up_{e}", "Travel upward", " cm", 100, 0, 35, .5, 1, P, "How far the wheel can go up into the arch."),
           (f"travel_down_{e}", "Travel downward", " cm", -100, 1, 35, .5, 1, P, "How far the wheel can hang down."),
           (f"ride_height_{e}", "Height of the body", " cm", 100, -6, 10, .5, 1, N, "More than the start: the body stands higher over this axle."),
           (f"antiroll_{e}", "Anti-roll bar", "", 1, 0, 2, .05, 2, P, "Less leaning in bends.")] for g, e in (("front", "f"), ("rear", "r"))}}


class PickStart(QDialog):
    """the game's cars whose driving numbers one of our cars can take"""
    def __init__(self, parent, now=""):
        super().__init__(parent); self.setWindowTitle("Start from a GTA 6 car"); self.resize(460, 600); self.value = None; v = QVBoxLayout(self); v.setContentsMargins(16, 14, 16, 14); v.setSpacing(9)
        v.addWidget(label("Your car takes that car's engine, gears, brakes, grip and suspension. Your own changes on this page start over (Undo brings them back).", "dim"))
        self.find = QLineEdit(placeholderText="Search, for example Thrax"); self.find.setClearButtonEnabled(True); v.addWidget(self.find); self.list = QListWidget(); self.list.setObjectName("box"); v.addWidget(self.list, 1)
        self.yes = button("Start from this car", self.take, "main"); v.addLayout(row(None, button("Cancel", self.reject), self.yes)); self.now = now; self.find.textChanged.connect(self.fill); self.list.itemDoubleClicked.connect(self.take); self.fill(); self.find.setFocus()
    def fill(self):
        self.list.clear(); words = self.find.text().lower().split()
        for model, name in [("phoenix", "Imponte Phoenix")]*(("phoenix", "Imponte Phoenix") not in H.choices())+H.choices():
            if all(w in (name+" "+model).lower() for w in words):
                i = QListWidgetItem(name); i.setData(Qt.UserRole, model); self.list.addItem(i)
                if model == self.now: self.list.setCurrentItem(i)
        if not self.list.currentItem() and self.list.count(): self.list.setCurrentRow(0)
        if self.list.currentItem(): self.list.scrollToItem(self.list.currentItem(), QListWidget.PositionAtCenter)
        self.yes.setEnabled(self.list.count() > 0)
    def take(self, *_):
        if self.list.currentItem(): self.value = self.list.currentItem().data(Qt.UserRole); self.accept()


class Card(QWidget):
    """our rating card: five bars from 0 to 10, a mark for the compared car, four numbers of a test run"""
    ROWS = [("speed", "Speed"), ("acceleration", "Acceleration"), ("asphalt", "On asphalt"), ("offroad", "Off road"), ("strength", "Strength")]
    def __init__(self): super().__init__(); self.title = self.sub = ""; self.r = self.other = self.p = None; self.message = ""; self.setMinimumSize(300, 380); self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
    def show_numbers(self, title, sub, rating, perf, other=None):
        self.title, self.sub, self.r, self.p, self.other, self.message = title, sub, rating, perf, other, ""
        self.setAccessibleDescription("; ".join(f"{n} {rating[k]:.1f}" for k, n in self.ROWS)); self.update()
    def say(self, text): self.message, self.r = text, None; self.update()
    def paintEvent(self, _):
        q = QPainter(self); q.setRenderHint(QPainter.Antialiasing)
        w = min(self.width()-24, 620); h = min(self.height()-16, 600); x0 = (self.width()-w)/2; y0 = max(8, (self.height()-h)/2); k = min(1.25, max(.72, min(w/520, h/520)))
        def font(px, bold=False):
            f = QFont(self.font()); f.setPixelSize(max(10, round(px*k))); f.setBold(bold); q.setFont(f); return QFontMetrics(f)
        def text(x, y, wd, s, color=TEXT, how=Qt.AlignLeft, px=13, bold=False):
            m = font(px, bold); q.setPen(QColor(color)); q.drawText(QRectF(x, y, wd, m.height()), how | Qt.AlignVCenter, m.elidedText(s, Qt.ElideRight, int(wd))); return m.height()
        q.setPen(QColor(LINE)); q.setBrush(QColor(PANEL)); q.drawRoundedRect(QRectF(x0, y0, w, h), 3, 3)
        if self.message or not self.r:
            font(14); q.setPen(QColor(DIM)); q.drawText(QRectF(x0+20, y0+20, w-40, h-40), Qt.AlignCenter | Qt.TextWordWrap, self.message or "Choose a car."); return
        pad = 22*k; x = x0+pad; inw = w-2*pad; q.setPen(Qt.NoPen); q.setBrush(QColor("#9da09c")); q.drawRoundedRect(QRectF(x0, y0+pad, 5, 40*k), 2, 2)
        y = y0+pad-3*k; y += text(x, y, inw, self.title, TEXT, px=24, bold=True); y += text(x, y, inw, self.sub, DIM, px=12)
        foot = 118*k; step = max(30*k, (y0+h-foot-y-8*k)/len(self.ROWS)); y += 8*k
        for key, name in self.ROWS:
            value = self.r[key]; th = text(x, y, inw-70*k, name, TEXT, px=14, bold=True); text(x+inw-70*k, y, 70*k, f"{value:.1f}", TEXT, Qt.AlignRight, 16, True)
            by = y+th+5*k; bh = 9*k; gap = 3; seg = (inw-9*gap)/10
            for n in range(10):
                sx = x+n*(seg+gap); q.setPen(Qt.NoPen); q.setBrush(QColor("#3c3e3d")); q.drawRoundedRect(QRectF(sx, by, seg, bh), 2, 2); part = max(0., min(1., value-n))
                if part > 0: q.setBrush(QColor("#9da09c")); q.drawRoundedRect(QRectF(sx, by, seg*part, bh), 2, 2)
            if self.other:
                o = self.other[key]; n = min(9, int(o)); mx = x+n*(seg+gap)+seg*(o-n); q.setBrush(QColor("#ffffff")); q.drawPolygon(QPolygonF([QPointF(mx-5, by-6*k), QPointF(mx+5, by-6*k), QPointF(mx, by)])); q.drawRect(QRectF(mx-1, by, 2, bh+3*k))
            y += step
        y = y0+h-foot+6*k; q.setPen(QColor(LINE)); q.drawLine(QPointF(x, y), QPointF(x+inw, y)); y += 9*k
        p = self.p; numbers = [("Top speed", f"{p['top']:.0f} km/h"), ("0 to 100 km/h", f"{p['t100']:.1f} s" if p["t100"] else "not reached"), ("400 m", f"{p['t400']:.1f} s" if p["t400"] else "not reached"), ("Cornering", f"{p['lat_g']:.2f} g")]
        for i, (n, v) in enumerate(numbers):
            cx = x+i*inw/4; text(cx, y, inw/4-4, n, DIM, px=11); text(cx, y+16*k, inw/4-4, v, TEXT, px=17, bold=True)
        font(11); q.setPen(QColor(DIM)); q.drawText(QRectF(x, y+44*k, inw, y0+h-y-44*k-4), Qt.TextWordWrap | Qt.AlignLeft | Qt.AlignTop, "An estimate of this launcher, not the card of the game's shop. The top speed is the number the game drives.")


class Handling(ToolPage):
    ID = "handling"; TITLE = "Handling"; ICON = "handling"; HINT = "How this car drives. Only your car changes, never a car of the game."
    WORDS = ("speed", "engine", "brakes", "steering", "grip", "suspension", "gears", "weight", "torque", "drive", "tuning")
    ORDER = 40

    def __init__(self, win):
        super().__init__(win); self.base = None; self.slides = {}; self.group = "engine"; self.quiet = False
        v = QVBoxLayout(self); v.setContentsMargins(0, 0, 0, 0); v.setSpacing(8)
        self.tabs = Choices(GROUPS, 2); self.tabs.choose(self.group); self.tabs.picked.connect(self.show_group); v.addWidget(self.tabs)
        self.from_ = label("", "dim"); v.addWidget(self.from_)
        self.bstart = button("Start from a GTA 6 car", self.pick, tip_="Takes the engine, gears, brakes, grip and suspension of a car of the game."); self.breset = button("Back to the start", self.reset, tip_="Takes every change of this page back."); v.addLayout(row(self.bstart, self.breset))
        self.holder = QVBoxLayout(); v.addLayout(self.holder); self.shown_box = None; v.addStretch()
        # the rating card, shown instead of the 3D view
        self.board = QWidget(); self.board.setObjectName("page"); b = QVBoxLayout(self.board); b.setContentsMargins(12, 12, 12, 12); b.setSpacing(8); self.card = Card(); b.addWidget(self.card, 1)
        self.compare = QComboBox(); self.compare.setAccessibleName("Compare with a car of the game"); self.compare.setMaxVisibleItems(16); self.compare.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon); self.compare.setMinimumContentsLength(18)
        self.compare.currentIndexChanged.connect(self.compared); b.addLayout(row(None, label("White mark:", "dim", False), self.compare, None))

    def stage(self): return self.board

    # ---- what stands there ----
    def show_car(self):
        doc = self.win.doc; self.base = None; why = ""
        if doc is None: why = "This car can't be changed here."
        elif not H.catalog(): why = H.NOT_READ
        else: self.base = H.base(H.source(self.win.car, doc))
        for w in (self.tabs, self.bstart, self.breset, self.compare): w.setEnabled(self.base is not None)
        if self.base is None: self.from_.setText(why or H.NOT_READ); self.card.say(why or H.NOT_READ); self.place(None); return
        if self.compare.count() == 0:
            self.quiet = True; self.compare.addItem("The car it starts from", ""); [self.compare.addItem(n, m) for m, n in H.choices()]; i = self.compare.findData(memory().get("handling-compare", "")); self.compare.setCurrentIndex(max(0, i)); self.quiet = False
        self.build_group()

    def place(self, box):
        """the sliders of one group in the column; None = nothing"""
        if self.shown_box is not None: self.holder.removeWidget(self.shown_box); self.shown_box.hide(); self.shown_box.deleteLater()
        self.shown_box = box
        if box is not None: self.holder.addWidget(box)
        else: self.slides = {}

    def now(self):
        return H.values(self.win.car, self.win.doc)

    def show_group(self, g):
        self.group = g; self.tabs.choose(g)
        if self.base is not None: self.build_group()

    def build_group(self):
        box, b = inner(10); b.setContentsMargins(0, 4, 4, 8); self.slides = {}; values = self.now()
        if self.group == "gears": self.gear_rows(b, values)
        else:
            for key, name, unit, factor, low, high, step, decimals, proven, what in FIELDS[self.group]:
                if key not in self.base: continue        # this game car has no such part
                start = self.base[key]*factor; here = values.get(key, self.base[key])*factor
                low_, high_ = min(low, start, here), max(high, start, here)      # a game car's own number always fits
                s = Slide(name, round(low_/step), round(high_/step), unit, step, round(start/step), decimals, " ".join(t for t in (what, "" if proven else UNPROVEN) if t), big=False); s.show_exact(here)
                self.connect_slide(s, key, factor); b.addWidget(s); self.slides[key] = s
                if not proven: b.addWidget(label("effect not proven", "small"))
        self.place(box); self.source_text(); self.draw_card()

    def connect_slide(self, s, key, factor):
        def shown(x, typed=False):
            start = self.base[key]*factor
            same = abs(x-start) < 1e-9 if typed else s.slider.value() == round(s.start)      # on the start mark: exactly the game car's number
            if same and not typed: s._field(start)
            self.put(key, None if same else round(x/factor, 6))
        s.slider.valueChanged.connect(lambda _: shown(s.box.value() if s.slider.value() == round(s.start) else s.shown(s.slider.value())))
        s.exact.connect(lambda x: shown(x, True))

    def gear_rows(self, b, values):
        gears = values.get("gears")
        if not gears: b.addWidget(label("This game car has no gear list.", "dim")); return
        start = self.base["gears"]; b.addWidget(label("Gear ratios. Large: more pull, less speed in that gear. The last gear ends at the top speed.", "dim"))
        self.bfewer = button("One gear fewer", lambda: self.gear_count(-1)); self.bmore = button("One gear more", lambda: self.gear_count(1)); self.bfewer.setEnabled(len(gears) > 1); self.bmore.setEnabled(len(gears) < 10); b.addLayout(row(self.bfewer, self.bmore))
        names = ["1st", "2nd", "3rd"]+[f"{n}th" for n in range(4, 11)]
        for i, ratio in enumerate(gears):
            first = start[i] if i < len(start) else start[-1]
            s = Slide(f"{names[i]} gear", round(min(.4, ratio, first)/.01), round(max(6, ratio, first)/.01), "", .01, round(first/.01), 2, "", big=False); s.show_exact(ratio); b.addWidget(s); self.slides[f"gear{i}"] = s
            s.slider.valueChanged.connect(lambda x, i=i, s=s: self.set_gear(i, self.base["gears"][i] if i < len(self.base["gears"]) and x == round(s.start) else x*.01)); s.exact.connect(lambda x, i=i: self.set_gear(i, x))
        first = self.base["reverse"]; s = Slide("Reverse gear", 50, 800, "", .01, round(first/.01), 2, "", big=False); s.show_exact(values["reverse"]); b.addWidget(s); self.slides["reverse"] = s
        s.slider.valueChanged.connect(lambda x, s=s: self.put("reverse", None if x == round(s.start) else round(x*.01, 4))); s.exact.connect(lambda x: self.put("reverse", round(x, 4)))

    def source_text(self):
        m = H.source(self.win.car, self.win.doc); h = (self.win.doc or {}).get("handling") or {}; n = len(h.get("values") or {})+bool(h.get("gears"))
        self.from_.setText(f"Starts from the {H.name_of(m)}. "+(f"{n} of its numbers changed by you." if n else "Nothing changed yet.")); self.breset.setEnabled(bool(h))

    # ---- changes ----
    def saved(self, change, key):
        """change(dict doc["handling"]); empty parts are taken away, so that a car without changes is as before"""
        doc = self.win.doc; h = json_copy(doc.get("handling") or {}); change(h)
        if not h.get("values"): h.pop("values", None)
        if h == (doc.get("handling") or {}): return
        if h: doc["handling"] = h
        else: doc.pop("handling", None)
        self.win.touched("handling-"+key); self.source_text(); self.draw_card()

    def put(self, key, value):
        def change(h):
            v = h.setdefault("values", {})
            if value is None: v.pop(key, None)
            else: low, high = H.FIELDS[key][3:5] if key in H.FIELDS else (.5, 8); v[key] = min(high, max(low, value))
        self.saved(change, key)

    def set_gears(self, gears):
        def change(h):
            if gears == self.base["gears"]: h.pop("gears", None)
            else: h["gears"] = gears
        self.saved(change, "gears")

    def set_gear(self, i, ratio):
        gears = list(self.now()["gears"])
        if i < len(gears): gears[i] = round(min(8., max(.2, ratio)), 4); self.set_gears(gears)

    def gear_count(self, by):
        gears = list(self.now()["gears"]); start = self.base["gears"]
        if by < 0 and len(gears) > 1: gears.pop()
        elif by > 0 and len(gears) < 10: gears.append(start[len(gears)] if len(gears) < len(start) else round(max(.2, gears[-1]*.85), 3))
        self.set_gears(gears); self.build_group()

    def pick(self):
        w = PickStart(self.win, H.source(self.win.car, self.win.doc))
        if w.exec() and w.value: self.start_from(w.value)

    def start_from(self, model):
        def change(h):
            h.clear()
            if model != H.usual(self.win.car, self.win.doc): h["from"] = model
        self.saved(change, "from"); self.show_car(); self.win.hint(f"Now it starts from the {H.name_of(model)}. It is in the game after the next build.")

    def reset(self):
        self.saved(lambda h: h.clear(), "reset"); self.show_car(); self.win.hint("Back to the start. Undo brings your changes back.")

    # ---- the card ----
    def compared(self, _):
        if self.quiet: return
        remember("handling-compare", self.compare.currentData()); self.draw_card()

    def draw_card(self):
        if self.base is None: return
        v = self.now(); p = H.performance(v); d = self.win.doc
        other = H.base(self.compare.currentData()) if self.compare.currentData() else self.base
        title = " ".join(t for t in (d.get("maker", ""), d.get("name", "")) if t and t != "Car") or "Your car"
        front = v.get("drive_front", 0); drive = "rear wheel drive" if front <= .02 else "front wheel drive" if front >= .98 else "all wheel drive"
        self.card.show_numbers(title, f"{v['mass']:.0f} kg  ·  {v['torque']:.0f} Nm  ·  {len(v.get('gears') or [])} gears  ·  {drive}", H.rating(v, p), p, H.rating(other) if other else None)


def json_copy(x): return json.loads(json.dumps(x))
