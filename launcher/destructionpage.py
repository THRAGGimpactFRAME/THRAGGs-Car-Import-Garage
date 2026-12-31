"""destructionpage.py: the page "Destruction": how much damage the car takes and what may not come off.
Only doc["destruction"] is written; destructiondata.py says how it gets into the game. Doors, hood and trunk that stay on are green on the car."""
import json
import traceback
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QCheckBox, QVBoxLayout
import destructiondata as D
from toolpages import ToolPage
from ui import Choices, Fold, button, label

GREEN = (.25, .85, .40)


class Destruction(ToolPage):
    ID = "destruction"; TITLE = "Destruction"; ICON = "destruction"; HINT = "How much your car can take. Only your car changes, never a car of the game."
    WORDS = ("strength", "damage", "crash", "unbreakable", "armor", "tyres", "doors")
    ORDER = 45

    def __init__(self, win):
        super().__init__(win); self.quiet = False; self.on = False; self.parts_of = None
        v = QVBoxLayout(self); v.setContentsMargins(0, 0, 0, 0); v.setSpacing(8)
        v.addWidget(label("Damage the car takes", "h2"))
        self.whole = Choices([(k, n) for k, n, _ in D.LEVELS], 3); self.whole.picked.connect(self.set_level); v.addWidget(self.whole); self.mix = label("", "small"); v.addWidget(self.mix)
        fine = Fold("Each kind on its own", "destruction-fine", False); self.slides = {}
        for key, name in D.VALUES:
            fine.box.addWidget(label(name, "small")); s = Choices([(k, n) for k, n, _ in D.LEVELS], 3); fine.box.addWidget(s); self.slides[key] = s
            s.picked.connect(lambda k, key=key: self.put(key, next(x for l, _, x in D.LEVELS if l == k)))
        v.addWidget(fine)
        v.addSpacing(6); v.addWidget(label("Stays on after a crash", "h2"))
        self.parts = {}
        for key, name, _ in D.PARTS:
            b = QCheckBox(name); b.setCursor(Qt.PointingHandCursor); b.toggled.connect(lambda on, key=key: self.set_stay(key, on)); v.addWidget(b); self.parts[key] = b
        v.addSpacing(6); v.addWidget(label("Wheels and lamps", "h2"))
        self.switches = {}
        for key, name in D.SWITCHES:
            b = QCheckBox(name); b.setCursor(Qt.PointingHandCursor); b.toggled.connect(lambda on, key=key: self.set_switch(key, on)); v.addWidget(b); self.switches[key] = b
        v.addSpacing(8); self.bback = button("Set everything back as in the game", self.back, tip_="Takes every change of this page back."); v.addWidget(self.bback)
        self.why = label("Damage works on the car you sit in. Dents and windows break as in the game; no setting for them is known. It is in the game after the next build.", "small"); v.addWidget(self.why)
        v.addStretch()

    # ---- what stands there ----
    def data(self): return (self.win.doc or {}).get("destruction") or {}

    def value(self, key): return D.level((self.data().get("values") or {}).get(key, 1.))

    def show_car(self):
        doc = self.win.doc; was, self.quiet = self.quiet, True
        self.setEnabled(doc is not None)
        level = next((k for k, _, x in D.LEVELS if all(abs(self.value(w)-x) < 1e-6 for w in D.WHOLE)), None)
        self.mark(self.whole, level)
        self.mix.setText("" if level else "A mix of your own (see below)."); self.mix.setVisible(not level)
        for key, s in self.slides.items(): self.mark(s, next(k for k, _, x in D.LEVELS if x == self.value(key)))
        for key, b in self.parts.items(): b.setChecked(key in (self.data().get("stay") or []))
        for key, b in self.switches.items(): b.setChecked(bool(self.data().get(key)))
        self.bback.setEnabled(bool(self.data())); self.quiet = was; self.paint()

    @staticmethod
    def mark(choices, level):
        g = choices.group; g.setExclusive(False); [b.setChecked(k == level) for k, b in choices.of.items()]; g.setExclusive(True)

    def enter(self): self.on = True; self.parts_of = None; self.paint()

    def leave(self):
        self.on = False; view = self.win.view
        if view is not None: view.set_marks({})

    def found(self):
        """{part: [(node, material, triangles)]} of the doors, hood and trunk of this car, as the preview opens them"""
        view = self.win.view; scene = getattr(view, "scene", None)
        if scene is None: return {}
        if self.parts_of and self.parts_of[0] is scene: return self.parts_of[1]
        try:
            import rigdata
            found = {k: x["parts"] for k, x in rigdata.lids(self.win.car, self.win.doc, scene).items()}
        except Exception: traceback.print_exc(); found = {}
        self.parts_of = (scene, found); return found

    def paint(self):
        view = self.win.view
        if not self.on or view is None or getattr(view, "scene", None) is None: return
        stay = self.data().get("stay") or []
        found = self.found() if stay else {}
        view.set_marks({"stays "+k: (GREEN, found[k]) for k in stay if k in found})

    # ---- changes ----
    def saved(self, change, key):
        """change(dict doc["destruction"]); what is as in the game is taken away"""
        if self.quiet or self.win.doc is None: return
        doc = self.win.doc; d = json.loads(json.dumps(self.data())); change(d)
        for k in [k for k, x in d.items() if not x]: del d[k]
        if d == self.data(): return
        if d: doc["destruction"] = d
        else: doc.pop("destruction", None)
        self.win.touched("destruction-"+key); self.show_car()

    def values_to(self, keys, x, name):
        def change(d):
            v = d.setdefault("values", {})
            for k in keys:
                if abs(x-1) < 1e-6: v.pop(k, None)
                else: v[k] = round(min(4., max(0., x)), 4)
        self.saved(change, name)

    def put(self, key, x): self.values_to((key,), x, key)
    def set_level(self, level): self.values_to(D.WHOLE, next(x for k, _, x in D.LEVELS if k == level), "level")

    def set_stay(self, key, on):
        def change(d):
            have = [k for k, _, _ in D.PARTS if k in (d.get("stay") or []) and k != key]
            d["stay"] = [k for k, _, _ in D.PARTS if k in have or on and k == key]
        self.saved(change, "stay")

    def set_switch(self, key, on):
        self.saved(lambda d: d.__setitem__(key, bool(on)), key)

    def back(self):
        self.saved(lambda d: d.clear(), "back"); self.win.hint("Damage is as in the game again. Undo brings your changes back.")
