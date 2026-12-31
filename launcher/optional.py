"""optional.py: the group "Optional parts of this model" on the page Parts: one row per part that GTA 5 can switch on and off, with a tick. What they are and what Auto does: extras.py. A model without any shows no group."""
import json
from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import QButtonGroup, QCheckBox, QStyle, QStyleOptionButton
import extras, steps
from ui import GOOD, MISSING, UNSURE, Fold, Latest, PartRow, button, emptied, inner, label, row


class NameRow(PartRow):
    """a row without the colored dot: the tick stands in front of it"""
    def paintEvent(self, _):
        o = QStyleOptionButton(); self.initStyleOption(o); o.text = ""; q = QPainter(self); self.style().drawControl(QStyle.CE_PushButton, o, q, self); h = self.height(); f = QFont(self.font()); small = QFont(f); small.setPixelSize(12); q.setFont(small); w = q.fontMetrics().horizontalAdvance(self.state); q.setPen(QColor(self.tone)); q.drawText(QRectF(0, 0, self.width()-10, h), Qt.AlignVCenter | Qt.AlignRight, self.state)
        q.setFont(f); q.setPen(QColor("#a4a6ad" if self.faint else "#e8e6e1")); q.drawText(QRectF(12, 0, self.width()-w-30, h), Qt.AlignVCenter | Qt.AlignLeft, q.fontMetrics().elidedText(self.name, Qt.ElideRight, self.width()-w-30))


class Optional(Fold):
    def __init__(self, page):
        super().__init__("Optional parts of this model", "parts-optional", True); self.page, self.w = page, page.w; self.rows, self.one, self.job = [], None, Latest(); self.lines = {}; self.hide()
        self.box.addWidget(label("GTA 5 can switch these parts on and off. Tick the ones the car should have. Click a name to see the part on the car.", "small")); self.list, v = inner(4); self.items = v; self.box.addWidget(self.list); self.group = QButtonGroup(self); self.group.setExclusive(False)
        self.detail, d = inner(7); d.setContentsMargins(12, 4, 0, 8); self.say = label("", "dim"); d.addWidget(self.say); self.fine = button("This is right", self.confirm, tip_="Takes the question mark away."); self.back = button("Back to Auto", lambda: self.change(self.one)); d.addLayout(row(button("Zoom to it", self.fly), self.back, self.fine, None)); self.detail.hide()
        self.all = button("All on Auto", lambda: self.change(), tip_="The launcher decides for all of these parts. Undo brings your choices back."); self.box.addLayout(row(self.all, None)); self.search = QTimer(self, singleShot=True, interval=900); self.search.timeout.connect(page.search_when_new)
    # ---- which car ----
    def new_car(self): self.job.drop(); self.rows, self.one = [], None; self.search.stop(); self.fill()
    def look(self):
        """the car is on the screen: which optional parts does it have"""
        v, car, doc = self.w.view, self.w.car, self.w.doc
        if not v.scene or not doc or doc.get("hand") or not any(extras.is_one(p.node) for p in v.scene.pieces): return      # a finished car has its optional parts fixed
        copy = json.loads(json.dumps(doc)); self.job.ask(lambda: steps.optional_parts(car, copy), lambda r: self.got(car, r))
    def got(self, car, r):
        if car != self.w.car or not self.w.doc: return
        self.rows = r or []; self.fill(); self.w.optional_known()
    def fill(self):
        self.detail.setParent(None); emptied(self.items); self.lines = {}; [self.group.removeButton(b) for b in self.group.buttons()]
        for r in self.rows:
            n = r["node"]; t = QCheckBox(); t.setAccessibleName(r["name"]); t.setToolTip("On the car, or left out."); t.toggled.connect(lambda on, n=n: self.change(n, on)); b = NameRow(r["name"], (1, 1, 1)); b.clicked.connect(lambda _=0, n=n: self.pressed(n)); self.group.addButton(b); h, v = inner(0); x = row(t, b); x.setStretch(1, 1); v.addLayout(x); self.items.addWidget(h); self.lines[n] = (t, b, h)
        self.setVisible(bool(self.rows)); self.labels()
    def of(self, node): return next((r for r in self.rows if r["node"] == node), None)
    def name(self, node): r = self.of(node); return r["name"] if r else ""
    def labels(self):
        d = self.w.doc
        if not d or not self.rows: return
        ask = {r["node"] for r in extras.doubtful(d, self.rows)}; now = extras.all_of(d, self.lines)
        for n, (t, b, _) in self.lines.items():
            on, by = extras.is_on(d, n), now[n]["by"]; t.blockSignals(True); t.setChecked(on); t.blockSignals(False); b.set_state({"hand": "By hand", "old": "As before"}.get(by, "Auto")+(", not sure" if n in ask and by == "auto" else ""), UNSURE if n in ask else GOOD if by == "hand" else "#a4a6ad", not on)
        self.set_more(f"{len(ask)} to check" if ask else f"{sum(extras.is_on(d, n) for n in self.lines)} of {len(self.lines)} on", UNSURE if ask else "#a4a6ad"); self.all.setEnabled(any(e["by"] != "auto" for e in now.values())); self.text()
    # ---- one part ----
    def text(self):
        r = self.of(self.one); d = self.w.doc
        if not r or not d: return
        by, on = extras.all_of(d, self.lines)[self.one]["by"], extras.is_on(d, self.one); why = r["why"]+"."; auto = f"Auto {'keeps it' if r['on'] else 'leaves it out'}: {why[:1].lower()+why[1:]}" if not why.startswith(("The car file", "Keeps")) else "Auto "+why[:1].lower()+why[1:] if why.startswith("Keeps") else f"Auto {'keeps it' if r['on'] else 'leaves it out'}. {why}"
        self.say.setText({"hand": f"You {'switched it on' if on else 'left it out'}. ", "old": f"It is {'on' if on else 'left out'}, as this car was before. "}.get(by, "It stays on because you chose it for another part. " if on != r["on"] else "")+auto+(" Please check it." if r["doubt"] and by == "auto" else "")); self.back.setVisible(by != "auto"); self.fine.setVisible(r in extras.doubtful(d, self.rows))
    def pressed(self, n): self.close() if n == self.one else self.choose(n, True)
    def close(self):
        self.one = None; self.detail.hide(); [b.setChecked(False) for _, b, _ in self.lines.values()]; self.mark()
    def choose(self, n, fly=False):
        if n not in self.lines: return
        p = self.page; p.close() if p.role else None; self.one = n; p.plain(); [b.setChecked(k == n) for k, (_, b, _) in self.lines.items()]; self.set_open(True); self.items.insertWidget([self.items.itemAt(i).widget() for i in range(self.items.count()) if self.items.itemAt(i).widget() is not self.detail].index(self.lines[n][2])+1, self.detail); self.detail.show(); self.text(); self.mark(); self.fly() if fly else None; QTimer.singleShot(0, lambda: self.w.see(self.lines[n][2], self.detail) if self.one == n and self.lines else None)
    def mark(self):
        """an outline around the part, also when it is left out: one sees where it would be"""
        v = self.w.view
        if v.scene and self.page.shown: v.set_selected(v.pieces_of_node(self.one) if self.one else ())
    def fly(self): v = self.w.view; v.focus_on([(n, m, None) for n, m in v.pieces_of_node(self.one)]) if self.one and v.scene else None
    def change(self, node=None, on=None):
        """on or off by hand; without on: back to Auto; without node: all of them"""
        if not self.w.doc or not self.rows: return
        extras.change(self.w.doc, self.rows, node, on); self.w.optional_changed(); self.w.touched()
    def confirm(self): self.change(self.one, extras.is_on(self.w.doc, self.one))
    def show_all(self):
        """from a question or a note: opens the group at the first part to check"""
        if not self.rows: return
        ask = extras.doubtful(self.w.doc, self.rows); self.choose((ask or self.rows)[0]["node"], True)
    def note(self): d = self.w.doc; return extras.line(d, self.rows) if d and self.rows and extras.doubtful(d, self.rows) else ""
