"""setupwin.py: the window "Set up": which LMB folder, and the first setup that reads the user's own game (firstrun.py). Opens by itself on a new PC, later with "LMB folder" in the left column.
Where LMB and the game are: tools/scripts/places.py, one place for launcher and tools."""
import os, subprocess, sys, threading
from pathlib import Path
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QCheckBox, QDialog, QFileDialog, QListWidget, QListWidgetItem, QMessageBox, QProgressBar, QVBoxLayout
import progress, steps      # steps first: it knows where places.py is
import places, runnerbox
from ui import APP, GOOD, Task, button, label, row

def needed():
    """what the first setup still has to make; empty = this PC is ready"""
    try: import firstrun
    except ImportError: return []
    return list(firstrun.needed())
def problems():
    """what is in the way of the first setup, in sentences"""
    try: import firstrun
    except ImportError: return []
    return list(firstrun.check())
def lmb_wrong():
    """"" = a good LMB is chosen, else the sentence for the user"""
    p = places.lmb()
    if not p: return "Choose the folder of the program that starts your game first (LMB, Tequila or CNF)."
    r = places.look(p, every=True, newer=True); return "" if r["ok"] else r["why"]
def ready(): return not lmb_wrong() and not needed()


class SetUp(QDialog):
    """.moved = another LMB than before was chosen; .again = the cars have to go into the same one once more"""
    line, over = Signal(float, str), Signal(int, str)
    def __init__(self, parent=None):
        super().__init__(parent); self.setWindowTitle("Set up"); self.setMinimumWidth(620); self.was = places.lmb(); self.moved = self.again = False; self.good = None; self.p = None; self.stopped = False; self.search = None; self.off = False
        v = QVBoxLayout(self); v.setContentsMargins(22, 18, 22, 18); v.setSpacing(10); new = bool(needed()) or not self.was; self.title = label("Set up the launcher" if new else "Where you play", "h1"); v.addWidget(self.title)
        v.addWidget(label("Your cars go into the program that starts your GTA 6: LMB (LarpMoreBetter), Tequila or CNF. Which one do you play with?", "dim"))
        self.list = QListWidget(); self.list.setObjectName("box"); self.list.setFixedHeight(104); v.addWidget(self.list); self.list.currentItemChanged.connect(lambda *_: self.look()); self.said = label(""); self.other = button("Choose another folder…", self.choose); self.more = button("Other runner (experimental)…", self.add_other, "flat", "A program that starts GTA 6 and is not in the list."); h = row(self.said, self.other, gap=12); h.setStretch(0, 1); v.addLayout(h); self.said.setMinimumHeight(38); self.out = button("Take the cars out again", self.cars_out); self.box = runnerbox.StateBox(self.checked, self.put_again); v.addWidget(self.box); self.box.hide(); v.addLayout(row(self.more, None, self.out)); self.out.hide()
        self.first = label("The first setup", "h2"); self.why = label("The launcher reads the parts it needs from your own GTA 6. This happens once and takes a few minutes. Your game files stay as they are, and nothing is sent anywhere.", "dim"); self.agree = QCheckBox("This is my own copy of GTA 6, and the launcher may read its files on this PC."); self.agree.setChecked(bool(places.read().get("agreed"))); self.agree.toggled.connect(self.buttons)
        self.now = label("", "dim"); self.meter = QProgressBar(); self.meter.setTextVisible(False); self.meter.setFixedHeight(6); self.meter.setRange(0, 1000); self.part = [self.first, self.why, self.agree]; [v.addWidget(x) for x in (*self.part, self.now, self.meter)]; self.now.hide(); self.meter.hide()
        v.addStretch(); self.no = button("Later" if new else "Cancel", self.reject); self.yes = button("", self.go, "main"); self.yes.setDefault(True); v.addLayout(row(None, self.no, self.yes)); self.line.connect(self.tell, Qt.QueuedConnection); self.over.connect(self.ended, Qt.QueuedConnection)
        if self.was: self.put(self.was, True)
        for p, r in (places.read().get("others") or {}).items(): self.put(r.get("path") or p) if os.path.isdir(p) else None
        self.buttons(); self.seek()
    # ---- the folder ----
    def seek(self):
        self.said.setText("Looking for LMB, Tequila and CNF on this PC…") if not self.list.count() else None
        def found(rows):
            self.search = None
            if self.off: return
            self.found(rows)
        self.search = Task(lambda task: places.find(stop=lambda: self.off, each=task.half, every=True), found, lambda p: self.put(p) if not self.off else None)
    def found(self, rows):
        for p in rows or []: self.put(p)
        if not self.list.count(): self.said.setText("Nothing was found. Press \"Choose another folder…\" and show the folder of LMB, Tequila or CNF."); self.said.setObjectName("warn"); self.said.setStyle(self.said.style())
        elif not self.list.currentItem(): self.list.setCurrentRow(0)
    def put(self, p, take=False):
        p = str(p); i = next((self.list.item(k) for k in range(self.list.count()) if os.path.normcase(self.list.item(k).data(Qt.UserRole)) == os.path.normcase(p)), None)
        if not i: i = QListWidgetItem(self.named(p)); i.setData(Qt.UserRole, p); i.setToolTip(p); self.list.addItem(i)
        if take or not self.list.currentItem(): self.list.setCurrentItem(i)
    def named(self, p): k = places.kind(p); return f"{'Other (experimental)' if k == 'other' else places.NAMES[k]}   {p}" if k else p
    def add_other(self):
        d = runnerbox.OtherRunner(self)
        if d.exec(): self.put(d.path, True); self.list.currentItem().setText(self.named(d.path)); self.look()
    def checked(self, r): self.buttons(); self.fit_in()
    def put_again(self): self.again = True; self.go()
    def choose(self):
        p = QFileDialog.getExistingDirectory(self, "The folder of LMB, Tequila or CNF", self.path() or "C:/")
        if p: self.put(places.base(os.path.normpath(p)), True)
    def cars_out(self):
        """an LMB that was updated under our cars: so that the game starts again. The cars stay in the launcher"""
        try:
            if steps.game_running(): raise steps.Problem("GTA 6 is running. Close the game first.")
            steps.run(Path(__file__).with_name("runners.py"), "remove", self.path(), log="tolmb-out.log"); self.look(); self.said.setText("The cars are out. It starts as it came. "+self.said.text())
        except steps.Problem as e: self.said.setText(str(e))
    def path(self): i = self.list.currentItem(); return i.data(Qt.UserRole) if i else ""
    def look(self):
        p = self.path(); r = places.look(p, every=True, newer=True) if p else None; self.good = r if r and r["ok"] else None
        self.said.setText((f"LMB {r['version']}" if r.get("kind", "lmb") == "lmb" else r["version"])+f" · GTA 6 in {r['game']}" if self.good else r["why"] if r else ""); self.said.setObjectName("dim" if self.good else "warn"); self.said.setStyle(self.said.style()); self.out.setVisible(bool(self.good and (r.get("kind") == "other" or r["version"] == "new version") and (places.bodies(p)/"installed.json").is_file())); self.box.ask(p if self.good else "", True); self.buttons()
    def fit_in(self):
        """as high as its text needs; never smaller than it is"""
        self.layout().activate(); h = self.layout().totalHeightForWidth(self.width()); self.resize(self.width(), max(self.height(), h)) if h > self.height() else None
    def buttons(self, *_):
        if self.p: return
        todo = bool(needed()); [x.setVisible(todo) for x in self.part]; self.yes.setText("Set up" if todo else "Use this one"); self.yes.setEnabled(bool(self.good) and not self.box.busy() and (self.box.now or {}).get("state") != "no" and (not todo or self.agree.isChecked()))
    # ---- the button ----
    def go(self):
        if not self.good: return
        places.save(lmb=self.good["path"], **({"agreed": True} if self.agree.isChecked() and needed() else {})); self.moved = bool(self.was) and os.path.normcase(str(self.was)) != os.path.normcase(self.good["path"])
        if not needed(): return self.accept()
        bad = problems()
        if bad: self.now.setObjectName("warn"); self.now.setStyle(self.now.style()); self.now.setText("\n".join(bad)); self.now.show(); self.fit_in(); return
        self.stopped = False; self.now.setObjectName("dim"); self.now.setStyle(self.now.style()); self.now.setText("One moment…"); self.now.show(); self.meter.setValue(0); self.meter.show(); [x.setEnabled(False) for x in (self.list, self.other, self.agree, self.yes)]; self.no.setText("Stop"); self.fit_in()
        self.p = subprocess.Popen([str(steps.PY), "-B", str(Path(__file__).with_name("firstrun.py"))], cwd=steps.ROOT, env=steps.env(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", creationflags=steps.NOWIN); threading.Thread(target=self.read, args=(self.p,), daemon=True).start()
    def read(self, p):
        out = []
        for l in p.stdout:
            out.append(l); a = l[3:].strip().split(" ", 1) if l.startswith("@@ ") else []
            try: self.line.emit(float(a[0]), a[1])
            except (ValueError, IndexError): pass
            except RuntimeError: return       # the window is gone
        p.wait(); text = "".join(out)
        try: steps.LOGS.mkdir(parents=True, exist_ok=True); (steps.LOGS/"first-setup.log").write_text(text, encoding="utf-8")
        except OSError: pass
        try: self.over.emit(p.returncode, text)
        except RuntimeError: pass
    def tell(self, share, text): self.meter.setValue(round(share*1000)); self.now.setText(f"{round(share*100)} % · {text}") if not self.stopped else None
    def ended(self, code, text):
        self.p = None; [x.setEnabled(True) for x in (self.list, self.other, self.agree)]; self.no.setText("Later"); self.no.setEnabled(True); self.meter.hide(); self.buttons()
        if code == 0 and not needed(): return self.accept()
        self.now.setObjectName("dim" if self.stopped else "warn"); self.now.setStyle(self.now.style()); self.now.setText("Stopped. Press \"Set up\" to go on later: finished steps are kept." if self.stopped else steps.reason(text)+" Press \"Set up\" to try again."); self.fit_in()
    def reject(self):
        if self.p:
            if self.stopped: return
            self.stopped = True; self.no.setEnabled(False); self.now.setText("Stopping…"); progress.end_children(self.p.pid); return
        self.off = True; super().reject()
    def accept(self): self.off = True; super().accept()
    def closeEvent(self, e): e.ignore() if self.p else (setattr(self, "off", True), e.accept()); self.reject() if self.p else None
