"""rigpages.py: the pages Model parts, Structure, Pivots and Skeleton. Window code only: what they set is in rigdata.py (doc["rig"]) and built there.
SelectBox (below) is the set of buttons of the 3D view's selection tool; other pages may use it."""
import json
import re
import traceback

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QIcon, QPixmap, QPainter
from PySide6.QtWidgets import QAbstractItemView, QCheckBox, QComboBox, QHBoxLayout, QLineEdit, QSizePolicy, QListWidget, QListWidgetItem, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget

import rigdata as R
import steps
import ui
from toolpages import ToolPage
from ui import button, label, row

TREE = ("QTreeWidget { background: #1c1d1d; border: 1px solid #3b3d3c; border-radius: 3px; padding: 3px; } QTreeWidget::item { padding: 3px; }"
        " QTreeWidget::item:hover { background: #363838; } QTreeWidget::item:selected { background: #4a4c4b; color: #fff; }")


def dot(color, size=12):
    p = QPixmap(size, size)
    p.fill(Qt.transparent)
    q = QPainter(p)
    q.setRenderHint(QPainter.Antialiasing)
    q.setPen(Qt.NoPen)
    q.setBrush(QColor.fromRgbF(*color))
    q.drawEllipse(1, 1, size-2, size-2)
    q.end()
    return QIcon(p)


def node_words(n):
    n = re.split(r"__(?:on|vf|rig)_", n)[0]
    return ui.spoken_node(n)


def material_words(name):
    low = name.lower()
    if "vehglass" in low:
        return "glass"
    if low.startswith("carpaint zone "):
        return "color area "+low.split()[2]
    if low.startswith("carpaint"):
        return "picture" if "livery" in low else "paint"
    words = re.sub(r"~\S+| piece \d+", "", name).split()
    if words and words[0].lower().startswith(("vehicle_", "carpaint")):
        first, words = words[0].lower(), words[1:]
        if "light" in first:
            return "lamp "+" ".join(words[-2:-1] if len(words) > 1 and words[-1].isdigit() else words[-1:]).replace("_", " ")
    text = " ".join(words) or name
    return text.replace("vehicle_generic_", "").replace("_", " ")[:28]


# ---------- one reading of the car for all pages ----------
class Model:
    """the parts of the open car, read once beside the window"""

    def __init__(self):
        self.key = self.loading = None
        self.data = None
        self.waiting = []

    def want(self, car, doc, done):
        """done(data) at once or when it is there; data None = the car could not be read"""
        try:
            key = R.state_key(car, doc)
        except OSError:
            return done(None)
        if key == self.key:
            self.loading, self.waiting = None, []          # a reading of another state that is still running is out of date (undo)
            return done(self.data)
        if key == self.loading:
            self.waiting.append(done)
            return
        self.loading, self.waiting = key, [done]
        doc = json.loads(json.dumps({k: v for k, v in doc.items() if k != "rig"}))

        def work(_):
            ref = R.shapes(R.reference_file(car, doc))
            parts = R.base(car, doc)
            auto = R.auto_lids(car, doc)
            R.turn(car, doc)
            joints = R.donor_joints()
            return dict(car=car, ref=ref, parts=parts, auto=auto, joints=joints)

        def ready(data):
            if key != self.loading:
                return
            self.key, self.data, self.loading = key, data, None
            waiting, self.waiting = self.waiting, []
            for f in waiting:
                f(data)
        self.task = ui.Task(work, ready)


MODEL = Model()


class RigPage(ToolPage):
    """what the four pages share: the car's parts, and the marks in the 3D view"""
    WORDS = ("parts", "pieces", "bones")

    def __init__(self, win):
        super().__init__(win)
        self.data = None
        self.active = self.wired = self.quiet = False
        self.v = QVBoxLayout(self)
        self.v.setContentsMargins(0, 0, 0, 0)
        self.v.setSpacing(8)
        self.wait = label("", "dim")
        self.v.addWidget(self.wait)
        self.box, self.lay = ui.inner(8)
        self.v.addWidget(self.box)
        self.box.hide()
        self.build()
        self.v.addStretch()

    # -- the car
    def show_car(self):
        doc, car = self.win.doc, self.win.car
        if not doc or not car:
            self.data = None
            self.box.hide()
            self.wait.setText("This car can't be changed here.")
            self.wait.show()
            return
        if self.data and self.data["car"] != car:
            self.data = None
            self.box.hide()
        if not self.data:
            self.wait.setText("Reading the parts of the car…")
            self.wait.show()
        MODEL.want(car, doc, lambda d, car=car: self.got(d, car))
        if self.data and MODEL.loading:          # still the car as it was: say that it is read again
            self.wait.setText("Reading the parts of the car again…")
            self.wait.show()

    def got(self, data, car):
        if car != self.win.car:
            return
        if not data:
            self.wait.setText("The parts of this car could not be read. The reason is in the log of the launcher.")
            self.wait.show()
            return
        self.data = data
        self.wait.hide()
        self.box.show()
        self.fill()
        if self.active:
            self.marks()

    def enter(self):
        self.active = True
        view = self.win.view
        if not self.wired:
            self.wired = True
            view.selection_changed.connect(lambda: self.active and self.selected())
            view.handle_moved.connect(lambda i, p: self.active and self.moved(i, p))
            view.handle_released.connect(lambda i: self.active and self.released(i))
            view.handle_clicked.connect(lambda i: self.active and self.handled(i))
        if self.data:
            self.marks()

    def leave(self):
        self.active = False
        view = self.win.view
        view.set_handles([])
        view.set_overlay(self.ID)
        view.set_alone(None)
        view.set_marks({})
        view.show_selection(False)
        view.set_select(None)
        view.set_lids({})
        view.see_through(False)

    # -- the pages fill these in
    def build(self): pass
    def fill(self): pass
    def marks(self): pass
    def selected(self): pass
    def moved(self, i, p): pass
    def released(self, i): pass
    def handled(self, i): pass

    # -- the choices of the player
    def rig(self):
        return (self.win.doc or {}).get("rig") or {}

    def keep(self, key, value, step):
        """doc["rig"][key] = value (empty = gone), saved and one step of undo"""
        doc = self.win.doc
        rig = dict(doc.get("rig") or {})
        if value:
            rig[key] = value
        else:
            rig.pop(key, None)
        if rig:
            doc["rig"] = rig
        else:
            doc.pop("rig", None)
        self.win.touched(step)

    def codes(self):
        return R.codes_of(self.data["ref"], self.data["parts"], self.rig().get("assign"))

    def lids(self):
        return R.lids(self.win.car, self.win.doc, self.win.view.scene, self.data["auto"], self.data["parts"])

    def scene(self):
        return self.win.view.scene if self.data else None

    def give(self, parts, role):
        """the triangles of parts [(node, material, numbers)] belong to role from now on"""
        ref = self.data["ref"]
        self.keep("assign", R.assigned(ref, self.rig().get("assign"), parts, role), "rig-assign")

    def role_parts(self, codes, roles):
        ids = [R.IDS.index(r) for r in roles]
        return [(k[0], k[1], np.flatnonzero(np.isin(c, ids))) for k, c in codes.items() if np.isin(c, ids).any()]


# ---------- the selection tool ----------
class SelectBox(QWidget):
    """the buttons of the selection tool of the 3D view (view3d.py, "Selection tool")"""
    MODES = [("click", "Triangle"), ("piece", "Piece"), ("material", "Material"), ("box", "Box"), ("lasso", "Lasso"), ("brush", "Brush")]

    def __init__(self, win, mode="piece"):
        super().__init__()
        self.win, self.mode = win, mode
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(6)
        self.choice = ui.Choices(self.MODES, cols=3)
        self.choice.picked.connect(self.use)
        v.addWidget(self.choice)
        v.addWidget(label("Click or drag on the car. Shift adds, Alt takes away. The right button turns the car.", "small"))
        self.brush = ui.Slide("Brush size", 8, 80, " px", start=30, big=False)
        self.brush.slider.setValue(30)
        self.brush.slider.valueChanged.connect(lambda x: self.win.view.set_brush(x))
        v.addWidget(self.brush)
        self.through = QCheckBox("Also what is hidden behind (box, lasso, brush)")
        self.through.toggled.connect(lambda on: self.win.view.set_through(on))
        v.addWidget(self.through)
        V = lambda name: (lambda: getattr(self.win.view, name)())
        v.addLayout(row(button("Grow", V("select_grow"), tip_="One ring of triangles more."), button("Shrink", V("select_shrink"), tip_="One ring of triangles less."),
                        button("Connected", V("select_connected"), tip_="Everything that hangs together with what is chosen.")))
        v.addLayout(row(button("Same material", V("select_material")), button("Other side", V("select_mirror"), tip_="Adds the same places on the other side of the car."),
                        button("Invert", V("select_invert"))))
        v.addLayout(row(button("All", V("select_all")), button("Nothing", V("select_none"))))
        self.count = label("Nothing chosen.", "h2")
        v.addWidget(self.count)

    def on(self):
        view = self.win.view
        view.set_brush(self.brush.slider.value())
        view.set_through(self.through.isChecked())
        self.use(self.mode)
        view.show_selection(True)
        self.counted()

    def use(self, mode):
        self.mode = mode
        self.choice.choose(mode)
        self.brush.setVisible(mode == "brush")
        self.win.view.set_select(mode)

    def counted(self):
        tris, pieces = self.win.view.selection_count()
        self.count.setText(f"Chosen: {tris:,} triangle{'s' if tris != 1 else ''} in {pieces} piece{'s' if pieces != 1 else ''}." if tris else "Nothing chosen.")


# ---------- Model parts ----------
class ModelParts(RigPage):
    ID = "modelparts"; TITLE = "Model parts"; ORDER = 20
    HINT = "Choose pieces or single triangles of your car and say which part they belong to."
    WORDS = ("select", "selection", "tree", "triangles", "belongs", "door", "hood", "trunk", "bumper")

    def build(self):
        lay = self.lay
        self.tool = SelectBox(self.win)
        lay.addWidget(self.tool)
        self.to = QComboBox()
        for r, name, _, color in R.ROLES:
            self.to.addItem(dot(color), name, r)
        self.to.setAccessibleName("Belongs to")
        self.move = button("Belongs to this", self.give_chosen, "main", "The chosen triangles move with this part from now on.")
        lay.addWidget(label("This belongs to", "h2", False))
        lay.addLayout(row(self.to, self.move))
        self.forget = button("Automatic again for the chosen", self.forget_chosen, tip_="Takes back what you said about the chosen triangles.")
        lay.addWidget(self.forget)
        self.alone = button("Show alone", self.show_alone, "seg")
        self.alone.setCheckable(True)
        lay.addLayout(row(self.alone, button("Hide", self.hide_chosen, tip_="Hides the chosen triangles, to get at what is behind."), button("Show all", self.show_all)))
        self.tint = QCheckBox("Color the car by part")
        self.tint.setChecked(True)
        self.tint.toggled.connect(lambda _: self.marks())
        lay.addWidget(self.tint)
        self.open = ui.Slide("Try it: open what opens", 0, 100, " %", start=0, big=False)
        self.open.slider.valueChanged.connect(self.opened)
        lay.addWidget(self.open)
        self.find = QLineEdit()
        self.find.setPlaceholderText("Search: mirror, glass, bumper, hood …")
        self.find.textChanged.connect(lambda _: self.filter())
        lay.addWidget(self.find)
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setStyleSheet(TREE)
        self.tree.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.tree.setMinimumHeight(300)
        self.tree.itemSelectionChanged.connect(self.from_tree)
        lay.addWidget(self.tree)
        self.changed = label("", "dim")
        lay.addWidget(self.changed)
        self.reset = button("Back to automatic for everything", self.reset_all, "danger")
        lay.addWidget(self.reset)

    def fill(self):
        codes, ref = self.codes(), self.data["ref"]
        mine = {}
        for a in self.rig().get("assign", ()):
            R.paint(mine, ref, a["parts"], 1)
        names = [m.get("name", "") for m in ref.g.get("materials", [])]
        opened = {self.tree.topLevelItem(i).data(0, Qt.UserRole) for i in range(self.tree.topLevelItemCount()) if self.tree.topLevelItem(i).isExpanded()}
        self.quiet = True
        self.tree.clear()
        for i, (role, name, _, color) in enumerate(R.ROLES):
            keys = []
            for key in ref.keys:
                c = codes.get(key)
                w = (np.arange(ref.size[key]) if c is None else np.flatnonzero(c <= 0)) if i == 0 else np.zeros(0, int) if c is None else np.flatnonzero(c == i)
                if len(w) and not key[0].startswith("wheel_"):
                    keys.append((key, w))
            if not keys:
                continue
            top = QTreeWidgetItem([f"{name}   {sum(len(w) for _, w in keys):,}"])
            top.setIcon(0, dot(color))
            top.setData(0, Qt.UserRole, role)
            top.setData(0, Qt.UserRole+1, [(k[0], k[1], w) for k, w in keys])
            self.tree.addTopLevelItem(top)
            for key, w in sorted(keys, key=lambda x: (node_words(x[0][0]), -len(x[1]))):
                mat = names[key[1]] if 0 <= key[1] < len(names) else ""
                moved = key in mine and (mine[key][w] >= 0).any()
                child = QTreeWidgetItem([f"{node_words(key[0])} · {material_words(mat)}   {len(w):,}{'   (moved by you)' if moved else ''}"])
                child.setData(0, Qt.UserRole+1, [(key[0], key[1], w)])
                child.setData(0, Qt.UserRole+2, f"{key[0]} {mat} {name}".lower())
                child.setToolTip(0, f"{name}: {len(w):,} triangles")
                top.addChild(child)
            top.setExpanded(role in opened)
        self.quiet = False
        self.filter()
        moved = sum(int((c >= 0).sum()) for c in mine.values())
        self.changed.setText(f"You said where {moved:,} triangles belong." if moved else "Everything belongs where the launcher found it.")
        self.reset.setEnabled(bool(moved))

    def filter(self):
        q = self.find.text().strip().lower()
        for i in range(self.tree.topLevelItemCount()):
            top, any_ = self.tree.topLevelItem(i), False
            for j in range(top.childCount()):
                child = top.child(j)
                hit = not q or q in child.text(0).lower() or q in child.data(0, Qt.UserRole+2)
                child.setHidden(not hit)
                any_ |= hit
            top.setHidden(not any_)
            if q and any_:
                top.setExpanded(True)

    def from_tree(self):
        if self.quiet or not self.scene():
            return
        parts = [p for item in self.tree.selectedItems() for p in item.data(0, Qt.UserRole+1)]
        self.win.view.set_selection(parts)

    def marks(self):
        view = self.win.view
        if not self.scene():
            return
        self.tool.on()
        view.set_lids(self.lids())
        view.open_all(self.open.slider.value()/100)
        codes = self.codes()
        view.set_marks({r: (R.COLOR[r], self.role_parts(codes, [r])) for r in R.IDS[1:] if self.role_parts(codes, [r])} if self.tint.isChecked() else {})

    def opened(self, x):
        if self.scene():
            self.win.view.open_all(x/100)

    def selected(self):
        self.tool.counted()
        some = self.win.view.selection_count()[0] > 0
        self.move.setEnabled(some)
        self.forget.setEnabled(some)

    def give_chosen(self):
        parts = self.win.view.selection_parts()
        if not parts or not self.data:
            return
        self.give(parts, self.to.currentData())
        self.win.view.select_none()
        self.fill()
        self.marks()
        self.win.hint(f"Done: {sum(len(p[2]) for p in parts):,} triangles belong to {R.NAME[self.to.currentData()].lower()}.")

    def forget_chosen(self):
        parts = self.win.view.selection_parts()
        if not parts or not self.data:
            return
        self.keep("assign", R.forgotten(self.data["ref"], self.rig().get("assign"), parts), "rig-assign")
        self.fill()
        self.marks()

    def reset_all(self):
        if self.data:
            self.keep("assign", [], "rig-assign-reset")
            self.fill()
            self.marks()

    def show_alone(self):
        view = self.win.view
        if not self.scene():
            return
        if self.alone.isChecked():
            parts = view.selection_parts()
            if not parts:
                self.alone.setChecked(False)
                return self.win.hint("Choose something first.")
            view.set_alone(parts)
        else:
            view.set_alone(None)

    def hide_chosen(self):
        view, s = self.win.view, self.scene()
        if not s or not view.selection_count()[0]:
            return
        self.win.hider.hide([self.win.hider.named(np.flatnonzero(view.selection_mask()))])
        view.select_none()                                  # here the choice is what the next button works on: nothing unseen in it

    def show_all(self):
        self.alone.setChecked(False)
        self.win.view.set_alone(None)
        self.win.hider.show_all()

    def leave(self):
        self.alone.setChecked(False)
        super().leave()

    def clicked(self, node, material, point, keys):
        return True


# ---------- Structure ----------
THINGS = [("mirror_left", "Left mirror", r"mirror_?l\b|mirror_l"), ("mirror_right", "Right mirror", r"mirror_?r\b|mirror_r"),
          ("handle_left", "Left door handle", r"handle_dside"), ("handle_right", "Right door handle", r"handle_pside"),
          ("glass_front", "Front lamp glass", r"headlight.*glass"), ("light_front", "Front lamps", r"headlight"),
          ("glass_rear", "Rear lamp glass", r"taillight.*glass"), ("light_rear", "Rear lamps", r"taillight|brakelight|reversinglight"),
          ("exhaust_left", "Left exhaust tip", r"exhaust(?!.*r\b)"), ("exhaust_right", "Right exhaust tip", r""),
          ("wipers", "Wipers", r"wiper"), ("fuel_flap", "Fuel flap", r"fuel"), ("spoiler", "Spoiler", r"spoiler|^wing$"),
          ("plate_light", "Light over the plate", r"platelight"), ("seat_left", "Left front seat", r"seat_(dside_f|lf)"), ("seat_right", "Right front seat", r"seat_(pside_f|rf)"),
          ("seats_rear", "Rear seats", r"seat_(.side_r|lr|rr|rear)"), ("splitter", "Front splitter", r"splitter"), ("diffuser", "Diffuser", r"diffuser"),
          ("skirt_left", "Left side skirt", r"skirt_?l"), ("skirt_right", "Right side skirt", r"skirt_?r")]


class Structure(RigPage):
    ID = "structure"; TITLE = "Structure"; ORDER = 21
    HINT = "What hangs on what. Put a part on another one with one click."
    WORDS = ("hierarchy", "hangs", "mirror", "lamps", "plate", "seats", "exhaust", "missing")

    def build(self):
        self.lay.addWidget(label("Parts of the car", "h2", False))
        self.roles = QListWidget()
        self.roles.setObjectName("box")
        self.roles.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.roles.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.roles.setTextElideMode(Qt.ElideRight)
        self.roles.itemSelectionChanged.connect(self.pick_role)
        self.lay.addWidget(self.roles)
        self.warn = label("", "warn")
        self.lay.addWidget(self.warn)
        self.lay.addWidget(label("What hangs on what", "h2", False))
        self.lay.addWidget(label("Choose where a thing belongs: it then moves with that part.", "small"))
        self.table, self.rows = ui.inner(4)
        self.lay.addWidget(self.table)
        self.plate_name = label("The rear license plate moves with", "h2", False)
        self.plate = ui.Choices([("trunk", "Trunk lid"), ("bumper", "Rear bumper"), ("body", "Body")], cols=3)
        self.plate.picked.connect(self.set_plate)
        self.lay.addWidget(self.plate_name)
        self.lay.addWidget(self.plate)
        self.things = None
        self.thing_key = None
        self.combos = {}

    def fill(self):
        codes = self.codes()
        ref = self.data["ref"]
        self.quiet = True
        self.roles.clear()
        warns = []
        for role, name, kind, color in R.ROLES[1:]:
            P = R.corners_of(ref, codes, role).reshape(-1, 3)
            n = len(P)//3
            pieces = sum(1 for c in codes.values() if (c == R.IDS.index(role)).any())
            item = QListWidgetItem(dot(color if n else (.35, .36, .4)), f"{name}: "+(f"{pieces} piece{'s' if pieces != 1 else ''}, {n:,} triangles" if n else "not on this car"))
            item.setData(Qt.UserRole, role)
            if not n:
                item.setForeground(QColor(ui.DIM))
            self.roles.addItem(item)
            if n:
                side = -1 if role.endswith(("_left", "_left_rear")) else 1 if role.endswith(("_right", "_right_rear")) else 0
                if side and (P[:, 0]*side < -.15).mean() > .02:
                    warns.append(f"{name} also reaches to the other side of the car.")
                if role == "hood" and (P[:, 2] > .3).mean() > .05:
                    warns.append("The hood has pieces in the back half of the car.")
                if role == "trunk" and (P[:, 2] < -.3).mean() > .05:
                    warns.append("The trunk lid has pieces in the front half of the car.")
        has = {r for r in R.IDS if any((c == R.IDS.index(r)).any() for c in codes.values())}
        for a, b in (("door_left", "door_right"), ("door_left_rear", "door_right_rear")):
            if (a in has) != (b in has):
                warns.append(f"There is a {R.NAME[a if a in has else b].lower()} but no {R.NAME[b if a in has else a].lower()}.")
        for r in R.MAIN:
            if r not in has:
                warns.append(f"No {R.NAME[r].lower()}: it stays closed. Choose its triangles on Model parts, or pick it on Parts.")
        self.roles.setFixedHeight(min(17, self.roles.count())*max(24, self.roles.sizeHintForRow(0))+10)
        self.warn.setText("\n".join(warns))
        self.warn.setVisible(bool(warns))
        self.quiet = False
        self.want_things()
        cfg = R.auto_config(self.home())
        rear = (cfg.get("plates") or {}).get("rear")
        self.plate_name.setVisible(bool(rear))
        self.plate.setVisible(bool(rear))
        if rear:
            self.plate.choose(self.rig().get("plate_on") or rear.get("on") or "body")

    def home(self):
        doc = self.win.doc
        from pathlib import Path
        return Path(doc.get("home") or self.win.car) if doc.get("hand") else self.win.car

    def want_things(self):
        """the single things (mirrors, lamps, exhaust ...): from the search of the page Parts for added cars, else by the names in the file"""
        key = MODEL.key
        if self.thing_key == key and self.things is not None:
            return self.fill_things()
        self.thing_key, self.things = key, None
        ui.emptied(self.rows)
        self.rows.addWidget(label("Looking for mirrors, lamps and more…", "dim"))
        car, doc, ref = self.win.car, json.loads(json.dumps(self.win.doc)), self.data["ref"]

        def work(_):
            out = {}
            if not doc.get("hand"):
                try:
                    found = steps.find_parts(car, {k: v for k, v in doc.items() if k != "rig"})
                    for kind, name, _ in THINGS:
                        x = found.get(kind)
                        if x and x.get("parts"):
                            t = {}
                            R.paint(t, ref, x["parts"], 1)
                            parts = [(k[0], k[1], np.flatnonzero(c == 1)) for k, c in t.items() if (c == 1).any()]
                            if parts:
                                out[kind] = (name, parts)
                except Exception:
                    traceback.print_exc()
            for kind, name, pattern in THINGS:
                if kind in out or not pattern:
                    continue
                parts = [(k[0], k[1], np.arange(ref.size[k])) for k in ref.keys if re.search(pattern, node_words_raw(k[0]))]
                if parts:
                    out[kind] = (name, parts)
            return out

        def done(things, key=key):
            if key != self.thing_key:
                return
            self.things = things or {}
            self.fill_things()
        self.task = ui.Task(work, done)

    def fill_things(self):
        codes = self.codes()
        ui.emptied(self.rows)
        self.combos = {}
        for kind, name, _ in THINGS:
            if kind not in self.things:
                continue
            _, parts = self.things[kind]
            count = np.zeros(len(R.IDS), int)
            for node, mat, w in parts:
                c = codes.get((node, mat))
                if c is None:
                    count[0] += len(w)
                else:
                    count += np.bincount(np.maximum(c[w], 0), minlength=len(R.IDS))
            combo = QComboBox()
            for r, text, _, color in R.ROLES:
                combo.addItem(dot(color), text, r)
            now = int(count.argmax())
            combo.setCurrentIndex(now)
            combo.setAccessibleName(f"{name} belongs to")
            combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
            combo.setMinimumContentsLength(10)
            combo.setFixedWidth(172)
            combo.setFocusPolicy(Qt.StrongFocus)
            combo.wheelEvent = lambda e: e.ignore()
            combo.activated.connect(lambda _=0, kind=kind, c=combo: self.hang(kind, c.currentData()))
            split = count[now] != count.sum()
            show = button(name+(" *" if split else ""), lambda kind=kind: self.show_thing(kind), "flat", "Show it on the car."+(" * = parts of it belong to something else." if split else ""))
            show.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
            show.setStyleSheet("text-align: left")
            line = QHBoxLayout()
            line.addWidget(show, 1)
            line.addWidget(combo)
            self.rows.addLayout(line)
            self.combos[kind] = combo
        if not self.combos and self.rows.count() == 0:
            self.rows.addWidget(label("No single things like mirrors or lamps were found in this car.", "dim"))

    def hang(self, kind, role):
        name, parts = self.things[kind]
        self.give(parts, role)
        self.fill()
        self.marks()
        self.win.view.set_selection(parts)
        self.win.hint(f"{name}: now part of {R.NAME[role].lower()}.")

    def show_thing(self, kind):
        if self.scene():
            self.win.view.set_selection(self.things[kind][1])
            self.win.view.show_selection(True)

    def set_plate(self, on):
        self.keep("plate_on", on, "rig-plate")
        self.win.hint("The rear plate moves with "+dict(trunk="the trunk lid.", bumper="the rear bumper.", body="the body.")[on])

    def pick_role(self):
        items = self.roles.selectedItems()
        if self.quiet or not items or not self.scene():
            return
        self.win.view.set_selection(self.role_parts(self.codes(), [items[0].data(Qt.UserRole)]))
        self.win.view.show_selection(True)

    def marks(self):
        if not self.scene():
            return
        view = self.win.view
        view.set_select(None)
        view.show_selection(True)
        codes = self.codes()
        view.set_marks({r: (R.COLOR[r], self.role_parts(codes, [r])) for r in R.IDS[1:] if self.role_parts(codes, [r])})

    def leave(self):
        self.win.view.select_none()
        super().leave()


def node_words_raw(n):
    return re.split(r"__(?:on|vf|rig)_", n)[0].lower()


# ---------- Pivots ----------
AXES = [("up", "Up and down", (0., 1., 0.)), ("across", "Across the car", (1., 0., 0.)), ("along", "Along the car", (0., 0., 1.))]
OTHER_SIDE = {"door_left": "door_right", "door_right": "door_left", "door_left_rear": "door_right_rear", "door_right_rear": "door_left_rear"}


def cm(name, lo, hi, tip_=""):
    s = ui.Slide(name, lo*2, hi*2, " cm", .5, None, 1, tip_, big=False)
    return s


class Pivots(RigPage):
    ID = "pivots"; TITLE = "Pivots"; ORDER = 22
    HINT = "Where each moving part has its hinge, and how it opens."
    WORDS = ("hinge", "axis", "open", "door", "hood", "trunk", "sunroof", "angle")

    def build(self):
        lay = self.lay
        self.pick = QComboBox()
        self.pick.setAccessibleName("Moving part")
        self.pick.activated.connect(lambda _: self.choose(self.pick.currentData()))
        lay.addWidget(self.pick)
        self.what = label("", "small")
        lay.addWidget(self.what)
        self.fault = label("", "warn")
        lay.addWidget(self.fault)
        self.open = ui.Slide("Try it: open", 0, 100, " %", start=0, big=False)
        self.open.slider.valueChanged.connect(self.opened)
        lay.addWidget(self.open)
        lay.addWidget(label("Hinge", "h2", False))
        lay.addWidget(label("Drag the arrows on the car, or set the numbers.", "small"))
        self.x, self.y, self.z = cm("To the right", -200, 200, "From the middle of the car."), cm("Height", -150, 150, "From the middle of the car."), cm("To the front", -350, 350, "From the middle of the car.")
        for i, s in enumerate((self.x, self.y, self.z)):
            lay.addWidget(s)
            s.slider.valueChanged.connect(lambda v, i=i, s=s: self.number(i, s.shown(v)))
            s.exact.connect(lambda v, i=i: self.number(i, v))
        lay.addLayout(row(button("Front edge", lambda: self.snap("front"), tip_="The front edge of the part."), button("Back edge", lambda: self.snap("back")),
                          button("Top edge", lambda: self.snap("top"))))
        lay.addLayout(row(button("Middle, across", lambda: self.snap("across")), button("Middle, height", lambda: self.snap("height"))))
        self.mirror = button("Copy to the other side", self.copy_other, tip_="The hinge of the other side, mirrored.")
        lay.addWidget(self.mirror)
        self.moving, m = ui.inner(6)
        m.addWidget(label("How it moves", "h2", False))
        self.angle = ui.Slide("Angle", -110, 110, "°", big=False)
        self.angle.slider.valueChanged.connect(lambda v: self.lid_value("angle", float(v)))
        m.addWidget(self.angle)
        self.axis = ui.Choices([(a, n) for a, n, _ in AXES], cols=3)
        self.axis.picked.connect(lambda a: self.lid_value("axis", list(next(v for k, _, v in AXES if k == a))))
        m.addWidget(label("Turns around the line", "small"))
        m.addWidget(self.axis)
        self.back, self.up = cm("Slides back", -150, 150), cm("Slides up", -80, 80)
        for s, i in ((self.back, 2), (self.up, 1)):
            m.addWidget(s)
            s.slider.valueChanged.connect(lambda v, i=i, s=s: self.slide_value(i, s.shown(v)))
            s.exact.connect(lambda v, i=i: self.slide_value(i, v))
        lay.addWidget(self.moving)
        self.auto = button("Automatic again for this part", self.automatic, "danger")
        lay.addWidget(self.auto)
        self.role = None
        self.piv = {}
        self.dragged = False

    def read(self):
        codes = self.codes()
        self.piv = R.pivots(self.win.car, self.win.doc, self.data["ref"], codes, self.data["auto"])
        return codes

    def fill(self):
        self.read()
        self.quiet = True
        self.pick.clear()
        for r in self.piv:
            self.pick.addItem(dot(R.COLOR[r]), R.NAME[r]+(" (changed)" if self.piv[r]["own"] else ""), r)
        if self.role not in self.piv:
            self.role = next(iter(self.piv), None)
        self.pick.setCurrentIndex(self.pick.findData(self.role))
        self.quiet = False
        if not self.piv:
            self.wait.setText("No part of this car opens. Give triangles to a door, the hood or the trunk on Model parts first.")
            self.wait.show()
            self.box.hide()
            return
        self.numbers()

    def numbers(self):
        x = self.piv.get(self.role)
        if not x:
            return
        self.quiet = True
        h = x["hinge"]
        for s, v in ((self.x, h[0]), (self.y, h[1]), (self.z, -h[2])):
            s.show_exact(round(v*100, 1))
        extra = self.role in R.EXTRA
        self.moving.setVisible(extra)
        self.what.setText("This part is moved by our own add-on in the game, so you can set its hinge, the line it turns around, the angle and a slide." if extra else
                          "The game opens this part itself: it turns around its own line by its own angle. You set where the hinge is.")
        self.mirror.setVisible(self.role in OTHER_SIDE and OTHER_SIDE[self.role] in self.piv)
        if extra:
            self.angle.show_exact(x["angle"])
            axis = np.abs(np.asarray(x["axis"], float))
            self.axis.choose(("across", "up", "along")[int(axis.argmax())])
            slide = x.get("slide") or [0, 0, 0]
            self.back.show_exact(round(slide[2]*100, 1))
            self.up.show_exact(round(slide[1]*100, 1))
        self.auto.setEnabled(x["own"])
        fault = R.fault_of(self.win.car, self.win.doc, self.role, x["hinge"], self.data["ref"], self.codes()) if self.role in R.MAIN else ""
        self.fault.setText(fault and fault+" The build would keep the automatic hinge.")
        self.fault.setVisible(bool(fault))
        self.quiet = False

    def choose(self, role):
        if role in self.piv:
            self.role = role
            self.pick.setCurrentIndex(self.pick.findData(role))
            self.open.slider.setValue(0)
            self.numbers()
            self.marks()

    def marks(self):
        view = self.win.view
        if not self.scene() or not self.piv:
            return
        view.set_select(None)
        view.show_selection(False)
        view.set_lids(self.lids())
        view.open_lid(self.role, self.open.slider.value()/100, False)
        view.set_marks({self.role: (R.COLOR[self.role], self.role_parts(self.codes(), R.moves_with(self.win.car, self.role)))} if self.role else {})
        self.handles()

    def handles(self):
        view = self.win.view
        x = self.piv.get(self.role)
        if not x:
            return
        h = np.asarray(x["hinge"], float)
        view.set_handles([dict(id=self.role, at=h.tolist(), kind="move", label=R.NAME[self.role]+" hinge", color=R.COLOR[self.role])] +
                         [dict(id=r, at=list(y["hinge"]), kind="dot", color=R.COLOR[r], label="") for r, y in self.piv.items() if r != self.role])
        lo, hi = x["box"]
        a = np.asarray(x["axis"], float)
        a /= max(np.linalg.norm(a), 1e-9)
        reach = max(float(np.abs(a)@(hi-lo))*.65, .35)
        view.set_overlay(self.ID, lines=[([tuple(h-a*reach), tuple(h+a*reach)], (1., .85, .2), 2, True)])

    def set_hinge(self, h, step):
        hinges = dict(self.rig().get("hinges") or {})
        hinges[self.role] = [round(float(v), 4) for v in h]
        self.keep("hinges", hinges, step)

    def refresh(self):
        self.read()
        self.numbers()
        self.pick.setItemText(self.pick.currentIndex(), R.NAME[self.role]+(" (changed)" if self.piv[self.role]["own"] else ""))
        if self.scene():
            self.win.view.set_lids(self.lids())
            self.win.view.open_lid(self.role, self.open.slider.value()/100, False)
            self.handles()

    def number(self, i, value):
        if self.quiet or not self.piv:
            return
        h = list(self.piv[self.role]["hinge"])
        h[i] = value/100 if i < 2 else -value/100
        self.set_hinge(h, f"rig-hinge-{self.role}")
        self.refresh()

    def moved(self, i, p):
        if i != self.role:
            return
        x = self.piv[self.role]
        x["hinge"] = [float(v) for v in p]
        self.quiet = True
        for s, v in ((self.x, p[0]), (self.y, p[1]), (self.z, -p[2])):
            s.show_exact(round(v*100, 1))
        self.quiet = False
        self.win.view.set_lids({r: dict(y, hinge=list(p)) if r == self.role else y for r, y in self.lids().items()})

    def released(self, i):
        if i == self.role:
            self.set_hinge(self.piv[self.role]["hinge"], f"rig-hinge-{self.role}")
            self.refresh()

    def handled(self, i):
        if i != self.role:
            self.choose(i)

    def opened(self, x):
        if self.scene() and self.role:
            self.win.view.open_lid(self.role, x/100, False)

    def snap(self, where):
        x = self.piv.get(self.role)
        if not x:
            return
        lo, hi = x["box"]
        h = list(x["hinge"])
        if where == "front":
            h[2] = float(lo[2])
        elif where == "back":
            h[2] = float(hi[2])
        elif where == "top":
            h[1] = float(hi[1])
        elif where == "across":
            h[0] = float(lo[0]+hi[0])/2
        else:
            h[1] = float(lo[1]+hi[1])/2
        self.set_hinge(h, f"rig-snap-{self.role}-{where}")
        self.refresh()

    def copy_other(self):
        other = OTHER_SIDE.get(self.role)
        if other not in self.piv:
            return
        h = list(self.piv[self.role]["hinge"])
        hinges = dict(self.rig().get("hinges") or {})
        hinges[other] = [-h[0], h[1], h[2]]
        hinges[self.role] = h
        self.keep("hinges", hinges, "rig-mirror")
        self.refresh()
        self.win.hint(f"The {R.NAME[other].lower()} has the same hinge, mirrored.")

    def lid_value(self, key, value):
        if self.quiet or self.role not in R.EXTRA:
            return
        lids = json.loads(json.dumps(self.rig().get("lids") or {}))
        lids.setdefault(self.role, {})[key] = value
        self.keep("lids", lids, f"rig-lid-{self.role}-{key}")
        self.refresh()

    def slide_value(self, i, value):
        if self.quiet or self.role not in R.EXTRA:
            return
        slide = list(self.piv[self.role].get("slide") or [0., 0., 0.])
        slide[i] = round(value/100, 4)
        self.lid_value("slide", slide)

    def automatic(self):
        for key in ("hinges", "lids"):
            d = dict(self.rig().get(key) or {})
            if d.pop(self.role, None) is not None:
                self.keep(key, d, f"rig-auto-{self.role}")
        self.fill()
        self.marks()

    def leave(self):
        self.open.slider.setValue(0)
        super().leave()

    def notes(self):
        if not self.data or not (self.win.doc or {}).get("rig"):
            return []
        out = []
        codes = self.read()
        for r in R.MAIN:
            if r in (self.rig().get("hinges") or {}) and r in self.piv:
                why = R.fault_of(self.win.car, self.win.doc, r, self.piv[r]["hinge"], self.data["ref"], codes)
                if why:
                    out.append(f"{R.NAME[r]}: your hinge would not be used. {why}")
        return out


# ---------- Skeleton ----------
# joint -> (plain name, why it can't be moved here or None)
HINGED = "The hinge of this part: move it on the page Pivots."
WHEELS = "Follows the wheels: set them on the page Wheels."
LAMP = "Stays where the game has it. The lamps you see are your model's: choose them on the page Parts."
COCKPIT = "Set on the page Cockpit."
JOINTS = {
    "chassis": ("Body", "The middle of the car: everything hangs on it."),
    "door_dside_f": ("Left front door", HINGED), "door_pside_f": ("Right front door", HINGED), "bonnet": ("Hood", HINGED), "boot": ("Trunk lid", HINGED),
    "slipstream_l": ("Sunroof / folding roof", HINGED), "sunvisor_l": ("Left rear door", HINGED), "sunvisor_r": ("Right rear door", HINGED),
    "bumper_f": ("Front bumper", "Follows your front bumper: change it on Model parts."), "bumper_r": ("Rear bumper", "Follows your rear bumper: change it on Model parts."),
    "wing_lf": ("Left front fender", "Follows your fender: change it on Model parts."), "wing_rf": ("Right front fender", "Follows your fender: change it on Model parts."),
    "windscreen": ("Windshield", "Follows your windshield glass."), "windscreen_r": ("Rear window", "Follows your rear window glass."),
    "window_lf": ("Left front window", "Follows your window glass, inside the door."), "window_rf": ("Right front window", "Follows your window glass, inside the door."),
    "mirror_l": ("Left mirror", "Moves with the left door."), "mirror_r": ("Right mirror", "Moves with the right door."),
    "seat_dside_f": ("Driver's seat", COCKPIT), "seat_pside_f": ("Passenger's seat", COCKPIT), "steeringwheel": ("Steering wheel", COCKPIT),
    "wheel_lf": ("Front left wheel", WHEELS), "wheel_rf": ("Front right wheel", WHEELS), "wheel_lr": ("Rear left wheel", WHEELS), "wheel_rr": ("Rear right wheel", WHEELS),
    "headlight_l": ("Left headlight", LAMP), "headlight_r": ("Right headlight", LAMP), "taillight_l": ("Left tail light", LAMP), "taillight_r": ("Right tail light", LAMP),
    "brakelight_l": ("Left brake light", LAMP), "brakelight_r": ("Right brake light", LAMP), "indicator_lf": ("Front left turn signal", LAMP), "indicator_rf": ("Front right turn signal", LAMP),
    "indicator_lr": ("Rear left turn signal", LAMP), "indicator_rr": ("Rear right turn signal", LAMP), "reversinglight_l": ("Left reverse light", LAMP), "reversinglight_r": ("Right reverse light", LAMP),
    **{k: (n, None) for k, n in R.MOVABLE.items()},
}
LINKS = {"door_dside_f": "chassis", "door_pside_f": "chassis"}          # the joint in between is the same place


class Skeleton(RigPage):
    ID = "skeleton"; TITLE = "Skeleton"; ORDER = 23
    HINT = "The joints of the car in the game: where the game holds, turns and lights it."
    WORDS = ("joints", "bones", "exhaust", "handle", "plate", "engine", "light")

    def build(self):
        lay = self.lay
        self.see = QCheckBox("See through the body")
        self.see.setChecked(True)
        self.see.toggled.connect(lambda on: self.win.view.see_through(on))
        lay.addWidget(self.see)
        lay.addWidget(label("Yellow joints can be moved: click one, then drag its arrows.", "small"))
        self.list = QListWidget()
        self.list.setObjectName("box")
        self.list.setMinimumHeight(240)
        self.list.itemSelectionChanged.connect(lambda: not self.quiet and self.list.selectedItems() and self.choose(self.list.selectedItems()[0].data(Qt.UserRole)))
        lay.addWidget(self.list)
        self.name = label("", "h2")
        lay.addWidget(self.name)
        self.why = label("", "small")
        lay.addWidget(self.why)
        self.edit, e = ui.inner(4)
        self.x, self.y, self.z = cm("To the right", -200, 200), cm("Height", -150, 150), cm("To the front", -350, 350)
        for i, s in enumerate((self.x, self.y, self.z)):
            e.addWidget(s)
            s.slider.valueChanged.connect(lambda v, i=i, s=s: self.number(i, s.shown(v)))
            s.exact.connect(lambda v, i=i: self.number(i, v))
        self.auto = button("Automatic again for this joint", self.automatic, "danger")
        e.addWidget(self.auto)
        lay.addWidget(self.edit)
        self.edit.hide()
        self.joint = None
        self.places = {}

    def home(self):
        from pathlib import Path
        doc = self.win.doc
        return Path(doc.get("home") or self.win.car) if doc.get("hand") else self.win.car

    def game_places(self):
        """{joint: place in the game's axes} as the build sets them without the player's joints; and the hinges with them"""
        car, doc, data = self.win.car, self.win.doc, self.data
        T = R.turn(car, doc)
        cfg = R.auto_config(self.home())
        donor = data["joints"]
        P = {n: np.array(donor[n][0], float) for n in JOINTS if n in donor}
        # hinges: the joints below come along
        piv = R.pivots(car, doc, data["ref"], self.codes(), data["auto"])
        for role, x in piv.items():
            g = R.to_game(T, x["hinge"])
            if role in R.HINGE_JOINT:
                root = "door_dside_f" if role == "door_left" else "door_pside_f" if role == "door_right" else R.HINGE_JOINT[role]
                d = g-np.array(donor[R.HINGE_JOINT[role]][0], float)
                for n in P:
                    up = n
                    while up:
                        if up in (R.HINGE_JOINT[role], root):
                            P[n] = P[n]+d
                            break
                        up = donor[up][1]
            else:
                joint = "slipstream_l" if role in ("sunroof", "roof") else "sunvisor_l" if role == "door_left_rear" else "sunvisor_r"
                P[joint] = g
        for name, at in (cfg.get("joints") or {}).items():
            if name in P:
                P[name] = np.array(at, float)
        for name, end in R.PLATES.items():
            at = (cfg.get("plates") or {}).get(end, {}).get("at")
            if at is not None:
                P[name] = np.array(at, float)
        return T, P

    def read(self):
        T, P = self.game_places()
        own = self.rig().get("joints") or {}
        out = {}
        for n, g in P.items():
            out[n] = dict(at=np.asarray(own[n], float) if n in own else R.to_car(T, g), auto=R.to_car(T, g), own=n in own)
        wheels = self.win.doc.get("wheels") or {}
        for k, v in wheels.items():
            if f"wheel_{k}" in out:
                out[f"wheel_{k}"]["at"] = np.asarray(v, float)
        self.places = out

    def parent(self, n):
        donor = self.data["joints"]
        up = LINKS.get(n) or donor[n][1]
        while up and up not in self.places:
            up = donor[up][1]
        return up

    def fill(self):
        self.read()
        self.quiet = True
        self.list.clear()
        order = [n for n in self.places if JOINTS[n][1] is None]+[n for n in self.places if JOINTS[n][1] is not None]
        head = None
        for n in order:
            fixed = JOINTS[n][1] is not None
            if fixed != head:
                head = fixed
                item = QListWidgetItem("Fixed, or set on another page" if fixed else "Can be moved here")
                item.setFlags(Qt.NoItemFlags)
                item.setForeground(QColor(ui.DIM))
                self.list.addItem(item)
            item = QListWidgetItem(dot((.55, .57, .62) if fixed else (.95, .75, .25)), self.title(n))
            item.setData(Qt.UserRole, n)
            self.list.addItem(item)
            if n == self.joint:
                self.list.setCurrentItem(item)
        self.quiet = False
        self.numbers()

    def title(self, n):
        return JOINTS[n][0]+("   (moved)" if self.places[n]["own"] else "")

    def numbers(self):
        x = self.places.get(self.joint)
        self.name.setText(JOINTS[self.joint][0] if x else "Click a joint.")
        fixed = x and JOINTS[self.joint][1]
        self.why.setText(fixed or ("" if not x else "You can move it up to 1.2 m from where it was."))
        self.edit.setVisible(bool(x) and not fixed)
        if x and not fixed:
            self.quiet = True
            for s, v in ((self.x, x["at"][0]), (self.y, x["at"][1]), (self.z, -x["at"][2])):
                s.show_exact(round(float(v)*100, 1))
            self.auto.setEnabled(x["own"])
            self.quiet = False

    def marks(self):
        view = self.win.view
        if not self.scene() or not self.places:
            return
        view.set_select(None)
        view.show_selection(False)
        view.see_through(self.see.isChecked())
        self.draw()

    def draw(self):
        view = self.win.view
        lines = []
        for n, x in self.places.items():
            up = self.parent(n)
            if up and up != "chassis":                                  # everything else hangs on the body: no lines for that
                lines.append(([tuple(self.places[up]["at"]), tuple(x["at"])], (.45, .8, 1.), 2., False))
        view.set_overlay(self.ID, lines=lines)
        handles = []
        for n, x in self.places.items():
            movable = JOINTS[n][1] is None
            chosen = n == self.joint
            handles.append(dict(id=n, at=[float(v) for v in x["at"]], kind="move" if chosen and movable else "dot",
                                color=(.95, .75, .25) if movable else (.55, .65, .8), label=JOINTS[n][0] if chosen else ""))
        view.set_handles(handles)

    def choose(self, joint):
        if joint not in self.places:
            return
        self.joint = joint
        self.quiet = True
        for i in range(self.list.count()):
            if self.list.item(i).data(Qt.UserRole) == joint:
                self.list.setCurrentRow(i)
        self.quiet = False
        self.numbers()
        if self.scene():
            self.draw()

    def handled(self, i):
        self.choose(i)

    def together(self, joint):
        """joints at the very same place move together (the two exhaust points of one pipe)"""
        at = self.places[joint]["auto"]
        return [n for n, x in self.places.items() if JOINTS[n][1] is None and np.linalg.norm(x["auto"]-at) < .01]

    def put(self, joint, at, step):
        own = dict(self.rig().get("joints") or {})
        start = self.places[joint]["auto"]
        d = np.asarray(at, float)-start
        if np.linalg.norm(d) > R.REACH:
            at = start+d*R.REACH/np.linalg.norm(d)
            self.win.hint("A joint can move 1.2 m at most.")
        for n in self.together(joint):
            own[n] = [round(float(v), 4) for v in at]
        self.keep("joints", own, step)
        self.read()

    def number(self, i, value):
        if self.quiet or not self.places.get(self.joint):
            return
        at = [float(v) for v in self.places[self.joint]["at"]]
        at[i] = value/100 if i < 2 else -value/100
        self.put(self.joint, at, f"rig-joint-{self.joint}")
        for i in range(self.list.count()):
            n = self.list.item(i).data(Qt.UserRole)
            if n:
                self.list.item(i).setText(self.title(n))
        self.numbers()
        if self.scene():
            self.draw()

    def moved(self, i, p):
        if i == self.joint:
            self.places[i]["at"] = np.asarray(p, float)
            self.quiet = True
            for s, v in ((self.x, p[0]), (self.y, p[1]), (self.z, -p[2])):
                s.show_exact(round(float(v)*100, 1))
            self.quiet = False

    def released(self, i):
        if i == self.joint:
            self.put(i, self.places[i]["at"], f"rig-joint-{i}")
            self.fill()
            self.draw()

    def automatic(self):
        own = dict(self.rig().get("joints") or {})
        for n in self.together(self.joint):
            own.pop(n, None)
        self.keep("joints", own, f"rig-auto-{self.joint}")
        self.fill()
        if self.scene():
            self.draw()

    def clicked(self, node, material, point, keys):
        return True
