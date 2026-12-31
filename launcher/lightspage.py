"""lightspage.py: the page "Lights": every lamp of the car, which pieces are which lamp, how they look, and a try-out at night.

Which pieces: doc["select"][lamp] = {"auto": False, "parts": [...]}, the same choice as on the page "Parts" (the build takes it). Looks: doc["look"] (startlook.py writes it into the game)
and doc["lights"] (lightsdata.py). Everything else here is only the picture. Nothing for a build stands in this file."""
import numpy as np
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QComboBox, QListWidget, QListWidgetItem, QPushButton
import beam, colors, edits, kinds, lightsdata, steps
from audiopage import card, page_box
from pick import LIGHTS
from toolpages import ToolPage
from ui import GOOD, MISSING, UNSURE, Latest, Slide, button, inner, label, row

LAMPS = [("Front", ("low_beam_left", "low_beam_right", "daytime_left", "daytime_right", "indicator_front_left", "indicator_front_right", "light_front")),
         ("Rear", ("tail_left", "tail_right", "brake_left", "brake_right", "brake_middle", "reverse_left", "reverse_right", "indicator_rear_left", "indicator_rear_right", "plate_light", "light_rear")),
         ("Glass over the lamps", ("glass_front", "glass_rear"))]
ALL = [r for _, rs in LAMPS for r in rs]
FRONT = ("low_beam_left", "low_beam_right", "daytime_left", "daytime_right", "light_front")
TAIL = ("tail_left", "tail_right", "light_rear")
BRAKE = ("brake_left", "brake_right", "brake_middle")
BACK = ("reverse_left", "reverse_right")
SHOW = [("all", "All on"), ("brake", "Braking"), ("back", "Reversing"), ("left", "Turn left"), ("right", "Turn right"), ("one", "Only the chosen lamp")]
CHOSEN = (.1, .95, 1.)
AMBER, DIM_RED, RED, WHITE, PLATE = (.5, .24, 0.), (.33, 0., 0.), (.55, .01, .01), (1., 1., 1.), (.85, .9, 1.)      # colored ones below full: the view adds white on top, full red would look pink


class Lights(ToolPage):
    ID = "lights"; TITLE = "Lights"; ICON = "lights"; HINT = "Which piece is which lamp, and how the lamps look."
    WORDS = ("lamps", "headlights", "tail light", "brake", "indicator", "turn signal", "laser", "night", "color")
    ORDER = 61

    def __init__(self, win):
        super().__init__(win); v = page_box(self); self.quiet = False; self.found, self.of, self.role, self.picking, self.was_night, self.inside = {}, None, None, False, False, False; self.job = Latest(); self.failed = False
        self.blink = QTimer(self, interval=420); self.blink.timeout.connect(self.tick); self.lit = True

        f, c = card("Lamps of this car"); self.list = QListWidget(); self.list.setObjectName("box"); self.list.setMinimumHeight(250); self.list.setMaximumHeight(300); self.list.setAccessibleName("Lamps"); self.list.currentItemChanged.connect(self.choose); c.addWidget(self.list)
        self.say = label("Choose a lamp, or click it on the car.", "dim"); c.addWidget(self.say)
        self.bauto = QPushButton("Auto"); self.bman = QPushButton("Choose on the car")
        for b in (self.bauto, self.bman): b.setObjectName("seg"); b.setCheckable(True); b.setCursor(Qt.PointingHandCursor)
        self.bauto.clicked.connect(lambda *_: self.set_auto(True)); self.bman.clicked.connect(lambda *_: self.set_auto(False)); c.addLayout(row(self.bauto, self.bman))
        self.tools, t = inner(6); self.how = QComboBox(); self.how.setAccessibleName("What one click takes")
        for n, m in (("A click takes the whole piece", "piece"), ("A click takes all of one material", "material"), ("Drag a frame", "box"), ("Paint with a brush", "brush")): self.how.addItem(n, m)
        self.how.currentIndexChanged.connect(lambda *_: self.tool()); t.addWidget(self.how); t.addWidget(label("Shift adds, Alt takes away. The right mouse button turns the car.", "small")); c.addWidget(self.tools)
        self.every = QPushButton("Show all lamps in color"); self.every.setObjectName("pick"); self.every.setCheckable(True); self.every.setCursor(Qt.PointingHandCursor); self.every.toggled.connect(lambda *_: self.paint()); c.addWidget(self.every); v.addWidget(f)

        f, c = card("Try them at night"); self.night = QPushButton("Night view"); self.night.setObjectName("pick"); self.night.setCheckable(True); self.night.setCursor(Qt.PointingHandCursor); self.night.clicked.connect(lambda *_: self.set_night(self.night.isChecked())); c.addWidget(self.night)
        self.show_ = QComboBox(); self.show_.setAccessibleName("What shines")
        for k, n in SHOW: self.show_.addItem(n, k)
        self.show_.currentIndexChanged.connect(lambda *_: (self.set_night(True), self.shine())); c.addWidget(self.show_)
        self.blinks = QPushButton("Blink"); self.blinks.setObjectName("pick"); self.blinks.setCheckable(True); self.blinks.setCursor(Qt.PointingHandCursor); self.blinks.toggled.connect(lambda *_: self.shine()); c.addWidget(self.blinks)
        c.addWidget(label("A car without turn signals of its own blinks with its daytime and brake lamps in the game.", "small")); v.addWidget(f)

        f, c = card("Headlights"); c.addWidget(label("Color of the light", "", False)); self.color = QComboBox(); self.color.setAccessibleName("Color of the headlights"); self.color.setMaxVisibleItems(14)
        for i, n in enumerate(LIGHTS): self.color.addItem(n) if not i else self.color.addItem(colors.dot("#"+colors.LIGHT[i]), n)
        self.color.currentIndexChanged.connect(lambda x: self.look("front", x)); c.addWidget(self.color)
        self.bright = Slide("Brightness", lightsdata.LOW//10, lightsdata.HIGH//10, " %", 10, 10, big=False, tip_="Front lamps and their beam. 100 % is as the car comes."); self.bright.slider.valueChanged.connect(lambda x: self.glow(x*10)); c.addWidget(self.bright)
        self.one = QComboBox(); self.one.addItems(["Both headlights on", "Left headlight off", "Right headlight off"]); self.one.setAccessibleName("One headlight off"); self.one.currentIndexChanged.connect(lambda x: self.look("one", x)); c.addWidget(self.one)
        self.ftint = Slide("Dark front lamps", 0, 9, " %", 10, 0, big=False); self.ftint.slider.valueChanged.connect(lambda x: self.look("front_tint", x)); c.addWidget(self.ftint)
        self.rtint = Slide("Dark rear lamps", 0, 9, " %", 10, 0, big=False); self.rtint.slider.valueChanged.connect(lambda x: self.look("tail", x)); c.addWidget(self.rtint); v.addWidget(f)

        f, c = card("Laser eye"); self.side = QComboBox(); self.side.addItems(["No laser", "Left headlight", "Right headlight", "Both headlights"]); self.side.setAccessibleName("Laser eye"); self.side.setToolTip("A beam of light out of the lamp. It shines while the high beam is on."); self.side.currentIndexChanged.connect(lambda x: self.look("laser", x)); c.addWidget(self.side)
        self.more, m = inner(7); self.lcolor = QComboBox(); self.lcolor.setAccessibleName("Color of the beam"); self.lcolor.setMaxVisibleItems(14); self.lcolor.addItem("Same as the headlights")
        for i, n in enumerate(LIGHTS[1:], 1): self.lcolor.addItem(colors.dot("#"+colors.LIGHT[i]), n)
        self.lcolor.currentIndexChanged.connect(lambda x: self.look("laser_color", x)); m.addWidget(self.lcolor); self.clear = Slide("Transparency", 0, 9, " %", 10, 5, big=False); self.clear.slider.setValue(5); self.clear.slider.valueChanged.connect(lambda x: self.look("laser_clear", x+1)); m.addWidget(self.clear); self.beam = beam.Beam(); m.addWidget(self.beam); c.addWidget(self.more); v.addWidget(f)
        v.addWidget(label("Color, tint and laser are how the car starts; the mod shop can change them. Brightness and your choice of pieces are in the game after the next build.", "small")); v.addStretch()
        self.win.view.selection_changed.connect(self.selected) if hasattr(self.win.view, "selection_changed") else None

    # -- which pieces are which lamp
    def can_pick(self): d = self.win.doc; return bool(d and not d.get("hand") and self.win.car and (self.win.car/"vehicle.glb").is_file())
    def hand_choice(self, role):
        s = ((self.win.doc or {}).get("select") or {}).get(role); return s if s and not s.get("auto", True) else None
    def parts(self, role):
        s = self.hand_choice(role)
        return kinds.as_parts(s.get("parts") or []) if s else kinds.as_parts(self.found.get(role) or {})
    def numbers(self, role):
        sc = self.win.view.scene
        return sc.numbers([(p["node"], p["mat"], None if p.get("tris") is None else np.concatenate([np.arange(a, b+1) for a, b in p["tris"]] or [np.zeros(0, int)])) for p in self.parts(role)])
    def search(self):
        if not self.can_pick(): self.found, self.of = {}, None; return self.fill()
        car, doc = self.win.car, dict(self.win.doc, select={}); self.failed = False; self.of = car
        def work():
            try: return car, steps.find_parts(car, doc)
            except Exception:
                import traceback; traceback.print_exc(); return car, None
        def done(r):
            if not r or r[0] != self.win.car: return
            self.failed = r[1] is None; self.found = {k: x for k, x in (r[1] or {}).items() if k in ALL}; self.fill(); self.paint(); self.shine()
        self.job.ask(work, done)
    def state(self, role):
        if not self.can_pick(): return "built in", MISSING
        if self.hand_choice(role): return ("chosen by you", GOOD) if self.parts(role) else ("none, your choice", MISSING)
        x = self.found.get(role)
        if x: return ("found", GOOD) if x.get("sure", 1) >= .75 else ("please check", UNSURE)
        return ("looking…" if self.job.busy() else "search failed" if self.failed else "not found"), MISSING
    def fill(self):
        was, self.quiet = self.quiet, True; at = self.list.verticalScrollBar().value(); self.list.clear()
        for head, roles in LAMPS:
            h = QListWidgetItem(head); h.setFlags(Qt.NoItemFlags); h.setForeground(QColor("#a4a6ad")); self.list.addItem(h)
            for r in roles:
                text, tone = self.state(r); i = QListWidgetItem(f"{kinds.NAMES[r]}   ·   {text}"); i.setData(Qt.UserRole, r); i.setForeground(QColor("#e8e6e1" if tone != MISSING else "#8b8e96")); i.setIcon(colors.dot(QColor.fromRgbF(*kinds.COLOR[r]) if tone != MISSING else "#44474f", 12)); self.list.addItem(i)
                if r == self.role: self.list.setCurrentItem(i)
        self.list.verticalScrollBar().setValue(at); self.quiet = was; self.buttons()
    def buttons(self):
        r, can = self.role, self.can_pick(); manual = bool(r and self.hand_choice(r))
        for b in (self.bauto, self.bman): b.setEnabled(bool(r and can))
        self.bauto.setChecked(bool(r and can) and not manual); self.bman.setChecked(manual); self.tools.setVisible(manual and can)
        self.say.setText("This ready-made car has its lamps built in: which piece is which can't be changed." if self.win.doc and not can else f"{kinds.NAMES[r]}: {self.state(r)[0]}." if r else "Choose a lamp, or click it on the car.")
    def choose(self, item, _=None):
        if self.quiet or not item or not item.data(Qt.UserRole): return
        self.role = item.data(Qt.UserRole); self.buttons(); self.tool(); self.paint(); self.shine()
        note = (self.found.get(self.role) or {}).get("note")
        if note and not self.hand_choice(self.role): self.say.setText(note)
    def set_auto(self, auto):
        r = self.role
        if not r or not self.can_pick(): return
        d = self.win.doc
        if auto == (not self.hand_choice(r)): return self.buttons()
        if auto:
            d.get("select", {}).pop(r, None)
            if not d.get("select"): d.pop("select", None)
        else: d.setdefault("select", {})[r] = {"auto": False, "parts": self.parts(r)}      # start from what was found
        self.win.touched("select-"+r); self.fill(); self.tool(); self.paint(); self.shine()
    def tool(self):
        """the selection tool of the view is on while a lamp is chosen by hand"""
        view = self.win.view; on = bool(self.role and self.can_pick() and self.hand_choice(self.role) and view.scene)
        was, self.quiet = self.quiet, True
        if on: view.set_select(self.how.currentData()); view.set_through(False); view.set_selection(self.numbers(self.role))
        elif self.picking: view.set_select(None); view.select_none()
        self.picking = on; self.quiet = was
    def selected(self):
        """the user clicked, framed or painted"""
        if self.quiet or not self.picking or not self.role or not self.hand_choice(self.role): return
        parts = []
        for n, m, t in self.win.view.selection_parts():
            p = self.win.view.scene.piece(n, m); parts.append(dict(node=n, mat=m, tris=None if len(t) == p.count else edits.ranges(np.asarray(t))))
        self.win.doc["select"][self.role] = {"auto": False, "parts": parts}; self.win.touched("select-"+self.role); self.fill(); self.paint(); self.shine()
    def clicked(self, node, material, point, keys):
        """a click beside the selection tool: which lamp is this?"""
        sc = self.win.view.scene
        if not sc: return False
        t = sc.nearest_triangle(node, material, point); p = sc.piece(node, material)
        if t is None or p is None: return True
        n = p.start+int(t); hits = sorted((len(self.numbers(r)), r) for r in ALL if np.isin(n, self.numbers(r)))
        if hits:
            r = hits[0][1]
            for i in range(self.list.count()):
                if self.list.item(i).data(Qt.UserRole) == r: self.list.setCurrentRow(i)
        else: self.say.setText("This piece is no lamp.")
        return True

    # -- the picture
    def paint(self):
        view = self.win.view
        if not view.scene: return
        marks = {}
        if not (view.night() or self.picking):
            for r in ALL if self.every.isChecked() else [self.role] if self.role else []:
                n = self.numbers(r)
                if len(n): marks["lamp "+r] = (CHOSEN if r == self.role else kinds.COLOR[r], view.scene.parts(n))      # the chosen lamp stands out also on a car of its own color
        view.set_marks(marks)
    def front_color(self):
        x = ((self.win.doc or {}).get("look") or {}).get("front", 0); return colors.unit(colors.LIGHT[min(x, len(colors.LIGHT)-1)])
    def shine(self):
        view = self.win.view; d = self.win.doc
        self.blink.stop(); self.lit = True
        if d and view.scene and view.night():
            if self.blinks.isChecked() or self.show_.currentData() in ("left", "right"): self.blink.start()
        self.draw_light()
    def tick(self): self.lit = not self.lit; self.draw_light()
    def draw_light(self):
        view = self.win.view; d = self.win.doc; sc = view.scene
        if not d or not sc or not view.night(): return view.set_lights([], (0, 0, 0, 0., 0.))
        look = d.get("look") or {}; one = look.get("one", 0); front = self.front_color(); power = lightsdata.glow(d)/100.; what = self.show_.currentData(); blinking = self.blinks.isChecked()
        dark = 1.-look.get("tail", 0)/10.; face = 1.-look.get("front_tint", 0)/10.
        def side(roles, left_off, right_off):
            n = np.concatenate([self.numbers(r) for r in roles]+[np.zeros(0, int)])
            if len(n) and (left_off or right_off): x = sc.pos[sc.tri[n]][:, :, 0].mean(1); n = n[~(((x < 0) & left_off) | ((x >= 0) & right_off))]
            return n
        out = []
        def add(roles, color, k=1., left_off=False, right_off=False):
            n = side(roles, left_off, right_off)
            if len(n): out.append((tuple(min(v*k, 1.) for v in color), sc.parts(n)))
        if what == "one":
            r = self.role
            if r and (self.lit or not blinking):
                color = front if r in FRONT else AMBER if r.startswith("indicator") else RED if r in BRAKE or r in TAIL else WHITE if r in BACK else PLATE if r == "plate_light" else kinds.COLOR[r]
                add([r], color)
            return view.set_lights(out, (*front, 0., 0.))
        on = self.lit or not blinking
        if on:
            add(FRONT, front, power*(.5+.5*face), one == 1, one == 2); add(TAIL, DIM_RED, dark); add(["plate_light"], PLATE, .7)
            if what == "brake": add(BRAKE, RED); add(TAIL, RED, dark)
            if what == "back": add(BACK, WHITE)
        if what in ("left", "right") and self.lit: add([f"indicator_front_{what}", f"indicator_rear_{what}"], AMBER)
        beam_ = min(power, 1.)*(1.-.5*look.get("front_tint", 0)/10.) if on else 0.
        view.set_lights(out, (*front, 0. if one == 1 else beam_, 0. if one == 2 else beam_))
    def set_night(self, on):
        self.night.setChecked(on)
        if self.win.view.night() != on: self.win.set_night(on) if hasattr(self.win, "set_night") else self.win.view.set_night(on)
        self.paint(); self.shine()

    # -- how they look
    def look(self, key, x):
        if self.quiet or not self.win.doc: return
        self.win.doc.setdefault("look", {})[key] = x; self.win.touched("look-"+key); self.laser_look(); self.shine()
    def glow(self, percent):
        d = self.win.doc
        if self.quiet or not d: return
        if percent == 100: d.pop("lights", None)
        else: d["lights"] = {"glow": percent}
        self.win.touched("lights"); self.shine()
    def laser_look(self):
        x = (self.win.doc or {}).get("look") or {}; n = x.get("laser_color", 0) or x.get("front", 0); self.beam.show_it(colors.unit(colors.LIGHT[min(n, len(colors.LIGHT)-1)]), min(max((x.get("laser_clear", 0) or 6)-1, 0), 9)); self.more.setVisible(bool(x.get("laser", 0)))
    def read(self):
        x = (self.win.doc or {}).get("look") or {}; was, self.quiet = self.quiet, True
        self.color.setCurrentIndex(x.get("front", 0)); self.one.setCurrentIndex(x.get("one", 0)); self.ftint.slider.setValue(x.get("front_tint", 0)); self.rtint.slider.setValue(x.get("tail", 0)); self.side.setCurrentIndex(x.get("laser", 0)); self.lcolor.setCurrentIndex(x.get("laser_color", 0)); self.clear.slider.setValue((x.get("laser_clear", 0) or 6)-1); self.bright.slider.setValue(lightsdata.glow(self.win.doc)//10); self.quiet = was; self.laser_look()
        for w in (self.color, self.one, self.ftint, self.rtint, self.side, self.more, self.bright, self.night, self.show_, self.blinks, self.every, self.list): w.setEnabled(bool(self.win.doc))

    def show_car(self):
        if self.of != self.win.car: self.found, self.role = {}, None
        self.read(); self.fill()
        if self.isVisible(): self.search(); self.tool(); self.paint(); self.shine()
    def enter(self):
        if not self.inside: self.was_night, self.inside = self.win.view.night(), True      # also called again when the car has loaded
        self.night.setChecked(self.win.view.night()); self.search(); self.fill(); self.tool(); self.paint(); self.shine()
    def leave(self):
        self.blink.stop(); view = self.win.view; self.inside = False
        if self.picking: view.set_select(None); view.select_none(); self.picking = False
        view.set_marks({}); view.set_lights([])
        if hasattr(self.win, "set_night"): self.win.set_night(self.was_night)      # also puts the usual lamps back
        else: view.set_night(self.was_night)
