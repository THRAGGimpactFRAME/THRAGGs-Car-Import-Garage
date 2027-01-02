"""reportwin.py: "Report a bug", "Give feedback" and the report after a crash. First a small form, then the complete text, which can be changed. Nothing is sent from here: the browser opens GitHub's page with the text in it, and the user presses the button there. What goes in and how private things come out: report.py"""
import subprocess
from pathlib import Path
from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QApplication, QCheckBox, QComboBox, QDialog, QFileDialog, QLineEdit, QPlainTextEdit, QStackedWidget, QVBoxLayout, QWidget
import gamecars, report
from ui import Task, button, label, row
WHERE = ["In the game", "In the mod shop", "In the launcher", "While building or setting up"]
LOGS_FOR = {0: ("game",), 1: ("game",), 2: ("launcher",), 3: ("launcher", "build")}
NO_CAR = "No car in particular"

# the three ways out of this window; the tests put their own in here
def browse(address): return QDesktopServices.openUrl(QUrl.fromEncoded(address.encode()))
def copy(text): QApplication.clipboard().setText(text)
def reveal(path): subprocess.Popen(["explorer", "/select,", str(path)])

class ReportWindow(QDialog):
    """kind: "bug" | "crash" | "idea"; crash: what report.launcher_crash() or game_crash() found; what, more: a fault that the launcher just showed"""
    NAMES = {"bug": "Report a bug", "crash": "Report a crash", "idea": "Give feedback"}
    def __init__(self, win, kind, crash=None, what="", more=""):
        super().__init__(win); self.win, self.kind, self.crash, self.more = win, kind, crash, more; self.facts = None; self.cleaner = None; self.setWindowTitle(self.NAMES[kind]); self.resize(680, 600); self.setMinimumSize(560, 480); out = QVBoxLayout(self); out.setContentsMargins(20, 16, 20, 16); self.pages = QStackedWidget(); out.addWidget(self.pages)
        # the form
        q = QWidget(); v = QVBoxLayout(q); v.setContentsMargins(0, 0, 0, 0); v.setSpacing(7); self.pages.addWidget(q); v.addWidget(label(self.NAMES[kind], "h1")); v.addWidget(label({"bug": "Short answers are fine. Nothing is sent yet: you see the whole text next.", "crash": "The launcher adds the technical part. Nothing is sent yet: you see the whole text next.", "idea": "What do you miss, what do you like, what should be different? Nothing is sent yet: you see the whole text next."}[kind], "dim"))
        self.line = QLineEdit(placeholderText={"bug": "For example: the rear doors open the wrong way", "crash": "", "idea": "For example: a list of favorite colors"}[kind]); self.what = self.box(); self.did = self.box(); self.where = QComboBox(); self.where.addItems(WHERE); self.car = QComboBox(); self.car.addItem(NO_CAR, ""); self.ticks = {}
        for i in range(win.list.count()): x = win.list.item(i); self.car.addItem(x.text().split("\n")[0], x.data(Qt.UserRole)[0])
        if win.car and win.mode == "car" and kind != "idea": self.car.setCurrentIndex(max(0, next((i for i in range(self.car.count()) if self.car.itemData(i) and Path(self.car.itemData(i)) == win.car), 0)))
        v.addWidget(label("In one line", "h2")); v.addWidget(self.line)
        if kind == "crash":
            game = crash.get("kind"); self.line.setText("GTA 6 crashed with the cars in it" if game else "The launcher closed by itself"); v.addWidget(label(f"{report.spoken(crash['when'])}: {crash['what'][:150]}", "small")); self.where.setCurrentIndex(0 if game else 2)
        elif kind == "bug": v.addWidget(label("Where?", "h2")); v.addWidget(self.where)
        v.addWidget(label({"bug": "What happened?", "crash": "What did you do just before? (one sentence is enough)", "idea": "Tell us more"}[kind], "h2")); v.addWidget(self.what, 2)
        if kind == "bug": v.addWidget(label("What did you do before it?", "h2")); v.addWidget(self.did, 1)
        if what: self.what.setPlainText(what); self.line.setText(what.split(". ")[0][:90].rstrip(".")); self.where.setCurrentIndex(3)
        if kind != "idea":
            v.addWidget(label("Which car?", "h2")); v.addWidget(self.car); self.place = label("Reading your versions…", "small"); v.addWidget(self.place); v.addWidget(label("Add the last lines of these logs", "h2"))
            for k, t in report.LOGNAMES: self.ticks[k] = QCheckBox(t)
            v.addLayout(row(*self.ticks.values(), None, gap=16)); self.where.currentIndexChanged.connect(self.pick_logs); self.pick_logs()
            self.read = Task(lambda _: (report.facts(), report.cars(), report.Cleaner()), self.known)
        else: self.read = Task(lambda _: (report.facts(), [], report.Cleaner()), self.known)
        self.next = button("Look at the text", self.preview, "main"); self.next.setDefault(True); v.addLayout(row(None, button("Cancel", self.reject), self.next))
        # the text
        q = QWidget(); v = QVBoxLayout(q); v.setContentsMargins(0, 0, 0, 0); v.setSpacing(8); self.pages.addWidget(q); v.addWidget(label("This is the whole text", "h1")); v.addWidget(label("Names, folders and accounts were taken out. Read it and change what you like. Everybody can read what is posted on GitHub.", "dim")); self.head = QLineEdit(); v.addWidget(self.head); self.text = QPlainTextEdit(); v.addWidget(self.text, 1)
        self.warn = label("There may be something private in this text.", "warn", False); self.fix = button("Take it out", self.again, "view"); v.addLayout(row(self.warn, None, self.fix)); self.say = label("", "small"); v.addWidget(self.say); self.post = button("Open GitHub with this text", self.to_github, "main", "Opens the page for a new message in your browser. You need a free GitHub account there, and nothing is posted before you press the button on that page.")
        v.addLayout(row(button("Back", lambda: self.pages.setCurrentIndex(0)), None, button("Copy", self.to_clipboard, tip_="For a chat or a forum."), button("Save as a file…", self.to_file), self.post)); self.text.textChanged.connect(self.changed); self.head.textChanged.connect(self.changed); self.line.setFocus() if kind != "crash" else self.what.setFocus()
    @staticmethod
    def box(): b = QPlainTextEdit(); b.setTabChangesFocus(True); b.setMinimumHeight(54); b.setStyleSheet("font-size: 13px"); return b
    def pick_logs(self, *_):
        on = LOGS_FOR[self.where.currentIndex()]; [c.setChecked(k in on) for k, c in self.ticks.items()]
    def known(self, r):
        if not r: return
        self.facts, self.cars, self.cleaner = r; fits = getattr(getattr(self.win, "fits", None), "now", None)
        if fits and fits.get("head"): self.facts.insert(2, ("The launcher says about the runner", fits["head"]+(". "+fits["why"] if fits.get("state") in ("unsure", "no") else "")))
        if self.kind != "idea": d = dict(self.facts); self.place.setText(f"Filled in by itself: launcher {d['Launcher']}, {d['Runner']}, {d['System']}, {d['Graphics card']}, and the names of your cars in the game.")
    def car_line(self):
        if not self.car.currentData(): return NO_CAR
        x = next((self.win.list.item(i) for i in range(self.win.list.count()) if self.win.list.item(i).data(Qt.UserRole)[0] == self.car.currentData()), None); h = gamecars.car(x.data(Qt.UserRole+2)) if x else None; state = x.text().split("\n")[-1] if x else ""; return self.car.currentText()+(f", a variant of the {h['name']}" if h else "")+(f" ({state})" if state else "")
    def preview(self):
        if self.cleaner is None: self.known((report.facts(), report.cars() if self.kind != "idea" else [], report.Cleaner()))      # quicker than the reading beside the window
        what, did = self.what.toPlainText(), self.did.toPlainText(); f = self.facts
        if self.kind == "idea": t = report.text_of("idea", [("Feedback", what or self.line.text())], f[:2], cleaner=self.cleaner)
        else:
            rows = ([("What did you do just before?", what)] if self.kind == "crash" else [("Where?", self.where.currentText()), ("What happened?", what), ("What did you do before it?", did)])+[("Which car?", self.car_line())]; L = report.logs([k for k, c in self.ticks.items() if c.isChecked()], self.car.currentData() or None)
            if self.more: L.insert(0, ("What the launcher said", self.more[-6000:]))
            t = report.text_of(self.kind, rows, f, self.crash, L, self.cars, self.cleaner)
        self.head.setText(self.cleaner.clean(self.line.text().strip() or {"bug": "A bug", "idea": "Feedback", "crash": "A crash"}[self.kind])); self.text.setPlainText(t); self.pages.setCurrentIndex(1); self.changed()
    def content(self): return self.head.text().strip() or self.NAMES[self.kind], self.text.toPlainText()
    def changed(self):
        t, x = self.content(); bad = self.cleaner.clean(t) != t or self.cleaner.clean(x).strip() != x.strip(); self.warn.setVisible(bad); self.fix.setVisible(bad); self.say.setText("" if report.address(t, x)[1] else "This text is too long for the address of a page. GitHub opens with the short part, and the folder with the whole report opens too: drop that file into the page.")
    def again(self): t, x = self.content(); self.head.setText(self.cleaner.clean(t)); self.text.setPlainText(self.cleaner.clean(x))
    def to_github(self):
        t, x = self.content(); u, whole = report.address(t, x)
        if not whole:
            try: f = report.save(t, x)
            except OSError: return self.say.setText("The file could not be saved. Press \"Save as a file…\" and choose another folder.")
        if not browse(u): return self.say.setText("No browser opened. Press \"Copy\" and paste the text on GitHub yourself: github.com/THRAGGimpactFRAME/THRAGGs-Car-Import-Garage, page Issues.")
        if not whole: reveal(f)
        self.say.setText("GitHub is open in your browser. Look at it once more there, then press the button on that page to post it."+("" if whole else f" Drop the file {f.name} into the text first."))
    def to_clipboard(self): t, x = self.content(); copy(f"{t}\n\n{x}"); self.say.setText("Copied.")
    def to_file(self):
        p, _ = QFileDialog.getSaveFileName(self, "Save the report", str(Path.home()/"Downloads/car-report.txt"), "Text (*.txt)")
        if not p: return
        t, x = self.content()
        try: Path(p).write_text(f"{t}\n\n{x}", encoding="utf-8"); self.say.setText("Saved.")
        except OSError: self.say.setText("The file could not be saved there. Choose another folder.")

def show(w): w.setAttribute(Qt.WA_DeleteOnClose); w.exec()
def bug(win, what="", more=""): show(ReportWindow(win, "bug", what=what, more=more))
def idea(win): show(ReportWindow(win, "idea"))
def crash(win, c): show(ReportWindow(win, "crash", c))
