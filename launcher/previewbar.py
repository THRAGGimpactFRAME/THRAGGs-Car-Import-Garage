"""previewbar.py: the strip at the bottom of the 3D view with the switches of what one can try out there: the lamps (lampview.py) and a crash (crashview.py). One at a time; nothing of it changes the car."""
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QPushButton, QVBoxLayout
import numpy as np
import crashpreview, kinds, lampview
from ui import DIM, Latest, button, glyph_icon, label

BLINK = 420


def switch(text, do, tip_=""):
    b = button(text, lambda: None, "view", tip_); b.setCheckable(True); b.clicked.connect(lambda *_: do(b.isChecked())); return b


class Strip(QFrame):
    """a card at the lower edge of the view: a title, a cross, and buttons in as many lines as they need"""
    MOST = 99      # so many buttons in a line
    def __init__(self, view, title, close):
        super().__init__(view); self.setObjectName("float"); self.hide(); v = QVBoxLayout(self); v.setContentsMargins(12, 7, 8, 9); v.setSpacing(6); self.title = label(title, "h2", False); self.say = label("", "small", False); self.say.setMinimumWidth(10); self.cross = button("", close, "flat", "Puts everything back."); self.cross.setIcon(glyph_icon("cross", DIM, 14)); self.cross.setFixedWidth(26); self.cross.setAccessibleName(f"Close: {title}")
        self.head = QHBoxLayout(); self.head.setSpacing(8); self.head.addWidget(self.title); self.head.addWidget(self.say, 1); self.head.addWidget(self.cross); v.addLayout(self.head); self.grid = QGridLayout(); self.grid.setSpacing(5); v.addLayout(self.grid); self.items = []; self.wide = 0
    def set_items(self, items): self.items = items; self.wide = 0
    def place(self):
        r = self.parentWidget().rect(); room = r.width()-16; need = [max(x.sizeHint().width(), 60) for x in self.items]; cols = min(self.MOST, len(need))
        while cols > 1 and sum(max(need[i] for i in range(c, len(need), cols)) for c in range(cols))+5*(cols-1)+22 > room: cols -= 1
        if cols < len(need): rows = -(-len(need)//cols); cols = -(-len(need)//rows)       # lines of the same length
        if cols != self.wide:
            [self.grid.removeWidget(x) for x in self.items]; [self.grid.addWidget(x, i//cols, i % cols) for i, x in enumerate(self.items)]; self.wide = cols
        rows = -(-len(need)//cols); tall = max(x.sizeHint().height() for x in self.items); w = min(max(sum(max(need[i] for i in range(c, len(need), cols)) for c in range(cols))+5*(cols-1)+22, 330), room)
        self.setFixedSize(max(w, 100), 16+6+max(self.cross.sizeHint().height(), self.title.sizeHint().height())+rows*tall+5*(rows-1)); self.move((r.width()-self.width())//2, r.height()-self.height()-8); self.raise_()


class LampStrip(Strip):
    def __init__(self, window):
        super().__init__(window.view, "Lights", lambda: window.set_night(False)); self.w = window; self.lamps = window.lamps; self.on = set(lampview.USUAL); self.buttons = {}; self.lit = True
        for k, n in lampview.NAMES: self.buttons[k] = switch(n, lambda on, k=k: self.turn(k, on), {"laser": "The beam of the laser eye. It shines with the high beam, and that lamp goes dark.", "left": "Blinks.", "right": "Blinks."}.get(k, ""))
        self.dark = switch("Dark", self.darken, "Night around the car."); self.set_items([*self.buttons.values(), self.dark]); self.blink = QTimer(self, interval=BLINK); self.blink.timeout.connect(self.tick)
    def turn(self, k, on):
        if k == "laser" and on and not self.lamps.has_laser(): self.buttons[k].setChecked(False); return self.w.hint("This car has no laser yet. Choose one on the page \"Lights\", under \"Laser eye\".")
        (self.on.add if on else self.on.discard)(k)
        if k == "laser" and on: self.on.add("high")          # in the game it shines only with the high beam
        if k == "high" and not on: self.on.discard("laser")
        if k == "high" and on and self.lamps.has_laser(): self.on.add("laser")
        if k in ("left", "right") and on: self.on.discard({"left": "right", "right": "left"}[k])
        self.show_now()
    def darken(self, on): self.w.view.set_night(on)
    def tick(self): self.lit = not self.lit; self.lamps.put(self.on, self.lit)
    def show_now(self):
        for k, b in self.buttons.items(): b.setChecked(k in self.on)
        self.lit = True; self.blink.start() if {"left", "right"} & self.on else self.blink.stop(); self.lamps.put(self.on, True); self.words()
    def words(self): self.say.setText("" if self.lamps.known() else "Still looking for the lamps of this car…")
    def open(self): self.dark.setChecked(self.w.view.night()); self.show_now(); self.show(); self.place(); self.w.view.set_fill(.6)
    def close_(self): self.blink.stop(); self.lamps.put(()); self.hide(); self.w.view.set_fill(None)


class CrashStrip(Strip):
    MOST = 4      # where it is hit, and under that how hard
    LEVELS = ("Light", "Medium", "Hard")
    def __init__(self, window):
        super().__init__(window.view, "Crash", self.close_); self.w = window; self.job = Latest(); self.bound = self.key = self.shown = None; self.made = {}; self.side, self.level = "front", 1; self.later = QTimer(self, singleShot=True, interval=400); self.later.timeout.connect(self.choose)
        self.sides = [(k, switch(n, lambda on, k=k: (self.turn(k), self.choose(side=k)), f"The car is hit {t}.")) for k, n, t in (("front", "Front", "at the front"), ("rear", "Rear", "at the rear"), ("left", "Left", "on the left side"), ("right", "Right", "on the right side"))]
        self.levels = [(i, switch(n, lambda on, i=i: self.choose(level=i), t)) for i, (n, t) in enumerate(zip(self.LEVELS, ("About 35 km/h.", "About 60 km/h.", "About 110 km/h.")))]
        self.fix = button("Repair", self.repair, "view", "The car is whole again."); self.set_items([b for _, b in (*self.sides, *self.levels)]+[self.fix])
    def turn(self, side):
        """the side that is hit comes into sight"""
        v = self.w.view; c = v._framed("three", False); c.yaw = dict(front=-146, rear=35, left=-112, right=112)[side]; c.pitch = 14; v._flat_side, v._fit_view, v._fresh, v._stale = None, None, True, False; v._go(c, True)
    def marks(self, on=True):
        for k, b in self.sides: b.setChecked(on and k == self.side)
        for i, b in self.levels: b.setChecked(on and i == self.level)
        self.fix.setEnabled(self.w.view.crashed())
    def open(self):
        if not self.w.doc or not self.w.view.scene: return
        self.w.lampbar.hide(); self.w.crash_button.setChecked(True); self.show(); self.place(); self.choose()
    def close_(self):
        was = not self.isHidden(); self.job.drop(); self.later.stop(); self.w.view.set_crash(); self.hide(); self.w.crash_button.setChecked(False)
        if was: self.w.lamps.again(); self.w.lampbar.open() if self.w.night_button.isChecked() and self.w.doc and self.w.view.scene and not self.w.on_lights() else None
    def new_car(self): self.bound = self.key = None; self.made = {}; self.close_()
    def repair(self): self.job.drop(); self.later.stop(); self.w.view.set_crash(); self.w.lamps.again(); self.marks(False); self.say.setText("")
    def choose(self, side=None, level=None):
        self.side, self.level = side or self.side, self.level if level is None else level; self.marks(); w = self.w; s = w.view.scene; d = w.doc; p = w.pick; self.later.stop()
        if not s or not d or self.isHidden(): return
        if p.waiting():                                    # doors, hood and windows bend and break on their own: they have to be known; all the rest may come later
            p.search_when_new(); self.later.start()
            if not p.auto: return self.say.setText("Looking for doors, hood and windows first…")
        stay = tuple(sorted((d.get("destruction") or {}).get("stay") or [])); roles = {r: w.lamps.numbers(r) for _, rs in crashpreview.OF for r in rs if r in kinds.NAMES}
        key = (id(s), tuple((r, len(n), int(n.sum()) if len(n) else 0) for r, n in roles.items())); side, level = self.side, self.level; what = side, level, stay
        if key != self.key: self.key, self.bound, self.made = key, None, {}
        if what in self.made and self.shown == (key, what) and w.view.crashed(): return
        if what in self.made: return self.show_it(what, self.made[what])
        self.say.setText("Bending the car…"); bound = self.bound; wheels = d.get("wheels") or {}
        def work():
            b = bound
            try:
                if b is None: b = crashpreview.Bind(s, wheels, crashpreview.groups(s, lambda r: roles.get(r, ())))
                return key, b, crashpreview.points(b, *crashpreview.bend(b, side, level, stay), s._nor)
            except Exception:
                import traceback; traceback.print_exc(); return key, None, None
        def done(r):
            if r[0] != self.key or self.isHidden(): return
            if r[1] is None: self.marks(False); return self.say.setText("No preview: the files of the building tools for it are not there.")
            self.bound = r[1]; self.made[what] = r[2]; len(self.made) > 6 and self.made.pop(next(iter(self.made))); self.show_it(what, r[2])
        self.job.ask(work, done)
    def show_it(self, what, got):
        side, level, _ = what; w = self.w; self.shown = self.key, what; n = len(w.view.scene.tri); safe = (w.doc.get("destruction") or {}).get("lamps")
        def mask(roles): m = np.zeros(n, bool); [m.__setitem__(w.lamps.numbers(r), True) for r in roles if r in kinds.NAMES]; return m
        gone, dark = mask(crashpreview.GLASS.get((side, level), ())), mask(() if safe else crashpreview.LAMPS.get((side, level), ()))
        w.view.set_crash(*got, gone, dark); w.lamps.again(); self.marks(); self.say.setText("A preview: the game bends it differently.")
