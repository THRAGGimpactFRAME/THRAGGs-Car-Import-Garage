"""cockpitpage.py: the page "Cockpit": driver and passenger drawn in their seats, the steering wheel, and the view from the driver's seat. What is chosen: doc["cockpit"] (cockpitdata.py takes
it into the game). The size and pose of a person, and how far the game lowers a seat point, are the measured ones of tools/scripts/seatfit.py. Nothing for a build stands in this file."""
import json, math, sys
from pathlib import Path
import numpy as np
from PySide6.QtWidgets import QPushButton
import carparts, cockpitdata, steps
from audiopage import card, page_box
from toolpages import ToolPage
from ui import Choices, Latest, Slide, button, label, row

COLORS = {"left": (.35, .8, 1.), "right": (.55, .9, .5), "wheel": (1., .72, .2)}
SEAT_WORDS = (("forward", "Forward (+) / back (−)", 1), ("up", "Up (+) / down (−)", 2), ("side", "Right (+) / left (−)", 0))

def people():
    """seatfit.py's measured person. It puts the live launcher on the search path when it is read: that is taken back here"""
    if not hasattr(people, "m"):
        keep = list(sys.path); sys.path.append(str(steps.ROOT/"tools/scripts"))
        try: import seatfit; people.m = seatfit
        finally: sys.path[:] = keep
    return people.m

def capsule(a, b, r, n=12):
    """the lines of a capsule from a to b: rings at both ends, four lines along it and two round caps"""
    d = b-a; l = np.linalg.norm(d); d = d/l if l > 1e-6 else np.array([0, 0, 1.]); u = np.cross(d, [1., 0, 0] if abs(d[0]) < .9 else [0, 1., 0]); u /= np.linalg.norm(u); v = np.cross(d, u); t = np.linspace(0, 2*np.pi, n+1); seg = []
    for p in (a, b): ring = p+r*(np.cos(t)[:, None]*u+np.sin(t)[:, None]*v); seg.append(np.stack([ring[:-1], ring[1:]], 1))
    for s in (u, -u, v, -v):
        seg.append(np.array([[a+r*s, b+r*s]])); q = np.linspace(0, np.pi/2, 5)
        for p, out in ((a, -d), (b, d)): arc = p+r*(np.cos(q)[:, None]*s+np.sin(q)[:, None]*out); seg.append(np.stack([arc[:-1], arc[1:]], 1))
    return np.concatenate(seg)


class Cockpit(ToolPage):
    ID = "cockpit"; TITLE = "Cockpit"; ICON = "cockpit"; HINT = "Where people sit, where the wheel is, and the view from the driver's seat."
    WORDS = ("seat", "driver", "passenger", "steering wheel", "camera", "inside", "clipping", "sinks")
    ORDER = 62

    def __init__(self, win):
        super().__init__(win); v = page_box(self); self.quiet = False; self.place = None; self.of = None; self.job = Latest(); self.failed = False; self.who = "left"
        self.say = label("", "warn"); v.addWidget(self.say); self.say.hide()

        f, c = card("Seats"); self.whose = Choices([("left", "Driver"), ("right", "Passenger")]); self.whose.picked.connect(self.pick_seat); c.addWidget(self.whose); self.seat = {}
        for k, n, i in SEAT_WORDS:
            most = cockpitdata.MOST["left"][i]; s = Slide(n, -most, most, " cm", 1, 0, big=False); s.slider.valueChanged.connect(lambda x, i=i: self.put(self.who, i, x)); c.addWidget(s); self.seat[i] = s
        self.room = label("", "small"); c.addWidget(self.room); v.addWidget(f)

        f, c = card("Steering wheel"); self.wheel = {}
        for k, n, i in SEAT_WORDS:
            most = cockpitdata.MOST["wheel"][i]; s = Slide(n, -most, most, " cm", 1, 0, big=False); s.slider.valueChanged.connect(lambda x, i=i: self.put("wheel", i, x)); c.addWidget(s); self.wheel[i] = s
        c.addWidget(label("The point the wheel turns around and the hands reach for. It is found at the middle of the car's own wheel: change it only when the hands miss.", "small")); v.addWidget(f)

        f, c = card("How they sit"); self.sit = Choices([("auto", "As the build decides"), ("suv", "Upright, as in an SUV"), ("classic", "Laid back, as in a sports car")], cols=1); self.sit.picked.connect(self.set_sit); c.addWidget(self.sit); v.addWidget(f)

        f, c = card("In the picture"); self.draw_them = QPushButton("Show people and wheel"); self.through = QPushButton("See through the car")
        for b in (self.draw_them, self.through): b.setObjectName("pick"); b.setCheckable(True); b.setChecked(True); b.setCursor(self.cursor()); b.toggled.connect(lambda *_: self.draw()); c.addWidget(b)
        self.binside = button("View from the driver's seat", self.inside, "main", "Look out of the car from where the driver's eyes are."); self.boutside = button("Look from outside", lambda: self.win.view.look("three")); c.addWidget(self.binside); c.addWidget(self.boutside); v.addWidget(f)
        v.addWidget(button("Back to what the build does", self.reset, tip_="Takes every change of this page away."))
        v.addWidget(label("Changes are in the game after the next build. The figure is a simple one with the size of the game's people; the car's own seats stay where the model has them.", "small")); v.addStretch()

    # -- the car's data
    def config(self):
        try: return json.loads((self.win.car/"body.vehicle").read_text(encoding="utf-8-sig"))["config"]
        except (OSError, ValueError, KeyError, TypeError): return {}
    def ready(self): return bool(self.win.doc and self.win.car and (self.win.car/"body.glb").is_file() and self.config().get("seat_preview"))
    def ask(self):
        """where the finished car stands (read once per car and build)"""
        if not self.ready(): self.place, self.of = None, None; return self.show_state()
        car = self.win.car; s = (car/"body.glb").stat(); mark = (car, s.st_mtime_ns, s.st_size)
        if mark == self.of and self.place: return self.show_state()
        self.place, self.of, self.failed = None, mark, False
        def work():
            try:
                text = steps.run(Path(cockpitdata.__file__).resolve(), car, "places", need=False)
                return mark, json.loads(next(l for l in text.splitlines() if l.startswith("@places "))[8:])
            except (StopIteration, ValueError, OSError): return mark, None
        def done(r):
            if not r or r[0] != self.of: return
            self.failed = r[1] is None; self.place = cockpitdata.Place(r[1]["T"], r[1]["joints"]) if r[1] else None; self.show_state(); self.draw()
        self.job.ask(work, done); self.show_state()

    def now(self, side, off):
        """the live seat point (game axes) as the build would give it with these choices, and True when the game's limit cut the move short"""
        cfg = self.config(); seat = (cfg.get("seat_preview") or {}).get(side)
        if not seat or not self.place: return None, False
        auto = cockpitdata.auto_of(cfg, side, seat["position"]); p, cut = self.place.moved(auto, off.get(side, (0, 0, 0)), cockpitdata.SEATS[side]); return p+cockpitdata.LIVE, cut
    def wheel_now(self, off):
        cfg = self.config(); target = cfg.get("steering_target"); base = cockpitdata.auto_of(cfg, "wheel", target)
        start = base if base is not None else self.place.source(self.place.joints["wheel"]); return self.place.moved(start, off.get("wheel", (0, 0, 0)), "wheel")
    def kind(self):
        cfg = self.config(); return cockpitdata.sitting(self.win.doc) or cockpitdata.auto_of(cfg, "seating", cfg.get("seating") or "classic")

    # -- what stands on the page
    def show_state(self):
        doc = self.win.doc; ready = self.ready(); off = cockpitdata.offsets(doc)
        text = "" if ready and self.place else "No car." if not doc else "Build the car once: then its seats can be seen and moved here." if not ready else "The seats could not be read. Build the car again." if self.failed else "Reading the seats…"
        self.say.setText(text); self.say.setVisible(bool(text))
        was, self.quiet = self.quiet, True
        for i, s in self.seat.items(): s.slider.setValue(off.get(self.who, (0, 0, 0))[i])
        for i, s in self.wheel.items(): s.slider.setValue(off.get("wheel", (0, 0, 0))[i])
        self.whose.choose(self.who); self.sit.choose(cockpitdata.sitting(doc) or "auto"); self.quiet = was
        for w in (self.whose, *self.seat.values(), *self.wheel.values(), self.sit, self.draw_them, self.through, self.binside): w.setEnabled(ready and bool(self.place))
        self.measure()
    def measure(self):
        """what the numbers say: room above the head, and a move that the game cuts short"""
        self.room.setText("")
        if not self.ready() or not self.place: return
        off = cockpitdata.offsets(self.win.doc); live, cut = self.now(self.who, off)
        if live is None: return self.room.setText("No seat was found on this side: the game's own place is used.")
        cfg = self.config(); roof = cfg.get("headroom"); text = []
        if roof is not None:
            base = cockpitdata.auto_of(cfg, "headroom", roof); auto, _ = self.now(self.who, {}); S = people(); head = S.body(self.kind(), live)[1]
            left = int(round((base-(live[2]-auto[2])-head[2]-S.TOP)*100)); text.append(f"About {left} cm between hair and roof." if left >= 0 else f"The hair would be about {-left} cm in the roof.")
        if cut: text.append("The game can't move this seat any further.")
        self.room.setText(" ".join(text))

    # -- what the user does
    def pick_seat(self, side): self.who = side; self.show_state(); self.draw()
    def put(self, what, i, x):
        doc = self.win.doc
        if self.quiet or not doc: return
        d = dict(doc.get("cockpit") or {}); v = list(cockpitdata.offsets(doc).get(what, (0, 0, 0))); v[i] = int(x); d[what] = v
        if not any(v): d.pop(what)
        self.store(d, "cockpit-"+what)
    def set_sit(self, x):
        if self.quiet or not self.win.doc: return
        d = dict(self.win.doc.get("cockpit") or {})
        if x == "auto": d.pop("sit", None)
        else: d["sit"] = x
        self.store(d, "cockpit-sit")
    def reset(self):
        if self.win.doc and self.win.doc.get("cockpit"): self.store({}, "cockpit-reset")
    def store(self, d, key):
        if d: self.win.doc["cockpit"] = d
        else: self.win.doc.pop("cockpit", None)
        self.win.touched(key); self.show_state(); self.draw()

    # -- the picture
    def draw(self):
        view = self.win.view
        if not hasattr(view, "set_overlay"): return
        on = bool(view.scene and self.ready() and self.place and self.isVisible())
        if hasattr(view, "see_through"): view.see_through(on and self.through.isChecked())
        if not on or not self.draw_them.isChecked(): return view.set_overlay("cockpit")
        S = people(); off = cockpitdata.offsets(self.win.doc); kind = self.kind(); P = self.place; src = lambda pts: np.array([P.source(p) for p in pts]); wire, dots = [], []
        for side in cockpitdata.SEATS:
            live, _ = self.now(side, off)
            if live is None: continue
            capsules = S.body(kind, live)[0]; seg = np.concatenate([capsule(live+a, live+b, r) for a, b, r in capsules])
            wire.append((src(seg.reshape(-1, 3)).reshape(-1, 2, 3), COLORS[side], 1.6 if side == self.who else 1.)); dots.append((tuple(P.source(live)), COLORS[side], 5))
        cfg = self.config(); c, _ = self.wheel_now(off); n = cfg.get("steering_normal"); center = P.source(c)
        n = np.array(n if n else (0, .35, .94), float); n /= np.linalg.norm(n); u = np.cross(n, [0, 1., 0]); u /= np.linalg.norm(u); w = np.cross(n, u); t = np.linspace(0, 2*np.pi, 33); r = .18/float(P.T[0, 0] or 1.)
        ring = center+r*(np.cos(t)[:, None]*u+np.sin(t)[:, None]*w); spokes = [[center, center+r*x] for x in (u, -u, -w)]
        wire.append((np.concatenate([np.stack([ring[:-1], ring[1:]], 1), np.array(spokes)]), COLORS["wheel"], 2.)); dots.append((tuple(center), COLORS["wheel"], 4))
        view.set_overlay("cockpit", dots=dots, wire=wire)

    def eye(self):
        """the driver's eyes and a point ahead of them, in the axes of the car file"""
        live, _ = self.now("left", cockpitdata.offsets(self.win.doc))
        if live is None: return None
        head = people().body(self.kind(), live)[1]; at = self.place.source(live+head+[0, .075, .035]); at = self.under_roof(at); return at, at+np.array([0, -.10, -1.])*.5
    def under_roof(self, at, room=.15):
        """the eyes a little lower (6 cm at most) when the roof or the sun visor is right above them"""
        s = self.win.view.scene
        if not s: return at
        m = s.pos[s.tri].mean(1); d = m-at; above = d[(np.abs(d[:, 0]) < .18) & (d[:, 2] > -.34) & (d[:, 2] < .08) & (d[:, 1] > .02) & (d[:, 1] < .4), 1]
        return at-np.array([0, float(np.clip(room-np.percentile(above, 3), 0, .06)), 0]) if len(above) > 8 else at
    def inside(self):
        e = self.eye(); view = self.win.view
        if e is None or not view.scene: return self.win.hint("The driver's seat was not found in this car.")
        at, ahead = e; self.draw_them.setChecked(False); self.through.setChecked(False)
        try:
            from view3d import _Camera
            c = _Camera(); c.inside = True; d = at-ahead; dist = float(np.linalg.norm(d)); to = d/dist; c.target, c.dist, c.yaw, c.pitch, c.FOV = ahead, dist, math.degrees(math.atan2(to[0], to[2])), math.degrees(math.asin(to[1])), 66.
            view._flat_side, view._fit_view, view._fresh, view._stale = None, None, True, False; view._go(c, True)      # as look("inside") does, at the driver's eyes
        except (ImportError, AttributeError, TypeError): view.look("inside")

    def show_car(self):
        if self.win.car != (self.of or (None,))[0]: self.place, self.of = None, None
        self.show_state()
        if self.isVisible(): self.ask(); self.draw()
    def enter(self): self.ask(); self.draw()
    def leave(self):
        view = self.win.view
        if hasattr(view, "set_overlay"): view.set_overlay("cockpit")
        if hasattr(view, "see_through"): view.see_through(False)
