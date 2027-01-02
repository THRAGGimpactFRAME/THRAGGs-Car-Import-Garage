"""pick.py: the page "Parts": the kind of body, and every part of the car that one can open, switch on, see through or color. Each can be left to Auto or chosen by hand on the car.
The list comes from kinds.py. Kept in launcher.json: doc["select"][id] = {"auto": true} or {"auto": false, "parts": [{"node", "mat", "tris"}]}, doc["body"], doc["engine"], doc["look"] (see tools/notes/select.md). "What to do with it" is kept in doc["edits"], marked with "part"."""
import json, time
from PySide6.QtCore import Qt, QSize, QTimer
from PySide6.QtGui import QIcon, QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import QButtonGroup, QCheckBox, QComboBox, QGridLayout, QPushButton, QVBoxLayout, QWidget
import numpy as np
import beam, carparts, checks, colors, edits, extras, insidefix, kinds, startlook, steps
from optional import Optional
from ui import GOOD, MISSING, UNSURE, Choices, Fold, Latest, Note, PartRow, Slide, Task, button, emptied, grid, inner, label, memory, remember, row

NAMES, COLOR, OPEN = kinds.NAMES, kinds.COLOR, [k for k in kinds.LIDS if k in kinds.OF]
LIGHTS = ["Original Color", "Pure White", "Ice White", "Cool White", "Warm White", "Halogen Yellow", "Golden", "Yellow", "Amber", "Orange", "Burnt Orange", "Red", "Blood Red", "Hot Pink", "Pink", "Magenta", "Purple", "Violet", "Lavender", "Indigo", "Blue", "Royal Blue",
          "Electric Blue", "Sky Blue", "Ice Blue", "Cyan", "Turquoise", "Teal", "Mint", "Emerald", "Green", "Lime", "Acid Green"]   # the rows of the shop page "Headlight Color" (looks.inc), in that order
SURE = .75                  # from here on a part counts as found
KEPT = "Your choice is saved, but the game does not use this part yet."
INSIDE = ("color_seats", "color_dashboard", "color_trim")
# parts that can be given a look of their own ("What to do with it"): the choice is kept in doc["edits"], each entry marked with "part": <id>
ACTS = {k["id"] for k in kinds.KINDS if k["group"] == "Body kit" or k["id"] in ("mirror_left", "mirror_right", "wipers", "fuel_flap", "exhaust_left", "exhaust_right")}
DOINGS = [("normal", "As in the file"), ("paint", "Body color"), ("black", "Black"), ("color", "Other color…"), ("hide", "Take it off"), ("silver", "Silver"), ("chrome", "Chrome")]
BLACK = [12, 12, 12]
PIPES = ("exhaust_left", "exhaust_right")        # these get a color page of their own in the mod shop, so a color here is the one they start with
SHINY = {"silver": [175, 175, 175], "chrome": [222, 226, 230]}     # offered for the exhaust only; the edit keeps the game's paint as "kind" (steps.PIPES)
DONE_AS = {"paint": "body color", "black": "black", "color": "own color", "hide": "taken off", "silver": "silver", "chrome": "chrome"}
SAY_DO = {"paint": "It is in the body color.", "black": "It is black.", "color": "It has a color of its own.", "hide": "It is taken off the car.", "silver": "It is silver.", "chrome": "It is chrome."}
SAY_PIPE = {**SAY_DO, "black": "It starts black.", "color": "It starts in your color.", "silver": "It starts silver.", "chrome": "It starts chrome."}
SMOOTH = "Careful: this is a picture. With a color of its own it becomes a smooth plate."
SMOOTH_PIPE = "Careful: this is a picture. In the game it becomes a smooth plate."
GRILLES = ("color_grille", "color_mesh")
CALM = "#b6b8b4"
SLOW = 45000                # ms after which a search counts as slow: the window says so, and a new one may start


class Choice:
    """triangles of the car, by piece: {(node, material): numpy bool}"""
    def __init__(self, scene, parts=()):
        self.scene, self.on = scene, {}
        for p in parts: self.put(p["node"], p["mat"], None if p.get("tris") is None else np.concatenate([np.arange(a, b+1) for a, b in p["tris"]]) if p["tris"] else [])
    @classmethod
    def of(cls, scene, numbers):
        c = cls(scene); [c.put(n, m, t) for n, m, t in scene.parts(numbers)]; return c
    def put(self, node, mat, ids=None, on=True):
        p = self.scene.piece(node, mat)
        if p is None: return
        k = (node, mat); a = self.on.get(k)
        if a is None: a = self.on[k] = np.zeros(p.count, bool)
        if ids is None: a[:] = on
        else: i = np.asarray(ids, int); a[i[(i >= 0) & (i < len(a))]] = on
        if not a.any(): del self.on[k]
    def parts(self): return [dict(node=n, mat=m, tris=None if a.all() else edits.ranges(np.flatnonzero(a))) for (n, m), a in self.on.items()]
    def marks(self): return [(n, m, None if a.all() else np.flatnonzero(a)) for (n, m), a in self.on.items()]
    def numbers(self): return self.scene.numbers(self.marks())
    def count(self): return len(self.on), int(sum(a.sum() for a in self.on.values()))


class PickPage(QWidget):
    def __init__(self, window, box):
        super().__init__(window); self.hide(); self.w = window; self.role = None; self.found = {}; self.auto, self.hinge, self.notes = {}, {}, []; self.job = None; self.choice = None; self.quiet = False; self.shown = False; self.wait = None; self.stroke = False; self.check = True; self.alone = False
        self.asked = None; self.owner = None; self.tries = {}; self.swung = False; self.clip_say = ""; self.fitting = Latest(); self.clipping = Latest(); self.sweeping = Latest(); self.bodying = Latest(); self.picturing = Latest(); self.pictures = {}
        self.number = 0; self.undone = False; self.done = self.failed = self.slow = False; self.began = 0.; self.run = None; self.ask = []
        self.patience = QTimer(self, singleShot=True, interval=SLOW); self.patience.timeout.connect(self.too_slow); self.ticker = QTimer(self, interval=1000); self.ticker.timeout.connect(self.progress)
        self.logo_wait = QTimer(self, interval=100); self.logo_wait.timeout.connect(self.logos_done)
        v = box; self.bright = button("Auto-select everything", self.auto_all, "main", "Every part, the body type and the optional parts on Auto, plus the body color and the logos of the car. One step of Undo takes it all back."); v.addWidget(self.bright)
        self.runline = label("", "dim"); v.addWidget(self.runline); self.runline.hide(); self.again = button("Try again", self.try_again, tip_="Starts the search once more."); v.addWidget(self.again); self.again.hide()
        self.bnext = button("", self.next_unsure, key="U"); self.ball = button("They are all right", self.confirm_all, tip_="Takes all question marks away at once."); v.addLayout(row(self.bnext, self.ball)); self.bnext.hide(); self.ball.hide()
        v.addWidget(label("Where a part is wrong, choose it, press Manual and click it on the car.", "dim")); self.notebox = QVBoxLayout(); self.notebox.setSpacing(6); v.addLayout(self.notebox)
        self.bcheck = QPushButton("Show all parts in color"); self.bcheck.setObjectName("pick"); self.bcheck.setCheckable(True); self.bcheck.setChecked(True); self.bcheck.setCursor(Qt.PointingHandCursor); self.bcheck.setToolTip("Every part gets its own color on the car, so that a wrong one stands out. Hold the mouse over a part to read its name."); self.bcheck.clicked.connect(self.check_all)
        self.bopen = button("Open or close all", self.swing_all, tip_="Doors, hood, trunk and roof."); v.addLayout(row(self.bcheck, self.bopen))
        # kind of body
        self.body = Fold("Body type", "parts-body"); v.addWidget(self.body); self.bodies, self.bodysay, self.bodyfix = {}, {}, {}
        for o in kinds.OPTIONS:
            h, hv = inner(4); h.setToolTip(o.get("help", "")); hv.addWidget(label(o["name"], "", False)); c = Choices(o["choices"]); c.picked.connect(lambda x, i=o["id"]: self.set_body(i, x)); hv.addWidget(c); t = label("", "small"); hv.addWidget(t); f = button("Pick it on the car", lambda i=o["id"]: self.fix_body(i), "view"); hv.addLayout(row(f, None)); f.hide(); self.body.box.addWidget(h); self.bodies[o["id"]] = (h, c); self.bodysay[o["id"]] = t; self.bodyfix[o["id"]] = f
        self.bodyline = label("", "small"); self.body.box.addWidget(self.bodyline); self.bodyline.hide()
        self.opt = Optional(self); v.addWidget(self.opt)
        # the parts, by group
        self.group = QButtonGroup(self); self.group.setExclusive(True); self.rows, self.folds = {}, {}
        for g in kinds.GROUPS:
            items = [k for k in kinds.KINDS if k["group"] == g]
            if not items: continue
            f = self.folds[g] = Fold(g, "parts-"+g, g == "Openings"); v.addWidget(f)
            for k in items: b = PartRow(k["name"], COLOR[k["id"]]); b.clicked.connect(lambda _=0, r=k["id"]: self.pressed(r)); b.setToolTip(kinds.HELP.get(k["id"], "") if k["used"] else (kinds.HELP.get(k["id"], "")+" The game does not use it yet.").strip()); self.group.addButton(b); self.rows[k["id"]] = b; f.box.addWidget(b)
        self.unused = QCheckBox("Also show parts the game does not use yet"); self.unused.setChecked(memory().get("unused", False)); self.unused.toggled.connect(lambda on: remember("unused", on)); self.unused.toggled.connect(lambda *_: self.labels()); v.addWidget(self.unused)
        self._details(label, button, row); self.box.hide()
        self.clipper = QTimer(self, singleShot=True, interval=30); self.clipper.timeout.connect(self.clip); self.sweeper = QTimer(self, singleShot=True, interval=350); self.sweeper.timeout.connect(self.sweep)
        view = window.view; view.tris_picked.connect(self.painted); view.tris_released.connect(self.painted_end); view.engine_changed.connect(self.engine_dragged); view.engine_released.connect(lambda: self.w.touched("engine")); view.brush_changed.connect(lambda x: self.size.setValue(x)); view.hovered_at.connect(self.name_tip)
        QShortcut(QKeySequence("U"), window, activated=lambda: self.next_unsure() if self.shown and self.w.right.isVisible() and self.w.right.isEnabled() else None)

    def _details(self, label, button, row):
        """what is shown below the chosen part"""
        self.box = QWidget(); self.box.setObjectName("inner"); b = QVBoxLayout(self.box); b.setContentsMargins(12, 4, 0, 10); b.setSpacing(8); self.folds[kinds.GROUPS[0]].box.addWidget(self.box); self.say = label("", "dim"); b.addWidget(self.say); self.kept = label(KEPT, "warn"); b.addWidget(self.kept); self.fine = button("This is right", self.confirm, tip_="Takes the question mark away."); b.addWidget(self.fine)
        self.dbox, d = inner(6); b.addWidget(self.dbox); d.addWidget(label("What to do with it", "h2")); self.doing = Choices(DOINGS, 2); self.doing.picked.connect(self.set_do); d.addWidget(self.doing)
        # engine: which one
        self.ebox, e = inner(8); b.addWidget(self.ebox); self.emode = QComboBox(); self.emode.addItems(["The file's own engine", "No engine", "Another engine"]); self.emode.currentIndexChanged.connect(self.engine_mode); e.addWidget(self.emode); self.eother, o = inner(7); e.addWidget(self.eother); self.egrid = QGridLayout(); self.egrid.setSpacing(5); self.egroup = QButtonGroup(self); self.egroup.setExclusive(True); o.addLayout(self.egrid); self.esl, self.eslide = {}, {}
        for k, n, lo, hi, u in (("scale", "Size", 40, 115, " %"), ("up", "Height", -40, 40, " cm"), ("ahead", "Forward, back", -60, 60, " cm"), ("side", "Left, right", -30, 30, " cm"), ("turn", "Turn", -180, 180, "°")): s = Slide(n, lo, hi, u, start=None if k == "scale" else 0, big=False); s.slider.valueChanged.connect(lambda x, k=k: self.engine_slide(k, x)); o.addWidget(s); self.eslide[k] = s; self.esl[k] = (s.slider, s.box)
        self.eclip = label("", "dim"); o.addWidget(self.eclip); self.esee = QCheckBox("See through the body"); self.esee.toggled.connect(lambda on: self.w.view.see_through(on)); o.addLayout(row(button("Fit by itself", self.engine_fit, tip_="The biggest size that stays under the closed hood."), self.esee, None))
        # auto or manual
        self.mode = QButtonGroup(self); self.mode.setExclusive(True); self.bauto, self.bman = QPushButton("Auto"), QPushButton("Manual"); self.pickhead = label("Which parts are the engine", "h2"); b.addWidget(self.pickhead)
        for i, x in enumerate((self.bauto, self.bman)): x.setObjectName("pick"); x.setCheckable(True); x.setCursor(Qt.PointingHandCursor); self.mode.addButton(x, i); x.clicked.connect(lambda _=0, i=i: self.set_auto(i == 0))
        self.bauto.setToolTip("The launcher looks for the part itself."); self.bman.setToolTip("Choose the part yourself, on the car."); b.addLayout(row(self.bauto, self.bman)); self.mbox, m = inner(7); b.addWidget(self.mbox); self.tool = QButtonGroup(self); self.tool.setExclusive(True); tb = []
        for i, (n, tip) in enumerate((("Click", "One click takes a whole part."), ("Brush", "Paint over the parts you want. The mouse wheel changes the size of the brush."), ("Frame", "Drag a frame around the parts you want."))):
            x = QPushButton(n); x.setObjectName("pick"); x.setCheckable(True); x.setToolTip(tip); self.tool.addButton(x, i); x.clicked.connect(lambda *_: self.tools()); tb.append(x)
        tb[0].setChecked(True); m.addLayout(row(*tb)); self.scope = QComboBox(); self.scope.addItems(["Only this piece", "This part, same material", "The whole part", "Up to the next edge"]); self.scope.setCurrentIndex(1); self.scope.setToolTip("How much one click takes."); m.addWidget(self.scope)
        self.bsize = Slide("Brush size", 6, 120, start=28, big=False); self.size = self.bsize.slider; self.size.setValue(28); self.size.valueChanged.connect(lambda *_: self.tools()); m.addWidget(self.bsize); self.edges = QCheckBox("Stop at edges"); self.edges.setToolTip("The brush stays on the surface where you began."); self.edges.toggled.connect(lambda *_: self.tools()); m.addWidget(self.edges)
        self.through = QCheckBox("Also what is behind"); self.through.toggled.connect(lambda *_: self.tools()); m.addWidget(self.through); self.twin = QCheckBox("Left and right at once"); self.twin.setToolTip("What you choose on one side is chosen on the other side too."); m.addWidget(self.twin)
        self.act = QButtonGroup(self); self.act.setExclusive(True); self.badd, self.boff = QPushButton("Add"), QPushButton("Take away")
        for i, x in enumerate((self.badd, self.boff)): x.setObjectName("pick"); x.setCheckable(True); self.act.addButton(x, i)
        self.badd.setChecked(True); m.addLayout(row(self.badd, self.boff)); m.addWidget(label("Hold Alt to take away.", "small")); m.addLayout(row(button("Grow", lambda: self.reshape("grow"), tip_="A little more all around."), button("Shrink", lambda: self.reshape("shrink"), tip_="A little less all around."), button("Smooth edge", lambda: self.reshape("smooth")))); m.addLayout(row(button("Start from Auto", self.from_auto, tip_="Begin again with what the search found."), button("Clear", self.clear)))
        self.bfly = button("Zoom to it", self.fly); self.balone = QPushButton("Show only this"); self.balone.setObjectName("pick"); self.balone.setCheckable(True); self.balone.clicked.connect(self.show_alone); b.addLayout(row(self.bfly, self.balone)); self.bhide = button("Hide this part", lambda: self.w.hider.key(), tip_="Out of the way, to get at what is behind it. It stays chosen, and the car keeps it. With Shift: what is under the mouse.", key="H"); b.addWidget(self.bhide); self.bmirror = button("", self.mirror); b.addWidget(self.bmirror)
        # how it opens
        self.obox, o = inner(7); b.addWidget(self.obox); self.oslide = Slide("Open it here to check", 0, 100, " %", big=False); self.open_ = self.oslide.slider; self.open_.valueChanged.connect(lambda x: None if self.quiet else self.w.view.open_lid(self.role, x/100, animate=False)); o.addWidget(self.oslide); o.addLayout(row(button("Open or close", self.swing), button("Everything", self.swing_all, tip_="Opens or closes all doors, the hood and the trunk.")))
        # what the lamps look like from the start
        self.lbox, l = inner(7); b.addWidget(self.lbox); self.lhead = label("From the start", "h2"); l.addWidget(self.lhead); self.lcolor = QComboBox(); self.lcolor.setMaxVisibleItems(14)
        for n, c in zip(LIGHTS, colors.LIGHT): self.lcolor.addItem(colors.dot("#"+c, 16), n)
        self.lcolor.currentIndexChanged.connect(lambda x: self.look("front", x)); l.addWidget(self.lcolor); self.lone = QComboBox(); self.lone.addItems(["Both lamps on", "Left lamp off", "Right lamp off"]); self.lone.currentIndexChanged.connect(lambda x: self.look("one", x)); l.addWidget(self.lone)
        self.lnight = button("Look at it at night", lambda: self.w.set_night(not self.w.night_button.isChecked()), key="N"); l.addWidget(self.lnight); self.tslide = Slide("Tint", 0, 9, " %", 10, 0, big=False); self.ltint = self.tslide.slider; self.ltint.valueChanged.connect(lambda x: self.look("tail", x)); l.addWidget(self.tslide); self.hslide = Slide("Tint", 0, 9, " %", 10, 0, big=False, tip_="Makes the front lamps darker. At night they light the road a little less then."); self.htint = self.hslide.slider; self.htint.valueChanged.connect(lambda x: self.look("front_tint", x)); l.addWidget(self.hslide); l.addWidget(label("You can change this in the mod shop at any time.", "small"))
        # the beam of the "Laser Eye"
        self.zbox, z = inner(7, 6); b.addWidget(self.zbox); z.addWidget(label("Laser eye", "h2")); self.zside = QComboBox(); self.zside.addItems(["No laser", "Left headlight", "Right headlight", "Both headlights"]); self.zside.setAccessibleName("Laser eye"); self.zside.setToolTip("A beam of light out of the lamp. It shines while the high beam is on, and that lamp goes dark."); self.zside.currentIndexChanged.connect(lambda x: self.look("laser", x)); z.addWidget(self.zside)
        self.zmore, z2 = inner(7); z.addWidget(self.zmore); self.zcolor = QComboBox(); self.zcolor.setMaxVisibleItems(14); self.zcolor.setAccessibleName("Color of the beam"); self.zcolor.addItem("Same as the headlights")
        for n, c in list(zip(LIGHTS, colors.LIGHT))[1:]: self.zcolor.addItem(colors.dot("#"+c, 16), n)
        self.zcolor.currentIndexChanged.connect(lambda x: self.look("laser_color", x)); z2.addWidget(self.zcolor); self.zslide = Slide("Transparency", 0, 9, " %", 10, 5, big=False, tip_="0 % is a solid, very bright beam. At 90 % you hardly see it."); self.zclear = self.zslide.slider; self.zclear.setValue(5); self.zclear.valueChanged.connect(lambda x: self.look("laser_clear", x+1)); z2.addWidget(self.zslide); self.zbeam = beam.Beam(); z2.addWidget(self.zbeam)
        self.znow = button("Put the laser into the game now", self.laser_now, tip_="Only these laser settings. The car does not have to be built again."); z.addWidget(self.znow); z.addWidget(label("The mod shop has the same settings: Laser Eye, Laser Color, Laser Transparency.", "small"))
        # a color to try
        self.cbox, c = inner(7); b.addWidget(self.cbox); self.csay = label("", "dim"); c.addWidget(self.csay); self.cpaint = colors.Swatches(colors.paints(), 9); self.cinside = colors.Swatches(colors.INSIDE, 9)
        for s in (self.cpaint, self.cinside): s.picked.connect(self.try_color); c.addWidget(s)
        c.addLayout(row(button("Other color…", self.try_other), button("Stop trying", lambda: self.try_color(None)))); self.sorter = insidefix.Sorter(self); c.addWidget(self.sorter.button)

    # ---- the car as a whole ----
    @property
    def undo(self): return self.w.history.past()
    def new_car(self):
        """another car is shown, or none"""
        self.job = None; self.undone = self.done = self.failed = self.slow = False; self.run = None; self.patience.stop(); self.ticker.stop(); self.logo_wait.stop()
        self.found, self.auto, self.notes, self.role, self.choice, self.hinge, self.stroke, self.wait, self.asked = {}, {}, [], None, None, {}, False, None, None; self.tries = {}; self.owner = None; self.alone = False; self.swung = False; self.clip_say = ""; self.check = True; self.bcheck.setChecked(True); self.box.hide()
        for q in (self.fitting, self.clipping, self.sweeping, self.bodying): q.drop()
        self.unmark(); self.bodyline.hide(); self.opt.new_car(); self.labels(); self.fill_notes(); self.progress()
    def unmark(self): self.group.setExclusive(False); [b.setChecked(False) for b in self.rows.values()]; self.group.setExclusive(True)
    def restored(self, changed):
        """undo or redo changed the car's settings"""
        self.owner = None; self.stroke = False; self.run = None; self.undone = True; self.logo_wait.stop()
        if "edits" in changed: self.search_when_new()
        self.lids(); self.labels(); self.engine_show(); self.opt.labels(); self.opt.mark() if self.opt.one else None; self.w.optional_known() if self.opt.rows else None
        if "extras" in changed: self.opt.search.start()
        if self.role in kinds.left_out(self.w.doc, self.found.get("body")): self.close()
        elif self.role: self.choose(self.role)
        self.paint(); self.progress()
        if "body" in changed: self.look_body()
    def search_doc(self):
        """a copy for the search, without the looks of "What to do with it": a part that was taken off is still found, so that it can come back"""
        d = json.loads(json.dumps(self.w.doc)); d["edits"] = [e for e in d.get("edits") or [] if "part" not in e]; return d
    def mark_of(self): d = self.w.doc; return json.dumps([str(self.w.car), [e for e in d.get("edits") or [] if "part" not in e], d.get("exclude"), d.get("paint")])
    def show(self, on):
        """the page is opened or left"""
        v = self.w.view; self.shown = on
        if not on:
            self.stroke = False; self.show_alone(False); v.set_marks({}); v.set_tool("click"); v.set_engine_edit(False); v.lids_closed(); self.swung = False; v.see_through(False); self.apply_tries(); return
        self.search_when_new(); self.tools(); self.apply_tries(); self.opt.mark()
        if self.role in kinds.left_out(self.w.doc, self.found.get("body")): self.close()
        elif self.role: self.choose(self.role)          # another page may have changed this part (lamps and laser on Lights)
        self.paint()
    def running(self): return bool(self.job and self.job.isRunning())
    def waiting(self):
        """the answer is still to come: nothing may be called missing yet"""
        return self.running() or not (self.done or self.failed)
    def search_when_new(self):
        if self.w.doc and self.w.view.scene and self.mark_of() != self.asked and (self.slow or not self.running()): self.search()
    def search(self):
        """beside the window. A search that hangs or belongs to another car never stands in the way of a new one"""
        car, doc = self.w.car, self.search_doc(); self.asked = self.mark_of(); self.number += 1; n = self.number; self.failed = self.slow = False
        self.job = Task(lambda t: kinds.search(car, doc, t.half, lambda: car == self.w.car), lambda r: self.got(car, n, r), lambda r: self.got(car, n, r))
        self.began = time.monotonic(); self.patience.start(); self.ticker.start(); self.w.hint("Looking for doors, lamps and the other parts…") if self.shown else None; self.labels(); self.say_again()
    def try_again(self):
        if not self.w.doc or not self.w.view.scene: return
        if self.run: self.run["said"] = False
        self.search()
    def too_slow(self):
        if not self.running(): return
        self.slow = True; self.progress(); self.w.hint("The search takes longer than usual. You can go on working.") if self.shown else None
    def got(self, car, n, r):
        if car != self.w.car or not self.w.doc: return self.search_when_new() if self.w.car else None
        newest = n == self.number
        if not newest and (r is None or not r["full"] or self.done): return       # an older search: only its whole answer counts, and only while there is none
        if r is None:
            self.failed = True; self.slow = False; self.patience.stop(); self.ticker.stop(); self.w.hint("The search for the parts did not work on this car. Press \"Try again\", or choose them with Manual.")
            return self.refresh_parts()
        if r["full"]:
            self.done = True; self.failed = bool(r.get("failed"))
            if newest: self.slow = False; self.patience.stop(); self.ticker.stop(); self.job = None
        elif self.found.get("full"): return self.take_paint(r)        # a second search: the list stays as it is until everything is known
        self.found, self.auto, self.hinge, self.notes = r, r["roles"], r["hinges"], r["notes"]; self.take_paint(r); self.refresh_parts(); self.w.parts_known()
        if r["full"] and self.shown: self.w.hint("Ready.")
        if r["full"]: self.search_when_new(); self.finish_run()
    def refresh_parts(self):
        self.owner = None; self.lids(); self.labels(); self.engine_show(); self.fill_notes()
        if self.role: self.choose(self.role)
        self.paint(); self.lights(); self.apply_tries(); self.progress()

    # ---- "Auto-select everything" ----
    def hand_choices(self):
        """what the player chose by hand, in words: [] = all of it is on Auto"""
        d = self.w.doc; out = []; parts = {r for r, e in d.get("select", {}).items() if not e.get("auto", True)} | {e["part"] for e in d.get("edits") or [] if "part" in e}; opt = sum(e.get("by") == "hand" for e in (d.get("extras") or {}).values())
        if parts: out.append(f"{len(parts)} part{'s' if len(parts) != 1 else ''}")
        if d.get("body"): out.append("the body type")
        if opt: out.append(f"{opt} optional part{'s' if opt != 1 else ''}")
        return out
    def auto_all(self):
        """every part, the body type and the optional parts to Auto, and the search if it has not finished: one step of Undo"""
        w, d = self.w, self.w.doc
        if not d or not w.view.scene: return
        hand = self.hand_choices(); keep = False
        if hand:
            said = ", ".join(hand[:-1])+" and "+hand[-1] if len(hand) > 1 else hand[0]
            keep = w.question(f"You chose some things yourself: {said}. Keep them? Everything else is found by itself.", "Keep my choices", "Replace them with Auto")
            if w.doc is not d: return
        h = w.history; before = h.steps[h.at] if h.at >= 0 else None; body = d.get("body"); had = json.dumps(d.get("extras")); rows = self.opt.rows
        if not keep:
            d.pop("select", None); d.pop("body", None); d["edits"] = [e for e in d.get("edits") or [] if "part" not in e]; self.bodyline.setText("")
        if rows:
            now = extras.all_of(d, [r["node"] for r in rows])
            for r in rows:
                if not keep or now.get(r["node"], {}).get("by") != "hand": extras.change(d, rows, r["node"])
        self.wait = None; self.owner = None
        if json.dumps(d.get("extras")) != had: w.optional_changed()
        w.touched(); self.run = dict(step=h.at if h.at >= 0 and h.steps[h.at] != before else None, logos=False, said=False, end=False)
        if self.role in kinds.left_out(d, self.found.get("body")): self.close()
        w.roles(); w.changes_list(); self.take_paint(self.found); self.refresh_parts()
        if body != d.get("body"): self.look_body()
        if self.failed or (self.mark_of() != self.asked and (self.slow or not self.running())): self.search()
        elif not self.running() and self.done: self.finish_run()
        self.progress()
    def one_step(self):
        """what arrives later belongs to the same step of Undo, as long as the player changed nothing in between"""
        h, run = self.w.history, self.run
        if run["step"] is not None and h.at == run["step"] == len(h.steps)-1: h.absorb()
        else:
            h.touched()
            if h.at >= 0: run["step"] = h.at
        self.w.timer.start(); self.w.undo_buttons()
    def take_paint(self, r):
        """the body color the search found, only while the car has none and the player has set none"""
        d = self.w.doc
        if not d or self.undone and not self.run or d.get("paint") or not r.get("paint") or not self.entry("color_paint").get("auto", True) or any(e["do"] == "paint" and "part" not in e for e in d.get("edits") or []): return
        same = self.mark_of() == self.asked; d["paint"] = list(r["paint"])
        if self.run: self.one_step()
        else: self.w.history.absorb(); self.w.timer.start()
        self.w.roles(); self.fill_notes()
        if same: self.asked = self.mark_of()        # the search itself chose it: no reason to search again
    def finish_run(self):
        run, d, w = self.run, self.w.doc, self.w
        if not run or run["said"] or not d or self.running() or not self.done or self.search_due(): return
        if self.failed and (self.found.get("odd") or not self.auto): return self.progress()     # odd: turned or the wrong size, front and back of a logo could be swapped
        if not run["logos"]:
            run["logos"] = True
            if hasattr(w, "logo_auto") and not any(e["do"] == "area" for e in d.get("edits") or []) and self.entry("color_logo_front").get("auto", True) and self.entry("color_logo_rear").get("auto", True):
                w.logo_auto(); self.logo_wait.start(); return self.progress()
        if self.logo_wait.isActive(): return
        run["said"] = run["end"] = True; self.progress(); w.hint(self.runline.text())
    def search_due(self): return self.mark_of() != self.asked
    def logos_done(self):
        if not self.run or not self.w.doc: return self.logo_wait.stop()
        if self.w.cutting.busy(): return
        self.logo_wait.stop(); h, run = self.w.history, self.run
        def other(step): x = json.loads(step); x[0]["edits"] = [e for e in x[0].get("edits") or [] if e["do"] != "area"]; return x
        if h.at == len(h.steps)-1 and h.at > 0 and h.steps[h.at] != h.steps[h.at-1] and other(h.steps[h.at]) == other(h.steps[h.at-1]):       # the logos made a step of their own
            if run["step"] == h.at-1: del h.steps[h.at-1]; h.at -= 1; h.key = None; self.w.undo_buttons()
            run["step"] = h.at
        self.asked = self.mark_of(); self.finish_run()
    def counts(self):
        out = kinds.left_out(self.w.doc, self.found.get("body")); c = dict(found=0, check=0, gone=0, hand=0)
        for k in kinds.KINDS:
            r = k["id"]
            if r in out or not (k["used"] or r in ACTS): continue
            if not self.entry(r).get("auto", True): c["hand"] += bool(self.parts(r))
            elif not self.parts(r): c["gone"] += 1
            elif self.state(r)[1] == UNSURE: c["check"] += 1
            else: c["found"] += 1
        return c
    def progress(self):
        """the line under the main button: what the search does, or how it ended"""
        if not self.w.doc: self.runline.hide(); self.again.hide(); return
        t = ""; look = self.running(); run = self.run
        if look and self.slow: t = "The search is taking longer than usual. You can go on working: what it finds is added when it is there."
        elif look:
            n = sum(1 for k in kinds.KINDS if self.parts(k["id"])); t = f"{'Looking for the other parts' if self.auto else 'Looking for doors and lamps'}… {n} part{'s' if n != 1 else ''} found so far ({int(time.monotonic()-self.began)} s)"
        elif self.failed and not self.logo_wait.isActive(): t = (self.found.get("why") or "One part of the search did not work on this car.")+(" Choose the missing parts with Manual." if self.found.get("odd") else " Try again, or choose the missing parts with Manual.") if self.done and any(self.parts(k["id"]) for k in kinds.KINDS) else "The search did not work on this car. Try again, or choose the parts with Manual."
        elif self.logo_wait.isActive(): t = "Looking for the logos…"
        elif run and run["end"]:
            c = self.counts(); opt = len(extras.doubtful(self.w.doc, self.opt.rows)) if self.opt.rows else 0
            t = f"Done: {c['found']} parts found, {c['check']} to check, {c['gone']} not in this file"+(f", {c['hand']} chosen by you" if c["hand"] else "")+"."+(f" Optional parts to check: {opt}." if opt else "")
        self.runline.setText(t); self.runline.setVisible(bool(t)); self.again.setVisible(self.failed and not look and not self.found.get("odd") or look and self.slow); self.bright.setEnabled(not (look and not self.slow and run and not run["said"]))
    def say_again(self):
        """the details of the chosen part, after the search changed its mind about waiting"""
        if self.role and self.choice: self.text()
        self.progress()

    def entry(self, role): return (self.w.doc or {}).get("select", {}).get(role) or {"auto": True}
    def parts(self, role):
        if self.w.doc and role in kinds.left_out(self.w.doc, self.found.get("body")): return []
        e = self.entry(role)
        if not e.get("auto", True): return e.get("parts", [])
        return self.auto.get(role) or [dict(node=x["node"], mat=x["mat"], tris=x.get("tris")) for x in self.looks(role)]      # taken off and no longer found: still there to bring back
    def looks(self, role): return [e for e in (self.w.doc or {}).get("edits") or [] if e.get("part") == role]
    def doing_of(self, role):
        """what "What to do with it" says for this part"""
        e = self.looks(role)
        if not e: return "normal"
        if e[-1]["do"] != "color": return e[-1]["do"]
        return next((n for n in SHINY if e[-1].get("kind") == steps.PIPES[n]), "black" if e[-1].get("rgb") == BLACK else "color")
    def set_do(self, what):
        r = self.role
        if not r or not self.w.doc: return
        rgb = None
        if what == "color":
            c = colors.ask(self.w, "Other color")
            if c is None or r != self.role: return self.doing.choose(self.doing_of(r))
            rgb = [c.red(), c.green(), c.blue()]
        if what == "black": rgb = list(BLACK)
        if what in SHINY: rgb = list(SHINY[what])
        parts = self.parts(r); self.give(r, "color" if rgb else what, rgb, parts, steps.PIPES[what] if what in SHINY else None); self.w.edited(); self.after_look()
    def give(self, role, do, rgb, parts, kind=None):
        """the newer look of a part takes the place of the older one"""
        d = self.w.doc; d["edits"] = [e for e in d.get("edits") or [] if e.get("part") != role]
        if do != "normal": d["edits"] += [dict(node=p["node"], mat=p["mat"], tris=p.get("tris"), do=do, part=role, **(dict(rgb=rgb, shine=.7) if rgb else {}), **(dict(kind=kind) if kind else {})) for p in parts]
    def follow(self, role):
        """the parts were chosen anew: the look goes with them"""
        old = self.looks(role)
        if not old: return
        self.give(role, old[-1]["do"], old[-1].get("rgb"), kind=old[-1].get("kind"), parts=self.entry(role).get("parts", []) if not self.entry(role).get("auto", True) else self.auto.get(role, [])); self.w.roles(); self.w.changes_list()
    def forget_looks(self):
        """for "Reset this page": every part as in the file again"""
        if self.w.doc: self.w.doc["edits"] = [e for e in self.w.doc.get("edits") or [] if "part" not in e]; self.w.roles(); self.w.changes_list()
    def after_look(self):
        self.owner = None; self.labels()
        if self.role: self.choose(self.role)
        self.paint(); self.progress()
    def confirmed(self): return (self.w.doc or {}).get("seen", {}).get("ok", [])
    def state(self, r):
        """(word, color) for the row of a part"""
        hand = not self.entry(r).get("auto", True); n = bool(self.parts(r)); lid = r in OPEN; do = self.doing_of(r)
        if n and do != "normal": return DONE_AS[do], CALM if do == "hide" else GOOD
        if hand: return ("chosen by you", GOOD) if n else ("stays closed" if lid else "none", MISSING)
        if not n and r == "color_mesh" and self.found.get("say", {}).get(r) == carparts.PICTURE: return "a picture", MISSING
        if not n: return ("looking…" if self.waiting() else "search failed" if self.failed else "not in this file", UNSURE if self.failed and not self.waiting() else MISSING)
        return ("found", GOOD) if self.found.get("sure", {}).get(r, 1) >= SURE or r in self.confirmed() else ("not sure", UNSURE)
    def tip_of(self, r):
        k = kinds.OF[r]; t = kinds.HELP.get(r, "") if k["used"] or r in ACTS else (kinds.HELP.get(r, "")+" The game does not use it yet.").strip()
        return f"{NAMES[r]}: {self.state(r)[0]}"+(f"\n{t}" if t else "")
    def name_tip(self, hit):
        """the name under the mouse gets the state of the part; the window has shown the name already"""
        w = self.w; r = self.under(hit) if self.shown and hit and w.pages.currentIndex() == 2 and w.tip.isVisibleTo(w.view) else None
        if not r: return
        w.tip.setText(f"{NAMES[r]}: {self.state(r)[0]}"); w.tip.adjustSize(); x, y = hit["at"]; w.tip.move(int(min(max(x+16, 4), w.view.width()-w.tip.width()-4)), int(min(max(y+18, 4), w.view.height()-w.tip.height()-4)))
    def labels(self):
        doc = self.w.doc; out = kinds.left_out(doc, self.found.get("body")) if doc else set(); ask = []
        for g, f in self.folds.items():
            have = seen = 0; bad = []
            for k in kinds.KINDS:
                if k["group"] != g: continue
                r = k["id"]; s, tone = self.state(r) if doc else ("", MISSING); works = k["used"] or r in ACTS; on = r not in out and (works or self.unused.isChecked()); self.rows[r].setVisible(on); self.rows[r].set_state(s, tone, not works or s == "taken off")
                if doc: self.rows[r].setToolTip(self.tip_of(r))
                if on: seen += 1; have += tone == GOOD or s == "taken off"
                if on and tone == UNSURE and works and s == "not sure": bad.append(k["name"]); ask.append(r)
            f.setVisible(bool(seen)); f.set_more(f"{len(bad)} to check" if bad else f"{have} of {seen}" if doc and self.auto else "", UNSURE if bad else CALM)
        self.ask = ask; self.bnext.setVisible(bool(ask)); self.ball.setVisible(len(ask) > 1); self.bnext.setText(f"{len(ask)} to check: show {'the next' if len(ask) != 1 else 'it'}"); self.bopen.setEnabled(any(self.parts(r) for r in OPEN)); self.body_labels()
    def confirm_all(self):
        if not self.ask or not self.w.doc: return
        n = len(self.ask); s = self.w.doc.setdefault("seen", {}); s["ok"] = sorted({*s.get("ok", []), *self.ask}); self.w.touched(); self.labels(); self.say_again(); self.w.hint(f"{n} parts marked as right.")
    def next_unsure(self):
        if self.ask: self.choose(self.ask[(self.ask.index(self.role)+1) % len(self.ask) if self.role in self.ask else 0], True)
    def confirm(self):
        s = self.w.doc.setdefault("seen", {}); s["ok"] = sorted({*s.get("ok", []), self.role}); self.w.touched(); self.labels(); self.say_again()
    def fill_notes(self):
        emptied(self.notebox); n = self.opt.note()
        if n: self.notebox.addWidget(Note(n, "Open the optional parts", self.opt.show_all))
        for t in ((self.w.doc or {}).get("notes") or [])[:12]:
            if not isinstance(t, str) or extras.NOTE.search(t) or t.startswith("No body color") and (self.w.doc.get("paint") or self.waiting()): continue
            page, name, id = checks.page_of(t, kinds.KINDS)
            if page == checks.PARTS: self.notebox.addWidget(Note(t, name, (lambda id=id: self.choose(id, True)) if id else None))

    # ---- the kind of body ----
    def body_labels(self):
        d = self.w.doc
        if not d: return self.body.set_more("")
        found = self.found.get("body") or {}; b, now = kinds.body(d), kinds.body_now(d, found); self.bodyline.setVisible(bool(self.bodyline.text()) and b == getattr(self, "noted", None)); self.body.set_more(kinds.summary(d, found) if found else "")
        for o in kinds.OPTIONS:
            i = o["id"]; h, c = self.bodies[i]; c.choose(b[i]); names = dict(o["choices"]); value, note = (*found[i], "")[:2] if i in found else (None, "")
            if "auto" in names: c.text("auto", "As in the file"+(f"\n({names.get(value, value).lower() if names.get(value) else {'4': '4 doors', '2': '2 doors'}.get(value, value)})" if value else ""))
            lost = {"doors": b[i] == "4" and not (self.parts("door_left_rear") or self.parts("door_right_rear")), "sunroof": b[i] == "yes" and not self.parts("sunroof"), "roof": b[i] in ("opens", "off") and not self.parts("roof")}.get(i, False) and bool(found) and not self.waiting() and not self.failed; self.bodysay[i].setText({"doors": "The rear doors were not found. Pick them on the car.", "sunroof": "The sunroof was not found. Pick its glass on the car.", "roof": "The roof was not found. Pick it on the car."}[i] if lost else note if b[i] != "no" else ""); self.bodysay[i].setObjectName("warn" if lost else "small"); self.bodysay[i].style().polish(self.bodysay[i]); self.bodysay[i].setVisible(bool(self.bodysay[i].text())); self.bodyfix[i].setVisible(lost)
        self.bodies["rear_doors"][0].setVisible(now["doors"] == "4") if "rear_doors" in self.bodies else None; self.w.body_line()
    def set_body(self, id, value):
        if not self.w.doc: return
        t = kinds.set_body(self.w.doc, id, value); self.bodyline.setText(t); self.bodyline.setVisible(bool(t)); self.noted = kinds.body(self.w.doc); self.owner = None
        if self.role in kinds.left_out(self.w.doc, self.found.get("body")): self.close()
        self.lids(); self.labels(); self.w.roles(); self.paint(); self.w.touched(); self.look_body()
        if id == "roof" and value == "opens" and self.parts("roof"): self.w.view.look("three"); self.w.view.open_lid("roof", 1.)
    def look_body(self):
        """the search for what this kind of body needs, beside the window"""
        if not self.found.get("full"): return
        car, doc, f = self.w.car, json.loads(json.dumps(self.w.doc)), json.loads(json.dumps({k: self.found[k] for k in ("roles", "hinges", "sure")})); self.w.hint("Looking for the parts of this kind of body…")
        def end(r):
            if car != self.w.car or not self.w.doc or r is None: return
            self.found["body"] = r; [self.found[k].update({i: x for i, x in f[k].items() if i == "roof"}) for k in ("roles", "hinges", "sure")]; self.owner = None; self.lids(); self.labels(); self.w.roles(); self.paint(); self.w.hint("Ready.")
            if self.role: self.choose(self.role)
        self.bodying.ask(lambda: kinds.search_body(car, doc, f), end)
    def fix_body(self, id):
        r = {"doors": "door_left_rear", "sunroof": "sunroof", "roof": "roof"}[id]; self.choose(r); self.set_auto(False); self.w.view.look("left" if id == "doors" else "top")

    # ---- one part ----
    def pressed(self, role): self.close() if role == self.role else self.choose(role, True)
    def close(self):
        self.role = None; self.choice = None; self.show_alone(False); self.box.hide(); self.unmark(); self.tools(); self.w.view.set_engine_edit(False); self.paint()
    def choose(self, role, fly=False):
        if not self.w.doc or not self.w.view.scene or role not in self.rows: return
        if role in kinds.left_out(self.w.doc, self.found.get("body")): return
        new = role != self.role; k = kinds.OF[role]
        if self.opt.one: self.opt.close()
        if new and self.alone: self.show_alone(False)
        self.role = role; self.rows[role].setChecked(True); e = self.entry(role); auto = e.get("auto", True); self.quiet = True
        if new: f = self.folds[k["group"]]; f.set_open(True); f.box.insertWidget([f.box.itemAt(i).widget() for i in range(f.box.count()) if f.box.itemAt(i).widget() is not self.box].index(self.rows[role])+1, self.box); self.check = False; self.bcheck.setChecked(False)
        self.box.show(); (self.bauto if auto else self.bman).setChecked(True); self.choice = Choice(self.w.view.scene, self.parts(role)); eng = role == "engine"; two = kinds.other(role)
        self.obox.setVisible(role in OPEN and bool(self.parts(role))); self.ebox.setVisible(eng); self.pickhead.setVisible(eng); self.lbox.setVisible(role in ("light_front", "glass_front", "glass_rear")); self.hslide.setVisible(role in ("light_front", "glass_front")); self.lcolor.setVisible(role == "light_front"); self.lone.setVisible(role == "light_front"); self.lnight.setVisible(role == "light_front"); self.tslide.setVisible(role == "glass_rear"); self.zbox.setVisible(role == "light_front"); self.cbox.setVisible(k["group"] == "Colors"); self.cinside.setVisible(role in INSIDE); self.cpaint.setVisible(role not in INSIDE)
        self.dbox.setVisible(role in ACTS and bool(self.parts(role))); [self.doing.of[v].setVisible(role in PIPES) for v in SHINY]; self.doing.choose(self.doing_of(role))
        self.bmirror.setVisible(bool(two) or k["group"] in ("Glass", "Lamps", "Colors") and "logo" not in role); self.bmirror.setText(f"Same on the other side: {NAMES[two][0].lower()+NAMES[two][1:]}" if two else "Also on the other side of the car"); self.bmirror.setToolTip("Chooses the matching parts there." if two else "Adds the matching parts of the other side."); self.kept.setVisible(not k["pick"] and role not in ACTS); self.kept.setText(KEPT if not k["used"] else "The search decides this part by itself. A choice by hand is saved, but not used yet.")
        self.sorter.button.setVisible(role in INSIDE)
        self.csay.setText("Try a color: exactly these surfaces change in the mod shop." if k["used"] else "Try a color to see the surfaces. The mod shop can't change them yet.")
        x = self.w.doc.get("look", {}); self.lcolor.setCurrentIndex(x.get("front", 0)); self.lone.setCurrentIndex(x.get("one", 0)); self.ltint.setValue(x.get("tail", 0)); self.htint.setValue(x.get("front_tint", 0)); self.zside.setCurrentIndex(x.get("laser", 0)); self.zcolor.setCurrentIndex(x.get("laser_color", 0)); self.zclear.setValue((x.get("laser_clear", 0) or 6)-1); self.laser_look(); self.open_.setValue(round(self.w.view.lid_open(role)*100)); self.quiet = False
        self.mbox.setVisible(not auto); self.text(); self.tools(); self.paint(); self.hide_text()
        if eng: self.engine_fill()
        elif new: self.w.view.set_engine_edit(False)
        if fly: self.fly()
        if new: QTimer.singleShot(0, lambda: self.w.see(self.rows[role], self.box))
    def text(self):
        n, _ = self.choice.count(); r = self.role; auto = self.entry(r).get("auto", True); unsure = auto and n and self.state(r)[1] == UNSURE; own = [x for x in self.notes if x.startswith(NAMES[r]) or f"separate {NAMES[r].lower()}" in x or f"The {NAMES[r].lower()} is" in x] if auto else []; note = self.found.get("say", {}).get(r, "") if auto and r not in self.confirmed() else ""; do = self.doing_of(r) if n else "normal"
        if do != "normal": note = ""; own = []        # the player has decided what happens with it
        if n and auto: what = "" if unsure and note else "Found, but not sure. Please check it." if unsure else "Found by itself."
        elif n: what = f"Chosen by you: {n} part{'s' if n != 1 else ''}."
        elif auto and self.waiting(): what = "Looking for it… You can also press Manual and pick it yourself."; own = []
        elif auto and self.failed: what = (self.found.get("why") or "The search failed.")+(" Press Manual to pick it." if self.found.get("odd") else " Press \"Try again\" at the top, or Manual to pick it."); own = []
        elif auto: what = "" if own or note and r == "color_mesh" else "Not in this file. If you can see it on the car, press Manual and click it."
        else: what = "Nothing chosen: it stays closed." if r in OPEN else "Nothing chosen yet. Click it on the car."
        if r in (*GRILLES, *PIPES) and n and not auto and self.picture_of(r): note = SMOOTH_PIPE if r in PIPES else SMOOTH
        self.say.setText(" ".join(x for x in ("" if r == "color_mesh" and not n and note else kinds.HELP.get(r, ""), (SAY_PIPE if r in PIPES else SAY_DO).get(do, ""), what, note, *own) if x).replace("Choose Manual", "Press Manual")); self.fine.setVisible(bool(unsure)); self.dbox.setVisible(r in ACTS and bool(n)); [w.setEnabled(bool(n) and do != "hide") for w in (self.bfly, self.balone)]; self.bmirror.setEnabled(bool(n))
    def picture_of(self, role):
        """is what was picked a picture? Looked up beside the window; the sentence comes when it is known"""
        car = self.w.car; parts = self.parts(role); key = json.dumps([str(car), parts], sort_keys=True)
        if key not in self.pictures:
            def end(x):
                self.pictures[key] = bool(x)
                if x and car == self.w.car and self.w.doc and self.role == role and self.choice: self.text()
            self.picturing.ask(lambda: carparts.picture_parts(car, parts), end)
        return self.pictures.get(key, False)
    def tools(self):
        man = self.manual() and self.shown; i = self.tool.checkedId(); v = self.w.view; self.scope.setVisible(i == 0); self.bsize.setVisible(i == 1); self.edges.setVisible(i == 1); self.through.setVisible(i == 2)
        v.set_brush(self.size.value()); v.set_edges(self.edges.isChecked()); v.set_through(self.through.isChecked()); v.set_tool(("click", "brush", "box")[i] if man else "click"); v.set_hover(bool(man and i == 0) or self.w.pages.currentIndex() == 1)
    def set_auto(self, auto):
        if not self.role or not self.w.doc: return
        old = self.entry(self.role)
        if old.get("auto", True) == auto: return
        s = self.w.doc.setdefault("select", {})
        if auto:
            self.wait = (self.role, old); s.pop(self.role, None)
            if not s: del self.w.doc["select"]
        else: s[self.role] = dict(auto=False, parts=self.wait[1]["parts"] if self.wait and self.wait[0] == self.role else Choice(self.w.view.scene, self.auto.get(self.role, [])).parts())
        self.follow(self.role); self.changed(); self.choose(self.role)
    def changed(self):
        self.owner = None; self.lids(); self.labels(); self.w.touched()
        if self.role in ("engine", "roof"): self.engine_show()
        self.lights(); self.apply_tries(); self.progress()

    def keep(self):
        """the choice was changed on the car"""
        r = self.role; s = self.w.doc["select"]; scene = self.w.view.scene; two = kinds.other(r)
        if self.twin.isChecked():            # the same change on the other side
            was = Choice(scene, s[r].get("parts", [])).numbers(); now = self.choice.numbers(); more, less = scene.mirrored(np.setdiff1d(now, was)), scene.mirrored(np.setdiff1d(was, now)); c = Choice(scene, self.parts(two)) if two else self.choice
            for t, on in ((more, True), (less, False)): [c.put(n, m, k, on) for n, m, k in scene.parts(t)]
            if two and (len(more) or len(less)): s[two] = dict(auto=False, parts=c.parts()); self.only_here(two, c)
        s[r]["parts"] = self.choice.parts(); self.only_here(r, self.choice); self.follow(r); self.follow(two) if two and self.twin.isChecked() else None; self.changed(); self.text(); self.paint(); self.obox.setVisible(r in OPEN and bool(self.choice.on)); self.w.view.set_selected()
    def only_here(self, r, choice):
        """a part belongs to one door only"""
        if r not in OPEN: return
        for o in OPEN:
            e = self.w.doc["select"].get(o)
            if o == r or not e or e.get("auto", True): continue
            c = Choice(self.w.view.scene, e["parts"]); n = c.count()
            for k, a in choice.on.items():
                if k in c.on: c.put(*k, np.flatnonzero(a), False)
            if c.count() != n: e["parts"] = c.parts()
    def manual(self): return bool(self.role and self.w.doc and not self.entry(self.role).get("auto", True))
    def owners(self):
        """per triangle the number of the part it belongs to in KINDS, -1 = none; where several lie on it the smallest one counts"""
        if self.owner is None and self.w.view.scene and self.auto:
            s = self.w.view.scene; o = self.owner = np.full(len(s.tri), -1, "i2"); all_ = [(k["group"] != "Colors", -len(t), i, t) for i, k in enumerate(kinds.KINDS) for t in [Choice(s, self.parts(k["id"])).numbers()] if len(t)]
            for _, _, i, t in sorted(all_, key=lambda x: x[:3]): o[t] = i
        return self.owner
    def under(self, hit):
        """id of the part under the mouse, or None"""
        o = self.owners(); i = int(o[hit["tri"]]) if o is not None and hit and "tri" in hit else -1; return kinds.KINDS[i]["id"] if i >= 0 else None
    def clicked(self, node, mat, point, keys):
        """a click on the car while this page is open"""
        v = self.w.view
        if not self.manual():      # what was clicked belongs to a part: show that one
            p = v.scene.piece(node, mat); r = self.under(dict(tri=p.start+v.scene.nearest_triangle(node, mat, point))) if p else None
            if r and r != self.role: self.choose(r)
            elif not r and self.opt.of(node): self.opt.choose(node)
            elif not r: self.w.hint("This belongs to no part yet. Choose a part in the list, then press Manual.")
            return
        k = self.scope.currentIndex(); on = self.act.checkedId() == 0 and not (keys and keys & Qt.AltModifier); self.w.hider.guard(lambda: self.choice, lambda: self.take(k, node, mat, point, on)); self.keep()
    def take(self, k, node, mat, point, on):
        v = self.w.view
        if k in (0, 3): i = v.island(node, mat, point) if k == 0 else v.scene.surface(node, mat, point); self.choice.put(node, mat, i["triangles"] if i else None, on)
        elif k == 1: self.choice.put(node, mat, None, on)
        else: [self.choice.put(n, m, None, on) for n, m in v.pieces_of_node(node)]
    def painted(self, hits, on):
        if not self.manual() or not self.shown: return
        if self.act.checkedId() == 1: on = not on
        self.stroke = True      # one stroke = one step back
        for n, m, t in hits: self.choice.put(n, m, t, on)
        self.paint()
    def painted_end(self):
        if self.stroke: self.stroke = False; self.keep()
    def from_auto(self): self.choice = Choice(self.w.view.scene, self.auto.get(self.role, [])); self.keep()
    def clear(self): self.choice = Choice(self.w.view.scene); self.keep()
    def reshape(self, how):
        s = self.w.view.scene; on = np.zeros(len(s.tri), bool); on[self.choice.numbers()] = True; new = s.reshape(on, how)
        if (new == on).all(): return self.w.hint("Nothing to change here.")
        self.w.hider.guard(lambda: self.choice, lambda: setattr(self, "choice", Choice.of(s, np.flatnonzero(new)))); self.keep()
    def mirror(self):
        s = self.w.view.scene; two = kinds.other(self.role); there = s.mirrored(self.choice.numbers())
        if not len(there): return self.w.hint("There is nothing like it on the other side.")
        d = self.w.doc.setdefault("select", {})
        if two: c = Choice.of(s, there); d[two] = dict(auto=False, parts=c.parts()); self.only_here(two, c); self.follow(two); self.changed(); self.w.hint(f"{NAMES[two]}: chosen like this one."); self.text(); self.paint(); return
        if self.entry(self.role).get("auto", True): d[self.role] = dict(auto=False, parts=self.choice.parts())
        [self.choice.put(n, m, t) for n, m, t in s.parts(there)]; d[self.role]["parts"] = self.choice.parts(); self.follow(self.role); self.changed(); self.choose(self.role); self.w.hint("The other side is chosen too.")

    # ---- the picture ----
    def plain(self): self.check = False; self.bcheck.setChecked(False); self.paint()
    def hide_text(self):
        if self.shown and self.role and hasattr(self.w, "hider"): t, on = self.w.hider.text(); self.bhide.setText(t); self.bhide.setEnabled(on)
    def check_all(self): self.check = self.bcheck.isChecked(); (self.show_alone(False), self.w.view.look("three")) if self.check else None; self.paint()
    def paint(self):
        v = self.w.view
        if not self.shown or not self.w.doc or not v.scene: return
        if self.check: c = {r: Choice(v.scene, self.parts(r)) for r in self.rows if kinds.OF[r]["group"] != "Colors" and self.parts(r)}; return v.set_marks({r: (COLOR[r], c[r].marks()) for r in sorted(c, key=lambda r: -c[r].count()[1])})
        v.set_marks({self.role: (COLOR[self.role], self.choice.marks())} if self.role and self.choice and not (self.role in self.tries or self.alone or self.doing_of(self.role) != "normal" or v.night() and kinds.OF[self.role]["group"] == "Lamps" and not self.bman.isChecked()) else {})      # at night one wants to see the lamp, not its mark
        if self.alone: v.set_alone(self.choice.marks())
    def fly(self):
        if self.choice and self.choice.on: self.w.view.focus_on(self.choice.marks())
    def show_alone(self, on=None):
        self.alone = self.balone.isChecked() if on is None else bool(on); self.balone.setChecked(self.alone)
        if not self.alone: self.w.view.set_alone(None)
        elif self.role: self.w.hider.show(self.role)      # only this, and hidden: nothing would be left
        self.paint()
    def lids(self):
        """what opens in the picture, and how: around the hinge that the build will use"""
        v = self.w.view
        if v.scene: v.set_lids({r: dict(self.hinged(r), parts=Choice(v.scene, self.parts(r)).marks()) for r in OPEN if self.parts(r) and not (r == "roof" and kinds.body(self.w.doc).get("roof") == "off")} if self.auto and self.w.doc else {})
    def hinged(self, r):
        import detect
        scene, parts = self.w.view.scene, self.parts(r); own = self.hinge.get(r) if self.entry(r).get("auto", True) else None
        if r == "roof":
            if own and own.get("hinge"): return own
            p = detect.points(scene, parts); lo, hi = p.min(0), p.max(0); return dict(hinge=[0., float(lo[1]), float(hi[2])], axis=[1., 0., 0.], angle=-95., slide=[0., -.15, .1], shrink=True)
        h = dict(detect.hinge(r, parts, scene, own))
        if r.endswith("_rear") and kinds.body_now(self.w.doc, self.found.get("body") or {}).get("rear_doors") == "back": p = detect.points(scene, parts); near = p[p[:, 2] > p[:, 2].max()-.2]; s = -1 if "left" in r else 1; h.update(hinge=[float(s*(np.abs(near[:, 0]).max()-.06)), float(h["hinge"][1]), float(p[:, 2].max()-.085)], angle=-h["angle"])
        return h
    def swing(self): to = 0. if self.w.view.lid_open(self.role) > .5 else 1.; self.w.view.open_lid(self.role, to); self.quiet = True; self.open_.setValue(round(to*100)); self.quiet = False
    def swing_all(self): self.swung = not any(self.w.view.lid_open(r) > .5 for r in OPEN if self.parts(r)); [self.w.view.open_lid(r, 1. if self.swung else 0.) for r in OPEN if self.parts(r)]; self.quiet = True; self.open_.setValue(100 if self.swung else 0); self.quiet = False
    def look(self, k, x):
        if self.quiet or not self.w.doc: return
        self.w.doc.setdefault("look", {})[k] = x; self.w.touched("look-"+k); self.laser_look()
        self.lights()
        if k not in startlook.LASER: self.apply_tries()
    def laser_look(self):
        """the small picture of the beam, and what can be done with it"""
        x = self.w.doc.get("look", {}); n = x.get("laser_color", 0) or x.get("front", 0); self.zbeam.show_it(colors.unit(colors.LIGHT[min(n, len(colors.LIGHT)-1)]), min(max((x.get("laser_clear", 0) or 6)-1, 0), 9)); self.zmore.setVisible(bool(x.get("laser", 0))); now = self.w.now(); self.znow.setVisible(bool(now and now[3]))
    def laser_now(self):
        """only the laser goes into the game: the plugin reads its file of looks when the game starts, and writes it while the game is open"""
        if steps.game_running(): return self.w.hint("GTA 6 is open. Close it, then press the button again. Or change the laser in the mod shop.")
        try: startlook.put(steps.plugins(), steps.model_hash(self.w.doc["model"]), self.w.doc, startlook.LASER)
        except OSError: return self.w.hint("The laser could not be saved in the game's folder. Is the disk full, or the file open?")
        self.w.store(); self.w.hint("The laser is in the game. It shines while the high beam is on.")
    def lights(self):
        """what shines in the picture: the lamps were found, or a color was changed"""
        if hasattr(self.w, "lamps"): self.w.lamps.again(); self.w.lampbar.words()
    def try_color(self, c):
        if c is None: self.tries.pop(self.role, None)
        else: self.tries[self.role] = colors.unit(c)
        self.apply_tries(); self.paint()
    def try_other(self):
        c = colors.ask(self.w, "Try a color", None, colors.INSIDE if self.role in INSIDE else None, "Colors of the mod shop")
        if c is not None: self.try_color(c)
    def apply_tries(self):
        """the colors that are tried out on this page, and the tint of the lamps"""
        d, v = self.w.doc, self.w.view
        if not d or not v.scene: return
        x = {r: (c, Choice(v.scene, self.parts(r)).marks(), "tint" if r in INSIDE else "paint") for r, c in self.tries.items() if self.shown}; tail = d.get("look", {}).get("tail", 0)
        if tail and self.parts("glass_rear"): x["tail tint"] = ((.02, .02, .02), Choice(v.scene, self.parts("glass_rear")).marks(), tail/10)
        head = d.get("look", {}).get("front_tint", 0); over = next((r for r in ("glass_front", "light_front") if self.parts(r)), None)      # no glass of its own over the lamps: the lamps themselves, like in the game
        if head and over: x["front tint"] = ((.02, .02, .02), Choice(v.scene, self.parts(over)).marks(), head/10)
        v.set_tries(x)

    # ---- the engine ----
    def engine(self): return self.w.doc.setdefault("engine", {"mode": "file"})
    def busy(self): return any(q.busy() for q in (self.fitting, self.clipping, self.sweeping, self.bodying, self.picturing)) or self.clipper.isActive() or self.sweeper.isActive()
    def engine_fill(self):
        import engine
        e = self.w.doc.get("engine") or {"mode": "file"}; self.quiet = True; self.emode.setCurrentIndex(("file", "hide", "other").index(e["mode"])); self.eother.setVisible(e["mode"] == "other")
        if not self.egroup.buttons():
            for i, x in enumerate(engine.library()): b = QPushButton(); b.setObjectName("pick"); b.setCheckable(True); b.setIcon(QIcon(QPixmap(str(x["picture"])))); b.setIconSize(QSize(134, 84)); b.setFixedSize(148, 96); b.setToolTip(x["name"]); b.setAccessibleName(x["name"]); b.setProperty("engine", x["id"]); b.clicked.connect(lambda _=0, k=x["id"]: self.engine_take(k)); self.egroup.addButton(b, i); self.egrid.addWidget(b, i//2, i % 2)
        for b in self.egroup.buttons(): b.setChecked(b.property("engine") == e.get("id"))
        if e.get("at"): self.engine_sliders()
        self.quiet = False; self.w.view.set_engine_edit(self.shown and e["mode"] == "other" and bool(e.get("at"))); self.clip()
    def engine_mode(self, i):
        if self.quiet or not self.w.doc: return
        e = self.engine(); e["mode"] = ("file", "hide", "other")[i]
        if e["mode"] == "other" and not e.get("at"):
            import engine
            a = engine.library()
            if a: return self.engine_take(e.get("id") or a[0]["id"])
            e["mode"] = "file"
        self.w.touched(); self.engine_show(); self.engine_fill()
    def space(self):
        """what measuring the free room needs; call it in the window, use it beside it"""
        import engine
        hood = [(p["node"], p["mat"], p.get("tris")) for p in self.parts("hood")]; own = self.parts("engine"); car = steps.car_file(self.w.car, self.w.doc); return lambda: engine.room(car, hood, own=own)
    def engine_take(self, k): e = self.engine(); e.update(mode="other", id=k); self.engine_fit()
    def engine_fit(self):
        import engine
        e = self.engine(); car = self.w.car; id = e.get("id"); room = self.space()
        if not id: return
        self.eclip.setText("Finding the best place for the engine…"); self.eother.setVisible(True)
        def end(q):
            if car != self.w.car or not self.w.doc or self.engine().get("id") != id: return
            if q is None: return self.eclip.setText("This engine could not be placed. Try another one.")
            e = self.engine(); e.update(at=[round(float(x), 4) for x in q["at"]], scale=round(float(q["scale"]), 3), turn=float(q["turn"])); e["home"] = e["at"]; self.eslide["scale"].set_start(round(e["scale"]*100)); self.w.touched(); self.engine_show(); self.sweep(); self.engine_fill() if self.role == "engine" else self.clip()
        self.fitting.ask(lambda: engine.fit(id, room()), end)
    def engine_sliders(self):
        e = self.engine(); h = e.get("home") or e["at"]; q, self.quiet = self.quiet, True
        for k, x in (("scale", e["scale"]*100), ("up", (e["at"][1]-h[1])*100), ("ahead", (h[2]-e["at"][2])*100), ("side", (e["at"][0]-h[0])*100), ("turn", e["turn"])): self.eslide[k].slider.setValue(round(x))
        self.quiet = q
    def engine_slide(self, k, x):
        if self.quiet or not self.w.doc or not self.engine().get("at"): return
        e = self.engine(); h = e.get("home") or e["at"]; a = list(e["at"])
        if k == "scale": e["scale"] = x/100
        elif k == "turn": e["turn"] = float(x)
        elif k == "up": a[1] = round(h[1]+x/100, 4)
        elif k == "ahead": a[2] = round(h[2]-x/100, 4)
        else: a[0] = round(h[0]+x/100, 4)
        e["at"] = a; self.engine_place(); self.w.touched("engine-"+k); self.clipper.start(); self.sweeper.start()
    def engine_dragged(self, at, scale, turn): self.engine().update(at=[round(float(x), 4) for x in at], scale=round(float(scale), 3), turn=round(float(turn), 1)); self.engine_sliders(); self.clipper.start(); self.sweeper.start()
    def sweep(self):
        """boxes and hoses of the file that the other engine would run through go away with the car's own engine"""
        if not self.w.doc: return
        e = self.engine(); car = self.w.car
        if e["mode"] != "other" or not e.get("at"): return
        import engine
        hood = [(p["node"], p["mat"], p.get("tris")) for p in self.parts("hood")]; own = self.parts("engine"); a = (e["id"], list(e["at"]), e["scale"], e["turn"])
        def end(r):
            n = self.engine() if self.w.doc and car == self.w.car else {}
            if r is None or n.get("mode") != "other" or (n.get("id"), n.get("at"), n.get("scale"), n.get("turn")) != a: return
            if n.get("away") != r: n["away"] = r; self.w.history.absorb(); self.w.timer.start(); self.engine_show()
        self.sweeping.ask(lambda: engine.in_the_way(steps.car_file(car, self.w.doc), hood, *a, own), end)
    def gone(self):
        """what is hidden with the choices of this page: [parts]"""
        d = self.w.doc; e = d.get("engine") or {"mode": "file"}; return (self.parts("engine")+(e.get("away", []) if e["mode"] == "other" else []) if e["mode"] != "file" else [])+(self.parts("roof") if kinds.body(d).get("roof") == "off" else [])
    def hide_gone(self):
        v = self.w.view
        for n, m, t in Choice(v.scene, self.gone()).marks(): v.set_role((n, m), "hidden") if t is None else v.set_triangles_role(n, m, t, "hidden")
    def engine_show(self):
        """own engine shown or hidden, the other one put in its place"""
        if self.w.doc and self.w.view.scene: self.w.roles(); self.engine_place()
    def engine_place(self):
        import engine
        e = self.w.doc.get("engine") or {"mode": "file"}; x = next((x for x in engine.library() if x["id"] == e.get("id")), None) if e["mode"] == "other" and e.get("at") else None; self.w.view.set_engine(x["glb"] if x else None, e.get("at") or [0, 0, 0], e.get("scale", 1.), e.get("turn", 0.))
    def clip(self):
        if not self.w.doc: return
        e = self.w.doc.get("engine") or {"mode": "file"}; car = self.w.car
        if e["mode"] != "other" or not e.get("at"): self.clip_say = ""; self.w.view.mark_engine_clip(None); return self.eclip.setText("")
        import engine
        room = self.space(); a = (e["id"], list(e["at"]), e["scale"], e["turn"])
        def end(r):
            if r is None or car != self.w.car or not self.w.doc or (self.w.doc.get("engine") or {}).get("mode") != "other": return
            t, say = r; self.clip_say = "The engine sticks out"+say[10:] if say.startswith("Sticks out") else ""; self.w.view.mark_engine_clip(t); self.eclip.setText(say); self.eclip.setObjectName("warn" if self.clip_say else "dim"); self.eclip.style().polish(self.eclip)
        self.clipping.ask(lambda: engine.clip(a[0], room(), *a[1:]), end)
