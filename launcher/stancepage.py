"""stancepage.py: the page "Stance": how high the car stands, how the wheels lean and how far out they are. Only doc["stance"] is written; stancedata.py says how it gets into the game."""
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QVBoxLayout
import stancedata as S
import ui
from toolpages import ToolPage
from ui import Choices, Slide, button, label

ui.GLYPHS.setdefault("stance", [("l", 4, 12, 20, 12), ("l", 12, 3, 12, 8.5), ("l", 9.5, 6, 12, 8.5, 14.5, 6), ("l", 12, 21, 12, 15.5), ("l", 9.5, 18, 12, 15.5, 14.5, 18)])
# ready choices: for height, tilt and width together (front, rear)
LEVELS = [("stock", "As it came", {}), ("sport", "Sport", dict(height_front=-25, height_rear=-25, tilt_front=10, tilt_rear=15)), ("low", "Low", dict(height_front=-50, height_rear=-50, tilt_front=20, tilt_rear=25, out_front=10, out_rear=10)),
          ("slammed", "Very low", dict(height_front=-75, height_rear=-75, tilt_front=50, tilt_rear=60, out_front=15, out_rear=15)), ("high", "Raised", dict(height_front=50, height_rear=50)), ("higher", "Very high", dict(height_front=100, height_rear=100, out_front=20, out_rear=20))]
GROUPS = [("Height of the body", "height", " cm", .1, 1), ("Wheel tilt (plus: the top leans in)", "tilt", " °", .1, 1), ("Wheels further out, each side", "out", " cm", .1, 1)]


class Stance(ToolPage):
    ID = "stance"; TITLE = "Stance"; ICON = "stance"; HINT = "How low the car sits and how its wheels stand."
    WORDS = ("suspension", "ride height", "lower", "lowered", "lift", "camber", "tilt", "tyres", "tires", "wheels", "track width", "offset", "spacer", "slammed")
    ORDER = 31

    def __init__(self, win):
        super().__init__(win); self.quiet = False
        v = QVBoxLayout(self); v.setContentsMargins(0, 0, 0, 0); v.setSpacing(8)
        v.addWidget(label("Ready-made", "h2")); self.level = Choices([(k, n) for k, n, _ in LEVELS], 3); self.level.picked.connect(self.set_level); v.addWidget(self.level)
        self.slide = {}; of = {k: (n, lo, hi) for k, n, lo, hi in S.ITEMS}
        for title, kind, unit, by, dec in GROUPS:
            v.addSpacing(4); v.addWidget(label(title, "h2"))
            for e in ("front", "rear"):
                key = f"{kind}_{e}"; n, lo, hi = of[key]; s = Slide(n, lo, hi, unit, by, 0, dec, big=False); s.slider.setPageStep(10); s.slider.setAccessibleName(f"{title}, {n.lower()}"); s.slider.valueChanged.connect(lambda x, key=key: self.put(key, x)); self.slide[key] = s; v.addWidget(s)
        v.addSpacing(4); self.gaps = label("", "small"); v.addWidget(self.gaps); self.gapper = QTimer(self, singleShot=True, interval=350); self.gapper.timeout.connect(self.measure)
        self.bback = button("Back to how it came", lambda: self.set_level("stock")); v.addWidget(self.bback)
        v.addWidget(label("This is how the car starts. Every mod shop can change it later, for each car on its own. It comes on top of the height on the page Handling, and it is in the game after the next build.", "small")); v.addStretch()

    def show_car(self):
        was, self.quiet = self.quiet, True; now = S.values(self.win.doc); self.setEnabled(self.win.doc is not None)
        for k, s in self.slide.items(): s.slider.setValue(now[k]); s._slid(now[k])
        level = next((k for k, _, x in LEVELS if all(now[i] == x.get(i, 0) for i in S.KEYS)), None); g = self.level.group; g.setExclusive(False); [b.setChecked(k == level) for k, b in self.level.of.items()]; g.setExclusive(True)
        self.bback.setEnabled(any(now.values())); self.quiet = was; self.gapper.start()

    def enter(self): self.show_car()
    def leave(self): self.gapper.stop()

    def measure(self):
        """do the tires still fit under the body?"""
        if not self.isVisible() or not self.win.doc: return
        try: g = self.win.view.gap_report() or {}
        except Exception: g = {}
        t = []
        for k, n in (("lf", "Front"), ("lr", "Rear")):
            a = (g.get(k) or {}).get("above")
            if a is not None: t.append(f"{n} tires: {a*100:.1f} cm of space above." if a >= 0 else f"{n} tires: the body covers the top {-a*100:.1f} cm.")
        self.gaps.setText("\n".join(t)); self.gaps.setVisible(bool(t))

    def saved(self, new, key):
        if self.quiet or self.win.doc is None or new == S.values(self.win.doc): return
        d = {k: x for k, x in new.items() if x}
        if d: self.win.doc["stance"] = d
        else: self.win.doc.pop("stance", None)
        self.win.wheels(); self.win.touched("stance-"+key); self.show_car()

    def put(self, key, x): self.saved({**S.values(self.win.doc), key: int(x)}, key)
    def set_level(self, level): self.saved({**dict.fromkeys(S.KEYS, 0), **next(x for k, _, x in LEVELS if k == level)}, "level")
