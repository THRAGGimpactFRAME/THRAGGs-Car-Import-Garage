"""liverymaker.py: the page Curated Liveries. A livery editor: stripes, flames, checkers, shapes, numbers, text and own pictures,
live on the car. curated.py draws them; they are saved as ordinary layers of liveries.json, so the build and undo need nothing new.
"My designs" (folder liverydesigns) puts a design on other cars; it is placed by the parts of the car's size."""
import base64
import hashlib
import io
import json
import re
import sys
import uuid
from pathlib import Path

import numpy as np
from PIL import Image
from PySide6.QtCore import QProcess, QSize, Qt, QTimer
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import QCheckBox, QComboBox, QFileDialog, QLineEdit, QListWidget, QMenu, QPushButton, QVBoxLayout, QWidget

import colors
import curated
import materialsdata
from materialspage import finish_words
import originalpaint
import steps
from toolpages import ToolPage
from ui import Slide, button, grid, label, row

LIBRARY = steps.ROOT/"liverydesigns"
MOST = 20                                       # designs on one car
NO_COLOR = "No color"
ABOUT = dict(stripes="Stripes", checker="Squares across", flames="Tongues of flame", splash="Drops", fade="Steps", shape="How many")


def _safe(name):
    return re.sub(r"[^A-Za-z0-9 _()-]+", "", name).strip()[:40] or "livery"


class Curated(ToolPage):
    ID = "curated"; TITLE = "Curated Liveries"; ORDER = 36
    HINT = "Make your own liveries. Each one can be chosen in the game's mod shop."
    WORDS = ("livery", "stripes", "flames", "checker", "number", "design", "decal", "sticker", "wrap")

    def __init__(self, win):
        super().__init__(win)
        self.design = None                      # the design being worked on (a copy; the car has it in its layers)
        self.at = 0                             # the chosen part of it
        self.quiet = False
        self.car_of = None
        self.tidied = set()
        self.timer = QTimer(self, singleShot=True, interval=140)
        self.timer.timeout.connect(self.apply)
        self.key = ""
        v = QVBoxLayout(self); v.setContentsMargins(0, 0, 0, 0); v.setSpacing(7)

        # ---- the painting the car file brings (also for the Trackhawks, which take no curated liveries) ----
        self.see = False                        # the preview shows that painting, not a design
        self.was_on = ("", False)               # (car, painting on it) when the box was filled last
        self.looking, self.nothing, self.hidden = {}, set(), {}      # cars being looked at, cars where that failed, parts taken out of the preview
        self.orig = QWidget(); self.orig.setObjectName("inner"); v.addWidget(self.orig); self.orig.hide()
        o = QVBoxLayout(self.orig); o.setContentsMargins(0, 0, 0, 0); o.setSpacing(6)
        o.addWidget(label("Original paint", "h2"))
        self.orig_say = label("", "dim"); o.addWidget(self.orig_say)
        self.orig_which = QComboBox(); self.orig_which.activated.connect(lambda _: (self.show_original(True), self.fill_original())); o.addWidget(self.orig_which)
        self.orig_offer = QCheckBox("Offer it in the mod shop"); self.orig_offer.toggled.connect(self.offer); o.addWidget(self.orig_offer)
        self.orig_start = QCheckBox("A new car starts with it"); self.orig_start.toggled.connect(self.starts); o.addWidget(self.orig_start)
        self.orig_see = QPushButton("Show it on the car"); self.orig_see.setObjectName("seg"); self.orig_see.setCheckable(True); self.orig_see.clicked.connect(self.show_original); o.addWidget(self.orig_see)

        self.why = label("", "dim"); v.addWidget(self.why)
        self.all = QWidget(); self.all.setObjectName("inner"); v.addWidget(self.all); v.addStretch()
        v = QVBoxLayout(self.all); v.setContentsMargins(0, 0, 0, 0); v.setSpacing(7)

        # ---- the designs of this car ----
        self.pick = QComboBox(); self.pick.activated.connect(self.picked); v.addWidget(self.pick)
        self.new = QPushButton("New design"); m = QMenu(self.new); m.addAction("Empty", lambda: self.add_design(None))
        for n in [r[0] for r in curated.READY]: m.addAction(n, lambda n=n: self.add_design(n))
        self.new.setMenu(m)
        self.copy_b = button("Copy", self.copy_design); self.del_b = button("Delete", self.delete_design)
        v.addLayout(row(self.new, self.copy_b, self.del_b))
        self.mine = QPushButton("My designs"); self.mine_menu = QMenu(self.mine); self.mine_menu.aboutToShow.connect(self.fill_mine); self.mine.setMenu(self.mine_menu)
        v.addLayout(row(self.mine, button("Open a file…", self.open_file, tip_="A design that was saved as a file.")))
        self.none = label("This car has no curated livery yet. Start with \"New design\".", "dim"); v.addWidget(self.none)
        self.edit = QWidget(); self.edit.setObjectName("inner"); v.addWidget(self.edit)
        v = QVBoxLayout(self.edit); v.setContentsMargins(0, 0, 0, 0); v.setSpacing(7)
        v.addWidget(label("Name in the mod shop", "h2"))
        self.name = QLineEdit(); self.name.setMaxLength(32); self.name.editingFinished.connect(self.renamed); v.addWidget(self.name)
        v.addLayout(row(button("Keep for other cars", self.keep, tip_="Saved to \"My designs\"."), button("Save as a file…", self.save_file)))

        # ---- colors ----
        v.addWidget(label("Colors", "h2"))
        v.addWidget(label("In the mod shop each of these can be changed, on the pages \"Custom Livery … Color\".", "small"))
        self.over = label("", "warn"); v.addWidget(self.over)
        self.paint, self.finish = [], []
        for k, n in enumerate(("Color 1", "Color 2", "Color 3", "Color 4", "Outline")):
            b = QPushButton(); b.setMenu(self.color_menu(k)); f = QComboBox(); f.setFixedWidth(112); f.activated.connect(lambda _, k=k: self.set_finish(k))
            name = label(n, "", False); name.setFixedWidth(58); v.addLayout(row(name, b, f)); self.paint.append(b); self.finish.append(f)

        # ---- the parts of the design ----
        v.addWidget(label("Parts of the design", "h2"))
        self.list = QListWidget(); self.list.setObjectName("box"); self.list.setFixedHeight(128); self.list.currentRowChanged.connect(self.chose); v.addWidget(self.list)
        self.add = QPushButton("Add"); m = QMenu(self.add)
        for k, n in curated.TYPES: m.addAction(n, lambda k=k: self.add_part(k))
        self.add.setMenu(m)
        self.dup_b = button("Copy", self.copy_part); self.up_b = button("Up", lambda: self.move(-1), tip_="Lies lower."); self.down_b = button("Down", lambda: self.move(1), tip_="Lies higher, over the others."); self.gone_b = button("Remove", self.remove_part)
        v.addLayout(row(self.add, self.dup_b, self.gone_b))
        v.addLayout(row(self.up_b, self.down_b))

        # ---- the chosen part ----
        self.part = QWidget(); self.part.setObjectName("inner"); v.addWidget(self.part)
        p = QVBoxLayout(self.part); p.setContentsMargins(0, 0, 0, 0); p.setSpacing(6)
        p.addWidget(label("Click on the car to move the chosen part there.", "small"))
        self.on = QComboBox(); [self.on.addItem(n, k) for k, n in curated.PLACES.items()]; self.on.activated.connect(lambda _: self.set("on", self.on.currentData(), True)); p.addWidget(self.on)
        self.text = QLineEdit(); self.text.setMaxLength(30); self.text.textEdited.connect(lambda t: self.set("text", t)); p.addWidget(self.text)
        self.font_ = QComboBox(); self.font_.addItems(sorted({f for f in QFontDatabase.families() if not f.startswith("@")})); self.font_.activated.connect(lambda _: self.set("font", self.font_.currentText())); p.addWidget(self.font_)
        self.bold = self.check("Bold", "bold"); self.italic = self.check("Slanted", "italic"); self.row_style = row(self.bold, self.italic, None); p.addLayout(self.row_style)
        self.shape = QComboBox(); [self.shape.addItem(n, k) for k, n in curated.SHAPES]; self.shape.activated.connect(lambda _: self.set("shape", self.shape.currentData(), True)); p.addWidget(self.shape)
        self.plate = QComboBox(); [self.plate.addItem(n, k) for k, n in (("circle", "On a round plate"), ("square", "On a square plate"), ("none", "No plate"))]; self.plate.activated.connect(lambda _: self.set("plate", self.plate.currentData())); p.addWidget(self.plate)
        self.picture_b = button("Choose a picture…", self.choose_picture); p.addWidget(self.picture_b)
        self.own_colors = self.check("Keep the colors of the picture", "keep"); p.addWidget(self.own_colors)
        self.sliders = {}
        for key, name, lo, hi, unit, by, scale, start in (("x", "Along the car", -20, 120, " %", 1, 100, None), ("y", "Height", -20, 120, " %", 1, 100, None), ("size", "Size", 2, 140, " %", 1, 100, None),
                                                          ("stretch", "Stretch", 5, 400, " %", 1, 100, 100), ("turn", "Turn", -180, 180, "°", 1, 1, 0), ("n", "Count", 1, 40, "", 1, 1, None),
                                                          ("gap", "Gap", 0, 300, " %", 1, 100, None), ("edge", "Outline width", 4, 60, " mm", 1, 1000, 15)):
            s = Slide(name, lo, hi, unit, by, start, 0, big=False)
            s.slider.valueChanged.connect(lambda x, key=key, s=s, scale=scale: self.slid(key, s.shown(x)/scale))
            s.exact.connect(lambda x, key=key, scale=scale: self.set(key, x/scale))
            self.sliders[key] = s; p.addWidget(s)
        self.fill_a, self.fill_b = QComboBox(), QComboBox()
        self.fill_a.addItems(["Color 1", "Color 2", "Color 3", "Color 4"]); self.fill_b.addItems(["No second color", "Color 1", "Color 2", "Color 3", "Color 4"])
        self.fill_a.activated.connect(lambda i: self.set("a", i)); self.fill_b.activated.connect(lambda i: self.set("b", i-1))
        p.addLayout(row(self.fill_a, self.fill_b))
        self.line = self.check("Outline", "line"); p.addWidget(self.line)
        self.dots = self.check("Dots instead of bars", "dots"); p.addWidget(self.dots)
        self.fade = self.check("Getting smaller to the back", "fade"); p.addWidget(self.fade)
        self.shuffle_b = button("Another shape", self.shuffle); p.addWidget(self.shuffle_b)

        v.addWidget(label("Look at it from", "h2"))
        v.addLayout(grid([button(n, lambda k=k: self.look(k), "view") for k, n in (("left", "Left"), ("right", "Right"), ("top", "Top"), ("front", "Front"), ("rear", "Back"), ("three", "Angle"))], 3, 4))
        self.count = label("", "small"); v.addWidget(self.count)

    # ---------- reading the car ----------
    def usable(self):
        w = self.win
        return bool(getattr(w, "car", None) and w.doc and w.doc.get("pictures") is not False)      # the Trackhawks: a build takes no added pictures

    def show_car(self):
        self.timer.stop()
        w = self.win
        if self.car_of != getattr(w, "car", None):
            self.hidden = {}                          # another car, another 3D file
            self.see = bool(getattr(w, "car", None)) and bool(originalpaint.names_on(w.liveries)) and not curated.designs(w.liveries)
        self.fill_original()
        ok = self.usable()
        self.all.setVisible(ok); self.why.setVisible(not ok)
        if not ok:
            self.design = None
            self.car_of = getattr(w, "car", None)
            self.why.setText("Choose a car first." if not getattr(w, "car", None) else
                             "This car has its own liveries in the mod shop. To make curated ones for a Trackhawk, add its car file once more with \"Add a car file\"." if w.doc and w.doc.get("pictures") is False else
                             "This car cannot take curated liveries yet.")
            if self.isVisible():
                self.preview()
            return
        if self.car_of != w.car:
            self.car_of, self.design, self.at = w.car, None, 0
            if str(w.car) not in self.tidied:          # first visit of this run: no undo step can ask for an older picture
                self.tidied.add(str(w.car))
                curated.tidy(w.car, w.liveries)
        have = curated.designs(w.liveries)
        was = self.design and self.design["id"]
        self.design = next((d for d in have if d["id"] == was), have[0] if have else None)
        self.fill()
        if self.isVisible():
            self.preview()

    def enter(self):
        self.show_car()
        self.preview()

    def leave(self):
        if self.timer.isActive():
            self.apply()
        self.unhide()
        if hasattr(self.win, "draw"):
            self.win.draw()                     # the preview of the window again

    def preview(self):
        """this design alone on the car (and the logos), as in the game; or the car file's own painting"""
        w = self.win
        if not getattr(w, "car", None) or not w.doc or not w.view.scene:
            return
        own = self.painting() if self.see else []
        if not own and not self.usable():
            self.unhide()
            if hasattr(w, "draw"):
                w.draw()
            return
        d = self.design
        no_edge = d and not d["edge"]
        logos = [l for l in w.liveries if l.get("kind") == "logo"]
        now = logos+own if own else logos+[l for l in w.liveries if d and l.get("cur") == d["id"] and not (no_edge and str(l.get("areas", "")).endswith("_2.png"))]
        self.hide_parts(bool(own))
        self.win.view.set_liveries(now, self.win.car)
        self.win.view.set_active_livery(None)

    # ---------- the painting of the car file ----------
    def painting(self):
        """the layers of the chosen painting (on the car or not yet)"""
        w = self.win
        names = originalpaint.names_on(w.liveries) or originalpaint.offered(w.car) or []
        if not names:
            return []
        name = self.orig_which.currentText() if self.orig_which.currentText() in names else names[0]
        return originalpaint.put(w.car, [l for l in w.liveries if originalpaint.is_original(l)], [name])

    def hide_parts(self, painting):
        """as in the game: the model's own sheets of the painting belong to it, and a one-color drawing of it goes while it is on"""
        view, w = self.win.view, self.win
        self.unhide()
        signs = originalpaint.signs(w.car) if originalpaint.names_on(w.liveries) or painting else set()
        if not signs:
            return
        for i, m in enumerate(view.scene.materials):
            name = m.name.lower()
            if name.startswith("vehicle_decal") and any(x in name.split() for x in signs) or painting and name.startswith(("carpaint livery", "carpaint zone edge_hawk")):
                self.hidden[i] = view._mat_roles.get(i)
                view.set_role(i, "hidden")

    def unhide(self):
        view = self.win.view
        if view.scene:
            for i, before in self.hidden.items():
                if i < len(view.scene.materials) and view.role_of(None, i) == "hidden":
                    view.set_role(i, before)
        self.hidden = {}

    def fill_original(self):
        w = self.win
        car = getattr(w, "car", None) if w.doc else None
        on = originalpaint.names_on(w.liveries) if car else []
        names = originalpaint.offered(car) if car else []
        if names is None and not on and str(car) not in self.nothing and originalpaint.has_file(car):
            self.orig.show(); self.orig_say.setText("Looking in the car file for a painting of its own. This takes about a minute.")
            for x in (self.orig_offer, self.orig_start, self.orig_which, self.orig_see):
                x.hide()
            if self.isVisible():
                self.look_for(car)
            return
        names = list(dict.fromkeys([*(names or []), *on]))
        if self.was_on != (str(car), tuple(on)):       # offered or taken back (also by Undo): the preview follows
            if self.was_on[0] == str(car):
                self.see = bool(on)
            self.was_on = str(car), tuple(on)
        self.orig.setVisible(bool(names))                 # a car without a painting of its own: nothing is offered
        if not names:
            return
        self.orig_say.setText("The car file brings its own painting. In the mod shop it stands on the page \"Curated Liveries\", next to \"None\"." if len(names) == 1 else
                              f"The car file brings {len(names)} paintings of its own. Choose one to look at it; each can be offered on the mod shop page \"Curated Liveries\".")
        quiet, self.quiet = self.quiet, True
        now = self.orig_which.currentText()
        now = now if now in names else (on or names)[0]
        self.orig_which.clear(); self.orig_which.addItems(names); self.orig_which.setCurrentText(now)
        self.orig_offer.setChecked(now in on); self.orig_start.setChecked(now == self.starting())
        self.orig_start.setEnabled(now in on); self.orig_see.setChecked(self.see)
        self.orig_offer.show(); self.orig_start.show(); self.orig_see.show(); self.orig_which.setVisible(len(names) > 1)
        self.quiet = quiet

    def starting(self):
        """the painting a new car starts with, None when it starts with another livery or with none"""
        w = self.win
        first = next((l for l in w.liveries if l.get("kind", "livery") == "livery" and l.get("visible") is not False), None)
        return first.get("design") if first and originalpaint.is_original(first) and not (w.doc.get("look") or {}).get("no_livery") else None

    def look_for(self, car):
        """the car file is read beside the window (a process of its own: it takes memory for a short while only)"""
        key = str(car)
        if key in self.looking:
            return
        p = self.looking[key] = QProcess(self)
        p.setProcessChannelMode(QProcess.MergedChannels)
        p.finished.connect(lambda code, *_: self.looked(key, car, code))
        p.errorOccurred.connect(lambda e: self.looked(key, car, 1) if e == QProcess.FailedToStart else None)
        quiet = Path(sys.executable).with_name("pythonw.exe")      # no black window beside the launcher
        p.start(str(quiet) if quiet.is_file() else sys.executable, ["-B", str(Path(originalpaint.__file__)), key])

    def looked(self, key, car, code):
        p = self.looking.pop(key, None)
        if p is None:
            return
        try:
            if code or originalpaint.offered(car) is None:
                self.nothing.add(key)
                print("original paint:", bytes(p.readAll()).decode("utf-8", "replace")[-2000:])
            p.deleteLater()
        except RuntimeError:                      # the window is closing: the process object is gone already
            return
        if getattr(self.win, "car", None) == car:
            self.fill_original()

    def offer(self, on):
        """the chosen painting into the mod shop, or out of it; the first one that is offered is also what a new car starts with"""
        w = self.win
        name = self.orig_which.currentText()
        if self.quiet or not w.doc or not name:
            return
        before = originalpaint.names_on(w.liveries)
        names = [n for n in before if n != name]+([name] if on else [])
        start = not before or originalpaint.is_original(next((l for l in w.liveries if l.get("kind", "livery") == "livery"), {}))
        self.place_paintings(names, start)
        self.see = on
        self.done("original-"+("on" if on else "off"))
        self.fill_original()

    def starts(self, on):
        w = self.win
        name = self.orig_which.currentText()
        names = originalpaint.names_on(w.liveries)
        if self.quiet or not w.doc or name not in names:
            return
        self.place_paintings([name]+[n for n in names if n != name] if on else names, on)
        self.done("original-start"+str(int(on)))
        self.fill_original()

    def place_paintings(self, names, start):
        """these paintings of the car file into liveries.json and what goes with them: the model's sheets of it, the start without any livery"""
        w = self.win
        w.liveries[:] = originalpaint.put(w.car, w.liveries, names, start)
        if names:
            w.doc["curated"] = {"sheets": sorted(originalpaint.signs(w.car))}      # the build takes the model's sheets of it off the body
        else:
            w.doc.pop("curated", None)
        other = any(l.get("kind", "livery") == "livery" and not originalpaint.is_original(l) for l in w.liveries)
        self.none_at_start(bool(names) and not start and not other)

    def none_at_start(self, none):
        """no other livery to start with: the new car starts without one (startlook.py tells the game)"""
        doc = self.win.doc
        if none:
            doc.setdefault("look", {})["no_livery"] = 1
        elif "look" in doc:
            doc["look"].pop("no_livery", None)

    def show_original(self, on):
        if self.timer.isActive():
            self.apply()
        self.see = bool(on)
        self.orig_see.setChecked(self.see)
        self.preview()

    # ---------- filling the controls ----------
    def fill(self):
        self.quiet = True
        have = curated.designs(self.win.liveries)
        self.pick.clear()
        for d in have:
            self.pick.addItem(d["name"], d["id"])
        d = self.design
        self.pick.setVisible(bool(have)); self.none.setVisible(not d); self.edit.setVisible(bool(d))
        self.copy_b.setEnabled(bool(d) and len(have) < MOST); self.del_b.setEnabled(bool(d)); self.new.setEnabled(len(have) < MOST)
        if d:
            self.pick.setCurrentIndex(self.pick.findData(d["id"]))
            if not self.name.hasFocus():
                self.name.setText(d["name"])
            for k in range(5):
                pair = d["edge"] if k == 4 else d["colors"][k]
                b, f = self.paint[k], self.finish[k]
                b.setText(pair[0] if pair else NO_COLOR)
                b.setIcon(colors.dot("#"+materialsdata.shade(*pair), 14) if pair else colors.dot("#00000000", 14))
                f.clear()
                for x in materialsdata.finishes_of(pair[0]) if pair else []:
                    if x != materialsdata.BRUSHED:          # a surface of the car, not a paint of a design
                        f.addItem(finish_words(pair[0], x), x)
                f.setCurrentIndex(f.findData(pair[1]) if pair else -1); f.setEnabled(f.count() > 1)
            self.list.clear()
            kinds = dict(curated.TYPES)
            for l in d["layers"]:
                more = f" \"{l['text']}\"" if l["type"] in ("text", "number") else f": {dict(curated.SHAPES)[l['shape']]}" if l["type"] == "shape" else ""
                self.list.addItem(f"{kinds[l['type']]}{more}  ·  {curated.PLACES[l['on']].split(' (')[0]}")
            self.at = max(0, min(self.at, len(d["layers"])-1))
            self.list.setCurrentRow(self.at if d["layers"] else -1)
            self.fill_part()
        said = ((self.win.doc or {}).get("materials") or {}).get("areas") or {}          # the page Materials comes first (curated.start_lines)
        names = dict(livery_main="Color 1", livery_alt1="Color 2", livery_alt2="Color 3", livery_alt3="Color 4", livery_edge="Outline")
        first = [n for z, n in names.items() if z in said]
        self.over.setText(f"The page Materials sets the start of {' and '.join(first)}: a new car starts with that, not with the color here." if first else "")
        self.over.setVisible(bool(first and d))
        self.count.setText(f"{len(have)} curated liver{'y' if len(have) == 1 else 'ies'} on this car (at most {MOST}).")
        self.quiet = False

    def now(self):
        d = self.design
        return d["layers"][self.at] if d and 0 <= self.at < len(d["layers"]) else None

    def fill_part(self):
        l = self.now()
        quiet, self.quiet = self.quiet, True
        self.part.setVisible(bool(l))
        for b in (self.dup_b, self.up_b, self.down_b, self.gone_b):
            b.setEnabled(bool(l))
        if l:
            kind = l["type"]
            self.up_b.setEnabled(self.at > 0); self.down_b.setEnabled(self.at < len(self.design["layers"])-1)
            self.on.setCurrentIndex(self.on.findData(l["on"]))
            for w, show in ((self.text, kind in ("text", "number")), (self.font_, kind in ("text", "number")), (self.bold, kind in ("text", "number")), (self.italic, kind in ("text", "number")),
                            (self.shape, kind == "shape"), (self.plate, kind == "number"), (self.picture_b, kind == "picture"), (self.own_colors, kind == "picture"),
                            (self.dots, kind == "fade"), (self.fade, kind == "checker"), (self.shuffle_b, kind in ("flames", "splash"))):
                w.setVisible(show)
            if "text" in l and not self.text.hasFocus():
                self.text.setText(l["text"])
            if "font" in l:
                self.font_.setCurrentText(l["font"])
            self.bold.setChecked(bool(l.get("bold", True))); self.italic.setChecked(bool(l.get("italic")))
            if "shape" in l:
                self.shape.setCurrentIndex(self.shape.findData(l["shape"]))
            if "plate" in l:
                self.plate.setCurrentIndex(self.plate.findData(l["plate"]))
            if kind == "picture":
                self.picture_b.setText("Choose another picture…" if l["image"] else "Choose a picture…")
            self.own_colors.setChecked(bool(l.get("keep"))); self.dots.setChecked(bool(l.get("dots"))); self.fade.setChecked(bool(l.get("fade"))); self.line.setChecked(bool(l["line"]))
            side = l["on"]
            self.sliders["x"].name.setText("Left to right" if side in ("front", "rear") else "Front to back")
            self.sliders["y"].name.setText("Left to right" if side == "top" else "Height")
            many = kind in ("stripes", "checker", "flames", "splash", "fade") or kind == "shape" and l["shape"] in ("chevrons", "slashes")
            self.sliders["n"].setVisible(many); self.sliders["n"].name.setText(ABOUT.get(kind, "Count"))
            self.sliders["gap"].setVisible(kind == "stripes")
            self.sliders["edge"].setVisible(l["line"])
            for key, s in self.sliders.items():
                if key in l:
                    scale = dict(x=100, y=100, size=100, stretch=100, gap=100, edge=1000).get(key, 1)
                    s.show_exact(round(float(l[key])*scale))
            colored = not (kind == "picture" and l["keep"])
            self.fill_a.setVisible(colored); self.fill_b.setVisible(colored and kind not in ("text", "picture", "stripes") or kind == "stripes")
            self.fill_a.setCurrentIndex(l["a"]); self.fill_b.setCurrentIndex(l["b"]+1)
        self.quiet = quiet

    def chose(self, i):
        if not self.quiet and i >= 0:
            self.at = i
            self.fill_part()

    # ---------- changes ----------
    def changed(self, key):
        """draw it again soon (a slider that is still moving draws once)"""
        self.key = key
        self.timer.start()

    def apply(self):
        self.timer.stop()
        if not self.design or not self.usable():
            return
        self.see = False
        self.orig_see.setChecked(False)
        try:
            new, self.design = curated.put(self.win.car, self.win.liveries, self.design)
        except (OSError, ValueError) as e:
            self.win.hint(f"The design could not be drawn: {e}")
            return
        self.win.liveries[:] = new
        self.done("curated-"+self.key)

    def done(self, key):
        if hasattr(self.win, "livery_list"):
            self.win.livery_list()
        self.win.touched(key)
        self.preview()
        self.fill_list_only()

    def fill_list_only(self):
        d = self.design
        if d and self.pick.findData(d["id"]) < 0:
            self.fill()
        elif d:
            self.pick.setItemText(self.pick.findData(d["id"]), d["name"])

    def set(self, key, value, refill=False):
        l = self.now()
        if self.quiet or not l or l.get(key) == value:
            return
        l[key] = value
        if refill or key in ("on", "text", "line", "keep", "b"):
            self.fill()
        self.changed(f"{key}{self.at}")

    def slid(self, key, value):
        self.set(key, int(value) if key == "n" else value)

    def check(self, text, key):
        c = QCheckBox(text)
        c.toggled.connect(lambda on: self.set(key, on))
        return c

    def shuffle(self):
        l = self.now()
        if l:
            self.set("seed", (int(l.get("seed", 1))*37+11) % 9973)

    # ---------- colors ----------
    def color_menu(self, k):
        m = QMenu(self)
        if k == 4:
            m.addAction(NO_COLOR, lambda: self.set_color(k, None))
        for c in materialsdata.table()["colors"]:
            m.addAction(colors.dot("#"+c["rgb"], 14), c["name"], lambda n=c["name"], k=k: self.set_color(k, n))
        return m

    def set_color(self, k, name):
        d = self.design
        if not d:
            return
        old = d["edge"] if k == 4 else d["colors"][k]
        finish = old[1] if old and name and old[1] in materialsdata.finishes_of(name) else "Standard"
        pair = [name, finish] if name else None
        if k == 4:
            d["edge"] = pair
            if not name:
                self.win.hint("No color: the outline stays off. It can be bought in the mod shop, on the page \"Custom Livery Outline Color\".")
        else:
            d["colors"][k] = pair
        self.fill(); self.changed(f"color{k}")

    def set_finish(self, k):
        d = self.design
        pair = d and (d["edge"] if k == 4 else d["colors"][k])
        if pair:
            pair[1] = self.finish[k].currentData() or "Standard"
            self.fill(); self.changed(f"finish{k}")

    # ---------- parts ----------
    def add_part(self, kind):
        d = self.design
        if not d or len(d["layers"]) >= 40:
            return
        l = curated.new_layer(kind)
        if kind in ("stripes",):
            l.update(on="top", y=.5)
        d["layers"].append(l); self.at = len(d["layers"])-1
        self.fill(); self.changed("add")
        if kind == "picture":
            self.choose_picture()

    def copy_part(self):
        l = self.now()
        if l and len(self.design["layers"]) < 40:
            self.design["layers"].insert(self.at+1, dict(l, x=min(1.2, l["x"]+.05))); self.at += 1
            self.fill(); self.changed("copy")

    def move(self, by):
        d, l = self.design, self.now()
        if l and 0 <= self.at+by < len(d["layers"]):
            d["layers"].pop(self.at); self.at += by; d["layers"].insert(self.at, l)
            self.fill(); self.changed("order")

    def remove_part(self):
        if self.now():
            self.design["layers"].pop(self.at); self.at = max(0, self.at-1)
            self.fill()
            if not self.design["layers"]:
                self.win.hint("The design is empty now: it is taken off the car. Undo brings it back.")
                self.win.liveries[:] = curated.remove(self.win.liveries, self.design["id"]); self.done("curated-empty")
            else:
                self.changed("remove")

    def choose_picture(self):
        l = self.now()
        if not l:
            return
        f, _ = QFileDialog.getOpenFileName(self, "Choose a picture", "", "Pictures (*.png *.jpg *.jpeg *.bmp *.webp)")
        if not f:
            return
        try:
            with open(f, "rb") as h:
                l["image"] = self.own_picture(h.read())
        except (OSError, ValueError, Image.DecompressionBombError):
            self.win.hint("That picture could not be read.")
            return
        self.fill(); self.changed("picture")

    def own_picture(self, data):
        """the picture inside the car's folder (at most 1400 pixels, under a name made of what is in it)"""
        with Image.open(io.BytesIO(data)) as im:
            im = im.convert("RGBA")
            im.thumbnail((1400, 1400))
            b = io.BytesIO(); im.save(b, "PNG")
        data = b.getvalue()
        rel = f"livery/cur_own_{hashlib.sha1(data).hexdigest()[:14]}.png"
        f = self.win.car/rel
        f.parent.mkdir(parents=True, exist_ok=True)
        if not f.is_file():
            f.write_bytes(data)
        return rel

    # ---------- designs ----------
    def picked(self, i):
        if self.timer.isActive():
            self.apply()
        id_ = self.pick.itemData(i)
        self.design = next((d for d in curated.designs(self.win.liveries) if d["id"] == id_), self.design)
        self.at = 0
        self.see = False
        self.orig_see.setChecked(False)
        self.fill(); self.preview()

    def put_new(self, d, key):
        if self.timer.isActive():
            self.apply()
        self.design, self.at = d, 0
        self.key = key
        self.apply()
        self.fill()

    def add_design(self, ready):
        if len(curated.designs(self.win.liveries)) >= MOST:
            return
        d = curated.ready(ready) if ready else curated.new_design("My livery", [curated.new_layer("stripes")])
        d["name"] = curated.free_name(self.win.liveries, d["name"])
        self.put_new(d, "new"+d["id"])

    def copy_design(self):
        if self.design:
            d = json.loads(json.dumps(self.design))
            d["id"] = uuid.uuid4().hex[:6]
            d["name"] = curated.free_name(self.win.liveries, d["name"])
            self.put_new(d, "new"+d["id"])

    def delete_design(self):
        d = self.design
        if not d:
            return
        self.timer.stop()
        self.win.liveries[:] = curated.remove(self.win.liveries, d["id"])
        self.design, self.at = next(iter(curated.designs(self.win.liveries)), None), 0
        self.done("curated-delete"+d["id"])
        self.fill(); self.preview()
        self.win.hint(f"\"{d['name']}\" is off this car. Undo brings it back.")

    def renamed(self):
        d, n = self.design, self.name.text().replace("|", " ").strip()
        if d and n and n != d["name"]:
            d["name"] = n
            self.key = "name"; self.apply(); self.fill()

    # ---------- my designs and files ----------
    def packed(self):
        """the design with its own pictures inside, as one text"""
        d = json.loads(json.dumps(self.design))
        pictures = {}
        for l in d["layers"]:
            f = self.win.car/l["image"] if l.get("image") else None
            if f and f.is_file():
                pictures[l["image"]] = base64.b64encode(f.read_bytes()).decode("ascii")
        return json.dumps({"livery-design": 1, "design": d, "pictures": pictures}, indent=1)

    def unpack(self, path):
        if Path(path).stat().st_size > 40 << 20:
            raise ValueError("The file is too big.")
        x = json.loads(Path(path).read_text(encoding="utf-8"))
        if not isinstance(x, dict) or x.get("livery-design") != 1:
            raise ValueError("This is not a livery design.")
        raw = x["design"]
        names = {}
        for l in raw.get("layers", [])[:40]:
            old = l.get("image") if isinstance(l, dict) else None
            if old and old in x.get("pictures", {}):
                names.setdefault(old, self.own_picture(base64.b64decode(x["pictures"][old])))
                l["image"] = names[old]
        d = curated.clean(raw)
        d["id"] = uuid.uuid4().hex[:6]
        return d

    def keep(self):
        d = self.design
        if not d:
            return
        try:
            LIBRARY.mkdir(exist_ok=True)
            (LIBRARY/f"{_safe(d['name'])}.json").write_text(self.packed(), encoding="utf-8")
        except OSError:
            self.win.hint("The design could not be saved: the disk is full or the file is in use.")
            return
        self.win.hint(f"Kept as \"{_safe(d['name'])}\" in \"My designs\". Open another car and take it from there.")

    def fill_mine(self):
        m = self.mine_menu
        m.clear()
        files = sorted(LIBRARY.glob("*.json")) if LIBRARY.is_dir() else []
        for f in files:
            m.addAction(f.stem, lambda f=f: self.load(f))
        if not files:
            m.addAction("Nothing kept yet").setEnabled(False)

    def load(self, path):
        if not self.usable() or len(curated.designs(self.win.liveries)) >= MOST:
            return
        try:
            d = self.unpack(path)
        except (OSError, ValueError, KeyError, TypeError, AttributeError, Image.DecompressionBombError) as e:
            self.win.hint(str(e) if isinstance(e, ValueError) else "That design could not be read.")
            return
        d["name"] = curated.free_name(self.win.liveries, d["name"])
        self.put_new(d, "new"+d["id"])

    def open_file(self):
        f, _ = QFileDialog.getOpenFileName(self, "Open a livery design", "", "Livery design (*.json)")
        if f:
            self.load(f)

    def save_file(self):
        if not self.design:
            return
        f, _ = QFileDialog.getSaveFileName(self, "Save the design as a file", _safe(self.design["name"])+".json", "Livery design (*.json)")
        if f:
            try:
                Path(f).write_text(self.packed(), encoding="utf-8")
                self.win.hint("Saved. Give the file to anybody who uses this launcher.")
            except OSError:
                self.win.hint("The file could not be written.")

    # ---------- the car ----------
    def look(self, k):
        (getattr(self.win, "look", None) or self.win.view.look)(k)

    def clicked(self, node, material, point, keys):
        l = self.now()
        if not l or not self.design:
            return False
        lo, hi = curated.box(self.win.car)
        x, y, z = (np.asarray(point, float)-lo)/(hi-lo)
        if l["on"] == "top":
            new = dict(x=float(z), y=float(x))
        elif l["on"] in ("front", "rear"):
            new = dict(x=float(x), y=float(y))
        else:
            new = dict(x=float(z), y=float(y))
        l.update({k: round(v, 3) for k, v in new.items()})
        self.fill_part(); self.changed(f"place{self.at}")
        return True
