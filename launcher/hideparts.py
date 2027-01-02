"""hideparts.py: "Hide this part": parts of the car are out of the way for a moment, so that one gets at what is behind them. Only a look: the car, the choices and the build know nothing of it.
Hidden parts can't be hit by clicks, boxes or brushes; what was chosen of them stays chosen. Key H: the part one works on; Shift+H: what is under the mouse. The list lies over the 3D view.
Undo and redo: a step here is taken back before the older steps of the car (history.py), in the order in which they were made."""
import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import QFrame, QHBoxLayout, QMenu, QPushButton
import kinds
from ui import button, emptied, label

WITH = {"door_left": ("window_left", "handle_left"), "door_right": ("window_right", "handle_right"), "door_left_rear": ("window_left_rear",), "door_right_rear": ("window_right_rear",)}      # go with it, but can be shown again alone
CHIPS = 3


class HiddenBar(QFrame):
    """Hidden: [Left door x] [Left window x] Show all"""
    def __init__(self, hider, view):
        super().__init__(view); self.h = hider; self.setObjectName("float"); self.box = QHBoxLayout(self); self.box.setContentsMargins(10, 5, 6, 5); self.box.setSpacing(5); self.hide()
    def fill(self, items):
        emptied(self.box); self.hide()
        if not items: return
        self.box.addWidget(label("Hidden:", "small", False)); room = CHIPS if self.parentWidget().width() > 640 else 1
        for k, name, _ in items[:room]:
            b = button(f"{name}  ×", lambda k=k: self.h.show(k), "view", "Shows it again."); b.setAccessibleName(f"Show again: {name}"); self.box.addWidget(b)
        if len(items) > room:
            b = QPushButton(f"{len(items)-room} more"); b.setObjectName("view"); m = QMenu(b); [m.addAction(name, lambda k=k: self.h.show(k)) for k, name, _ in items[room:]]; b.setMenu(m); self.box.addWidget(b)
        self.box.addWidget(button("Show all", self.h.show_all, "flat", "Everything is back in the picture.")); self.show(); [self.box.itemAt(i).widget().show() for i in range(self.box.count())]; self.place()
    def place(self): self.box.invalidate(); self.box.activate(); self.resize(min(self.sizeHint().width(), max(self.parentWidget().width()-16, 60)), self.sizeHint().height()); self.move(8, 8); self.raise_()


class Hider:
    def __init__(self, window):
        self.w = window; self.items = (); self.past, self.coming = [], []; self.hit = None; self.car = None; self.told = []       # told: called when the list changes
        view = window.view; self.bar = HiddenBar(self, view); view.hovered_at.connect(self._over)
        for k, do in (("H", self.key), ("Shift+H", self.hide_under)): window.single.append(QShortcut(QKeySequence(k), window, activated=do))
    def _over(self, hit): self.hit = hit or self.hit

    # -- what is hidden
    def ready(self): return bool(self.w.mode == "car" and self.w.doc and self.w.view.scene and not self.w.job)
    def mask(self, items=None):
        m = np.zeros(len(self.w.view.scene.tri), bool)
        for _, _, n in self.items if items is None else items: m[n] = True
        return m
    def is_hidden(self, numbers):
        """all of it?"""
        v = self.w.view.veiled(); return bool(v is not None and len(numbers) and v[numbers].all())
    def _put(self, items, step=True):
        if step: self.past.append((self._at(), self.items)); self.coming = []; self.past = self.past[-200:]
        self.items = tuple(items); self.w.view.set_veiled(self.mask()) if self.w.view.scene else None; self.bar.fill(self.items); self.w.undo_buttons()
        for f in self.told: f()
    def hide(self, things):
        """things: [(key, name, numbers of triangles), ...]: one step"""
        new = {k: (k, name, n) for k, name, n in self.items}
        for k, name, n in things:
            n = np.asarray(n, np.int64)
            if k in new: n = np.union1d(new[k][2], n)
            if len(n): new[k] = (k, name, n)
        if {k: len(x[2]) for k, x in new.items()} != {k: len(n) for k, _, n in self.items}:
            self._put(new.values()); self.w.hint(f"{things[0][1]}: hidden. Only here in the picture, the car keeps it.")
    def show(self, *keys):
        left = [x for x in self.items if x[0] not in keys]
        if len(left) < len(self.items): self._put(left)
    def show_all(self): self.show(*(k for k, _, _ in self.items))
    def new_car(self): self.past, self.coming, self.hit = [], [], None; self.items = (); self.w.view.set_veiled(None); self.bar.fill(()); [f() for f in self.told]
    def again(self):
        """the 3D file was read again: the numbers of the triangles may be other ones now"""
        if self.items: self.new_car()

    # -- what one works on
    def role_numbers(self, role):
        from pick import Choice
        p = self.w.pick; return (p.choice if role == p.role and p.choice else Choice(self.w.view.scene, p.parts(role))).numbers()
    def role_things(self, role):
        out = [(role, kinds.NAMES[role], self.role_numbers(role))]
        return out+[(r, kinds.NAMES[r], self.role_numbers(r)) for r in WITH.get(role, ()) if r in kinds.NAMES and self.w.pick.parts(r)]
    def current(self):
        """[(key, name, numbers), ...] of the part that is being edited on this page; [] when there is none"""
        w = self.w; v = w.view; t = w.tool_at.get(w.pages.currentIndex()); p = w.pick
        if p.shown:
            if p.role: return self.role_things(p.role)
            one = p.opt.one
            return [("node "+one, w.spoken(one), v.scene.numbers([(n, m, None) for n, m in v.pieces_of_node(one)]))] if one else []
        role = getattr(t, "role", None)
        if t is not None and type(t).__name__ == "Lights": return [(role, kinds.NAMES[role], t.numbers(role))] if role and len(t.numbers(role)) else []
        n = np.flatnonzero(v.selection_mask()) if v.selection_count()[0] else []
        if len(n): return [self.named(n)]
        k = v.selected()
        return [self.named(v.scene.numbers([(a, b, None) for a, b in k]))] if k else []
    def named(self, numbers):
        """a name for some triangles: of the part they are in most"""
        s = self.w.view.scene; i = np.bincount(np.searchsorted(s.starts, numbers, "right")-1).argmax(); name = self.w.spoken(s.pieces[i].node); return "piece "+name, name, numbers
    def key(self):
        if not self.ready(): return
        now = self.current()
        if not now or not len(now[0][2]): return self.hide_under()
        if self.is_hidden(now[0][2]): self.show(*(k for k, _, _ in now)) if any(k == now[0][0] for k, _, _ in self.items) else self.show_all()
        else: self.hide(now)
    def hide_under(self):
        """what is under the mouse: the part it belongs to, else the piece"""
        if not self.ready(): return
        v, at = self.w.view, (self.hit or {}).get("at") or self.w.view._hover_at; hit = v.pick(*at) if at is not None else None
        if not hit: return self.w.hint("Point at a part of the car first, then press the key.")
        t = v.scene.piece(hit["node"], hit["material"]).start+hit["triangle"]; p = self.w.pick; role = p.under(dict(tri=t)) if p.shown else None
        self.hide(self.role_things(role) if role else [self.named(np.flatnonzero(v.linked([t]) & v._selectable()))])
    def text(self):
        """(words of the button, can it be pressed)"""
        now = self.current() if self.ready() else []; some = bool(now and len(now[0][2])); return ("Show this part" if some and self.is_hidden(now[0][2]) else "Hide this part"), some
    def guard(self, choice, do):
        """do() changes a Choice by a click: what is hidden keeps what it was. -> the choice to go on with"""
        v = self.w.view; veil = v.veiled()
        if veil is None: do(); return
        def mask(): m = np.zeros(len(veil), bool); m[choice().numbers()] = True; return m
        old = mask(); do(); new = mask(); want = np.where(veil, old, new)
        if (want != new).any(): c = choice(); c.on = type(c).of(v.scene, np.flatnonzero(want)).on

    # -- back and forth
    def _at(self): h = self.w.history; return h.at, hash(h.steps[h.at]) if 0 <= h.at < len(h.steps) else 0
    def _ripe(self, stack):
        """is the last one of these steps the newest thing that was done? Steps that no longer fit go away"""
        at = self._at()
        while stack and (stack[-1][0][0] == at[0] and stack[-1][0] != at or stack is self.past and stack[-1][0][0] > at[0]): stack.pop()
        return bool(stack) and stack[-1][0] == at
    def does(self, by):
        """what undo (-1) or redo (1) would do here, "" when the car's own steps come first"""
        stack = self.past if by < 0 else self.coming
        if not stack or not self._ripe(stack): return ""
        a, b = {x[0]: len(x[2]) for x in self.items}, {x[0]: len(x[2]) for x in stack[-1][1]}; names = {x[0]: x[1] for x in (*self.items, *stack[-1][1])}; k = next((k for k in names if a.get(k) != b.get(k)), None); more = (len(a) > len(b)) == (by < 0)
        return f"{names[k]} {'hidden' if more else 'shown again'}" if k else "what is hidden"
    def go(self, by):
        """-> what was done, or "" """
        what = self.does(by)
        if what: a, b = (self.past, self.coming) if by < 0 else (self.coming, self.past); at, items = a.pop(); b.append((at, self.items)); self._put(items, False)
        return what
