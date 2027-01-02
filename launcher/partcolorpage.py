"""partcolorpage.py: the page Part colors. Chosen parts of the body get a color and a material of their own, with their own rows in the mod shop;
the first one is the secondary body color. Saved in launcher.json as "partcolors" (ready-made cars: handcar.json) and built in by partcolordata.py."""
import json
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QCheckBox, QComboBox, QGridLayout, QHBoxLayout, QLineEdit, QMenu, QPushButton, QVBoxLayout, QWidget

import colors
import materialsdata
import partcolordata as data
import steps
import view3d
from toolpages import ToolPage
from ui import Task, button, emptied, label

# how the preview shows a finish and a surface: (metal, roughness, clear coat)
LOOK = dict(Solid=(0., .3, 1.), Metallic=(.5, .3, 1.), Matte=(0., .85, 0.), Chrome=(1., .05, 0.))
SURFACE_LOOK = dict(carbon=(0., .28, 1.), forged=(0., .28, 1.), brushed=(.75, .42, .3), plastic=(0., .75, 0.))
NAMES_TO_TRY = ("Roof Color", "Mirror Color", "Accent Color", "Trim Color", "Hood Color", "Stripe Color", "Detail Color", "Extra Color")
STORE = steps.ROOT/"appdata"/"partcolor-preview.glb"


def lin(h):
    v = [int(h[i:i+2], 16)/255 for i in (0, 2, 4)]
    return [x/12.92 if x <= .04045 else ((x+.055)/1.055)**2.4 for x in v]


def shade(zone):
    return materialsdata.shade(zone["color"], zone["finish"])


def finish_words(color, finish):
    return materialsdata.color(color)["standard"] if finish == "Standard" else {"Matte": "Matte Black"}.get(finish, finish)


class Preview(view3d.CarView):
    """the car as its file is, with the zones in their color and surface"""

    def __init__(self):
        super().__init__()
        self.want = None                        # (zones, paint material numbers, paint color, other area colors {number: rgb})
        self.loaded.connect(lambda *_: self.dress())

    def dress(self):
        if not self.scene or not self.want:
            return
        zones_, paint, body, areas = self.want
        looks = {f"partcolor x{z['n']}": z for z in zones_}
        for i, m in enumerate(self.scene.materials):
            z = looks.get(m.name)
            if "inner side" in m.name:
                self.set_role(i, "hidden")
            elif z:
                m.color = view3d.np.array(lin(shade(z)) if z["surface"] == "paint" else [1., 1., 1.], m.color.dtype)      # a weave and plastic: the color is in their picture
                m.metal, m.rough, m.coat = SURFACE_LOOK.get(z["surface"]) or LOOK.get(materialsdata.color(z["color"])["standard"] if z["finish"] == "Standard" else z["finish"], LOOK["Solid"])
                if z["surface"] != "plastic" and z["color"] == "Chrome":
                    m.metal, m.rough = 1., max(m.rough if z["surface"] != "paint" else .05, .05)
                self.set_role(i, "normal")
            elif i in paint or m.name.startswith("vehicle_paint"):
                self.set_role(i, "paint")
            elif i in areas:
                n = f"pc{i}"
                self.set_area_color(n, areas[i])
                self.set_role(i, "area:"+n)
        self.set_paint_color(*body)
        self._touch("state", "shadow", "sides")


class PartColors(ToolPage):
    ID = "partcolors"; TITLE = "Part colors"; ORDER = 36; ICON = "colors"
    HINT = "A second body color, or an own color and material for any part."
    WORDS = ("secondary", "second color", "two tone", "carbon", "forged", "brushed", "plastic", "hood", "roof", "spoiler", "mirror", "splitter", "bumper", "variant")

    def __init__(self, win):
        super().__init__(win)
        self.picked = None                      # number of the zone that is shown below the list
        self.picking = False                    # clicks on the car add and take out pieces
        self.car_data = None                    # partcolordata.Car of the shown car
        self.asked = None                       # what car_data is being read for
        self.big = None
        self.shown = None                       # what the preview file holds
        self.building = None
        self.quiet = False
        v = QVBoxLayout(self); v.setContentsMargins(0, 0, 0, 0); v.setSpacing(6)
        self.why = label("", "dim"); v.addWidget(self.why)
        self.top = QWidget(); self.top.setObjectName("inner"); v.addWidget(self.top)
        t = QVBoxLayout(self.top); t.setContentsMargins(0, 0, 0, 0); t.setSpacing(5)
        self.list = QVBoxLayout(); self.list.setSpacing(4); t.addLayout(self.list)
        self.add_b = button("", self.add_zone); t.addWidget(self.add_b)
        self.free = label("", "small"); t.addWidget(self.free)
        self.editor = QWidget(); self.editor.setObjectName("inner"); v.addWidget(self.editor)
        e = QVBoxLayout(self.editor); e.setContentsMargins(0, 6, 0, 0); e.setSpacing(6)
        e.addWidget(label("Name in the mod shop", "h2"))
        self.name = QLineEdit(); self.name.setMaxLength(data.NAME_MAX); self.name.editingFinished.connect(self.rename); e.addWidget(self.name)
        e.addWidget(label("Color and material", "h2"))
        h = QHBoxLayout(); h.setSpacing(6); e.addLayout(h)
        self.color_b = QPushButton(); self.color_b.setAccessibleName("Color"); h.addWidget(self.color_b, 1)
        self.finish = QComboBox(); self.finish.setFixedWidth(120); self.finish.setAccessibleName("Finish"); self.finish.activated.connect(lambda *_: self.change(finish=self.finish.currentData())); h.addWidget(self.finish)
        self.surface = QComboBox(); self.surface.setAccessibleName("Material"); self.surface.activated.connect(lambda *_: self.set_surface(self.surface.currentData())); e.addWidget(self.surface)
        e.addWidget(label("Which parts", "h2"))
        self.parts = QGridLayout(); self.parts.setSpacing(4); e.addLayout(self.parts)
        self.empty = label("", "small"); e.addWidget(self.empty)
        self.all_c = QCheckBox("Black plastic and trim on these parts too"); self.all_c.clicked.connect(lambda on: self.change(all=bool(on))); e.addWidget(self.all_c)
        h = QHBoxLayout(); h.setSpacing(6); e.addLayout(h)
        self.pick_b = button("Pick pieces on the car", lambda: self.set_picking(self.pick_b.isChecked()), tip_="Click a piece to add it, click it again to take it out. Shift takes everything of the same look on that part.")
        self.pick_b.setObjectName("pick"); self.pick_b.setCheckable(True); h.addWidget(self.pick_b, 1)
        self.reset_b = button("Forget picks", lambda: self.change(add=[], drop=[])); h.addWidget(self.reset_b)
        e.addWidget(label("Also for sale in the mod shop", "h2"))
        g = QGridLayout(); g.setSpacing(4); e.addLayout(g)
        self.shop = {}
        for i, (k, words, _) in enumerate(data.SURFACES):
            c = QCheckBox(words); c.clicked.connect(lambda on, k=k: self.set_shop(k, on)); g.addWidget(c, i//2, i % 2); self.shop[k] = c
        self.remove_b = button("Remove this color", self.remove); e.addWidget(self.remove_b)
        v.addWidget(label("The first color is the secondary body color. Carbon and brushed take the color you choose; textured plastic stays black. "
                          "Glass, lamps, logos and the inside keep their own color.", "small"))
        v.addStretch()

    # ---------- the car ----------
    def usable(self):
        return bool(getattr(self.win, "car", None) and self.win.doc)

    def zones(self):
        return data.zones_of(self.win.doc) if self.win.doc else []

    def zone(self):
        return next((z for z in self.zones() if z["n"] == self.picked), None)

    def key_of_car(self):
        d = self.win.doc
        f = steps.car_file(self.win.car, d)
        try:
            stamp = f.stat().st_mtime_ns
        except OSError:
            return None
        return json.dumps([str(f), stamp, d.get("edits"), d.get("exclude"), d.get("paint"), d.get("select"), d.get("body")], sort_keys=True, default=str)

    def read_car(self):
        """finds the parts of the car in the background; self.car_data is there when done"""
        key = self.key_of_car()
        if key is None or (self.car_data and self.car_data[0] == key) or self.asked == key:
            return
        self.asked = key
        car, doc = self.win.car, json.loads(json.dumps(self.win.doc, default=str))

        def done(c):
            if self.asked != key:
                return
            self.asked = None
            if c is None:
                self.why.setText("The parts of this car could not be read. The technical text is in the list \"Logs\"."); self.why.show()
                return
            self.car_data = key, c
            self.fill()
            self.refresh()
        self.task = Task(lambda _: data.Car(car, doc), done)

    def parts_here(self):
        """the car's analysis when it is the shown car's, else None"""
        return self.car_data[1] if self.car_data and self.car_data[0] == self.key_of_car() else None

    # ---------- the page ----------
    def show_car(self):
        ok = self.usable()
        self.top.setVisible(ok)
        if not ok:
            self.editor.hide()
            self.why.setText("Choose a car first." if not getattr(self.win, "car", None) else "The colors of this car cannot be changed yet."); self.why.show()
            return
        self.why.hide()
        zones_ = self.zones()
        if not any(z["n"] == self.picked for z in zones_):
            self.picked = zones_[0]["n"] if zones_ else None
            self.set_picking(False)
        self.read_car()
        self.fill()
        self.refresh()

    def fill(self):
        if not self.usable():
            return
        self.quiet = True
        zones_ = self.zones()
        emptied(self.list)
        for z in zones_:
            b = QPushButton(f"{z['name']}   ·   {data.LABEL[z['surface']]}"); b.setCheckable(True); b.setChecked(z["n"] == self.picked); b.setCursor(Qt.PointingHandCursor); b.setObjectName("pick")
            b.setIcon(colors.dot("#"+(shade(z) if z["surface"] != "plastic" else "2a2b2e"), 14)); b.clicked.connect(lambda _=0, n=z["n"]: self.select(n)); b.setStyleSheet("text-align:left")
            self.list.addWidget(b)
        second = not any(z["name"] == data.SECONDARY for z in zones_)
        free = data.free_number(self.win.doc)
        self.add_b.setText("Add a secondary body color" if second else "Add another color")
        self.add_b.setEnabled(free is not None)
        self.free.setText(f"{len(zones_)} of {data.MAX} colors used on this car." if free is not None else f"No more colors are free on this car ({data.MAX} is the most). Remove one first.")
        z = self.zone()
        self.editor.setVisible(bool(z))
        if z:
            self.fill_editor(z)
        self.quiet = False

    def fill_editor(self, z):
        if not self.name.hasFocus():
            self.name.setText(z["name"])
        plastic = z["surface"] == "plastic"
        self.color_b.setText(z["color"]); self.color_b.setIcon(colors.dot("#"+shade(z), 14)); self.color_b.setEnabled(not plastic)
        m = QMenu(self)
        for c in materialsdata.table()["colors"]:
            m.addAction(colors.dot("#"+c["rgb"], 14), c["name"], lambda n=c["name"]: self.set_color(n))
        self.color_b.setMenu(m)
        self.color_b.setToolTip("Textured plastic has its own black." if plastic else "The color the car starts with; in the mod shop it can be changed.")
        self.finish.clear()
        for x in materialsdata.finishes_of(z["color"]):
            self.finish.addItem(finish_words(z["color"], x), x)
        self.finish.setCurrentIndex(max(0, self.finish.findData(z["finish"])))
        self.finish.setEnabled(self.finish.count() > 1 and not plastic)
        self.surface.clear()
        for k, words, _ in data.SURFACES:
            self.surface.addItem(words, k)
        self.surface.setCurrentIndex(max(0, self.surface.findData(z["surface"])))
        for k, c in self.shop.items():
            fixed = k in ("paint", z["surface"])
            c.setChecked(fixed or k in z["shop"]); c.setEnabled(not fixed)
        self.fill_parts(z)

    def fill_parts(self, z):
        emptied(self.parts)
        c = self.parts_here()
        self.all_c.setChecked(z["all"])
        self.pick_b.setEnabled(bool(c))
        self.reset_b.setEnabled(bool(z["add"] or z["drop"]))
        if not c:
            self.empty.setText("Looking for the parts of this car…"); self.empty.show()
            return
        have = c.kinds()
        shown = [(i, n) for i, n, _, _ in data.PARTS if i in have or i in z["parts"]]
        for at, (i, n) in enumerate(shown):
            b = QPushButton(n); b.setObjectName("pick"); b.setCheckable(True); b.setChecked(i in z["parts"]); b.setCursor(Qt.PointingHandCursor); b.clicked.connect(lambda on, i=i: self.set_part(i, on))
            self.parts.addWidget(b, at//2, at % 2)
        text = []
        for pid, name, kinds, black in data.PARTS:
            if pid in z["parts"] and not (black or z["all"]):
                if not any(c.usable(k, v, False) is not None for x in kinds for k, v in c.found.get(x, {}).items()):
                    text.append(f"{name}: nothing painted there. Switch on black plastic and trim too.")
        got = c.choose(self.zones()).get(z["n"])
        if got and not got[0] and not got[1]:
            text.append("No piece has this color yet: choose a part or pick pieces on the car.")
        self.empty.setText("\n".join(text)); self.empty.setVisible(bool(text))

    # ---------- changes ----------
    def store(self, zones_, key):
        if zones_:
            self.win.doc["partcolors"] = dict(zones=zones_)
        else:
            self.win.doc.pop("partcolors", None)
        self.win.touched(key)
        self.fill()
        self.refresh()

    def change(self, **new):
        z = self.zone()
        if not z or self.quiet:
            return
        zones_ = [dict(x, **new) if x["n"] == z["n"] else x for x in self.zones()]
        self.store(zones_, f"partcolors-{z['n']}-{'-'.join(new)}")

    def add_zone(self):
        n = data.free_number(self.win.doc)
        if n is None:
            return self.win.hint("No more colors are free on this car: remove one first.")
        zones_ = self.zones()
        have = self.parts_here().kinds() if self.parts_here() else []
        if not any(z["name"] == data.SECONDARY for z in zones_):
            new = dict(n=n, name=data.SECONDARY, parts=[p for p in ("roof", "mirrors") if p in have or not have], color="Black", finish="Standard", surface="paint", shop=["carbon"])
        else:
            taken = {z["name"] for z in zones_}
            new = dict(n=n, name=next((x for x in NAMES_TO_TRY if x not in taken), f"Color {n}"), parts=[], color="Black", finish="Standard", surface="paint", shop=[])
        self.picked = n
        self.store(data.zones_of(dict(partcolors=dict(zones=zones_+[new]))), "partcolors-add")

    def select(self, n):
        self.picked = n
        self.set_picking(False)
        self.fill()
        self.refresh()

    def remove(self):
        z = self.zone()
        if z:
            zones_ = [x for x in self.zones() if x["n"] != z["n"]]
            self.picked = zones_[0]["n"] if zones_ else None
            self.set_picking(False)
            self.store(zones_, f"partcolors-remove-{z['n']}")

    def rename(self):
        z = self.zone()
        t = data.clean_name(self.name.text())
        if not z or self.quiet or t == z["name"]:
            return
        if not t or any(x["name"].lower() == t.lower() for x in self.zones() if x["n"] != z["n"]):
            self.win.hint("Each color needs a name of its own."); self.name.setText(z["name"])
            return
        self.change(name=t)

    def set_color(self, name):
        z = self.zone()
        if z:
            self.change(color=name, finish=z["finish"] if z["finish"] in materialsdata.finishes_of(name) else "Standard")

    def set_surface(self, k):
        z = self.zone()
        if not z or self.quiet or k == z["surface"]:
            return
        new = dict(surface=k, shop=[s for s in z["shop"] if s != k]+([z["surface"]] if z["surface"] != "paint" else []))
        if z["color"] == data.USUAL[z["surface"]]:          # the color was not chosen by the player: the usual one of the new material
            new.update(color=data.USUAL[k], finish="Standard")
        self.change(**new)

    def set_shop(self, k, on):
        z = self.zone()
        if z:
            self.change(shop=[s for s in z["shop"] if s != k]+([k] if on else []))

    def set_part(self, pid, on):
        z = self.zone()
        if z:
            self.change(parts=[p for p in z["parts"] if p != pid]+([pid] if on else []))

    # ---------- picking on the car ----------
    def set_picking(self, on):
        on = bool(on) and bool(self.zone())
        changed = on != self.picking
        self.picking = on
        self.pick_b.setChecked(on)
        if changed:
            if on:
                self.win.hint("Click a piece to add it, click it again to take it out. Shift takes everything of the same look on that part.")
            self.show_stage()

    def clicked(self, node, material, point, keys):
        z = self.zone()
        c = self.parts_here()
        if not self.picking or not z or not c:
            if z:
                self.win.hint("Press \"Pick pieces on the car\" first.")
            return True
        key = (node, material)
        if key in c.bad or key not in c.total:
            self.win.hint("Glass, lamps, logos and the inside keep their own color.")
            return True
        if keys & Qt.ShiftModifier:
            ids = list(range(c.total[key]))
        else:
            island = self.win.view.island(node, material, point)
            if not island:
                return True
            ids = [int(i) for i in island["triangles"]]
        zones_ = self.zones()
        parts, add = c.choose(zones_)[z["n"]]
        have = set(parts.get(key, [])) | set(add.get(key, []))
        adds, drops = data.ids_of(z["add"], c.total), data.ids_of(z["drop"], c.total)
        mine, gone = set(adds.get(key, [])), set(drops.get(key, []))
        if len(have.intersection(ids)) > len(ids)/2:
            mine -= set(ids); gone |= set(ids)
        else:
            mine |= set(ids); gone -= set(ids)
            for other in zones_:                             # what is picked for this color leaves the picks of the others
                if other["n"] != z["n"]:
                    theirs = data.ids_of(other["add"], c.total)
                    if key in theirs:
                        theirs[key] = data.np.setdiff1d(theirs[key], ids)
                        other["add"] = data.listed(theirs)
        adds[key] = data.np.array(sorted(mine), int); drops[key] = data.np.array(sorted(gone), int)
        self.store([dict(x, add=data.listed(adds), drop=data.listed(drops)) if x["n"] == z["n"] else x for x in zones_], f"partcolors-pick-{z['n']}")
        return True

    # ---------- the 3D view ----------
    def refresh(self):
        if getattr(self.win, "entered", None) is None or self.win.tool_at.get(self.win.entered) is not self:
            return
        self.mark()
        self.show_stage()

    def mark(self):
        """tints the pieces of every color on the window's own view (seen while picking)"""
        c = self.parts_here()
        view = self.win.view
        if not c:
            view.set_marks({})
            return
        zones_ = self.zones()
        got = c.choose(zones_)
        marks = {}
        for z in sorted(zones_, key=lambda z: z["n"] == self.picked):          # the shown one on top
            parts, add = got[z["n"]]
            rgb = colors.unit(shade(z))
            if z["n"] == self.picked and sum(rgb) < .6:
                rgb = (.25, .55, 1.)                          # a dark color would not be seen while picking
            marks[f"pc{z['n']}"] = rgb, [(n, m, ids) for d in (parts, add) for (n, m), ids in d.items()]
        view.set_marks(marks)

    def show_stage(self):
        if hasattr(self.win, "stage"):
            self.win.stage(self.stage())

    def stage(self):
        if self.picking or not self.usable() or not self.zones() or not self.parts_here():
            return None
        if self.big is None:
            self.big = Preview()
            self.big.loaded.connect(lambda *_: self.loaded())
        self.load()
        return self.big if self.shown else None

    def loaded(self):
        self.win.wheels(self.big)
        if self.win.doc:
            self.big.set_wheel_nodes(list(self.win.doc.get("exclude") or []))
        self.dress()

    def load(self):
        """makes the preview file in the background when the pieces or surfaces changed; a new color needs no new file"""
        d = self.win.doc
        key = json.dumps([self.key_of_car(), [(z["n"], z["parts"], z["add"], z["drop"], z["all"], z["surface"], [z["color"], z["finish"]] if z["surface"] in data.WOVEN else None) for z in self.zones()]], sort_keys=True, default=str)
        if self.shown == key or self.building:
            self.dress()
            return
        self.building = key
        c = self.parts_here()
        doc = json.loads(json.dumps(d, default=str))

        def work(_):
            STORE.parent.mkdir(parents=True, exist_ok=True)
            return data.preview(c, doc, STORE)

        def done(f):
            self.building = None
            if f is None:
                self.win.hint("The picture of the car could not be made. The technical text is in the list \"Logs\".")
                return
            first = not self.shown
            self.shown = key
            self.big.load_async(f, False)
            if first or not self.picking:
                self.refresh()
        self.task2 = Task(work, done)

    def dress(self):
        if not self.big or not self.usable():
            return
        d = self.win.doc
        areas = {}
        if d.get("hand") and hasattr(steps, "hand_look"):
            try:
                areas = steps.hand_look(self.win.car, d)
            except Exception:
                areas = {}
        self.big.want = self.zones(), set(d.get("paint") or []), tuple(self.win.view._paint), areas
        self.big.dress()

    def enter(self):
        self.show_car()
        self.mark()

    def leave(self):
        self.set_picking(False)
        self.win.view.set_marks({})

    def notes(self):
        zones_ = self.zones()
        c = self.parts_here()
        if not zones_:
            return []
        out = [f"Part colors: {', '.join(z['name'] for z in zones_)}."]
        if c:
            got = c.choose(zones_)
            out += [f"{z['name']}: no piece of this car has this color yet (page Part colors)." for z in zones_ if not got[z["n"]][0] and not got[z["n"]][1]]
        return out
