"""runnerbox.py: how well the car mod fits the chosen runner, in the window. What it says comes from runnercheck.py, which runs beside the window.
StateBox = the card in "Where I play"; StateLine = the short line next to the button that puts a car into the game; OtherRunner = the window for a runner that is not in the list."""
import html, os, time
from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QDialog, QFileDialog, QFrame, QPushButton, QVBoxLayout
import steps      # first: it knows where places.py is
import places, runnercheck, otherrunner
from runnercheck import COLORS
from ui import Latest, button, label, row

MARKS = {"ok": ("✓", COLORS["tested"]), "info": ("·", "#b6b8b4"), "unsure": ("?", COLORS["unsure"]), "here": ("?", COLORS["unsure"]), "no": ("✕", COLORS["no"])}
SHORT = {"tested": "Fully compatible", "worked": "Worked on this PC", "checked": "Should work, not tested", "unsure": "Not sure", "no": "Will not work"}

class StateBox(QFrame):
    """.now = the answer that is shown; done(answer) is called for every new one"""
    def __init__(self, done=None, again=None):
        super().__init__(); self.setObjectName("fits"); self.now = None; self.path = ""; self.done = done; self.jobs = Latest(); v = QVBoxLayout(self); v.setContentsMargins(12, 10, 12, 8); v.setSpacing(5)
        self.head, self.why, self.again, self.list = label("", "h2"), label("", "dim"), label("", "warn"), label("", "small"); self.list.setTextFormat(Qt.RichText); [v.addWidget(x) for x in (self.head, self.why, self.again)]
        self.more = button("What was checked", self.toggle, "flat"); self.redo = button("Check again", lambda: self.ask(self.path, True), "flat"); self.put = button("Put my cars in again", lambda: again and again()); v.addLayout(row(self.more, self.redo, None, self.put)); v.addWidget(self.list); [x.hide() for x in (self.list, self.put, self.again)]
    def toggle(self): on = self.list.isHidden(); self.list.setVisible(on); self.more.setText("Hide what was checked" if on else "What was checked"); self.window().fit_in() if hasattr(self.window(), "fit_in") else None
    def color(self, c): self.head.setStyleSheet(f"color: {c};"); self.setStyleSheet(f"#fits {{ background: #363838; border: none; border-left: 3px solid {c}; }}")
    def ask(self, path, fresh=False):
        """the answer comes a moment later; fresh: also when it is the same folder"""
        if not path: self.path = ""; self.now = None; self.jobs.drop(); self.hide(); return
        if str(path) == self.path and not fresh: return
        self.path = str(path); self.now = None; self.show(); self.color("#b6b8b4"); self.head.setText("Checking this version…"); self.why.setText(""); [x.hide() for x in (self.why, self.again, self.put)]; self.redo.setEnabled(False); self.more.setEnabled(False)
        self.jobs.ask(lambda p=self.path: (p, runnercheck.assess(p)), self.say)
    def say(self, r):
        if r and r[0] != self.path: return
        self.redo.setEnabled(True); r = r[1] if r else dict(state="unsure", head="Not sure", why="The check did not work. Close the game and press \"Check again\".", rows=[], again="", put=False, name=""); self.now = r
        self.color(COLORS[r["state"]]); self.head.setText(r["head"]); self.why.setText(r["why"]); self.why.setVisible(bool(r["why"])); self.again.setText(r["again"]); self.again.setVisible(bool(r["again"])); self.put.setVisible(bool(r.get("put")) and r["state"] != "no"); self.more.setEnabled(bool(r["rows"]))
        self.list.setText("<table cellspacing=0 cellpadding=2>"+"".join(f"<tr><td style='color:{MARKS[k][1]}'>{MARKS[k][0]}&nbsp;</td><td>{html.escape(t)}</td></tr>" for k, t in r["rows"])+"</table>")
        if self.done: self.done(r)
    def busy(self): return self.now is None and bool(self.path)


def dot(color):
    p = QPixmap(20, 20); p.fill(Qt.transparent); q = QPainter(p); q.setRenderHint(QPainter.Antialiasing); q.setBrush(QColor(color)); q.setPen(Qt.NoPen); q.drawEllipse(4, 4, 12, 12); q.end(); return QIcon(p)
class StateLine(QPushButton):
    """left of the button that puts a car into the game: one glance, a click opens "Where I play". Looks again when the window comes back to the front (an update may have run)"""
    def __init__(self, do):
        super().__init__(); self.setObjectName("flat"); self.setCursor(Qt.PointingHandCursor); self.setFocusPolicy(Qt.TabFocus); self.clicked.connect(lambda *_: do()); self.jobs = Latest(); self.now = None; self.at = 0; self.setIconSize(QSize(10, 10)); self.hide(); QApplication.instance().applicationStateChanged.connect(self.back)
    def back(self, s):
        if s == Qt.ApplicationActive and time.monotonic()-self.at > 20: self.refresh()
    def refresh(self):
        p = places.lmb(); self.at = time.monotonic()
        if not p or not places.kind(p): self.now = None; self.jobs.drop(); self.hide(); return
        self.jobs.ask(lambda: runnercheck.assess(p), self.say)
    def say(self, r):
        self.now = r
        if not r: self.hide(); return
        put = r.get("put") and r["state"] != "no"; c = COLORS["unsure"] if put else COLORS[r["state"]]; name = r["name"].split(" with ")[0].split(" (")[0]; self.setIcon(dot(c)); self.setStyleSheet(f"color: {c};"); self.setText(f"{name[:24]}\n{'Put your cars in again' if put else SHORT[r['state']]}"); self.setToolTip("\n".join(t for t in (r["head"]+".", r["why"], r["again"]) if t)); self.show()


class OtherRunner(QDialog):
    """.path = the folder that was added"""
    def __init__(self, parent=None):
        super().__init__(parent); self.setWindowTitle("Other runner"); self.setMinimumWidth(560); self.path = ""; self.found = None; self.game = None; self.jobs = Latest(); v = QVBoxLayout(self); v.setContentsMargins(22, 18, 22, 18); v.setSpacing(10); v.addWidget(label("Other runner (experimental)", "h1"))
        v.addWidget(label("For a program that starts GTA 6 and is not LMB, Tequila or CNF. Nobody has tested the cars with it: they may not show up, or the game may not start. Show its folder, and the launcher looks what can be done.", "dim"))
        self.where = label("No folder chosen yet.", "h2"); self.pick = button("Choose its folder…", self.choose); h = row(self.where, self.pick, gap=12); h.setStretch(0, 1); v.addLayout(h); self.say = label(""); v.addWidget(self.say); self.ask_game = button("Choose the game folder…", self.choose_game); v.addLayout(row(self.ask_game, None)); self.ask_game.hide()
        v.addStretch(); self.yes = button("Add it", self.go, "main"); self.yes.setEnabled(False); v.addLayout(row(None, button("Cancel", self.reject), self.yes))
    def fit_in(self): self.layout().activate(); h = self.layout().totalHeightForWidth(self.width()); self.resize(self.width(), h) if h > self.height() else None
    def choose(self):
        p = QFileDialog.getExistingDirectory(self, "The folder of the program that starts your GTA 6", self.path or "C:/")
        if p: self.game = None; self.look(os.path.normpath(p))
    def choose_game(self):
        p = QFileDialog.getExistingDirectory(self, "The folder of GTA 6 (packs.rpf is in it)", "C:/")
        if p: self.game = os.path.normpath(p); self.look(self.path)
    def look(self, p):
        self.path = str(p); self.found = None; self.where.setText(self.path); self.say.setObjectName("dim"); self.say.setStyle(self.say.style()); self.say.setText("Looking…"); self.yes.setEnabled(False); self.ask_game.hide(); self.jobs.ask(lambda: otherrunner.look(self.path, self.game), self.show_it)
    def show_it(self, r):
        self.found = r if r and r["ok"] else None; self.yes.setEnabled(bool(self.found)); self.say.setObjectName("" if self.found else "warn"); self.say.setStyle(self.say.style())
        self.say.setText("This is what will be tried. It is not tested.\n\n"+"\n".join("•  "+t for t in r["tries"]) if self.found else r["why"] if r else "This folder can't be read."); self.ask_game.setVisible(bool(r and r.get("ask"))); self.fit_in()
    def go(self):
        if self.found: otherrunner.add(self.path, self.found); self.accept()
