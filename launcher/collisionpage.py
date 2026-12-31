"""collisionpage.py: the page Collisions. Shows the car's collision shape in the 3D view; what it sets is in collisiondata.py (doc["collisions"])."""
import json
from pathlib import Path

from PySide6.QtWidgets import QCheckBox

import collisiondata as C
import rigdata as R
import ui
from rigpages import MODEL, RigPage
from ui import button, label

LOOK = {"part": ((1., .82, .25), "Yellow: fitted to your doors, hood, trunk, bumpers and glass."),
        "body": ((.35, .85, 1.), "Blue: fitted to the outline of your body. The numbers below move these."),
        "game": ((.55, .57, .64), "Grey: the game car's own (seats, engine, exhaust, mirrors).")}
NAMES = [("width", "Wider, each side"), ("front", "Longer at the front"), ("rear", "Longer at the back"), ("roof", "Higher at the roof")]


class Collisions(RigPage):
    ID = "collisions"; TITLE = "Collisions"; ORDER = 24
    HINT = "The shape that hits walls and other cars."
    WORDS = ("collision", "hitbox", "crash", "shape", "walls")

    def build(self):
        lay = self.lay
        self.show_ = {}
        for key, (color, text) in LOOK.items():
            box = QCheckBox({"part": "Parts", "body": "Body", "game": "The game's own"}[key])
            box.setChecked(key != "game")
            box.setIcon(dot_(color))
            box.setToolTip(text)
            box.toggled.connect(lambda _: self.draw())
            self.show_[key] = box
        lay.addLayout(ui.row(*self.show_.values(), None))
        lay.addWidget(label("\n".join(t for _, t in LOOK.values()), "small"))
        self.see = QCheckBox("See through the body")
        self.see.toggled.connect(lambda on: self.win.view.see_through(on))
        lay.addWidget(self.see)
        self.slide = {}
        for key, name in NAMES:
            s = ui.Slide(name, -25, 25, " cm", 1, 0, big=False)
            s.slider.setValue(0)
            s.slider.valueChanged.connect(lambda v, key=key: self.number(key, v))
            self.slide[key] = s
            lay.addWidget(s)
        self.reset = button("Back to automatic", self.automatic, "danger")
        lay.addWidget(self.reset)
        lay.addWidget(label("The shape follows the body by itself. Change it only if the car stops too early or too late at a wall. Which part a shape follows comes from Model parts.", "small"))

    def fill(self):
        self.quiet = True
        v = C.values(self.win.doc)
        for key, s in self.slide.items():
            s.slider.setValue(round(v[key]*100))
            s._slid(s.slider.value())
        self.reset.setEnabled(any(v.values()))
        self.quiet = False

    def number(self, key, cm):
        if self.quiet or not self.data:
            return
        doc = self.win.doc
        v = C.values(doc)
        v[key] = cm/100
        v = {k: x for k, x in v.items() if x}
        if v:
            doc["collisions"] = v
        else:
            doc.pop("collisions", None)
        self.reset.setEnabled(bool(v))
        self.win.touched(f"collisions-{key}")
        self.draw()

    def automatic(self):
        self.win.doc.pop("collisions", None)
        self.win.touched("collisions-reset")
        self.fill()
        self.draw()

    def marks(self):
        view = self.win.view
        if not self.scene():
            return
        view.set_select(None)
        view.show_selection(False)
        view.see_through(self.see.isChecked())
        self.draw()

    def draw(self):
        if not self.scene() or not self.active:
            return
        try:
            shapes = C.shapes(self.win.car, self.win.doc, self.data["ref"], self.codes())
        except (OSError, ValueError, KeyError) as e:
            self.win.hint("The collision shape could not be worked out for this car.")
            print("collisions:", repr(e))
            return
        wire = [(S, LOOK[follows][0], 1.) for _, S, follows in shapes if self.show_[follows].isChecked()]
        self.win.view.set_overlay(self.ID, wire=wire)

    def clicked(self, node, material, point, keys):
        return True


def dot_(color):
    from rigpages import dot
    return dot(color)
