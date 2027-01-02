"""guidepage.py: the page "Guide" (steps to the first car, help), the line above the pages that leads back to it, and the quiet question after a crash. The words: guide.py.
attach(window) puts it all into the launcher's window: menu, page, line, the two buttons for bugs and ideas."""
import sys, time
from pathlib import Path
from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFontMetrics, QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import QButtonGroup, QFrame, QHBoxLayout, QPushButton, QScrollArea, QSizePolicy, QVBoxLayout, QWidget
import gamecars, guide, report, reportwin, setupwin, steps
import places
from ui import CARD, GOOD, LINE, MenuItem, StepRow, Task, button, inner, label, memory, remember, row

def clear(layout):
    """takes everything out, also rows inside it"""
    while layout.count():
        i = layout.takeAt(0)
        if i.widget(): i.widget().hide(); i.widget().deleteLater()
        elif i.layout(): clear(i.layout())

class Picture(QWidget):
    """a picture with round corners, as wide as the page allows"""
    def __init__(self): super().__init__(); self.p = QPixmap(); self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed); self.hide()
    def show_file(self, name):
        f = guide.PICTURES/f"{name}.jpg"; self.p = QPixmap(str(f)) if name and f.is_file() else QPixmap(); self.setVisible(not self.p.isNull()); self.fit()
    def fit(self):
        if not self.p.isNull(): w = min(self.width(), 760, self.p.width()); self.setFixedHeight(round(w*self.p.height()/self.p.width()))
    def resizeEvent(self, e): super().resizeEvent(e); self.fit()
    def paintEvent(self, _):
        if self.p.isNull(): return
        q = QPainter(self); q.setRenderHint(QPainter.Antialiasing); q.setRenderHint(QPainter.SmoothPixmapTransform); r = QRectF(0, 0, min(self.width(), 760, self.p.width()), self.height()).adjusted(.5, .5, -.5, -.5); s = QPainterPath(); s.addRoundedRect(r, 0, 0); k = self.devicePixelRatioF(); q.setClipPath(s); q.drawPixmap(r.toRect(), self.p.scaled(round(r.width()*k), round(r.height()*k), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)); q.setClipping(False); q.setPen(QColor("#5a5d5b")); q.drawPath(s)

class Way(QWidget):
    """the way through the game's menus: words in boxes with arrows between them, as many in a line as fit"""
    def __init__(self, words): super().__init__(); self.words = words; self.setMinimumHeight(40); self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed); self.setAccessibleName(", then ".join(words))
    def boxes(self):
        m = QFontMetrics(self.font()); x = y = 0; out = []
        for i, t in enumerate(self.words):
            w = m.horizontalAdvance(t)+24
            if x and x+w > self.width(): x = 0; y += 42
            out.append((QRectF(x, y, w, 32), t)); x += w+26
        return out, y+34
    def resizeEvent(self, e): super().resizeEvent(e); self.setFixedHeight(self.boxes()[1])
    def paintEvent(self, _):
        q = QPainter(self); q.setRenderHint(QPainter.Antialiasing); b = self.boxes()[0]
        for i, (r, t) in enumerate(b):
            q.setPen(QColor(LINE)); q.setBrush(QColor(CARD)); q.drawRoundedRect(r.adjusted(.5, .5, -.5, -.5), 3, 3); q.setPen(QColor("#f2f2ee")); q.drawText(r, Qt.AlignCenter, t)
            if i < len(b)-1: q.setPen(QColor("#ffc61a")); q.drawText(QRectF(r.right(), r.y(), 26, r.height()), Qt.AlignCenter, "›")

class Strip(QFrame):
    """one line above the page: back to the guide, or a question. It takes no focus and covers nothing"""
    def __init__(self):
        super().__init__(); self.setObjectName("strip"); self.setStyleSheet("#strip { background: #343636; border-bottom: 1px solid #343636; }"); h = QHBoxLayout(self); h.setContentsMargins(16, 5, 10, 5); h.setSpacing(8); self.text = label("", "", False); self.text.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred); h.addWidget(self.text, 1); self.box = QHBoxLayout(); self.box.setSpacing(6); h.addLayout(self.box); self.hide(); self.about = ""
    def say(self, about, text, *buttons): self.about = about; self.text.setText(text); self.text.setToolTip(text); clear(self.box); [self.box.addWidget(b) for b in buttons]; self.show()
    def off(self): self.about = ""; self.hide()

class Guide(QWidget):
    def __init__(self, win, strip):
        super().__init__(); self.win, self.strip = win, strip; self.at = 0; self.help = None; self.ready = None; self.asks = []; self.seen_done = None
        out = QHBoxLayout(self); out.setContentsMargins(0, 0, 0, 0); out.setSpacing(0); left = QFrame(); left.setObjectName("panel"); left.setFixedWidth(268); s = QScrollArea(); s.setWidgetResizable(True); s.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff); q, v = inner(5); s.viewport().setObjectName("inner"); v.setContentsMargins(14, 14, 14, 14); l = QVBoxLayout(left); l.setContentsMargins(0, 0, 0, 0); l.addWidget(s); s.setWidget(q)
        v.addWidget(label("Your first car", "h2")); self.rows = [StepRow(f"{i+1}.  {x[1]}", lambda i=i: self.open(i)) for i, x in enumerate(guide.STEPS)]; [v.addWidget(r) for r in self.rows]; v.addSpacing(12); v.addWidget(label("When something is wrong", "h2")); self.group = QButtonGroup(self); self.asked = []
        for x in guide.HELP: b = button(x[1], lambda k=x[0]: self.open_help(k), "pick"); b.setCheckable(True); b.setStyleSheet("text-align: left; padding: 7px 10px"); self.group.addButton(b); self.asked.append(b); v.addWidget(b)
        v.addStretch(); out.addWidget(left); s = self.scroll = QScrollArea(); s.setWidgetResizable(True); s.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff); q, v = inner(12); s.viewport().setObjectName("inner"); v.setContentsMargins(28, 22, 28, 22); s.setWidget(q); page = QVBoxLayout(); page.setContentsMargins(0, 0, 0, 0); page.setSpacing(0); page.addWidget(s, 1); out.addLayout(page, 1)
        self.small = label("", "small"); self.title = label("", "h1"); self.text = label(""); self.live = QVBoxLayout(); self.live.setSpacing(5); self.buttons = QHBoxLayout(); self.buttons.setSpacing(8); self.picture = Picture(); self.foot = QHBoxLayout(); self.foot.setSpacing(8); [x.setMaximumWidth(760) for x in (self.small, self.title, self.text)]; [v.addWidget(x) for x in (self.small, self.title, self.text)]; v.addLayout(self.live); v.addLayout(self.buttons); v.addWidget(self.picture); v.addStretch(); self.foot.setContentsMargins(28, 8, 28, 12); page.addLayout(self.foot)      # below the scrolling part: always in view
        self.clock = QTimer(self, interval=1500); self.clock.timeout.connect(self.tick); win.pages.currentChanged.connect(self.page_seen)

    # ---- what the launcher knows ----
    def mine(self):
        """the car the steps are about: the one that is open, else the newest added one. -> (folder, its settings, is it in the game) or None"""
        w = self.win; n = w.now()
        if n and n[2] and w.doc: return Path(n[0]), w.doc, bool(n[3])
        best = None
        for i in range(w.list.count()):
            d, _, own, inside = w.list.item(i).data(Qt.UserRole); t = report._mtime(Path(d)/"launcher.json") if own else 0
            if t and (not best or t > best[0]): best = t, Path(d), inside
        if not best: return None
        try: return best[1], steps.load(best[1]/"launcher.json") or {}, bool(best[2])
        except (ValueError, OSError): return None
    def pages_of(self):
        """[(name, page number)] of the pages to look at"""
        app = sys.modules[type(self.win).__module__]; out = [("Colors", app.P_COLORS), ("Parts: doors, lamps, windows", app.P_PARTS), ("Wheels", app.P_WHEELS)]; k = next((i for i, c in enumerate(self.win.classes) if c.__module__ == "sizepage"), None); return out+([("Size", app.P_TOOLS+k)] if k is not None else [])
    def facts(self):
        if self.ready is None: self.look_ready()
        c = self.mine(); n = sum(bool(self.win.list.item(i).data(Qt.UserRole)[2]) for i in range(self.win.list.count())); looked = {}
        if c:
            seen = (c[1].get("seen") or {}).get("pages", []); looked = {i: i in seen or i > 8 and guide.state().get("size") == c[0].name for _, i in self.pages_of()}
        return dict(ready=self.ready, cars=n, car=c, inside=bool(c and c[2]), looked=looked)
    def look_ready(self):
        try: self.ready = setupwin.ready()
        except Exception: self.ready = True          # a fault in the check is no reason to hold anybody up
    def page_seen(self, i):
        c = self.win.car
        if i > 8 and c and self.win.mode == "car" and (i in [p for _, p in self.pages_of()]): guide.keep(size=c.name) if guide.state().get("state") == "on" else None
        QTimer.singleShot(0, self.refresh_strip)
    def host(self, f):
        c = f["car"]; g = gamecars.car((c[1].get("host") or {}).get("hash")) if c else None; return g["name"] if g else ""

    # ---- opening it ----
    def first(self):
        """right after the start. True = the guide is open and leads to the setup"""
        st = guide.state().get("state"); self.look_ready()
        if not st: guide.keep(state="off" if self.ready else "on", at=0); st = guide.state()["state"]
        if st == "on" and not self.ready: self.show_page(); return True
        self.refresh_strip(); return False
    def show_page(self, at=None):
        """the button "Guide": goes on where it was left"""
        w = self.win
        if w.mode == "car": w.store()
        w.leave_tool(); w.tip.hide(); w.finder.hide(); self.ready = None; st = guide.state(); f = self.facts(); d = guide.done(f)
        if at is None and st.get("state") != "on": at = next((i for i, x in enumerate(d) if not x), st.get("at", 0)) if not all(d) else 0
        self.open(st.get("at", 0) if at is None else at, False)
        if w.mode != "guide": w.set_mode("guide")
    def moved(self, mode):
        """the window shows another page (Window.set_mode)"""
        here = mode == "guide"; self.win.guide_button.setChecked(here)
        if here: self.clock.start()
        else: self.clock.stop()
        self.refresh_strip()
    def tick(self):
        """the setup or a build may have ended, or the game was closed, while the page is open"""
        f = self.facts(); now = (guide.done(f), steps.game_running(), bool(self.win.job), str(f["car"] and f["car"][0]))
        if now != self.seen_done: self.fill()
    def refresh_strip(self):
        st = guide.state(); f = self.facts() if st.get("state") == "on" else None; d = guide.done(f) if f else []; n = len(guide.STEPS); left = [i for i, x in enumerate(d) if not x]
        if f and not left: guide.keep(state="done"); f = None
        self.win.guide_button.set_more(f"{n-len(left)} of {n}" if f else "")
        if self.asks: return
        if f and self.win.mode != "guide":
            i = st.get("at", 0); i = i if i in left else left[0]; self.strip.say("guide", f"Your first car, step {i+1} of {n}:  {guide.STEPS[i][2]}", button("Back to the guide", lambda: self.show_page(i), "view"), button("Hide", self.later, "flat", "The guide stays where it is. The button \"Guide\" in the menu opens it again."))
        else: self.strip.off()
    def later(self): guide.keep(state="later"); self.refresh_strip()

    # ---- a step ----
    def open(self, i, by_hand=True):
        self.help = None; self.at = max(0, min(i, len(guide.STEPS)-1)); guide.keep(at=self.at, **({"state": "on"} if guide.state().get("state") in (None, "later") else {})); self.fill(); self.scroll.verticalScrollBar().setValue(0)
    def open_help(self, k): self.help = k; self.fill(); self.scroll.verticalScrollBar().setValue(0)
    def line(self, text, good=None):
        l = label(("✓  " if good else "")+text, "dim" if good is None else "warn" if not good else ""); l.setMaximumWidth(760)
        if good: l.setStyleSheet(f"color: {GOOD}")
        self.live.addWidget(l)
    def fill(self):
        f = self.facts(); d = guide.done(f); run = steps.game_running(); self.seen_done = (d, run, bool(self.win.job), str(f["car"] and f["car"][0])); nxt = next((i for i, x in enumerate(d) if not x), None)
        for i, r in enumerate(self.rows): r.set(d[i], i == nxt); r.setStyleSheet("#task { background: #4a4c4b; border-color: #ffc61a; }" if self.help is None and i == self.at else "")
        self.group.setExclusive(False); [b.setChecked(x[0] == self.help) for b, x in zip(self.asked, guide.HELP)]; self.group.setExclusive(True); [clear(x) for x in (self.live, self.buttons, self.foot)]
        if self.help: self.fill_help(); return self.refresh_strip()
        id_, _, title, text, pic = guide.STEPS[self.at]; self.small.setText(f"Your first car · step {self.at+1} of {len(guide.STEPS)}"+(" · done" if d[self.at] else "")); self.title.setText(title); self.picture.show_file(pic); acts = []; c = f["car"]; host = self.host(f); busy = bool(self.win.job)
        name = " ".join(x for x in (c[1].get("maker"), c[1].get("name")) if x and x != "Car") if c else ""; need = "Add a car first: step 3." if not c else ""
        if id_ == "setup":
            k = places.kind(places.lmb()); self.line(f"You play in {places.NAMES.get(k, Path(places.lmb()).name)}, and the game has been read." if f["ready"] and k else "Everything is ready." if f["ready"] else "This is not done yet.", True if f["ready"] else None); acts = [("Change it" if f["ready"] else "Choose where I play", "setup")]
        elif id_ == "file": acts = [("Get cars from LibertyCity", "cars")]
        elif id_ == "add":
            if c: self.line(f"{name} is in the launcher"+(f", as a variant of the {host}." if host else "."), True)
            acts = [("Add another car" if c else "Add a car file", "add")]
        elif id_ == "check":
            if need: self.line(need, False)
            else:
                self.line(f"Your car: {name}")
                for t, p in self.pages_of(): r = StepRow(t, lambda p=p: self.open_page(p)); r.set(f["looked"].get(p, False) or f["inside"], False); r.setMaximumWidth(340); self.live.addWidget(r)
                acts = [("See what it is not sure about", "tests")]
        elif id_ == "build":
            if need: self.line(need, False)
            else:
                self.line("GTA 6 is running. Save and close the game first." if run else "GTA 6 is closed.", not run); self.line(f"{name} is in the game.", True) if f["inside"] else self.line("It is being built right now." if busy else f"{name} is not in the game yet."); acts = [("Open Build", "build")]
        if id_ in guide.WAY:
            text = text or (f"{name} is one of the variants of the {host} now." if f["inside"] and host else "Your car is one of the variants of its GTA 6 car."); self.live.addWidget(Way([x.format(car=host or "GTA 6 car") for x in guide.WAY[id_]])); self.line(guide.MORE[id_])
            if id_ == "find": acts = [("Show its Variants list", "variants")] if f["inside"] else []; self.line(need or "It is not in the game yet: step 5.", False) if not f["inside"] else None
        self.text.setText(text); self.acts(acts, not d[self.at] and id_ != "find"); last = self.at == len(guide.STEPS)-1
        if id_ in guide.TICKS and not d[self.at]: self.buttons.insertWidget(len(acts), button(guide.TICKS[id_], lambda: self.ticked(id_), "" if id_ == "file" else "main"))
        if all(d): self.small.setText("Your first car · everything is done"); self.line("That was all. Have fun with your car! The next one goes the same way.", True) if last else None
        back = button("Previous", lambda: self.open(self.at-1)); back.setEnabled(self.at > 0); fwd = button("Next step", lambda: self.open(self.at+1), "main" if d[self.at] and not last else ""); fwd.setVisible(not last); self.foot.addWidget(back); self.foot.addWidget(fwd); self.foot.addStretch()
        if not all(d): self.foot.addWidget(button("Skip the guide", self.skip, "flat", "It closes. The button \"Guide\" in the menu opens it again at this step."))
        self.refresh_strip()
    def acts(self, acts, main=True):
        for i, (t, what) in enumerate(acts):
            b = button(t, lambda w=what: self.do(w), "main" if main and not i else ""); b.setEnabled(not self.win.job or what in ("build", "bug", "tests", "home", "lists")); self.buttons.addWidget(b)
        self.buttons.addStretch()
    def fill_help(self):
        x = next(x for x in guide.HELP if x[0] == self.help); self.small.setText("When something is wrong"); self.title.setText(x[1]); self.text.setText("\n\n".join(x[2])); self.picture.show_file(""); c = self.facts()["car"]; self.acts([a for a in x[3] if c or a[1] not in ("wheels", "parts", "colors")], False)
        if self.help != "crash": self.foot.addWidget(label("That did not help?", "dim", False)); self.foot.addWidget(button("Report a bug", lambda: self.do("bug"), "flat"))
        self.foot.addStretch()
    def ticked(self, id_): guide.keep(ticks=sorted({*guide.state().get("ticks", []), id_})); d = guide.done(self.facts()); self.fill() if all(d) or self.at == len(guide.STEPS)-1 else self.open(self.at+1)
    def skip(self): guide.keep(state="later"); self.win.show_home(); self.refresh_strip()

    # ---- the buttons ----
    def open_page(self, i):
        c = self.mine()
        if not c: return
        w = self.win
        if w.car != c[0]: w.open_car(c[0])
        w.open_page(i)
    def do(self, what):
        app = sys.modules[type(self.win).__module__]; w = self.win; c = self.mine()
        if what == "setup": w.set_up(); self.ready = None; self.fill()
        elif what == "cars": w.find_cars()
        elif what == "add": w.add()
        elif what == "home": w.show_home()
        elif what == "lists": w.browse(True)
        elif what == "bug": reportwin.bug(w)
        elif what == "variants": h = (c[1].get("host") or {}).get("hash") if c else None; w.browse(True); w.garage.choose(h, c[0]) if h else None
        elif what in ("tests", "build", "wheels", "parts", "colors"): self.open_page({"tests": app.P_TESTS, "build": app.P_BUILD, "wheels": app.P_WHEELS, "parts": app.P_PARTS, "colors": app.P_COLORS}[what])

    # ---- after a crash ----
    def look_back(self):
        """once after the start, beside the window: did the launcher or the game crash since the last look?"""
        asked = memory().get("asked", []); since = memory().get("looked", 0)
        def found(r):
            remember("looked", int(time.time())); self.asks = [x for x in r or () if x]
            if self.asks: remember("asked", (asked+[x["id"] for x in self.asks])[-20:]); self.ask()
        self.look = Task(lambda _: report.fresh(asked, since), found)
    def ask(self):
        """asked once for each crash, whatever the answer"""
        if not self.asks: return self.refresh_strip()
        c = self.asks[0]; t = report.spoken(c["when"]); what = f"GTA 6 crashed with your cars in it ({t})." if c.get("kind") else f"The launcher closed by itself last time ({t})."
        def end(go): self.asks.pop(0); self.ask(); reportwin.crash(self.win, c) if go else None
        self.strip.say("crash", what+" Make a report? You see it before anything is sent.", button("Make a report", lambda: end(True), "view"), button("No", lambda: end(False), "flat"))

def attach(win):
    """after the window is built"""
    strip = win.strip = Strip(); col = win.stack.parentWidget().layout().itemAt(1).layout(); col.insertWidget(col.indexOf(win.stack), strip); g = win.guide = Guide(win, strip); win.stack.addWidget(g)
    win.guide_button = MenuItem("Guide", "guide", g.show_page, "Step by step to your first car, and what to do when something is wrong."); v = win.left.layout(); v.insertWidget(v.indexOf(win.game_button)+1, win.guide_button)
    win.bug_button = button("Report a bug", lambda: reportwin.bug(win), "flat", "You write what happened, the launcher adds what helps. You see the whole text before anything is sent."); win.idea_button = button("Feedback", lambda: reportwin.idea(win), "flat", "An idea, a wish, or what you like or don't like."); win.update_button.parentWidget().layout().addLayout(row(win.bug_button, None, win.idea_button)); win.menu_fit()
