"""app.py: the car launcher's window. A GTA 5 car file becomes a variant of a GTA 6 car.
start: tools/venv/Scripts/pythonw.exe launcher/app.py     test picture without a window on the screen: app.py --shot <car folder> <out.png> [page]"""
import datetime, importlib, json, os, re, shutil, subprocess, sys, threading, time, traceback, uuid
from pathlib import Path
if __name__ == "__main__": sys.dont_write_bytecode = False      # the start file says -B; with ready-made code the window opens a quarter of a second sooner
sys.path.insert(0, str(Path(__file__).parent))
from PySide6.QtCore import QByteArray, QSize, QStandardPaths, Qt, QThread, QTimer, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QFont, QIcon, QImage, QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import (QApplication, QButtonGroup, QCheckBox, QComboBox, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QMenu, QMessageBox,
    QAbstractSpinBox, QPlainTextEdit, QProgressBar, QPushButton, QScrollArea, QSlider, QStackedWidget, QVBoxLayout, QWidget, QWidgetAction)
import hideparts, lampview, previewbar, areas, arrivals, buildhooks, checks, colors, edits, extras, fit, gamecars, kinds, progress, removecar, runnerbox, setupwin, share, stancedata, steps, toolpages, updater
from areaview import AreaWindow
from dialogs import AddCar, BeforeBuild, Finder, PickCar, RemovedCars, ShareCar, SharedCar, Trouble
from garage import Garage, TakeOut
from history import TYPED, History, print_of
from pick import PickPage
from steps import CARS, ROOT, Problem
from version import VERSION
import guidepage, report, reportwin
from ui import APP, STAGE, TITLE, GOOD, GLYPHS, MISSING, STYLE, UNSURE, Banner, CarGrid, CarTile, Float, ViewBar, Latest, Mark, MenuItem, Note, Slide, StepRow, Task, button, emptied, glyph_icon, grid, inner, label, memory, remember, row, spoken_node, tip, turn_icon, what_next
from view3d import CarView
HERE = Path(__file__).parent
SIDES = [("left", "Left side"), ("right", "Right side"), ("top", "Top"), ("front", "Front"), ("rear", "Back")]
LOGO_AREAS = [("logo", "Logo main"), ("edge", "Logo outline"), ("white", "Logo alternate 1"), ("alt2", "Logo alternate 2")]
AREA_SHOW = {"logo": (.89, .33, .18), "edge": (.95, .95, .94), "white": (.23, .63, 1.), "alt2": (.27, .77, .42)}   # only in the preview
PAINTS = ["#9c0f12", "#0d0d0d", "#f2f2f0", "#8d9196", "#163a8c", "#0f5a34", "#e0570f", "#f3c70d", "#55257c"]
VIEWS = [("three", "Whole car"), ("left", "Left"), ("right", "Right"), ("front", "Front"), ("rear", "Back"), ("top", "Top"), ("below", "Below"), ("inside", "Inside")]
PAGES = ["Car", "Colors", "Parts", "Wheels", "Liveries"]
P_CAR, P_COLORS, P_PARTS, P_WHEELS, P_LIVERIES, P_IDENTITY, P_TESTS, P_BUILD, P_LOGS = range(9)
P_TOOLS = 9          # the pages of toolpages.MODULES come after these, in the order of their ORDER
# name in the menu, line drawing, one sentence under the title ("" = the page starts with its own), words for the search
BUILTIN = {P_CAR: ("Overview", "overview", "What to do next with this car.", "what to do next steps state notes"),
           P_IDENTITY: ("Identity", "identity", "Name, GTA 6 car and everything about the car itself.", "brand name year gta 6 car variants list body type convertible sunroof doors preview color share remove delete"),
           P_COLORS: ("Colors", "colors", "", "paint color remove part glow logo emblem badge"),
           P_PARTS: ("Parts", "parts", "", "doors hood trunk lamps lights windows seats bumpers spoiler engine optional parts auto select body kit"),
           P_WHEELS: ("Wheels", "wheels", "", "rims tires size width offset stance"),
           P_LIVERIES: ("Liveries", "liveries", "", "picture logo brand sticker wrap decal"),
           P_TESTS: ("Tests", "tests", "Everything to look at before a build, from every page.", "problems check warnings"),
           P_BUILD: ("Build", "build", "Builds this car and puts it into the game.", "install put into the game take out remove update"),
           P_LOGS: ("Logs", "logs", "What happened at the last builds, in plain words.", "errors failed history technical details")}
NO_PICTURES = "This car has its own liveries and logos in the mod shop. To put your own pictures on a Trackhawk, add its car file once more with \"Add a car file\"."
SETTINGS = [("Name in the game", P_IDENTITY), ("Brand", P_IDENTITY), ("Year", P_IDENTITY), ("GTA 6 car", P_IDENTITY), ("Body type", P_IDENTITY), ("Body color in the preview", P_IDENTITY), ("Share this car", P_IDENTITY), ("Remove this car", P_IDENTITY),
            ("Body color", P_COLORS), ("Own color", P_COLORS), ("Remove a piece of the car", P_COLORS), ("Make it glow", P_COLORS), ("The car's own logo", P_COLORS),
            ("Doors", P_PARTS), ("Hood and trunk", P_PARTS), ("Lamps", P_PARTS), ("Windows", P_PARTS), ("Seats", P_PARTS), ("Engine", P_PARTS), ("Optional parts", P_PARTS), ("Auto-select everything", P_PARTS),
            ("Rims", P_WHEELS), ("Wheel size", P_WHEELS), ("Wheel width", P_WHEELS), ("Wheels further out", P_WHEELS),
            ("Hide a part in the preview", P_PARTS), ("Seats, dashboard and trim", P_PARTS), ("Add a livery", P_LIVERIES), ("Add a brand logo", P_LIVERIES), ("What is in the game", P_BUILD), ("Take out of the game", P_BUILD)]
SHARED = share.ENDING      # a finished car that somebody shared
CAR_FILES, PICTURES = (".zip", ".rar", ".7z", ".rpf", ".yft", SHARED), (".png", ".jpg", ".jpeg", ".webp", ".bmp")


sys.setswitchinterval(.0005)      # background work gives the computer back to the window after half a millisecond instead of five: nothing stutters while a car is examined
class Job(QThread):
    """one long step in the background. It can be stopped until hold() was called: from then on files go into the game"""
    say, done, failed, stopped = Signal(str), Signal(object), Signal(str, str), Signal()
    def __init__(self, work, kind): super().__init__(); self.work, self.meter = work, progress.Meter(kind); self.stop = self.held = False; self.lock = threading.Lock()
    def tell(self, text):
        if self.stop and not self.held: raise progress.Stopped()
        self.meter.tell(text); self.say.emit(text)
    def hold(self):
        with self.lock:
            if self.stop: raise progress.Stopped()
            self.held = True
    def cancel(self):
        """True = it will stop"""
        with self.lock:
            if self.held: return False
            self.stop = True
        progress.end_children(); return True
    def run(self):
        try: r = self.work(self.tell); self.meter.done(); self.done.emit(r)
        except progress.Stopped: self.stopped.emit()
        except Problem as e: self.stopped.emit() if self.stop and not self.held else self.failed.emit(str(e), "")
        except Exception as e:
            if self.stop and not self.held: return self.stopped.emit()
            t = traceback.format_exc(); no_room = isinstance(e, OSError) and e.errno == 28
            try: (steps.LOGS/"launcher-error.log").write_text(t, encoding="utf-8")
            except OSError: pass
            self.failed.emit("No space left on the disk." if no_room else "A file of this car is being used by another process." if isinstance(e, PermissionError) else "This step stopped before it was finished. Try it once more. If it happens again, press \"Copy details\" and send that text to the maker of the launcher.", t)


class Window(QMainWindow):
    def __init__(self):
        super().__init__(); self.setWindowTitle(TITLE); self.setMinimumSize(1050, 600); self.resize(1380, 860); self.setAcceptDrops(True); self.setStyleSheet(STYLE)
        self.car = self.doc = self.job = self.own_logos = None; self.sel = None; self.liveries = []; self.quiet = False; self.welcome = ""; self.painted = False; self.history = History(self); self.closing = False; self.rim_job = self.rim_task = self.rim_busy = self.rim_want = None; self.rim_shape = None, None; self.cutting = Latest(); self.here = set(); self.garage = Garage(self); self.garage.hide()
        self.mode = "home"; self.entered = None; self.stale = set(); self.tool_at = {}; self.classes = load_classes(); self.my_lids = False; self.saved_at = ""; self.dirty = False; self.spacer = None
        self.MENU = [P_CAR, P_IDENTITY, P_COLORS, P_PARTS, P_WHEELS, P_LIVERIES]+[P_TOOLS+k for k in range(len(self.classes))]+[P_TESTS, P_BUILD, P_LOGS]
        root = QWidget(); root.setObjectName("page"); self.setCentralWidget(root); out = QHBoxLayout(root); out.setContentsMargins(0, 0, 0, 0); out.setSpacing(0); out.addWidget(self.side()); col = QVBoxLayout(); col.setContentsMargins(0, 0, 0, 0); col.setSpacing(0); out.addLayout(col, 1); col.addWidget(self.header())
        self.stack = QStackedWidget(); col.addWidget(self.stack, 1); self.stack.addWidget(self.start_page()); work = QWidget(); w = QHBoxLayout(work); w.setContentsMargins(0, 0, 0, 0); w.setSpacing(0); self.centre = self.middle(); w.addWidget(self.panel()); w.addWidget(self.centre, 1); self.stack.addWidget(work); self.stack.addWidget(self.garage); col.addWidget(self.bar()); self.finder = Finder(self)
        self.timer = QTimer(self, singleShot=True, interval=500); self.timer.timeout.connect(self.store); self.gapper = QTimer(self, singleShot=True, interval=90); self.gapper.timeout.connect(self.wheel_gaps); self.clock = QTimer(self, interval=250); self.clock.timeout.connect(self.tick); self.keys(); self.hider = hideparts.Hider(self); self.hider.told.append(self.pick.hide_text); self.lamps = lampview.LampView(self); self.lampbar = previewbar.LampStrip(self); self.crashbar = previewbar.CrashStrip(self); self.view.keep_clear(*self.view._panels_over, self.lampbar, self.crashbar); QApplication.instance().focusChanged.connect(self.watch_field); self.paint_view(memory().get("paint", PAINTS[0])); self.refresh(); self.show_car(None); guidepage.attach(self); self.set_mode("home")
    def keys(self):
        def key(k, do): q = QShortcut(QKeySequence(k), self, activated=do); return q
        key("Ctrl+Z", self.undo_last); key("Ctrl+Y", self.redo_last); key("Ctrl+Shift+Z", self.redo_last); key("Ctrl+O", lambda: self.garage.add() if self.browsing() else self.add()); key("Ctrl+G", lambda: self.browse(not self.browsing())); key("Ctrl+F", self.find_key); key("Ctrl+K", self.open_finder); key("Ctrl+V", self.paste); key("F11", self.full_screen)
        key("Ctrl+PgDown", lambda: self.step_page(1)); key("Ctrl+PgUp", lambda: self.step_page(-1))
        self.single = [key("N", lambda: self.set_night(not self.night_button.isChecked()) if self.mode == "car" else None), key("B", self.before_button.click), key("Del", self.delete)]      # off on a page with keys of its own
        for i, (v, _) in enumerate(VIEWS): self.single.append(key(str(i+1), self.vb[v].click))
        for i in range(5): key(f"Ctrl+{i+1}", lambda i=i: (self.browse(False), self.go(i)) if self.tabs.button(i).isEnabled() and self.right.isEnabled() else None)
        for k, d in (("[", -4), ("]", 4)): key(k, lambda d=d: self.pick.size.setValue(self.pick.size.value()+d))
    def find_key(self):
        if self.browsing(): self.garage.find.setFocus()
        elif self.mode == "home" and self.search.isVisible(): self.search.setFocus()
        else: self.open_finder()
    def full_screen(self): self.showNormal() if self.isFullScreen() else self.showFullScreen()

    # ---- left: the menu ----
    def side(self):
        w = self.left = QFrame(); w.setObjectName("side"); w.setFixedWidth(224); v = QVBoxLayout(w); v.setContentsMargins(0, 12, 0, 10); v.setSpacing(3)
        h = QHBoxLayout(); h.setContentsMargins(14, 0, 8, 6); h.setSpacing(10); h.addWidget(Mark(34)); self.brand = label("THRAGG's Car\nImport Garage", "brand", False); b = QVBoxLayout(); b.setSpacing(1); b.addWidget(self.brand); b.addWidget(label(f"{STAGE} {VERSION}", "stage", False)); h.addLayout(b, 1); v.addLayout(h)
        self.search_button = button("Search          Ctrl+K", self.open_finder, "search", "Finds pages, settings and your cars."); self.search_button.setIcon(glyph_icon("search", "#b6b8b4")); h = QHBoxLayout(); h.setContentsMargins(10, 0, 10, 6); h.addWidget(self.search_button); v.addLayout(h)
        self.mine_button = MenuItem("My cars", "home", self.show_home, "The cars you added."); self.game_button = MenuItem("GTA 6 cars", "car", lambda: self.browse(True), "All cars of the game in lists. Each one has its own Variants list with your models.\nKey: Ctrl+G"); v.addWidget(self.mine_button); v.addWidget(self.game_button)
        s = self.pagebox = QScrollArea(); s.setWidgetResizable(True); s.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff); s.setFocusPolicy(Qt.NoFocus); q, b = inner(1); s.viewport().setObjectName("inner"); self.carname = label("", "carname"); b.addWidget(self.carname); self.tabs = QButtonGroup(self)
        for i in self.MENU:
            name, icon = BUILTIN[i][:2] if i < P_TOOLS else tool_face(self.classes[i-P_TOOLS])
            m = MenuItem(name, icon, lambda i=i: self.go(i), f"Key: Ctrl+{i+1}" if i < 5 else ""); self.tabs.addButton(m, i); b.addWidget(m)
        b.addStretch(); s.setWidget(q); v.addWidget(s, 1); self.garage.lists.hide(); v.addWidget(self.garage.lists, 1)
        foot = QWidget(); f = QVBoxLayout(foot); f.setContentsMargins(12, 4, 12, 0); f.setSpacing(5); self.places = label("", "small"); f.addWidget(self.places); self.room_button = button("What can I take out?", self.choose_out, "", "Shows every model that is in the game now."); f.addWidget(self.room_button)
        self.lmb_button = button("Where I play", lambda: self.set_up(), "flat", "LMB, Tequila or CNF: where your cars go."); self.full_button = button("Full screen", self.full_screen, "flat", "The window over the whole screen, and back.", "F11"); f.addLayout(row(self.lmb_button, None, self.full_button)); self.update_button = button("Check for updates", self.update_look, "flat", f"You have version {VERSION}. Asks GitHub for a newer one. The launcher goes online only when you press this."); f.addLayout(row(self.update_button, None)); v.addWidget(foot); return w

    # ---- the start page: your cars ----
    def start_page(self):
        w = self.home = QWidget(); v = QVBoxLayout(w); v.setContentsMargins(24, 16, 12, 6); v.setSpacing(10); v.addWidget(label("My cars", "h1"))
        self.banner = Banner(); self.add_button = button("Add a car file", self.add, "main", f"A car for GTA 5 or FiveM (.zip, .rar, .7z, .rpf, .yft) or a car that somebody shared ({SHARED}). You can also drop it on this window, or copy it in Explorer and press Ctrl+V here.", "Ctrl+O"); self.add_button.setMinimumWidth(160); self.cars_button = button("Get cars from LibertyCity", self.find_cars, "", "Opens the GTA 5 cars on LibertyCity.net in your browser. When your download is finished, the launcher finds it in your download folder and adds it. The models are by other authors; read on the page what each one allows."); self.found_button = button("Add this file", self.take_found); self.stop_button = button("Stop waiting", self.stop_waiting, "flat", "The launcher no longer looks for new files in your download folder."); self.found_button.hide(); self.stop_button.hide(); self.arrivals = self.found = None; self.arrived = []; self.look_timer = QTimer(self, interval=1000, timeout=self.look_downloads); self.banner_text = self.banner.say.text(); self.banner.add(self.add_button, self.cars_button, self.found_button, self.stop_button); h = QHBoxLayout(); h.setContentsMargins(0, 0, 12, 0); h.addWidget(self.banner); v.addLayout(h)
        self.search = QLineEdit(placeholderText="Search my cars"); self.search.setClearButtonEnabled(True); self.search.setFixedWidth(230); self.search.textChanged.connect(self.filter); self.count = label("", "small", False); self.removed_button = button("Removed cars", self.show_removed, "flat", "Cars you removed. They can be brought back for 14 days.")
        h = row(label("Your cars", "h2", False), self.count, None, self.search, self.removed_button); h.setContentsMargins(0, 6, 12, 0); h.setSpacing(12); v.addLayout(h); self.nothing = label("No car has this name.", "dim"); self.nothing.hide(); v.addWidget(self.nothing)
        g = self.list = CarGrid(); g.setItemDelegate(CarTile(g)); g.currentItemChanged.connect(self.picked); g.itemClicked.connect(lambda *_: self.open_view()); g.itemActivated.connect(lambda *_: self.open_view()); g.setContextMenuPolicy(Qt.CustomContextMenu); g.customContextMenuRequested.connect(self.card_menu); v.addWidget(g, 1)
        self.homedrop = label("Drop the car file here", "drop"); self.homedrop.setAlignment(Qt.AlignCenter); self.homedrop.setParent(w); self.homedrop.setAttribute(Qt.WA_TransparentForMouseEvents); self.homedrop.hide(); return w
    CARS_PAGE = "https://libertycity.net/files/gta-5/vehicles/cars/"
    def find_cars(self):
        """the page with GTA 5 cars, in the browser of the user. They choose and download there; the launcher waits for the file (arrivals.py)"""
        if self.mode != "home": self.show_home()
        if not self.arrivals: self.arrivals = arrivals.Arrivals(os.environ.get("RCB_DOWNLOADS") or QStandardPaths.writableLocation(QStandardPaths.DownloadLocation) or Path.home()/"Downloads")
        if not QDesktopServices.openUrl(QUrl(self.CARS_PAGE)): self.stop_waiting(); return self.banner.say.setText(f"No browser opened. The address is {self.CARS_PAGE[8:]}")
        self.waiting_text(); self.stop_button.show(); self.look_timer.start()
    def waiting_text(self): self.found = None; self.found_button.hide(); self.banner.say.setText("In your browser: choose a car, press Download and take the \"Archive\". When it is finished, the launcher adds it by itself.")
    def stop_waiting(self): self.look_timer.stop(); self.arrivals = None; self.arrived = []; self.waiting_text(); self.stop_button.hide(); self.banner.say.setText(self.banner_text)
    def look_downloads(self):
        """once a second while the launcher waits. A file from LibertyCity is taken at once, any other one after a click"""
        if not self.arrivals: return
        for p, kind in self.arrivals.look():
            if kind == "car": self.arrived.append(p); QApplication.alert(self)
            elif kind == "maybe": self.found = p; self.found_button.setToolTip(tip(str(p))); self.found_button.show(); self.banner.say.setText(f"New in your downloads: {p.name if len(p.name) < 50 else p.name[:46]+'…'}. Is this your car?"); QApplication.alert(self)
            else: self.banner.say.setText("That was LibertyCity's installer for GTA 5. It isn't needed here: go back to the car, press Download and take the \"Archive\".")
        if self.arrived and not self.job and not QApplication.activeModalWidget():
            p = self.arrived.pop(0)
            if p.is_file(): self.waiting_text(); self.take_file(str(p))
        elif self.arrivals and self.arrivals.over(): self.stop_waiting()
    def take_found(self):
        if self.job or not self.found: return
        p = self.found; self.waiting_text(); self.take_file(str(p))
    def card_menu(self, at):
        i = self.list.itemAt(at)
        if not i or self.job: return
        d, model, own, inside = i.data(Qt.UserRole); m = QMenu(self)
        m.addAction("Open", lambda: (self.list.setCurrentItem(i), self.open_view()))
        if inside: m.addAction("Take out of the game", lambda: self.take_out(i.data(Qt.UserRole)))
        elif not own: m.addAction("Put back into the game", lambda: self.put_back(i.data(Qt.UserRole)))
        m.addSeparator(); m.addAction(glyph_icon("removed", "#ff8a7c"), "Remove this car…", lambda: self.remove_car(d)); m.exec(self.list.viewport().mapToGlobal(at))
    def open_view(self):
        """from the start page to the car that is chosen there"""
        if not self.car or self.mode == "car": return
        self.set_mode("car"); self.go(self.pages.currentIndex()); QTimer.singleShot(0, self.place)
    def show_home(self):
        if self.mode != "home": self.store(); self.leave_tool(); self.tip.hide(); self.set_mode("home")
        else: self.set_mode("home")
        if self.list.currentItem(): QTimer.singleShot(0, lambda: self.list.scrollToItem(self.list.currentItem()) if self.list.currentItem() else None)

    # ---- the line at the top ----
    def header(self):
        w = self.headbar = QFrame(); w.setObjectName("topbar"); h = QHBoxLayout(w); h.setContentsMargins(16, 6, 10, 6); h.setSpacing(6); self.crumb = label("", "crumb", False); self.crumb.setMinimumWidth(60); h.addWidget(self.crumb, 1); self.saved = label("", "small", False); h.addWidget(self.saved); h.addSpacing(6)
        self.undo_button, self.redo_button = button("Undo", self.undo_last, "undo"), button("Redo", self.redo_last, "undo"); [(b.setIcon(turn_icon(back)), b.setIconSize(QSize(16, 16))) for b, back in ((self.undo_button, True), (self.redo_button, False))]; h.addWidget(self.undo_button); h.addWidget(self.redo_button); h.addSpacing(8)
        self.back_button, self.forward_button = button("Previous", lambda: self.step_page(-1), "seg", "The page before this one.", "Ctrl+Page up"), button("Next", lambda: self.step_page(1), "seg", "The page after this one.", "Ctrl+Page down"); self.back_button.setIcon(glyph_icon("left")); self.forward_button.setIcon(glyph_icon("right")); self.forward_button.setLayoutDirection(Qt.RightToLeft); h.addWidget(self.back_button); h.addWidget(self.forward_button)
        for b in (self.back_button, self.forward_button): q = b.sizePolicy(); q.setRetainSizeWhenHidden(True); b.setSizePolicy(q)          # Undo and Redo stay where they are
        return w
    def step_page(self, by):
        if self.mode != "car": return
        order = [i for i in self.MENU if self.tabs.button(i).isEnabled()]; now = self.pages.currentIndex()
        if now in self.MENU:
            at = self.MENU.index(now); side = [i for i in (self.MENU[at+1:] if by > 0 else self.MENU[:at][::-1]) if i in order]
            if side: self.go(side[0])
    def crumbs(self):
        """"Car > Page" at the top, and the arrows"""
        if not hasattr(self, "back_button"): return
        car = self.mode == "car"; name = self.car_title() if self.car else ""
        if car: i = self.pages.currentIndex(); self.crumb.setText(f"{name}   ›   {self.tabs.button(i).text()}" if self.doc else name)
        else: self.crumb.setText({"home": "My cars", "guide": "Guide"}.get(self.mode, "GTA 6 cars"))
        [b.setVisible(car) for b in (self.back_button, self.forward_button)]; self.saved.setVisible(self.mode not in ("home", "guide")); self.saved.setText(self.saved_at if self.saved_at else "Every change is saved" if self.doc else "")
        if car and self.pages.currentIndex() in self.MENU:
            at = self.MENU.index(self.pages.currentIndex()); on = lambda side: any(self.tabs.button(i).isEnabled() for i in side); self.back_button.setEnabled(bool(self.doc) and on(self.MENU[:at])); self.forward_button.setEnabled(bool(self.doc) and on(self.MENU[at+1:]))
        self.carname.setText(name.upper()[:34])
    def car_title(self):
        if self.doc: return " ".join(x for x in (self.doc.get("maker"), self.doc.get("name")) if x and x != "Car") or "New car"
        i = self.list.currentItem(); return i.text().split("\n")[0] if i else ""

    def set_mode(self, m):
        """"home" = your cars, "car" = one car with its pages, "game" = the lists of the game's cars"""
        self.mode = m; self.stack.setCurrentIndex({"home": 0, "car": 1, "game": 2}[m]) if m != "guide" else self.stack.setCurrentWidget(self.guide); game = m == "game"
        self.garage.lists.setVisible(game); self.pagebox.setVisible(m == "car"); self.mine_button.setChecked(m == "home"); self.game_button.setChecked(game); self.left_stretch()
        self.main.setVisible(m == "car"); self.out_button.setVisible(m == "car"); self.room_line(); self.crumbs()
        if m != "car": [q.setEnabled(True) for q in getattr(self, "single", [])]
        if m == "home": self.filter()
        if hasattr(self, "guide"): self.guide.moved(m)
    def left_stretch(self):
        """without a car's pages and without the lists, the lines at the bottom of the menu stay at the bottom"""
        v = self.left.layout(); need = self.mode in ("home", "guide")
        if need and not getattr(self, "spacer", None): v.insertStretch(v.count()-1, 1); self.spacer = True
        elif not need and getattr(self, "spacer", None): v.takeAt(v.count()-2); self.spacer = None
    def browsing(self): return self.mode == "game"
    def browse(self, on):
        """the lists of the game's cars, or back from them"""
        self.game_button.setChecked(on)
        if on == self.browsing(): return
        self.store(); self.tip.hide()
        if on: self.leave_tool(); self.set_mode("game"); self.garage.refresh(); self.garage.find.setFocus(); self.hint("") if not self.job else None
        else:
            self.set_mode("car" if self.car else "home")
            if self.car: self.go(self.pages.currentIndex())
            QTimer.singleShot(0, self.place)
        if on and self.doc and self.doc.get("host"): self.garage.choose(self.doc["host"]["hash"], self.car)

    def refresh(self, select=None):
        self.quiet = True; icons = {i.data(Qt.UserRole)[0]: i.icon() for i in map(self.list.item, range(self.list.count()))}; self.list.clear(); self.here = here = set(steps.installed()); rows = []; lines = steps.lines()
        for d in sorted(CARS.iterdir()):
            if d.name.startswith("zz-") or not d.is_dir(): continue          # cars of the test tools
            try: s = steps.load(d/"settings.json"); own = steps.load(d/"launcher.json"); made = {} if own else steps.load(d/"handcar.json") or {}
            except ValueError: continue
            if not s and not own: continue
            model = (own or s).get("model"); inside = model in here
            if own or inside or (d/"put-back.json").is_file(): rows.append((not inside, " ".join(x for x in ((own or made).get("maker") or s.get("manufacturer", ""), (own or made).get("name") or s.get("name") or d.name) if x and x != "Car"), d, model, own, inside))
        want = []
        for _, name, d, model, own, inside in sorted(rows, key=lambda r: (r[0], r[1].lower())):
            state, color = self.state_text(d, own, inside, None, lines); i = QListWidgetItem(f"{name}\n{state}"); i.setData(Qt.UserRole, (str(d), model, bool(own), inside)); i.setData(Qt.UserRole+1, color); i.setData(Qt.UserRole+2, gamecars.host_of(d, model, own, lines)); i.setToolTip(f"{name}\n{state}"); i.setIcon(icons.get(str(d), QIcon())); self.list.addItem(i); i.setText(i.text()+" · winged logo") if steps.model_hash(model) in steps.WINGS.values() else None; want.append((str(d), self.newest(d)))
            if select and Path(select) == d: self.list.setCurrentItem(i)
        self.room_line(); self.search.setVisible(self.list.count() > 7); n = self.list.count(); self.count.setText(f"{n} car{'' if n == 1 else 's'}" if n else "No car yet. Add one above."); self.filter(); self.quiet = False; self.garage.refresh(); self.pictures(want); self.list.widths()
    def room_line(self): n = len(self.here); self.places.setText(f"{n} of {steps.MAX} places in the game are taken." if n < steps.MAX else f"All {steps.MAX} places in the game are taken. To put a new car in, one has to come out."); self.room_button.setVisible(n >= steps.MAX and not self.browsing()); self.places.setVisible(self.height() >= 720 and not self.browsing())      # the lists of the game's cars say it on their own page
    def state_text(self, d, own, inside, liveries=None, lines=None):
        """how a car stands: (words, color)"""
        if not own:
            if hasattr(steps, "hand_state") and (d/"handcar.json").is_file():
                try: t = steps.hand_state(d, self.doc if d == self.car and self.doc else steps.load(d/"handcar.json"), inside)
                except Exception: traceback.print_exc(); t = None
                if t: return (t, GOOD if t == "In the game" else UNSURE if t == "Build it again" else MISSING)
            return ("In the game", GOOD) if inside else ("Taken out", MISSING)
        was = memory().get("built", {}).get(d.name)
        try: new = bool(was) and was != print_of(own, steps.load(d/"liveries.json", []) if liveries is None else liveries, d)
        except (ValueError, OSError, KeyError): new = False
        if inside and own.get("host"): at = gamecars.host_of(d, own["model"], None, lines); new = new or bool(at) and own["host"]["hash"] not in (at, *gamecars.shared(at, lines))       # moved to another GTA 6 car: the game knows it only after the next build
        if inside: return ("Build it again", UNSURE) if new else ("In the game", GOOD)
        return ("Not built yet", UNSURE) if new else ("Not in the game", MISSING) if own.get("built") else ("Not built yet", MISSING)
    @staticmethod
    def newest(d):
        """the small picture of a car: its own, or for the ready-made cars the one that came with the launcher"""
        own, made = d/"thumb.png", HERE/"thumbs"/f"{d.name}.png"; pictures = steps.load(d/"liveries.json", []) if made.is_file() else None; return own if own.is_file() and (pictures or not made.is_file()) else made if made.is_file() else d/"preview.png"
    def pictures(self, want):
        """the small pictures of the list, read beside the window"""
        def work(task):
            for d, f in want:
                q = QImage(str(f)) if f.is_file() else QImage()
                if not q.isNull(): q = q.scaled(464, 261, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation); task.half((d, q.copy((q.width()-464)//2, (q.height()-261)//2, 464, 261)))
        self.thumbs = None; QTimer.singleShot(0, lambda: setattr(self, "thumbs", Task(work, lambda _: None, lambda x: self.set_picture(*x))))
    def set_picture(self, d, q):
        for i in range(self.list.count()):
            if self.list.item(i).data(Qt.UserRole)[0] == d: self.quiet, k = True, self.quiet; icon = QIcon(QPixmap.fromImage(q)); self.list.item(i).setIcon(icon); self.garage.picture(d, icon); self.quiet = k
    def filter(self, *_):
        t = self.search.text().lower().split(); n = 0
        for i in range(self.list.count()): x = self.list.item(i); on = all(k in x.text().lower() for k in t); x.setHidden(not on); n += on
        self.nothing.setVisible(bool(self.list.count()) and not n)
    def now(self): i = self.list.currentItem(); return i.data(Qt.UserRole) if i else None

    def picked(self, now, _=None):
        if self.quiet or not now: return
        self.store(); self.show_car(now.data(Qt.UserRole)); remember("last", Path(now.data(Qt.UserRole)[0]).name)
        if self.mode != "game" and not self.list.keyed: self.set_mode("car"); QTimer.singleShot(0, self.place)
    def open_last(self):
        """the launcher starts with the car that was open last"""
        i = self.row_of(CARS/memory().get("last", "?")); self.list.setCurrentItem(i) if i is not None else None

    # ---- middle: the 3D view ----
    def middle(self):
        w = QWidget(); v = QVBoxLayout(w); v.setContentsMargins(0, 0, 0, 0); v.setSpacing(0); self.stages = QStackedWidget(); v.addWidget(self.stages, 1)
        self.view = CarView(); self.view.setFocusPolicy(Qt.ClickFocus); self.view.installEventFilter(self); self.stages.addWidget(self.view); self.view.piece_clicked.connect(self.clicked); self.view.empty_clicked.connect(self.unselect); self.view.loaded.connect(self.scene_ready); self.view.failed.connect(self.trouble); self.view.hovered_at.connect(self.hovered)
        self.view.livery_changed.connect(self.livery_moved); self.view.livery_released.connect(lambda *_: self.touched("livery-drag")); self.view.livery_clicked.connect(self.livery_pick); self.view.view_changed.connect(self.view_is)
        self.empty = QFrame(self.view); self.empty.setObjectName("start"); self.empty.setCursor(Qt.PointingHandCursor); self.empty.mouseReleaseEvent = lambda e: self.add(); b = QVBoxLayout(self.empty); b.setSpacing(8); b.addStretch(); [(x.setAlignment(Qt.AlignCenter), b.addWidget(x)) for x in (label("Add a GTA 5 car", "h1"), label("Drop a GTA 5 or FiveM car file here, or click to choose one."), label(f"Files that work: .zip, .rar, .7z, .rpf, .yft, and shared cars ({SHARED})", "small"))]; b.addSpacing(10); self.orlist = label("Or choose one of your cars on \"My cars\".", "dim"); self.orlist.setAlignment(Qt.AlignCenter); b.addWidget(self.orlist); b.addStretch(); self.info = label("", "tip"); self.info.setAlignment(Qt.AlignCenter); self.info.setParent(self.view); self.info.hide(); self.card = Float(self.view); self.view.keep_clear(self.card, self.info); self.tip = label("", "tip", False); self.tip.setParent(self.view); self.tip.hide(); self.drop = label("Drop the car file here", "drop"); self.drop.setAlignment(Qt.AlignCenter); self.drop.setParent(self.view); self.drop.hide(); [x.setAttribute(Qt.WA_TransparentForMouseEvents) for x in (self.tip, self.drop, self.info)]
        v.addWidget(self.make_viewbar()); return w
    def make_viewbar(self):
        t = self.viewbar = ViewBar(); h = t.first; self.vb = {}
        for i, (k, n) in enumerate(VIEWS): b = button(n, lambda k=k: self.look(k), "view", {"inside": "From between the seats. Drag to look around.", "below": "The underbody."}.get(k, ""), str(i+1)); b.setCheckable(True); self.vb[k] = b; h.addWidget(b)
        h = t.second
        def slider(name, lo, hi, do, tip_):
            q = QSlider(Qt.Horizontal); q.setRange(lo, hi); q.setMinimumWidth(34); q.setMaximumWidth(84); q.setToolTip(tip_); q.setAccessibleName(name); q.valueChanged.connect(do); l = label(name, "small", False); l.setToolTip(tip_); h.addWidget(l); h.addWidget(q); return q, l
        self.open_slider = slider("Open", 0, 100, self.open_parts, "Opens doors, hood and trunk in the preview.")
        self.steer_slider = slider("Steer", -35, 35, lambda x: self.view.set_steer(x) if hasattr(self.view, "set_steer") else None, "Turns the front wheels in the preview.")
        self.night_button = button("Lights", lambda: self.set_night(self.night_button.isChecked()), "view", "Night: shows what the lamps light up in the dark.", "N"); self.wire_button = button("Wireframe", lambda: self.view.set_wireframe(self.wire_button.isChecked()), "view", "Shows the edges of all triangles.")
        self.before_button = button("Original", self.before, "view", "Before and after: shows the car as it came, without your changes.", "B"); [b.setCheckable(True) for b in (self.before_button, self.night_button, self.wire_button)]
        self.color_button = button("Color", lambda: None, "view", "Only for this preview: in the game the mod shop sets the body color."); self.color_button.setIcon(colors.dot(PAINTS[0], 14)); m = QMenu(self); a = QWidgetAction(m); q = colors.Swatches([("", c) for c in PAINTS]+colors.paints(), 7); q.picked.connect(lambda c: (self.paint_view(c), m.close())); q.layout().setContentsMargins(8, 8, 8, 8); a.setDefaultWidget(q); m.addAction(a); self.color_button.setMenu(m)
        self.crash_button = button("Crash", lambda: self.crashbar.open() if self.crash_button.isChecked() else self.crashbar.close_(), "view", "Shows how the body bends when it is hit. Your car stays as it is."); self.crash_button.setCheckable(True)
        [h.addWidget(b) for b in (self.night_button, self.crash_button, self.wire_button, self.before_button, self.color_button)]
        if not hasattr(self.view, "set_steer"): [x.hide() for x in self.steer_slider]
        if not hasattr(self.view, "set_wireframe"): self.wire_button.hide()
        return t
    def open_parts(self, x):
        """the slider "Open": everything that can open, by so much. Lids that the page Parts has not set come from the model's own parts"""
        if not self.view.scene or not self.doc or not hasattr(self.view, "open_all"): return
        if x and not self.view.lid_roles():
            try:
                import rigdata
                self.view.set_lids(rigdata.lids(self.car, self.doc, self.view.scene)); self.my_lids = True
            except Exception: traceback.print_exc()
            if not self.view.lid_roles(): self.hint("The doors, hood and trunk of this car are not known yet: open the page Parts once.")
        self.view.open_all(x/100)
    def rest_view(self):
        """the sliders and the wireframe go back: another car, or another page"""
        for q, _ in (self.open_slider, self.steer_slider): q.blockSignals(True); q.setValue(0); q.blockSignals(False)
        if hasattr(self.view, "set_steer"): self.view.set_steer(0)
        if self.my_lids: self.view.set_lids({}); self.my_lids = False
        elif hasattr(self.view, "open_all") and self.view.lid_roles(): self.view.open_all(0)
    def look(self, k): self.view.look(k); self.view_is(k)
    def view_is(self, k):
        if hasattr(self, "vb"): [b.setChecked(n == k) for n, b in self.vb.items()]
    def place(self): [x.place() for x in (self.hider.bar, self.lampbar, self.crashbar) if x.isVisible()] if hasattr(self, "crashbar") else None; self.homedrop.setGeometry(self.home.rect().adjusted(24, 24, -24, -24)); self.finder.place(); r = self.view.rect(); self.empty.setGeometry(r.adjusted(24, 24, -24, -24)); self.info.setFixedWidth(min(520, max(r.width()-32, 200))); self.info.setFixedHeight(self.info.heightForWidth(self.info.width())); self.info.move((r.width()-self.info.width())//2, r.height()-self.info.height()-18); self.card.place(); self.drop.setGeometry(r.adjusted(24, 24, -24, -24))
    def resizeEvent(self, e):
        super().resizeEvent(e); w, h = self.width(), self.height(); self.left.setFixedWidth(196 if w < 1140 else 224 if w < 1700 else 248); self.right.setFixedWidth(372 if w < 1140 else 400 if w < 1700 else 430); self.brand.setStyleSheet("font-size: 13px" if w < 1140 else ""); self.banner.setMaximumHeight(112 if h < 720 else 170); self.banner.setMinimumHeight(112 if h < 720 else 170); self.banner.title.setVisible(h >= 720); self.menu_fit(); self.place()
    def menu_fit(self):
        """a low window has less room for the menu: shorter lines, and the count of places goes"""
        h = self.height(); items = len(self.tabs.buttons())+4; tall = 24 if h < 720 else 26 if items*30+230 > h else 29
        for m in (*self.tabs.buttons(), self.mine_button, self.game_button, *([self.guide_button] if hasattr(self, "guide_button") else [])): m.set_tall(tall)
        self.places.setVisible(h >= 720 and not self.browsing())
    def showEvent(self, e): super().showEvent(e); QTimer.singleShot(0, self.place); [QTimer.singleShot(300+150*k, self.set_page) for k in range(5)]
    def eventFilter(self, w, e):
        """arrow keys move the chosen picture; Ctrl+Z in a field that has nothing of its own to take back"""
        if e.type() == e.Type.ShortcutOverride and isinstance(w, (QLineEdit, QAbstractSpinBox)):
            if not self.field_passes(w, e): return False
            e.ignore(); return True
        d = {Qt.Key_Left: (-1, 0), Qt.Key_Right: (1, 0), Qt.Key_Up: (0, 1), Qt.Key_Down: (0, -1)}.get(e.key()) if w is getattr(self, "view", None) and e.type() == e.Type.KeyPress else None; l = self.livery() if d and self.pages.currentIndex() == P_LIVERIES else None
        if not l: return False
        k = .05 if e.modifiers() & Qt.ShiftModifier else .01; l["center"] = [round(l["center"][0]+d[0]*k, 4), round(l["center"][1]+d[1]*k, 4)]; self.livery_numbers(l); self.draw(); self.touched("livery-move"); return True
    def paint_view(self, c): q = QColor(c); self.view.set_paint_color(q.redF(), q.greenF(), q.blueF()); self.color_button.setIcon(colors.dot(q, 14)); remember("paint", q.name())
    def set_night(self, on):
        """the lamps of the car are tried out: dark around it, and the strip with their switches (not on the page Lights, which has its own)"""
        self.view.set_night(on); self.night_button.setChecked(on)
        if on and not self.on_lights() and self.doc and self.view.scene: self.crashbar.hide(); self.crash_button.setChecked(False); self.lampbar.open()
        else: self.lampbar.close_()
        self.pick.paint()
    def on_lights(self): t = self.tool_at.get(self.pages.currentIndex()); return bool(t and t.ID == "lights")
    def leave_out(self):
        """wheels of the car file and optional parts that are off: not to be seen, not to be clicked. "Original" shows the optional parts"""
        self.view.set_wheel_nodes([n for n in self.doc["exclude"] if not (self.before_button.isChecked() and extras.is_one(n))])
    def optional_changed(self):
        """an optional part was switched on or off"""
        self.leave_out(); o = self.pick.opt; o.labels(); o.mark() if o.one else None; self.pick.owner = None; self.pick.paint(); o.search.start(); self.optional_known()
    def has_paint(self): d = self.doc or {}; return bool(d.get("paint")) or any(e["do"] == "paint" for e in d.get("edits") or [])
    def optional_known(self): self.pick.fill_notes(); self.car_notes(); self.changes_list()
    def spoken(self, node): return self.pick.opt.name(node) or spoken_node(node)
    def before(self):
        on = self.before_button.isChecked(); s = self.view.scene; self.leave_out() if self.doc and not self.limited() else None; self.view.set_before(on, {i: "hidden" for i, m in enumerate(s.materials) if "inner side" in m.name} if s else {}); self.hint("This is the car as it came in the file." if on else "Ready.")
    def hovered(self, hit):
        """the name of what is under the mouse"""
        t = ""
        if hit and self.doc and not self.limited() and not self.job:
            i = self.pages.currentIndex(); r = self.pick.under(hit) if i == P_PARTS else None; t = kinds.NAMES[r] if r else self.spoken(hit["node"])+(" (no part yet)" if i == P_PARTS and self.pick.auto and not self.pick.opt.of(hit["node"]) else "")
        self.tip.setVisible(bool(t))
        if t: self.tip.setText(t); self.tip.adjustSize(); x, y = hit["at"]; self.tip.move(int(min(max(x+16, 4), self.view.width()-self.tip.width()-4)), int(min(max(y+18, 4), self.view.height()-self.tip.height()-4))); self.tip.raise_()

    # ---- the column beside the menu: the settings of the page ----
    def panel(self):
        w = QFrame(); w.setObjectName("panel"); w.setFixedWidth(400); v = QVBoxLayout(w); v.setContentsMargins(0, 0, 0, 0); v.setSpacing(0); self.right = w; self.pages = QStackedWidget(); self.unset = {}; self.boxes = {}
        makers = {P_CAR: self.page_car, P_COLORS: self.page_parts, P_PARTS: self.page_pick, P_WHEELS: self.page_wheels, P_LIVERIES: self.page_liveries, P_IDENTITY: self.page_identity, P_TESTS: self.page_tests, P_BUILD: self.page_build, P_LOGS: self.page_logs}
        for i in range(P_TOOLS+len(self.classes)):
            s = QScrollArea(); s.setWidgetResizable(True); s.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff); s.setFocusPolicy(Qt.NoFocus); q, box = inner(10); s.viewport().setObjectName("inner"); box.setContentsMargins(16, 14, 16, 16)
            name, _, under, _ = BUILTIN[i] if i < P_TOOLS else (*tool_face(self.classes[i-P_TOOLS]), self.classes[i-P_TOOLS].HINT, ""); box.addWidget(label(name, "h1")); box.addWidget(label(under, "dim")) if under else None
            if i < P_TOOLS: makers[i](box); box.addStretch(); self.unset[i] = (s, q)
            else: self.boxes[i] = (s, q, box)
            self.pages.addWidget(s)
        v.addWidget(self.pages, 1); f = QFrame(); f.setObjectName("bar"); self.nextbox = f; h = QHBoxLayout(f); h.setContentsMargins(16, 8, 16, 8); self.next_button = button("", self.next_step); h.addWidget(self.next_button); v.addWidget(f); return w
    def set_page(self, i=None):
        """puts a page into its place: the first one at once, the others in quiet moments or when they are opened"""
        i = next(iter(self.unset), None) if i is None else i
        if i in self.unset: s, q = self.unset.pop(i); s.setWidget(q)

    # ---- the pages from files of their own ----
    def tool(self, i):
        """the page number i, made when it is needed first; None when it could not be made"""
        if i not in self.tool_at:
            s, q, box = self.boxes[i]; cls = self.classes[i-P_TOOLS]
            try:
                t = cls(self); t.setObjectName(t.objectName() or "inner")
                if t.FILL: box.addWidget(t, 1)
                else: box.addWidget(t); box.addStretch()
            except Exception:
                page_failed(cls.__name__); t = None; box.addWidget(Note("This page could not be opened. The rest of the launcher works as always.")); box.addStretch()
            self.tool_at[i] = t; self.stale.add(i); s.setWidget(q)
        return self.tool_at[i]
    def call(self, t, what, *a):
        """a page's own code must never stop the window"""
        try: return getattr(t, what)(*a)
        except Exception: page_failed(f"{type(t).__name__}.{what}"); self.hint("Something on this page did not work. The technical text is in the list \"Logs\".")
    def fresh(self, i):
        """the page number i, showing the car as it is now"""
        t = self.tool(i)
        if t and i in self.stale: self.stale.discard(i); self.call(t, "show_car")
        return t
    def enter_tool(self, i):
        t = self.fresh(i)
        if t:
            self.entered = i; (self.lampbar.close_(), self.crashbar.close_()) if t.ID == "drive" else None; self.call(t, "enter"); [q.setEnabled(not t.OWNS_KEYS) for q in self.single]; self.stage(self.call(t, "stage"))
    def leave_tool(self):
        i, self.entered = self.entered, None
        if i is None or not self.tool_at.get(i): return
        self.call(self.tool_at[i], "leave"); self.set_night(True) if self.night_button.isChecked() and self.doc and not self.lampbar.isVisible() and self.tool_at[i].ID == "drive" else None; [q.setEnabled(True) for q in self.single]; self.stage(None)
    def stage(self, widget):
        """a page's own widget in the place of the 3D view; None = the view again"""
        if widget is not None:
            if self.stages.indexOf(widget) < 0: self.stages.addWidget(widget)
            self.stages.setCurrentWidget(widget)
        else: self.stages.setCurrentWidget(self.view)
        self.viewbar.setVisible(widget is None and bool(self.now()) if hasattr(self, "list") else widget is None); QTimer.singleShot(0, self.place)
    def page_open(self, i):
        """-> (does the car that is shown have this page?, why not). The one place that decides it"""
        d = self.doc
        if not d: return False, "This car is not in the game. Put it back to change it."
        cls = self.classes[i-P_TOOLS] if i >= P_TOOLS else None
        if d.get("hand"):
            if cls and not cls.HAND: return False, "Not for the ready-made cars."
            if not cls and self.limited() and i not in (P_LIVERIES, P_IDENTITY, P_TESTS, P_BUILD, P_LOGS): return False, "Not yet for the ready-made cars: they can get liveries and logos."
        return True, ""
    def limited(self): return self.hand() and not hasattr(steps, "hand_open")      # a ready-made car of which only the pictures can be changed

    def see(self, first, last):
        """scrolls so that what belongs to the chosen part can be seen"""
        s = self.pages.currentWidget(); s.widget().layout().activate(); y0 = first.mapTo(s.widget(), first.rect().topLeft()).y(); y1 = last.mapTo(s.widget(), last.rect().bottomLeft()).y(); b = s.verticalScrollBar(); h = s.viewport().height()
        if y0 < b.value() or y1 > b.value()+h: b.setValue(max(0, min(y0-8, max(y1-h+8, y0-8 if y1-y0 > h else 0))))

    def go(self, i):
        if not 0 <= i < self.pages.count(): return
        if self.mode in ("home", "guide") and self.car: self.set_mode("car")
        self.leave_tool(); self.set_page(i); self.tabs.button(i).setChecked(True); QTimer.singleShot(0, lambda: self.pagebox.ensureWidgetVisible(self.tabs.button(self.pages.currentIndex()), 0, 8)); was = self.pages.currentIndex(); self.pages.setCurrentIndex(i); self.unselect(); self.view.set_hover(i == P_COLORS); self.view.set_hover_names(i != P_LIVERIES); self.tip.hide(); self.pick.show(i == P_PARTS); self.finder.hide()
        if was != i: self.rest_view(); self.crashbar.close_() if hasattr(self, "crashbar") else None
        if i != P_LIVERIES: self.view.set_active_livery(None)
        elif self.livery(): self.view.set_active_livery(self.livery()["id"]) if self.view.flat_side() else self.livery_row(self.llist.currentRow())
        if self.doc and self.view.scene and not self.limited(): self.own_badge(self.shown())
        if i != P_WHEELS: self.own_wheels.setChecked(False)
        else:
            if not self.rims.count(): self.fill_rims()
            self.rims_look()
        if self.doc and not self.limited() and self.view.scene and 1 <= i <= 4:
            s = self.doc.setdefault("seen", {}); p = s.setdefault("pages", [])
            if i not in p: p.append(i); self.timer.start()
        if i >= P_TOOLS:
            if self.mode == "car" and self.doc: self.enter_tool(i)
        else: self.stage(None)
        if i == P_TESTS: self.fill_tests()
        elif i == P_BUILD: self.fill_build()
        elif i == P_LOGS: self.fill_logs()
        self.plan(); self.crumbs()

    # what to do next: the same five steps for every car
    TASKS = [("Choose the GTA 6 car", P_IDENTITY), ("Check the colors, remove what you don't want", P_COLORS), ("Check doors, lamps and the other parts", P_PARTS), ("Check the wheels", P_WHEELS), ("Add liveries and logos (if you like)", P_LIVERIES), ("Build it and put it into the game", None)]
    def plan(self):
        d = self.doc; self.build_mark()
        if not d or self.limited(): self.nextbox.hide(); return
        now = self.now(); seen = d.get("seen", {}).get("pages", []); ready = bool(now and now[3]); state = self.car_state()[0]; done = [bool(d.get("host"))]+[i in seen or ready for i in range(1, 5)]+[state == "In the game"]; self.at = next((i for i, x in enumerate(done) if not x), None)
        if self.hand(): done = [True]*5+[state == "In the game"]; self.at = None if done[5] else 5
        for i, r in enumerate(self.steps_): r.set(done[i], i == self.at)
        self.steps_[-1].setText("It is in the game" if done[5] else "Build it again: you changed something" if ready else self.TASKS[-1][0]); go = self.at is not None and self.at < 5 and self.pages.currentIndex() <= P_LIVERIES; self.nextbox.setVisible(go); self.next_button.setText("Next: "+self.steps_[self.at].text()) if self.at is not None else None
    def car_state(self):
        """how the shown car stands: (words, color)"""
        now = self.now()
        if not now: return "", MISSING
        if self.hand() and hasattr(steps, "hand_state"):
            try: t = steps.hand_state(self.car, self.doc, now[3])
            except Exception: traceback.print_exc(); t = None
            if t: return t, GOOD if t == "In the game" else UNSURE if t == "Build it again" else MISSING
        if not now[2]: return ("In the game", GOOD) if now[3] else ("Taken out", MISSING)
        return self.state_text(self.car, self.doc, now[3], self.liveries) if self.doc else ("Not in the game", MISSING)
    def build_mark(self):
        """a word beside "Build" when there is something to build"""
        m = self.tabs.button(P_BUILD); w, c = self.car_state() if self.doc else ("", MISSING); m.set_more({"Build it again": "changed", "Not built yet": "new"}.get(w, ""), c)
    def next_step(self): self.task(self.at) if self.at is not None else None
    def task(self, i):
        page = self.TASKS[i][1]
        if i == 0: self.pick_host()
        elif page is None: self.install()
        else: self.go(page)

    def page_car(self, v):
        self.carnotes = QVBoxLayout(); self.carnotes.setSpacing(6); v.addLayout(self.carnotes); self.todo = label("What to do next", "h2"); v.addWidget(self.todo); self.steps_ = [StepRow(t, lambda i=i: self.task(i)) for i, (t, _) in enumerate(self.TASKS)]; q, b = self.stepbox, _ = inner(5); [b.addWidget(r) for r in self.steps_]; v.addWidget(q)
        v.addSpacing(8); v.addWidget(label("This car", "h2")); self.facts = label("", "dim"); v.addWidget(self.facts); self.about = label("", "small"); v.addWidget(self.about)

    def page_identity(self, v):
        v.addWidget(label("Name in the game", "h2")); self.maker, self.name, self.year = QLineEdit(placeholderText="For example BMW"), QLineEdit(placeholderText="For example M4 Competition"), QLineEdit(placeholderText="For example 2022"); self.year.setMaxLength(4); self.maker.setMaxLength(24); self.name.setMaxLength(40); [e.setAccessibleName(n) for e, n in ((self.maker, "Brand"), (self.name, "Name"), (self.year, "Year"))]
        for e, k in ((self.maker, "maker"), (self.name, "name"), (self.year, "year")): e.textEdited.connect(lambda t, k=k: self.put(k, t.strip()))
        h = QGridLayout(); h.setHorizontalSpacing(14); h.setVerticalSpacing(6); h.setColumnStretch(1, 1); [(h.addWidget(label(n, "dim", False), i, 0), h.addWidget(e, i, 1)) for i, (n, e) in enumerate((("Brand", self.maker), ("Name", self.name), ("Year", self.year)))]; v.addLayout(h); v.addSpacing(6); v.addWidget(label("GTA 6 car", "h2")); self.host = label("", "dim"); v.addWidget(self.host); self.host_list = button("Show its Variants list", lambda: self.browse(True), tip_="All your models that belong to this GTA 6 car.", key="Ctrl+G"); self.host_button = button("Choose the GTA 6 car", self.pick_host, tip_="Your car shows up in the mod shop of this car, under \"Variants\"."); v.addLayout(row(self.host_button, self.host_list))
        v.addSpacing(6); self.bodyhead = label("Body type", "h2"); v.addWidget(self.bodyhead); self.bodyl = label("", "dim"); v.addWidget(self.bodyl); self.body_button = button("Change the body type", lambda: (self.go(P_PARTS), self.pick.body.set_open(True), self.pages.currentWidget().verticalScrollBar().setValue(0)), tip_="Doors, sunroof, convertible."); v.addWidget(self.body_button)
        v.addSpacing(6); v.addWidget(label("Body color in the preview", "h2")); v.addWidget(label("Only for this window: in the game the mod shop sets the body color.", "small")); self.swatches = colors.Swatches([("", c) for c in PAINTS]+colors.paints(), 9); self.swatches.picked.connect(self.paint_view); v.addWidget(self.swatches)
        v.addSpacing(6); self.others = [label("For others", "h2"), button("Share this car…", self.share_car, tip_="Saves this car with all your choices in one file that others can add to their launcher.")]; self.share_button = self.others[1]; [v.addWidget(x) for x in self.others]
        v.addSpacing(14); v.addWidget(label("Remove", "h2")); v.addWidget(label(f"Takes this car out of your list and out of the game. It can be brought back for {removecar.KEEP_DAYS} days.", "small")); self.remove_button = button("Remove this car", self.remove_car, "danger"); v.addLayout(row(self.remove_button, None))

    # ---- everything to look at before a build ----
    def page_tests(self, v):
        self.testbox = QVBoxLayout(); self.testbox.setSpacing(8); v.addLayout(self.testbox); v.addWidget(button("Check again", self.fill_tests))
    def all_problems(self):
        """(stops the build?, sentence, button text, page) from checks.py, from the car and from every page"""
        out = []
        if not self.doc: return out
        try: gaps = self.view.gap_report() if self.view.scene and not self.limited() else None
        except Exception: gaps = None
        out += checks.problems(self.car, self.doc, self.liveries, gaps, "" if self.hand() else self.pick.clip_say, optional="" if self.hand() else self.pick.opt.note())
        for t in (self.doc.get("notes") or [])[:12]:
            if isinstance(t, str) and not extras.NOTE.search(t) and not (self.has_paint() and t.startswith("No body color was found")): p, name, _ = checks.page_of(t, kinds.KINDS); out.append((False, t, name or f"Open {BUILTIN[p][0]}", p))
        return out+self.tool_problems()
    def tool_problems(self):
        """what the pages of their own have to say"""
        out = []
        for k, cls in enumerate(self.classes):
            i = P_TOOLS+k
            if cls.notes is toolpages.ToolPage.notes or not self.page_open(i)[0]: continue
            t = self.fresh(i)
            for n in (self.call(t, "notes") or []) if t else []:
                hard, text = n if isinstance(n, (tuple, list)) else (False, n); out.append((bool(hard), str(text), f"Open {tool_face(cls)[0]}", i))
        return out
    def fill_tests(self):
        emptied(self.testbox)
        if not self.doc: return
        found = self.all_problems(); n = len(found)
        self.testbox.addWidget(label("Nothing to fix: this car is ready to build." if not n else f"{n} thing{'s' if n > 1 else ''} to look at."+(" The red ones stop a build." if any(x[0] for x in found) else " You can also build the car as it is."), "dim"))
        for hard, text, name, page in sorted(found, key=lambda x: not x[0]):
            w = Note(text, name, (lambda p=page: self.show_problem(p)) if page is not None else None)
            if hard: w.setStyleSheet("QFrame#note { background: #3d3230; border: 1px solid #3d3230; }"); w.text.setStyleSheet("color: #ff8a7c")
            self.testbox.addWidget(w)
        self.tabs.button(P_TESTS).set_more(str(n) if n else "✓", UNSURE if n else GOOD)
    def show_problem(self, page):
        if page == "out": return self.choose_out()
        if page == "optional": self.go(P_PARTS); return self.pick.opt.show_all()
        self.go(page)
        if page == P_PARTS: self.pick.choose("engine", True) if self.pick.clip_say else None
        if page == P_IDENTITY and self.doc and not self.doc["name"]: self.name.setFocus()

    # ---- build ----
    def page_build(self, v):
        card = QFrame(); card.setObjectName("card"); b = QVBoxLayout(card); b.setContentsMargins(14, 12, 14, 12); b.setSpacing(5); self.state_big = label("", "h1"); self.state_more = label("", "dim"); self.build_say = label("", "small"); self.build_bar = QProgressBar(); self.build_bar.setTextVisible(False); self.build_bar.setFixedHeight(6); [b.addWidget(x) for x in (self.state_big, self.state_more, self.build_say, self.build_bar)]; v.addWidget(card)
        v.addWidget(label("The yellow button at the bottom builds this car and puts it into the game.", "small")); self.to_look = button("See what to look at first", lambda: self.go(P_TESTS)); v.addWidget(self.to_look); self.out_button2 = button("Take out of the game", self.take_out, tip_="Its files stay here, so you can put it back."); v.addWidget(self.out_button2)
        v.addSpacing(8); v.addWidget(label("In the game now", "h2")); self.ingame = QListWidget(); self.ingame.setObjectName("box"); self.ingame.setFixedHeight(150); self.ingame.setVerticalScrollMode(QListWidget.ScrollPerPixel); self.ingame.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff); self.ingame.setFocusPolicy(Qt.NoFocus); v.addWidget(self.ingame); self.places2 = label("", "small"); v.addWidget(self.places2); v.addWidget(button("What can I take out?", self.choose_out, tip_="Shows every model that is in the game now."))
        v.addSpacing(14); v.addWidget(label("Remove", "h2")); self.remove_button2 = button("Remove this car", self.remove_car, "danger"); v.addLayout(row(self.remove_button2, None))
    def fill_build(self):
        now = self.now()
        if not now: return
        state, color = self.car_state(); self.state_big.setText(state or "Not in the game"); self.state_big.setStyleSheet(f"color: {color}"); d = self.doc or {}; at = gamecars.car((d.get("host") or {}).get("hash") or (now[3] and gamecars.host_of(self.car, now[1], None)) or None)
        lines = [f"Last built: {self.when(d.get('built'))}." if d.get("built") else "", f"In the game as a variant of the {at['name']}." if now[3] and at else "In the game." if now[3] else "Not in the game.", "You changed something since the last build." if state == "Build it again" else ""]
        self.state_more.setText("\n".join(x for x in lines if x)); self.out_button2.setVisible(bool(now[3])); self.to_look.setVisible(bool(self.doc))
        self.ingame.clear()
        for i in range(self.list.count()):
            x = self.list.item(i)
            if x.data(Qt.UserRole)[3]: self.ingame.addItem(x.text().split("\n")[0])
        self.places2.setText(self.places.text()); self.build_progress()
    def build_progress(self):
        if not hasattr(self, "build_bar"): return
        j = self.job; self.build_say.setVisible(bool(j)); self.build_bar.setVisible(bool(j))
        if j: self.build_say.setText(self.status.text()); self.build_bar.setRange(self.busy.minimum(), self.busy.maximum()); self.build_bar.setValue(max(self.busy.value(), 0))

    # ---- logs ----
    def page_logs(self, v):
        self.logs = QListWidget(); self.logs.setObjectName("box"); self.logs.setFixedHeight(190); self.logs.setWordWrap(True); self.logs.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff); self.logs.setVerticalScrollMode(QListWidget.ScrollPerPixel); self.logs.currentRowChanged.connect(self.log_row); v.addWidget(self.logs); self.lognone = label("Nothing yet: this car has not been built.", "dim"); v.addWidget(self.lognone)
        self.logsay = label(""); v.addWidget(self.logsay); self.logmore = button("Show the technical text", self.log_details, "flat"); v.addLayout(row(self.logmore, None)); self.logtext = QPlainTextEdit(); self.logtext.setReadOnly(True); self.logtext.setFixedHeight(260); self.logtext.setLineWrapMode(QPlainTextEdit.NoWrap); self.logtext.hide(); v.addWidget(self.logtext); self.entries = []
    def log_entries(self):
        """[(when, title, went well?, plain words, file)] newest first"""
        out = []; car = self.car; model = (self.now() or (0, ""))[1]
        for name, title in ((f"c-{car.name}.log", "Build"), (f"i-{car.name}.log", "Putting it into the game"), (f"r-{model}.log", "Taking it out of the game"), (f"n-{car.name}.log", "Reading the car file"), ("launcher-error.log", "An unexpected error in the launcher")):
            f = steps.LOGS/name
            if not f.is_file(): continue
            try:
                when = f.stat().st_mtime; size = f.stat().st_size
                with open(f, "rb") as h: h.seek(max(0, size-60000)); text = h.read().decode("utf-8", "replace")
            except OSError: continue
            bad = name == "launcher-error.log" or bool(re.search(r"^Traceback|^\w*(Error|Exception)\b|SystemExit", text, re.M)) or name.startswith("c-") and "PACKAGE " not in text
            say = "Something in the launcher did not work as it should. Your cars are not harmed. The technical text says where." if name == "launcher-error.log" else (steps.reason(text) if bad else "It went through.")
            out.append((when, title, not bad, say, f))
        return sorted(out, key=lambda x: x[0], reverse=True)
    def fill_logs(self):
        self.logs.clear(); self.logtext.hide(); self.logmore.setText("Show the technical text"); self.entries = self.log_entries() if self.car else []
        for when, title, good, say, f in self.entries:
            t = datetime.datetime.fromtimestamp(when); i = QListWidgetItem(f"{title}\n{t.day} {t:%B}, {t:%H:%M} · {'went through' if good else 'did not work'}"); i.setIcon(colors.dot(QColor(GOOD if good else "#ff8a7c"), 12)); self.logs.addItem(i)
        n = len(self.entries); [w.setVisible(bool(n)) for w in (self.logs, self.logsay, self.logmore)]; self.lognone.setVisible(not n); self.logs.setCurrentRow(0) if n else None
    def log_row(self, k):
        if not 0 <= k < len(self.entries): return self.logsay.setText("")
        when, title, good, say, f = self.entries[k]; n = "" if good else what_next(say); self.logsay.setText(say+(("\n\n"+n) if n and n not in say else ""))
        if self.logtext.isVisibleTo(self): self.log_text()
    def log_text(self):
        k = self.logs.currentRow()
        if not 0 <= k < len(self.entries): return
        f = self.entries[k][4]
        try:
            with open(f, "rb") as h: h.seek(max(0, f.stat().st_size-20000)); self.logtext.setPlainText(h.read().decode("utf-8", "replace"))
        except OSError: self.logtext.setPlainText("The file can't be read right now.")
        self.logtext.moveCursor(self.logtext.textCursor().MoveOperation.End)
    def log_details(self):
        on = not self.logtext.isVisibleTo(self); self.logtext.setVisible(on); self.logmore.setText("Hide the technical text" if on else "Show the technical text")
        if on: self.log_text()

    def body_line(self): self.bodyl.setText(kinds.summary(self.doc, self.pick.found.get("body")).capitalize() if self.pick.found.get("body") else "Looking at the car…") if self.doc and not self.limited() else None
    def car_notes(self):
        """the sentences "I am unsure about …" that belong to other pages than Parts"""
        emptied(self.carnotes); n = self.pick.opt.note() if self.doc and not self.hand() else ""; self.painted = self.has_paint()
        if self.limited(): self.carnotes.addWidget(label("This ready-made car can get your own liveries and logos.", "dim"))
        if n: self.carnotes.addWidget(Note(n, "Open the optional parts", lambda: (self.go(P_PARTS), self.pick.opt.show_all())))
        for t in ((self.doc or {}).get("notes") or [])[:12]:
            if isinstance(t, str) and not extras.NOTE.search(t) and not (self.painted and t.startswith("No body color was found")): p, name, id = checks.page_of(t, kinds.KINDS); self.carnotes.addWidget(Note(t, name or f"Open {BUILTIN[p][0]}", lambda p=p, id=id: (self.go(p), self.pick.choose(id, True) if id else None)))

    def page_parts(self, v):
        v.addWidget(label("Click a part of the car in the picture, then choose what happens with it.", "dim")); self.what = label("", "h2"); v.addWidget(self.what)
        self.scope = QComboBox(); self.scope.addItems(["Only this piece", "This part, same material", "Everything with this material", "The whole part"]); self.scope.setCurrentIndex(1); self.scope.setToolTip("How much one click takes."); self.scope.currentIndexChanged.connect(lambda *_: self.mark()); v.addWidget(self.scope)
        self.acts = [button("Body color", lambda: self.edit("paint"), tip_="Follows the color you choose in the game's mod shop."), button("Own color…", self.own_color, tip_="A fixed color of its own. It stays the same in the mod shop."), button("Remove", lambda: self.edit("hide"), key="Delete"), button("As in the file", lambda: self.edit("normal"), tip_="Takes back what was changed on this part."), button("Make it glow", lambda: self.edit("glow", rgb=[255, 214, 90]), tip_="For lamps that stay dark in the game: this part shines when the lights are on, white at the front, red at the back."), button("Zoom to it", lambda: self.view.focus_on([(n, m, None if t is None else [i for a, b in t for i in range(a, b+1)]) for n, m, t in self.targets() if n != "*"]) if self.sel else None)]
        self.logo_acts = [button(n, lambda k=k: self.edit("area", area=k), tip_="Its color can be changed in the mod shop. Front and rear are kept apart.") for k, n in LOGO_AREAS]; v.addLayout(grid(self.acts)); v.addSpacing(4); v.addWidget(label("The car's own logo", "h2")); v.addWidget(label("Give its parts a logo color, then the mod shop can change them.", "dim")); v.addLayout(grid(self.logo_acts)); self.acts += self.logo_acts; v.addWidget(button("Auto: find the car's own logos", self.logo_auto, tip_="Looks for the logo at the front and at the back and gives its parts the logo colors."))
        v.addSpacing(4); self.changes_head = label("Your changes", "h2"); v.addWidget(self.changes_head); self.changes = QListWidget(); self.changes.setObjectName("box"); self.changes.setFixedHeight(132); self.changes.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff); self.changes.itemClicked.connect(self.change_show); v.addWidget(self.changes); self.change_back = button("Take this change back", self.change_drop); self.change_all = button("Take all back", self.colors_reset, tip_="Colors and removed parts are as in the file again. Undo brings your changes back."); v.addLayout(row(self.change_back, self.change_all)); self.hidden = QCheckBox("Show removed parts"); self.hidden.toggled.connect(self.view_hidden); v.addWidget(self.hidden)

    def page_pick(self, v): self.pick = PickPage(self, v); v.addWidget(button("Reset this page", self.parts_reset, tip_="Body type, parts, optional parts, engine and lamps: everything back to Auto. Undo brings your choices back."))

    def page_wheels(self, v):
        v.addWidget(label("The tires, brakes and calipers are the game's own, so you can change them in the mod shop. Here you set where the wheels sit.", "dim")); self.sl, self.slide = {}, {}
        self.rim_head = label("Rims", "h2"); self.rim_from = [button("From the model", lambda: self.rims_from(True), "seg", "The rims of the car file, on the game's tires."), button("From the game", lambda: self.rims_from(False), "seg", "One of the game's rims.")]; [b.setCheckable(True) for b in self.rim_from]; self.rim_say = label("", "dim"); v.addWidget(self.rim_head); v.addLayout(grid(self.rim_from)); v.addWidget(self.rim_say); v.addSpacing(6)
        if not steps.OWN_RIMS: [w.hide() for w in (self.rim_head, *self.rim_from, self.rim_say)]
        for k, n, vals in (("radius_front", "Size, front", list(fit.RADII)), ("radius_rear", "Size, rear", list(fit.RADII)), ("width", "Width", list(fit.WIDTHS)), ("out_front", "Further out, front", None), ("out_rear", "Further out, rear", None)):
            s = Slide(n, 0 if vals else -120, len(vals)-1 if vals else 200, " cm", .1, None, 0 if vals and k != "width" else 1, vals=[x*200 if "radius" in k else x*100 for x in vals] if vals else None); s.slider.valueChanged.connect(lambda x, k=k: self.wheel(k, x)); v.addWidget(s); self.slide[k] = s; self.sl[k] = (s.slider, s.box, vals)
        v.addWidget(button("Fit to the body again", self.refit, tip_="Measures the model's own wheels and the wheel arches.")); self.gaps = label("", "dim"); v.addWidget(self.gaps); self.own_wheels = QCheckBox("Show the file's own wheels to compare"); self.own_wheels.toggled.connect(lambda on: self.view.show_model_wheels(on)); v.addWidget(self.own_wheels)
        v.addSpacing(6); self.first = [label("First rims", "h2"), label("The car comes with these. You can change them in the mod shop.", "dim")]; [v.addWidget(w) for w in self.first]; self.rims = QListWidget(); self.rims.setObjectName("box"); self.rims.setViewMode(QListWidget.IconMode); self.rims.setResizeMode(QListWidget.Adjust); self.rims.setMovement(QListWidget.Static); self.rims.setUniformItemSizes(True); self.rims.setIconSize(QSize(84, 97)); self.rims.setGridSize(QSize(108, 116)); self.rims.setFixedHeight(364); self.rims.setVerticalScrollMode(QListWidget.ScrollPerPixel); self.rims.itemClicked.connect(self.rim); v.addWidget(self.rims)
    def fill_rims(self):
        """the 127 pictures come one after the other, beside the window"""
        files = sorted((HERE/"rims").glob("*.jpg")); none = QListWidgetItem("As the\nGTA 6 car"); none.setData(Qt.UserRole, ""); none.setTextAlignment(Qt.AlignCenter); none.setSizeHint(QSize(104, 112)); self.rims.addItem(none)
        for n, f in enumerate(files): i = QListWidgetItem(); i.setData(Qt.UserRole, f.stem); i.setSizeHint(QSize(104, 112)); i.setToolTip(f"Rim {n+1}"); self.rims.addItem(i)
        def work(task): [task.half((n+1, QImage(str(f)).scaled(168, 194, Qt.KeepAspectRatio, Qt.SmoothTransformation))) for n, f in enumerate(files)]
        self.rim_job = Task(work, lambda _: None, lambda x: self.rims.item(x[0]).setIcon(same_icon(QPixmap.fromImage(x[1])))); self.show_rim()
    def show_rim(self):
        for i in range(self.rims.count()):
            if self.doc and self.rims.item(i).data(Qt.UserRole) == (self.doc.get("rims") or ""): self.rims.setCurrentRow(i); self.rims.scrollToItem(self.rims.item(i), QListWidget.PositionAtCenter)
    def rim(self, i): self.put("rims", i.data(Qt.UserRole))
    # the model's own rims: steps.cut_rims takes them out of the car file, in a program of its own; the window only asks and shows
    def rims_look(self, again=False):
        """looks for the rims of this car file, beside the window, unless that is done"""
        if not steps.OWN_RIMS or not self.doc or self.hand() or self.job or not (self.car/"vehicle.glb").is_file(): return
        got = steps.rims_of(self.car, self.doc)
        if got and not (again and got["why"] == "slow") or self.rim_busy == self.car: return
        car, doc = self.car, json.loads(json.dumps(self.doc)); self.rim_busy = car
        def done(got):
            if self.rim_busy == car: self.rim_busy = None
            if car != self.car or not self.doc: return
            want, self.rim_want = self.rim_want == car, None
            if want and got and got["ok"]: self.doc["own_rims"] = True; self.touched("own-rims"); self.plan()
            elif want: self.hint(steps.RIM_SAY[(got or {}).get("why") or "broken"])
            self.rims_line(); self.wheels()
        self.rim_task = Task(lambda _: steps.cut_rims(car, doc, again), done); self.rims_line()
    def rims_from(self, model):
        if self.quiet or not self.doc: return
        got = steps.rims_of(self.car, self.doc); self.rim_want = None
        if model and not (got and got["ok"]):                   # not looked at yet, or it took too long last time: the choice counts when they are there
            if self.job: self.hint("Wait until this step is done.")
            else: self.rim_want = self.car; self.rims_look(True)
        elif bool(self.doc.get("own_rims")) != model: self.doc["own_rims"] = model; self.touched("own-rims"); self.wheels(); self.plan()
        self.rims_line()
    def rims_line(self):
        """which rims the car has, and why it can't have its own"""
        if not self.doc or self.limited(): return
        got = steps.rims_of(self.car, self.doc); busy = self.rim_busy == self.car; own = steps.own_rims(self.car, self.doc) or busy and (bool(self.doc.get("own_rims")) or self.rim_want == self.car); a, b = self.rim_from
        a.setChecked(bool(own)); b.setChecked(not own); a.setEnabled(bool(busy or not got or got["ok"] or got["why"] == "slow"))
        self.rim_say.setText("Taking the rims out of the car file…" if busy else "The car comes with the rims of its model. You can still choose a rim of the game in the mod shop." if own else steps.RIM_SAY[got["why"]] if got and not got["ok"] else "The car comes with a rim of the game.")
        [w.setVisible(not own) for w in (*self.first, self.rims)]
    def rims_shown(self):
        """the car's own rims for the 3D view: (the shapes, how large they are) or (None, None)"""
        if self.limited() or not self.doc or not steps.own_rims(self.car, self.doc): return None, None
        js, s = steps.rims_of(self.car, self.doc), self.doc["measured"]["scale"]; key = (str(self.car), js["of"])
        try:
            if self.rim_shape[0] != key:
                import numpy as np
                with np.load((Path(steps.rim_folder(self.car)) if hasattr(steps, "rim_folder") else self.car/"ownrims")/"rims.npz", allow_pickle=False) as z: self.rim_shape = key, dict(key=key, materials=[m["glb_material"] for m in js["materials"]], parts={k: tuple(z[f"{k}_near_{n}"] for n in ("points", "normals", "uvs", "triangles", "material")) for k in ("lf", "rf", "lr", "rr")})
            f = steps.rim_sizes(self.car, self.doc, js); return self.rim_shape[1], {k: (f[k]["axial"]/s, f[k]["radial"]/s, f[k]["shift"]/s, f[k]["opening"]/f[k]["tire"][0]) for k in ("front", "rear")}
        except (OSError, ValueError, KeyError): traceback.print_exc(); return None, None

    def page_liveries(self, v):
        v.addWidget(label("Put your own pictures on the car. See-through parts of a PNG stay see-through. You can also drop a picture on this window.", "dim")); self.addrow, a = inner(); a.addLayout(row(button("Add a livery", self.livery_add), button("Add a brand logo", lambda: self.livery_add(True)))); v.addWidget(self.addrow); self.llist = QListWidget(); self.llist.setObjectName("box"); self.llist.setIconSize(QSize(56, 34)); self.llist.setFixedHeight(132); self.llist.setVerticalScrollMode(QListWidget.ScrollPerPixel); self.llist.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff); self.llist.currentRowChanged.connect(self.livery_row); v.addWidget(self.llist); self.lnone = label("No picture yet.", "dim"); v.addWidget(self.lnone); self.lcur = button("", lambda: self.open_page(self.tool_page("curated")), "flat"); self.lcur.hide(); v.addWidget(self.lcur)
        self.lbox, b = inner(9); v.addWidget(self.lbox); b.addWidget(button("Choose color areas…", self.livery_areas, "", "Main color, outline and alternates: which parts of the picture you can recolor in the mod shop.")); self.lareas = label("", "dim"); b.addWidget(self.lareas); b.addWidget(label("Name in the mod shop", "h2")); self.lname = QLineEdit(); self.lname.setMaxLength(40); self.lname.setToolTip("Pictures with the same name belong together. Each name is one choice in the shop, next to \"No Livery\" or \"No Logo\"."); self.lname.textEdited.connect(lambda t: self.livery_set("design", t.strip())); b.addWidget(self.lname); b.addWidget(label("Where it is", "h2")); self.lside = QComboBox(); self.lside.addItems([n for _, n in SIDES]); self.lside.currentIndexChanged.connect(lambda i: self.livery_set("side", SIDES[i][0])); b.addWidget(self.lside)
        self.lboth = QCheckBox("Also on the other side"); self.lboth.setToolTip("The same picture at the same place on both sides. Writing stays readable."); self.lboth.toggled.connect(lambda on: self.livery_set("both", on)); b.addWidget(self.lboth); self.lglass = QCheckBox("Also over door windows and trims"); self.lglass.toggled.connect(lambda on: self.livery_set("on", "doors" if on else "paint")); b.addWidget(self.lglass); self.lflip = QCheckBox("Mirror the picture"); self.lflip.toggled.connect(lambda on: self.livery_set("flip", on)); b.addWidget(self.lflip); self.lsl = {}
        for k, n, lo, hi, u, start in (("width", "Size", 5, 600, " cm", None), ("rotate", "Turn", -180, 180, "°", 0), ("x", "Forward, back", -350, 350, " cm", None), ("y", "Height above the ground", -20, 260, " cm", None)): s = Slide(n, lo, hi, u, 1, start, 1); s.slider.valueChanged.connect(lambda x, k=k: self.livery_number(k, x)); s.exact.connect(lambda x, k=k: self.livery_number(k, x)); b.addWidget(s); self.lsl[k] = s
        self.lw, self.lr = self.lsl["width"].slider, self.lsl["rotate"].slider; b.addWidget(label("Drag the picture on the car to move it, its corners to resize it. Arrow keys move it by 1 cm, with Shift by 5.", "small")); self.lsnap = QCheckBox("Hold at door edges, wheels and the middle"); self.lsnap.setChecked(memory().get("snap", True)); self.lsnap.setToolTip("Keep Ctrl pressed to move it freely."); self.lsnap.toggled.connect(lambda on: (remember("snap", on), self.snaps())); b.addWidget(self.lsnap)
        self.lcopy = button("Mirrored copy on the other side", self.livery_mirror, tip_="Makes a second picture that looks to the other side. You can move it by itself."); b.addWidget(self.lcopy); b.addLayout(row(button("Lay it on top", lambda: self.livery_order(True), tip_="Over the other pictures."), button("Lay it below", lambda: self.livery_order(False), tip_="Under the other pictures."))); self.lbadge = button("Remove the car's own badge here", self.badge_drop, tip_="Takes away the emblem that sits under your logo."); b.addWidget(self.lbadge); b.addWidget(button("Remove this picture", self.livery_drop, key="Delete"))

    # ---- bottom: progress and the big button ----
    def bar(self):
        w = self.bottom = QFrame(); w.setObjectName("bar"); h = QHBoxLayout(w); h.setContentsMargins(16, 9, 16, 9); h.setSpacing(12); q, v = inner(5); self.status = label("Ready.", "dim", True); self.busy = QProgressBar(); self.busy.setTextVisible(False); self.busy.setFixedHeight(6); self.busy.hide(); v.addStretch(); v.addWidget(self.status); v.addWidget(self.busy); v.addStretch(); self.cancel_button = button("Stop", self.cancel, tip_="Stops this step. Nothing of it goes into the game."); self.cancel_button.hide()
        self.out_button = button("Take out of the game", self.take_out, tip_="Its files stay here, so you can put it back."); self.main = button("Build and put into the game", self.install, "main"); self.fits = runnerbox.StateLine(lambda: self.set_up()); h.addWidget(q, 1); h.addWidget(self.cancel_button); h.addWidget(self.fits); h.addWidget(self.out_button); h.addWidget(self.main); return w
    def hint(self, text):
        if not self.job: self.status.setText(text)

    def start(self, work, done, kind="step", undone=None, safe=""):
        """work(say) in the background, then done(result). undone() after a stop or a failure. safe: said with a failure that came before anything went into the game"""
        if self.job: return self.trouble("One step is still running. Wait until it is done.")
        self.job = Job(work, kind); self.card.hide(); self.busy.setRange(0, 0); self.busy.show(); self.cancel_button.setText("Stop"); self.cancel_button.setEnabled(True); self.cancel_button.show(); self.lock(True); self.job.say.connect(lambda t: self.tick()); self.clock.start(); self.status.setText("One moment…")
        def end(call, *a):
            j = self.job; self.job = None; self.clock.stop(); self.busy.hide(); self.cancel_button.hide(); self.setWindowTitle(TITLE); self.lock(False); j.wait(); call(*a); self.fits.refresh()
            if self.closing: self.close()
        def bad(call, *a): undone() if undone else None; call(*a)
        self.job.done.connect(lambda r: end(done, r)); self.job.failed.connect(lambda t, more, j=self.job: end(bad, self.trouble, t, more, *([safe] if safe and not j.held else []))); self.job.stopped.connect(lambda: end(bad, self.hint, "Stopped. Nothing was changed in the game.")); self.job.start()
    def tick(self):
        """how far the running step is"""
        j = self.job
        if not j: return
        if j.stop: self.status.setText("Stopping…"); progress.end_children(); return
        share, text, left = j.meter.now(); self.cancel_button.setEnabled(not j.held); self.cancel_button.setToolTip("Now it goes into the game. This can't be stopped any more." if j.held else "Stops this step. Nothing of it goes into the game.")
        if share is None: self.busy.setRange(0, 0)
        else: self.busy.setRange(0, 1000); self.busy.setValue(round(share*1000)); self.setWindowTitle(f"{round(share*100)} % · {TITLE}")
        self.status.setText((f"{round(share*100)} % · " if share is not None else "")+(text or "One moment")+(f", {progress.spoken(left)} left" if left is not None else "…")); self.build_progress()
    def cancel(self):
        if self.job and self.job.cancel(): self.cancel_button.setEnabled(False); self.status.setText("Stopping…")
    def lock(self, on):
        for w in (self.right, self.main, self.out_button, self.list, self.add_button, self.undo_button, self.redo_button, self.room_button, self.lmb_button, self.removed_button, self.update_button): w.setEnabled(not on)
        self.garage.lock(on)
        if not on: self.buttons()
        self.build_progress()
    def trouble(self, text, more="", safe=""):
        self.status.setText("Stopped."); w = Trouble(self, text, more, safe); w.exec()
        if w.tell: reportwin.bug(self, text, more)
    def question(self, text, yes, no="Cancel"):
        """True = the user pressed the button that is called `yes`.
        Escape and the close button of the question are always the choice that loses nothing: `no`, or `yes` when it is `no` that throws something away ("Replace …")"""
        w = QMessageBox(QMessageBox.NoIcon, APP, text, QMessageBox.Yes | QMessageBox.No, self); w.button(QMessageBox.Yes).setText(yes); w.button(QMessageBox.No).setText(no); w.button(QMessageBox.Yes).setObjectName("main"); w.setDefaultButton(QMessageBox.Yes); w.setEscapeButton(QMessageBox.Yes if no.startswith("Replace") else QMessageBox.No); return w.exec() == QMessageBox.Yes
    def buttons(self):
        now = self.now(); self.out_button.setEnabled(bool(now and now[3])); back = bool(now and not now[2] and not now[3]); self.main.setEnabled(bool(self.doc) or back); self.right.setEnabled(bool(self.doc) and not self.job); self.main.setText("Put back into the game" if back else "Build again and update" if self.doc and now and now[3] else "Build and put into the game"); self.undo_buttons(); [b.setEnabled(bool(now)) for b in (*self.vb.values(), self.before_button, self.night_button, self.color_button, self.wire_button, self.open_slider[0], self.steer_slider[0])]; self.plan()
    def undo_buttons(self):
        for b, by, does, key, none in ((self.undo_button, -1, "Takes back", "Ctrl+Z", "Nothing to take back yet. Every change you make to this car can be taken back here."), (self.redo_button, 1, "Does again", "Ctrl+Y or Ctrl+Shift+Z", "Nothing to do again. After Undo, this brings the change back.")):
            what = (self.hider.does(by) if hasattr(self, "hider") else "") or self.history.next_change(by, kinds.NAMES) if self.doc else ""; b.setEnabled(bool(what) and not self.job); b.setToolTip(tip(f"{does}: {what}." if what else none, key))

    # ---- one car ----
    def file3d(self, own):
        """the 3D file that the view shows"""
        if hasattr(steps, "car_file") and self.doc: return Path(steps.car_file(self.car, self.doc))
        return self.car/"vehicle.glb" if own else steps.own_body(self.car)
    def show_car(self, now):
        self.leave_tool(); self.rest_view(); self.stale = set(self.tool_at); self.saved_at = ""; self.dirty = False
        self.welcome = ""; self.car = self.doc = self.own_logos = self.body = None; self.sel = None; self.liveries = []; self.history.clear(); (self.hider.new_car(), self.crashbar.new_car(), self.lampbar.close_()) if hasattr(self, "crashbar") else None; self.view.set_liveries([], "."); self.view.set_scene(None); self.before_button.setChecked(False); self.view.set_before(False); self.empty.setVisible(not now); self.orlist.setVisible(self.list.count() > 0); self.card.hide(); self.info.hide(); self.viewbar.setVisible(bool(now)); self.wire_button.setChecked(False); self.view.set_wireframe(False) if hasattr(self.view, "set_wireframe") else None
        if now:
            d, model, own, inside = now; self.car = Path(d); self.doc = steps.load(self.car/"launcher.json") if own else None; trackhawk = model.startswith("rcb_trackhawk")
            if not own:
                if hasattr(steps, "hand_open"):
                    try: self.doc = steps.hand_open(self.car, model)
                    except Exception: page_failed("hand_open")
                    self.body = self.doc or steps.hand_doc(self.car, model)
                else: self.body = steps.hand_doc(self.car, model); self.doc = self.body if inside and not trackhawk else None
            self.hint("Reading the car…" if self.doc else "This car has its own liveries and logos in the mod shop. To put your own pictures on it, add its file once more with \"Add a car file\"." if trackhawk and inside else "This car is not in the game. Put it back to change it."); f = self.file3d(own)
            if self.doc: self.liveries = steps.load(self.car/"liveries.json", [])
            if f.is_file(): self.view.load_async(f, bool(self.liveries))
            elif self.doc: self.hint("The 3D file of this car is gone. Add its car file once more.")
            if not self.doc: self.info.setText(self.status.text()); self.info.show(); self.hint("")
            if self.doc: self.fill(); self.history.start()
        for i in range(self.pages.count()):
            ok, why = self.page_open(i) if now else (False, ""); m = self.tabs.button(i); m.setEnabled(ok); m.setToolTip(why or (f"Key: Ctrl+{i+1}" if i < 5 else "")); m.set_more("") if i in (P_TESTS, P_BUILD) else None
        self.pick.new_car(); self.car_notes(); self.livery_list(); self.changes_list(); self.go(P_LIVERIES if self.limited() else P_CAR); self.buttons(); self.right.setVisible(bool(self.doc)); self.right.setEnabled(bool(self.doc) and not self.job)
        if not now and self.mode == "car": self.set_mode("home")
        self.crumbs(); QTimer.singleShot(0, self.place)
    def hand(self): return bool(self.doc and self.doc.get("hand"))   # a ready-made car

    @staticmethod
    def when(t):
        """a day and a time as people write them"""
        try: d = datetime.datetime.fromisoformat(t); return f"{d.day} {d:%B %Y}, {d:%H:%M}"
        except (TypeError, ValueError): return "not yet"
    def fill(self):
        """the controls show what the car has"""
        d = self.doc
        if not d: return
        self.quiet = True; hand = self.hand()
        for e, k in ((self.maker, "maker"), (self.name, "name"), (self.year, "year")): e.setText(d[k]) if e.text().strip() != d[k] else None; e.setEnabled(True)
        h = d.get("host")
        if hand and not h: now = self.now(); at = now and now[3] and gamecars.car(gamecars.host_of(self.car, now[1], None)); h = gamecars.host(at) if at else None
        self.host.setText(f"A variant of the {gamecars.name_of(h)}." if h else "Not chosen yet." if not hand else "Not in the game at the moment."); self.host.setObjectName("dim" if h else "warn"); self.host.style().polish(self.host); self.host_button.setText("Choose another car" if h else "Choose the GTA 6 car"); self.host_list.setVisible(bool(h)); self.about.setText("" if hand and not d.get("built") else f"Last built: {self.when(d.get('built'))}"); self.facts.setText((f"A variant of the {gamecars.name_of(h)}." if h else "No GTA 6 car is chosen yet.")+(f" {d['year']}." if d.get("year") else ""))
        [x.setVisible(not self.limited()) for x in (self.bodyhead, self.bodyl, self.body_button, self.todo, self.stepbox)]; [x.setVisible(not hand) for x in self.others]
        if not self.limited():
            try: first = fit.propose(d["measured"])
            except (KeyError, TypeError, ValueError): first = d["fit"]
            for k, (s, _, vals) in self.sl.items(): f = lambda x: vals.index(fit.near(vals, x)) if vals else round(x*1000); self.slide[k].set_start(f(first[k])); s.setValue(f(d["fit"][k])); self.slide[k]._slid(s.value())
            self.show_rim(); self.rims_line(); self.body_line()
        self.quiet = False

    def scene_ready(self, scene):
        if not self.view.scene or not self.car: return
        self.hider.again(); self.set_night(True) if self.night_button.isChecked() else None
        if self.limited(): self.inner_sides(); self.wheels(); self.draw(); car = self.car; QTimer.singleShot(1200, lambda: self.find_logos() if car == self.car else None); self.snaps(); self.hint("This ready-made car can get your own liveries and logos.")
        elif self.doc:
            self.leave_out(); self.pick.opt.look(); self.roles(); self.wheels(); self.rims_look() if self.doc.get("own_rims") else None; self.draw(); self.hint(self.welcome or "Ready."); self.welcome = ""; self.go(self.pages.currentIndex()) if self.mode == "car" else None; car = self.car; QTimer.singleShot(1500, lambda: self.pick.search_when_new() if car == self.car else None)
            if self.hand(): self.inner_sides(); QTimer.singleShot(1200, lambda: self.find_logos() if car == self.car else None)
        elif self.body: self.inner_sides(); self.wheels()
        self.view_is("three"); QTimer.singleShot(400, self.thumb)
    def inner_sides(self):
        for i, m in enumerate(self.view.scene.materials):   # finished bodies have dark inner skins (closeholes.py) that the game shows only from the inside
            if "inner side" in m.name: self.view.set_role(i, "hidden")
    def thumb(self):
        """the small picture of the list, when the car looks different now"""
        if not self.car or not self.view.scene or self.job or self.before_button.isChecked(): return
        if self.view.busy() and self.view.isVisible(): return QTimer.singleShot(200, self.thumb)
        f = self.car/"thumb.png"; made = HERE/"thumbs"/f"{self.car.name}.png"
        if made.is_file() and not self.liveries: return
        new = max((x.stat().st_mtime for x in (self.car/"launcher.json", self.car/"liveries.json", made) if x.is_file()), default=0)
        if f.is_file() and f.stat().st_mtime >= new: return
        self.thumb_now()
    def thumb_now(self):
        q = self.view.grab_picture(624, 352, "three"); car = str(self.car); self.set_picture(car, q.scaled(464, 261, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation).copy(0, 0, 312, 176)); self.saving = Task(lambda _: q.save(car+"/thumb.png"), lambda _: None)

    def put(self, k, x):
        if self.quiet or not self.doc: return
        self.doc[k] = x; self.touched("put-"+k); self.plan()
    def touched(self, key=None):
        """something was changed by the user: saved soon, and one step back"""
        if self.doc and not self.hand() and extras.sync(self.doc): self.optional_changed()
        self.dirty = True; self.stale = set(self.tool_at)-{self.entered}; self.timer.start(); self.history.touched(key); self.undo_buttons()
    def store(self):
        self.timer.stop()
        if not self.car or not self.doc or self.job: return
        try:
            if hasattr(steps, "save_doc"):
                if not self.hand() or self.dirty or (self.car/"handcar.json").is_file(): steps.save_doc(self.car, self.doc, self.liveries)
            elif self.hand():
                if self.liveries or (self.car/"liveries.json").is_file(): steps.save(self.car/"liveries.json", self.liveries)
            else: steps.save(self.car/"launcher.json", self.doc); steps.save(self.car/"liveries.json", self.liveries)
        except OSError: self.hint("Your changes could not be saved: the disk is full or the file is in use."); self.saved_at = "Not saved"; self.crumbs(); return False
        if self.dirty: self.saved_at = f"Saved at {datetime.datetime.now():%H:%M}"
        self.row_state()
    def row_state(self):
        """the line of this car in the list"""
        for i in range(self.list.count()):
            x = self.list.item(i); d, _, own, inside = x.data(Qt.UserRole)
            if Path(d) == self.car and self.doc and (own or hasattr(steps, "hand_state")): s, c = self.car_state(); name = self.car_title() if own else x.text().split("\n")[0]; k, self.quiet = self.quiet, True; x.setText(f"{name}\n{s}"); x.setData(Qt.UserRole+1, c); x.setData(Qt.UserRole+2, (self.doc.get("host") or {}).get("hash") or x.data(Qt.UserRole+2)); x.setToolTip(x.text()); self.quiet = k
        self.plan(); self.crumbs()
    def closeEvent(self, e):
        if self.job:
            if self.closing: return e.ignore()
            held = self.job.held; w = QMessageBox(QMessageBox.Question, APP, "The car is going into the game right now. The window closes when it is done." if held else "A step is still running.", QMessageBox.Ok if held else QMessageBox.Yes | QMessageBox.No, self); w.setIcon(QMessageBox.NoIcon); [w.button(b).setText(t) for b, t in ((QMessageBox.Yes, "Stop it and close"), (QMessageBox.No, "Keep it running")) if w.button(b)]; a = w.exec(); e.ignore()
            if self.job and (held or a == QMessageBox.Yes): self.closing = True; self.cancel()
            elif not self.job and (held or a == QMessageBox.Yes): QTimer.singleShot(0, self.close)
            return
        if self.store() is False and not self.question("Your last changes could not be saved: the disk is full, or another program uses the file. Free some space, then close the window.", "Close anyway", "Keep it open"): return e.ignore()
        self.leave_tool()          # a page stops what it has running (sound, a drive)
        remember("window", bytes(self.saveGeometry().toHex()).decode()) if not self.testAttribute(Qt.WA_DontShowOnScreen) else None; e.accept()

    def pick_host(self):
        if not self.doc: return
        if self.hand():
            now = self.now()
            if not now[3]: return self.hint("Put the car back into the game first: then you can move it to another GTA 6 car.")
            at = self.doc.get("host") or gamecars.host(gamecars.car(gamecars.host_of(self.car, now[1], None))); return self.move_car(now, at)
        w = PickCar(self, self.doc.get("host"), self.garage.count())
        if w.exec() and w.value: self.set_host(w.value)
    def set_host(self, host):
        """this car goes into the Variants list of another GTA 6 car"""
        self.doc["host"] = host; self.touched(); self.store(); self.fill(); self.plan(); self.garage.refresh(); self.hint(f"It is in the Variants list of the {gamecars.name_of(host)} now."+(" Build it again to change it in the game." if self.now()[3] else ""))
    def row_of(self, car): return next((self.list.item(i) for i in range(self.list.count()) if Path(self.list.item(i).data(Qt.UserRole)[0]) == Path(car)), None)
    def open_car(self, car):
        """from a Variants list, or the search, to the car itself"""
        self.search.clear(); i = self.row_of(car); self.browse(False)
        if i is not None: self.list.setCurrentItem(i); self.list.scrollToItem(i); self.open_view()
    def move_car(self, now, at):
        """a model goes from one GTA 6 car to another"""
        d, model, own, inside = now; w = PickCar(self, None, self.garage.count(), at["hash"]); w.setWindowTitle("Move to which GTA 6 car?"); w.yes.setText("Move it there")
        if not w.exec() or not w.value: return
        host = w.value
        if own:
            i = self.row_of(d)
            if self.car != Path(d): self.list.setCurrentItem(i)
            if self.doc: self.set_host(host); self.garage.choose(host["hash"], d)
            return
        def done(_): self.refresh(self.car); self.garage.choose(host["hash"], d); self.hint(f"Moved to the {gamecars.name_of(host)}.")
        self.start(lambda say: (self.job.hold(), steps.move_hand(Path(d), model, host, say)), done, "move")
    def choose_out(self):
        """what is in the game, to make room"""
        if self.job: return
        rows = []
        for i in range(self.list.count()):
            x = self.list.item(i); now = x.data(Qt.UserRole); c = gamecars.car(x.data(Qt.UserRole+2))
            if now[3]: rows.append((now, x.text().split("\n")[0], f"Variant of the {c['name']}" if c else "In the game", x.icon()))
        w = TakeOut(self, rows)
        if w.exec() and w.value: self.take_out(w.value)

    # ---- back and forth ----
    @property
    def undo(self): return self.history.past()
    def undo_last(self): self.back_or_forth(-1)
    def redo_last(self): self.back_or_forth(1)
    def back_or_forth(self, by):
        if not self.doc or self.job: return
        hid = self.hider.go(by)
        if hid: self.undo_buttons(); return self.hint(("Undone" if by < 0 else "Done again")+f": {hid}.")
        l = self.livery(); what = self.history.next_change(by, kinds.NAMES); changed = self.history.go(by)
        if not changed: return
        self.dirty = True; self.timer.start(); self.undo_buttons()
        if not self.limited():
            if not self.hand(): extras.sync(self.doc)
            self.fill()
            if self.view.scene: self.leave_out(); self.roles(); self.wheels() if changed & {"fit", "own_rims"} else None; self.pick.restored(changed)
        if "liveries" in changed: self.livery_list(next((i for i, x in enumerate(self.liveries) if l and x["id"] == l["id"]), -1)); self.draw()
        self.changes_list(); self.plan(); name = ""
        self.stale = set(self.tool_at)
        if self.entered is not None: self.fresh(self.entered)
        if "host" in changed or self.browsing(): self.store(); self.garage.refresh(); name = " ".join(x for x in (self.doc.get("maker"), self.doc.get("name")) if x and x != "Car")
        if self.browsing() and "host" in changed and self.doc.get("host"): self.garage.choose(self.doc["host"]["hash"], self.car)
        self.hint(("Undone" if by < 0 else "Done again")+(f" on the {name}" if self.browsing() and name else "")+f": {what}."); self.crumbs()

    def watch_field(self, _, now):
        """a text or number field got the focus"""
        if isinstance(now, (QLineEdit, QAbstractSpinBox)) and now.window() is self: now.installEventFilter(self)
    def field_passes(self, field, e):
        """Ctrl+Z, Ctrl+Y in a field: its own undo first; when it has nothing left, the car's"""
        edit = field.lineEdit() if isinstance(field, QAbstractSpinBox) else field
        redo = e.matches(QKeySequence.Redo) or e.key() == Qt.Key_Z and e.modifiers() == Qt.ControlModifier | Qt.ShiftModifier
        return redo and not edit.isRedoAvailable() or e.matches(QKeySequence.Undo) and not edit.isUndoAvailable()

    # ---- colors ----
    def roles(self):
        """every part looks as the settings say: file, colors, removed parts, engine, roof"""
        v, d = self.view, self.doc
        if not d or not v.scene or self.limited(): return
        v.reset_roles(); self.inner_sides()
        for i in d["paint"]: v.set_role(i, "paint")
        if self.hand() and hasattr(steps, "hand_look"):
            try:
                for i, rgb in steps.hand_look(self.car, d).items(): n = "area:"+"".join(f"{int(c*255):02x}" for c in rgb); v.set_area_color(n[5:], rgb); v.set_role(i, n)
            except Exception: page_failed("hand_look")
        for e in d["edits"]: self.show_edit(e)
        self.pick.hide_gone(); self.own_badge(self.shown())
        if self.has_paint() != self.painted: self.car_notes()      # the note about a missing body color goes, or comes back
    def show_edit(self, e):
        role = {"paint": "paint", "hide": "hidden", "normal": "normal"}.get(e["do"])
        if e["do"] == "area": role = "area:logo-"+e["area"]; self.view.set_area_color(role[5:], AREA_SHOW[e["area"]])
        if not role: role = "area:"+"".join(f"{c:02x}" for c in e["rgb"]); self.view.set_area_color(role[5:], tuple(c/255 for c in e["rgb"]))
        nodes = [n for n, _ in self.view.pieces_of_material(e["mat"])] if e["node"] == "*" else [e["node"]]
        for n in nodes:
            if e.get("tris") is None: self.view.set_role((n, e["mat"]), role)
            else: self.view.set_triangles_role(n, e["mat"], [i for a, b in e["tris"] for i in range(a, b+1)], role)

    def clicked(self, node, mat, point, keys):
        self.view.setFocus()
        if self.job or not self.doc: return
        if self.pages.currentIndex() >= P_TOOLS:
            t = self.tool_at.get(self.pages.currentIndex())
            if t: self.call(t, "clicked", node, mat, point, keys)
            return
        if self.pages.currentIndex() == P_PARTS and not self.limited(): return self.pick.clicked(node, mat, point, keys)
        if self.pages.currentIndex() != P_COLORS: return
        self.sel = (node, mat, point); self.mark()
    def unselect(self):
        self.sel = None
        if hasattr(self, "acts"): self.view.set_selected(); self.what.setText("Nothing chosen."); [b.setEnabled(False) for b in self.acts]
    def delete(self):
        """the Delete key"""
        if self.browsing(): return self.garage.out() if self.garage.slots.hasFocus() else None
        if self.pages.currentIndex() == P_COLORS and self.sel: self.edit("hide")
        elif self.pages.currentIndex() == P_LIVERIES and self.livery(): self.livery_drop()
    def targets(self):
        """what the click means: [(node or *, material, triangles or None)]"""
        node, mat, point = self.sel; k = self.scope.currentIndex()
        if k == 0: i = self.view.island(node, mat, point); return [(node, mat, edits.ranges(i["triangles"]))] if i else [(node, mat, None)]
        if k == 1: return [(node, mat, None)]
        if k == 2: return [("*", mat, None)]
        return [(n, m, None) for n, m in self.view.pieces_of_node(node)]
    def mark(self):
        if not self.sel: return
        node, mat, point = self.sel; k = self.scope.currentIndex(); v = self.view
        if k == 0: v.set_selected((), v.island(node, mat, point))
        else: v.set_selected((v.pieces_of_material(mat) if k == 2 else v.pieces_of_node(node)) if k > 1 else [(node, mat)])
        self.what.setText(self.spoken(node)); [b.setEnabled(True) for b in self.acts]
    def edit(self, do, **more):
        if not self.sel: return
        for e in [dict(node=n, mat=m, tris=t, do=do, **more) for n, m, t in self.targets()]:   # a newer change of the same thing replaces the older one
            self.doc["edits"] = [o for o in self.doc["edits"] if (o["node"], o["mat"], o.get("tris")) != (e["node"], e["mat"], e["tris"]) and not (e["tris"] is None and o["mat"] == e["mat"] and e["node"] in ("*", o["node"]))]+[e]
        self.edited()
    def edited(self): self.roles(); self.unselect(); self.changes_list(); self.touched(); self.pick.lights()
    DID = {"paint": "Body color", "hide": "Removed", "normal": "As in the file", "glow": "Glows", "color": "Own color", "area": "Logo color"}
    def changes_list(self):
        """what was changed on this page, newest first"""
        self.changes.clear(); e = self.doc["edits"] if self.doc and not self.limited() else []
        for i in range(len(e)-1, -1, -1): x = e[i]; what = kinds.NAMES.get(x.get("part")) or ("everything with one material" if x["node"] == "*" else self.spoken(x["node"]))+("" if x.get("tris") is None else " (a piece of it)"); t = QListWidgetItem(f"{self.DID.get(x['do'], x['do'])}: {what}"); t.setData(Qt.UserRole, i); t.setIcon(colors.dot(QColor(*x["rgb"]), 14)) if x["do"] == "color" else None; self.changes.addItem(t)
        self.changes_head.setText(f"Your changes ({len(e)})" if e else "Your changes: none yet"); [w.setVisible(bool(e)) for w in (self.changes, self.change_back, self.change_all, self.hidden)]; self.change_back.setEnabled(False)
    def change_show(self, i):
        e = self.doc["edits"][i.data(Qt.UserRole)]; self.unselect(); self.change_back.setEnabled(True); ids = None if e.get("tris") is None else [k for a, b in e["tris"] for k in range(a, b+1)]; ps = [(n, m) for n, m in (self.view.pieces_of_material(e["mat"]) if e["node"] == "*" else [(e["node"], e["mat"])])]
        self.view.set_selected(ps if ids is None else (), None if ids is None else dict(node=e["node"], material=e["mat"], triangles=ids)); self.view.focus_on([(*p, ids) for p in ps]) if e["node"] != "*" else None
    def change_drop(self):
        i = self.changes.currentItem()
        if i: self.doc["edits"] = [e for k, e in enumerate(self.doc["edits"]) if k != i.data(Qt.UserRole)]; self.edited(); self.hint("Taken back.")
    def as_made(self, what):
        """a ready-made car: back to how it was made (only that part of it)"""
        r = steps.as_made(self.car, self.doc, what)
        if isinstance(r, dict) and r is not self.doc: self.doc.clear(); self.doc.update(r)
        self.fill(); self.roles(); self.wheels(); self.changes_list(); self.touched(); self.pick.restored({"edits", "select", "body", "fit", "own_rims"}); self.hint("This is as the car was made. Undo brings your changes back.")
    def colors_reset(self):
        if self.hand() and hasattr(steps, "as_made"): return self.as_made("colors")
        self.doc["edits"] = []; self.edited(); self.hint("Everything is as in the file. Undo brings your changes back.")
    def parts_reset(self):
        if self.hand() and hasattr(steps, "as_made"): return self.as_made("parts")
        for k in ("select", "body", "engine", "look"): self.doc.pop(k, None)
        if self.pick.opt.rows: extras.change(self.doc, self.pick.opt.rows); self.optional_changed()
        self.pick.forget_looks(); self.touched(); self.pick.close(); self.pick.opt.close(); self.pick.restored({"select", "body", "engine", "look"}); self.pick.lights(); self.pick.apply_tries(); self.hint("Everything on this page is on Auto. Undo brings your choices back.")
    def logo_auto(self):
        """the car's own logo at the front and the back gets the logo colors: its biggest part is the main color, then outline and alternates"""
        s, d, car = self.view.scene, self.doc, self.car
        if not d or not s: return
        plain = dict(d, select={}, body={}); self.hint("Looking for the logos…")
        def work():
            new = []; auto = steps.find_parts(car, plain, partial=True)      # the same search as Auto-select: emblem, lettering and badges
            for side in ("front", "rear"):
                mats = {}
                for x in (auto.get(f"color_logo_{side}") or {}).get("parts", []): mats.setdefault(x["mat"], []).append((x["node"], x.get("tris"), sum(b-a+1 for a, b in x["tris"]) if x.get("tris") else len(s.triangles(x["node"], x["mat"]))))
                for m, k in zip(sorted(mats, key=lambda m: -sum(x[2] for x in mats[m])), [k for k, _ in LOGO_AREAS]): new += [dict(node=n, mat=m, tris=t, do="area", area=k) for n, t, _ in mats[m]]
            return new
        def end(new):
            if car != self.car or not self.doc: return
            if not new: return self.hint("No logo found. Click its parts yourself and choose their colors.")
            self.doc["edits"] = [e for e in self.doc["edits"] if e["do"] != "area"]+new; self.edited(); self.hint(f"Logo parts found: {len(new)}. You can change them by clicking a part.")
        self.cutting.ask(work, end)
    def own_color(self):
        c = colors.ask(self, "Own color")
        if c is not None: self.edit("color", rgb=[c.red(), c.green(), c.blue()], shine=.7)
    def view_hidden(self, on): self.view.show_hidden(on)

    # ---- wheels ----
    def wheels(self, view=None):
        view = view or self.view; d = self.doc or self.body
        if not d: return
        f = d["fit"]; s = d["measured"]["scale"]; at = {}
        for k, (x, y, z) in d["wheels"].items(): at[k] = ((-1 if x < 0 else 1)*fit.HUB["front" if k[1] == "f" else "rear"]/s, y, z)
        at = stancedata.places(d, at, s); rims, sizes = self.rims_shown(); view.set_rims(rims); view.set_wheels(at, f["radius_front"]/s, f["radius_rear"]/s, f["width"]/s, f["out_front"]/s, f["out_rear"]/s, rims=sizes); stancedata.tilt(view, d); self.gapper.start() if view is self.view and self.doc and not self.limited() else None
    def wheel_gaps(self):
        try: g = self.view.gap_report()
        except Exception: g = None
        t = []
        for k, n in (("lf", "Front"), ("lr", "Rear")):
            r = (g or {}).get(k) or {}; a, i = r.get("above"), r.get("inside")
            if a is not None and i is not None: t.append(f"{n} tires: "+(f"{a*100:.1f} cm of space above" if a >= 0 else f"the body covers the top {-a*100:.1f} cm")+(f", {i*100:.1f} cm behind the side of the body." if i >= 0 else f", they stick out {-i*100:.1f} cm at the side."))
        self.gaps.setText("\n".join(t))
    def wheel(self, k, x):
        if self.quiet or not self.doc: return
        f = self.doc["fit"]; f[k] = self.sl[k][2][x] if self.sl[k][2] else x/1000
        if "radius" in k and f["radius_front"] != f["radius_rear"] and not (f["radius_front"] == fit.STOCK_R and f["radius_rear"] in fit.REAR_ONLY):   # the game changes both together, with one exception
            o = "radius_rear" if k == "radius_front" else "radius_front"; f[o] = f[k]; self.quiet = True; self.sl[o][0].setValue(x); self.quiet = False; self.hint("The game sizes front and rear wheels together.")
        self.wheels(); self.touched("wheel-"+k)
    def refit(self):
        if self.hand() and hasattr(steps, "as_made"): return self.as_made("wheels")
        self.doc["fit"] = fit.propose(self.doc["measured"]); self.fill(); self.wheels(); self.touched()

    # ---- liveries ----
    @staticmethod
    def design(l): return l.get("design") or ("Custom Logo" if l.get("kind") == "logo" else "Custom Livery")
    def livery(self): i = self.llist.currentRow(); return self.liveries[i] if 0 <= i < len(self.liveries) else None
    def shown(self):
        """the preview shows one livery and one logo at a time, as the game does: the chosen one, or the first"""
        i = self.llist.currentRow(); now = self.liveries[i] if 0 <= i < len(self.liveries) else None; on = {}
        for l in ([now] if now else [])+self.liveries: on.setdefault(l.get("kind", "livery"), self.design(l))
        return [l for l in self.liveries if self.design(l) == on[l.get("kind", "livery")]]
    def draw(self):
        """the pictures on the car; the car's own logo is hidden where a new one is, as in the game"""
        now = self.shown()
        if not self.view.scene or not self.doc: return
        if self.hand():
            if any(l.get("kind") == "logo" for l in now): self.find_logos()
            ends = {"r" if l["side"] == "rear" or (l["side"] == "top" and l["center"][1] < 0) else "f" for l in now if l.get("kind") == "logo"}
            for e in "fr":
                for k in (self.own_logos or {}).get(e, ()): self.view.set_role(k, "hidden" if e in ends else None)
        if not self.limited(): self.own_badge(now)
        self.view.set_liveries(now, self.car)
    def find_logos(self):
        """where the own logos of a ready-made car are; read beside the window, because its file is big"""
        if self.own_logos is not None or not self.hand(): return
        import pieces
        car = self.car; self.own_logos = {}
        def work(_):
            f = steps.own_body(car); g, b = pieces.read_glb(f); names = {}; [names.setdefault(x["mesh"], []).append(x.get("name", "")) for x in g["nodes"] if "mesh" in x]
            return {**{e: {(n, g["meshes"][i]["primitives"][k]["material"]) for i, k in pieces.badge(g, b, e)[0] for n in names.get(i, [])} for e in "fr"}, "at": {e: (pieces.place(f, e), pieces.spot(f, e)) for e in "fr"}}
        def end(r):
            if r and car == self.car: self.own_logos = r; self.draw() if self.liveries else None
        self.logo_job = Task(work, end)
    def own_badge(self, now):
        """on the page Liveries: the logo the player gave logo colors is hidden where a new one is. On the other pages it stays, to be clicked"""
        ends = {"r" if l["side"] == "rear" or (l["side"] == "top" and l["center"][1] < 0) else "f" for l in now if l.get("kind") == "logo"} if self.pages.currentIndex() == P_LIVERIES else set()
        for e in self.doc["edits"]:
            if e["do"] != "area" or e.get("tris") is None or e["node"] == "*": continue
            front = self.view.scene.triangles(e["node"], e["mat"])[e["tris"][0][0]][:, 2].mean() < 0
            self.view.set_triangles_role(e["node"], e["mat"], [i for a, b in e["tris"] for i in range(a, b+1)], "hidden" if "rf"[bool(front)] in ends else "area:logo-"+e["area"])
    def livery_title(self, l): return ("Logo: " if l.get("kind") == "logo" else "Livery: ")+self.design(l)
    def livery_list(self, at=-1):
        self.quiet = True; self.llist.clear()
        for l in self.liveries: i = QListWidgetItem(self.livery_title(l)+f"\n{dict(SIDES).get(l['side'], '')}{' and right' if l.get('both') and l['side'] == 'left' else ' and left' if l.get('both') else ''}"); i.setIcon(self.small(l)); i.setSizeHint(QSize(100, 48)); self.llist.addItem(i); i.setHidden(bool(l.get("cur")))          # a curated design is many layers: it has its own page
        at = -1 if 0 <= at < len(self.liveries) and self.liveries[at].get("cur") else at; made = len({l["cur"] for l in self.liveries if l.get("cur") and not l["cur"].startswith("0000")}); self.lcur.setText(f"{made} curated liver{'y' if made == 1 else 'ies'}: open Curated Liveries"); self.lcur.setVisible(bool(made) and self.tool_page("curated") is not None)
        self.llist.setCurrentRow(at); self.quiet = False; n = sum(not l.get("cur") for l in self.liveries); self.llist.setFixedHeight(min(n, 3)*50+12); none = self.no_pictures(); self.addrow.setVisible(not none); self.lnone.setText(NO_PICTURES if none else "No picture yet."); self.llist.setVisible(bool(n)); self.lnone.setVisible(none or not n and not made); self.livery_row(at)
    def tool_page(self, id_):
        """the number of a page of its own, or None when it did not load"""
        return next((P_TOOLS+k for k, c in enumerate(self.classes) if c.ID == id_), None)
    def small(self, l):
        """a small picture for the list"""
        f = self.car/l["image"]; k = (str(f), f.stat().st_mtime_ns if f.is_file() else 0); keep = self.__dict__.setdefault("smalls", {})
        if k not in keep:
            p = QPixmap(112, 68); p.fill(QColor("#4d4d4d")); q = QImage(str(f))
            if not q.isNull(): from PySide6.QtGui import QPainter; q = q.scaled(104, 60, Qt.KeepAspectRatio, Qt.SmoothTransformation); t = QPainter(p); t.drawImage((112-q.width())//2, (68-q.height())//2, q); t.end()
            keep[k] = QIcon(p); keep[k].addPixmap(p, QIcon.Selected)
        return keep[k]
    def livery_row(self, i):
        if self.quiet: return
        l = self.liveries[i] if 0 <= i < len(self.liveries) else None; self.lbox.setVisible(bool(l))
        if not l: self.view.set_active_livery(None); return
        self.area_text(l); self.lbadge.setVisible(l.get("kind") == "logo" and not self.limited()); self.quiet = True; self.lname.setText(self.design(l)); self.lside.setCurrentIndex([k for k, _ in SIDES].index(l["side"])); side = l["side"] in ("left", "right"); self.lboth.setChecked(l.get("both", False)); self.lboth.setVisible(side); self.lcopy.setVisible(side); self.lglass.setChecked(l.get("on") != "paint"); self.lflip.setChecked(l.get("flip", False)); self.quiet = False; self.livery_numbers(l)
        if self.pages.currentIndex() != P_LIVERIES: return
        if self.view.scene and self.view.flat_side() != l["side"]: self.view.look_flat(l["side"]); self.view_is("")
        self.draw(); self.view.set_active_livery(l["id"])
    def ground(self): return self.view._ground() if self.view.scene else 0.
    def livery_numbers(self, l):
        """the fields show the place, size and angle"""
        along = l["side"] in ("left", "right"); s = self.lsl; s["x"].name.setText("Forward, back" if along else "Left, right"); s["y"].name.setText("Forward, back" if l["side"] == "top" else "Height above the ground"); s["y"].box.setRange(-350, 350) if l["side"] == "top" else s["y"].box.setRange(-20, 260); s["y"].slider.setRange(*((-350, 350) if l["side"] == "top" else (-20, 260))); c = l["center"]
        for k, x in (("width", l["width"]*100), ("rotate", l["rotate"]), ("x", c[0]*100*(-1 if l["side"] == "left" else 1)), ("y", (c[1]-(0 if l["side"] == "top" else self.ground()))*100)): s[k].show_exact(round(x, 1))
    def livery_number(self, k, x):
        l = self.livery()
        if self.quiet or not l: return
        if k == "width": l["width"] = round(x/100, 4)
        elif k == "rotate": l["rotate"] = float(x)
        elif k == "x": l["center"] = [round(x/100*(-1 if l["side"] == "left" else 1), 4), l["center"][1]]
        else: l["center"] = [l["center"][0], round(x/100+(0 if l["side"] == "top" else self.ground()), 4)]
        self.draw(); self.touched("livery-"+k)
    def livery_pick(self, id_): self.llist.setCurrentRow(next((i for i, l in enumerate(self.liveries) if l["id"] == id_ and not l.get("cur")), -1))
    def area_text(self, l):
        names = []
        if l.get("areas") and (self.car/l["areas"]).is_file(): g = areas.groups(self.car/l["areas"]); names = [areas.AREAS[n].lower() for n in areas.ORDER[1:]+(areas.OUT,) if n in g]
        self.lareas.setText("You can recolor: "+", ".join(n for n in names if n != "leave out")+"." if [n for n in names if n != "leave out"] else "Keeps its own colors in the mod shop.")
    def livery_areas(self):
        l = self.livery()
        if not l: return
        if not (self.car/l["image"]).is_file(): return self.trouble("The picture file is not there any more. Remove this picture and add it again.")
        f = f"livery/{l['id']}_areas.png"; w = AreaWindow(self, self.car/l["image"], self.car/f if l.get("areas") else None, l.get("kind") == "logo")
        if not w.exec() or not w.work: return
        if ((w.work.number > 0) & w.work.on).any(): w.work.save(self.car/f); l["areas"] = f
        else: l.pop("areas", None)
        self.area_text(l); self.touched()
    def no_pictures(self): return bool(self.doc) and self.doc.get("pictures") is False      # the Trackhawks: a build does not take added pictures
    def livery_add(self, logo=False):
        if self.no_pictures(): return self.hint(NO_PICTURES)
        f, _ = QFileDialog.getOpenFileName(self, "Choose a picture", memory().get("pictures", ""), "Pictures (*.png *.jpg *.jpeg *.webp *.bmp)")
        if f: remember("pictures", str(Path(f).parent)); self.livery_take(f, logo)
    def middle_of(self, side):
        """where a new picture starts"""
        c = [sum(p[i] for p in self.doc["wheels"].values())/4 for i in range(3)]; return {"left": [c[2], c[1]+.45], "right": [-c[2], c[1]+.45], "top": [0, 1.2], "front": [0, c[1]+.4], "rear": [0, c[1]+.5]}[side]
    def livery_take(self, f, logo=False):
        if self.no_pictures(): return self.hint(NO_PICTURES)
        q = QImage(f)
        if q.isNull(): return self.trouble("This picture can't be opened. Save it as a PNG file and try again.")
        if max(q.width(), q.height()) > 4096: q = q.scaled(4096, 4096, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        n = uuid.uuid4().hex[:6]; (self.car/"livery").mkdir(exist_ok=True); rel = f"livery/{n}_{steps.slug(Path(f).stem)}.png"; q.save(str(self.car/rel), "PNG", 80); s = self.view.flat_side() or "left"; s = s if not logo or s == "rear" else "front"
        self.liveries.append(dict(id=n, image=rel, side=s, center=self.middle_of(s), width=.12 if logo else 1.2, rotate=0, both=s in ("left", "right"), on="paint" if logo else "doors", color=None, flip=False, kind="logo" if logo else "livery", design=(Path(f).stem.replace("_", " ").replace("-", " ").strip().title() or "Custom")[:40])); note = self.on_badge(self.liveries[-1]); self.draw(); self.livery_list(len(self.liveries)-1); self.touched(); self.livery_areas()
        if logo and self.hand(): self.hint("Put the logo in its place. In the mod shop you choose between it and the car's own logo.")
        elif logo: self.hint((note+" " if note else "")+"Put the logo in its place, then press \"Remove the car's own badge here\".")
        else: self.hint("Drag the picture to its place on the car.")
    def on_badge(self, l):
        """a new logo starts where the car's own one is, or else just below the edge of the hood or trunk"""
        if l.get("kind") != "logo" or l["side"] not in ("front", "rear"): return
        import pieces
        end = l["side"][0]; known = (self.own_logos or {}).get("at"); q = (known[end][0] if known else pieces.place(steps.own_body(self.car), end)) if self.hand() else None
        if not self.hand() and self.view.scene:
            import badge
            b = badge.find(self.view.scene, l["side"], self.doc["exclude"])
            if b: l["center"] = [b[0], b[1]]; l["width"] = round(min(max(b[2]*1.15, .08), .4), 3); return None if b[3] >= .6 else "This may not be the car's own badge: the place is a guess."
        if q: l["center"] = [-q[0] if end == "f" else q[0], q[1]]; l["width"] = round(min(max(q[2]*1.2, .08), .4), 3); return
        y = known[end][1] if known else pieces.spot(steps.own_body(self.car) if self.hand() else self.car/"vehicle.glb", end)
        if y is not None: l["center"] = [0, min(y, l["center"][1]+.3)]
        if not self.hand(): return "No badge found on this car: the place is a guess."
    def livery_set(self, k, x):
        l = self.livery()
        if self.quiet or not l: return
        l[k] = x
        if k == "side": l["both"] = l.get("both", False) and x in ("left", "right"); l["center"] = self.middle_of(x); note = self.on_badge(l); note and self.hint(note)
        self.draw(); self.touched("livery-"+k if k == "design" else None); i = self.llist.currentRow()
        if k == "side": self.livery_row(i)
        self.llist.item(i).setText(self.livery_title(l)+f"\n{dict(SIDES)[l['side']]}{' and right' if l.get('both') and l['side'] == 'left' else ' and left' if l.get('both') else ''}")
    def livery_moved(self, id_, center, width, rotate):
        for l in self.liveries:
            if l["id"] == id_: l.update(center=[float(center[0]), float(center[1])], width=float(width), rotate=float(rotate)); self.livery_numbers(l)
    def livery_mirror(self):
        """a second picture on the other side that looks the other way"""
        l = self.livery()
        if not l: return
        n = dict(json.loads(json.dumps(l)), id=uuid.uuid4().hex[:6], side="right" if l["side"] == "left" else "left", center=[-l["center"][0], l["center"][1]], rotate=-float(l["rotate"]), flip=not l.get("flip", False), both=False); l["both"] = False
        if l.get("areas") and (self.car/l["areas"]).is_file(): n["areas"] = f"livery/{n['id']}_areas.png"; shutil.copyfile(self.car/l["areas"], self.car/n["areas"])
        self.liveries.append(n); self.draw(); self.livery_list(len(self.liveries)-1); self.touched(); self.hint("The copy looks to the other side. You can move it by itself.")
    def livery_order(self, up):
        l = self.livery()
        if l: self.liveries.remove(l); self.liveries.insert(len(self.liveries) if up else 0, l); self.draw(); self.livery_list(self.liveries.index(l)); self.touched()
    def parts_known(self): self.snaps(); self.body_line()
    def snaps(self):
        """where a dragged picture holds: edges of the doors, wheels, middle of the car"""
        s = self.view.scene
        if not s or not self.doc: return
        doors = [[(p["node"], p["mat"], None if p.get("tris") is None else [i for a, b in p["tris"] for i in range(a, b+1)]) for p in self.pick.parts(r)] for r in ("door_left", "door_left_rear", "door_right", "door_right_rear")] if not self.limited() else [[(p.node, p.material, None) for p in s.pieces if p.node.lower().startswith(n)] for n in ("door_dside_f", "door_dside_r", "door_pside_f", "door_pside_r")]; u, v = {"left": [], "right": []}, []
        for i, d in enumerate(doors):
            t = s.numbers(d)
            if len(t): p = s.pos[s.tri[t].reshape(-1)]; a, b = (float(x) for x in (p[:, 2].min(), p[:, 2].max())); u["left" if i < 2 else "right"] += [a, b, (a+b)/2] if i < 2 else [-a, -b, -(a+b)/2]; v.append(float(p[:, 1].min()))
        w = list(self.doc["wheels"].values()); z = [p[2] for p in w]; u["left"] += z+[sum(z)/len(z)]; u["right"] += [-x for x in z]+[-sum(z)/len(z)]; v += [w[0][1]]
        self.view.set_snaps({"left": (u["left"], v), "right": (u["right"], v), "top": ([0.], [-x for x in z]), "front": ([0.], []), "rear": ([0.], [])}, self.lsnap.isChecked())
    def badge_drop(self):
        """the car's own emblem under the chosen logo gets a Remove edit"""
        l = self.livery()
        if not l: return
        import badge
        q = QImage(str(self.car/l["image"])); gone = {(e["node"], e["mat"]) for e in self.doc["edits"] if e["do"] == "hide" and e.get("tris") is None}
        found = [dict(node=n, mat=m, tris=None if share > .999 else t, do="hide") for n, m, t, share in badge.under(self.view.scene, l, (max(q.width(), 1), max(q.height(), 1)), self.doc["exclude"]) if (n, m) not in gone]; found = [e for e in found if e not in self.doc["edits"]]
        if not found: self.hint("No badge found under this logo."); return
        self.doc["edits"] += found; self.roles(); self.changes_list(); self.touched(); self.hint(f"The car's own badge is removed ({len(found)} pieces). Undo brings it back.")
    def livery_drop(self):
        i = self.llist.currentRow()
        if 0 <= i < len(self.liveries): self.liveries.pop(i); self.draw(); self.livery_list(min(i, len(self.liveries)-1)); self.touched(); self.hint("Removed. Undo brings it back.")

    # ---- the steps ----
    @staticmethod
    def dropped(urls):
        """(kind, file) of what was dragged or copied: the car file, even when pictures or a readme come along"""
        f = [u.toLocalFile() for u in urls if u.isLocalFile()]
        for kind, fits in (("car", lambda p: p.suffix.lower() in CAR_FILES), ("car", Path.is_dir), ("picture", lambda p: p.suffix.lower() in PICTURES)):
            x = next((p for p in f if fits(Path(p))), None)
            if x: return kind, x
        return None, None
    def can_drop(self, e):
        k = self.dropped(e.mimeData().urls())[0]
        return None if self.job or k == "picture" and (not self.doc or self.browsing()) else k
    def dragEnterEvent(self, e):
        if not e.mimeData().hasUrls(): return
        k = self.can_drop(e); c = self.garage.car if self.browsing() else None; drop = self.garage.drop if self.browsing() else self.drop; drop.setText({"car": "Drop the car file here"+("" if not c or c["no"] else f".\nIt becomes a variant of the {c['name']}."), "picture": "Drop the picture on the car", None: "One step is still running" if self.job else "This is no car file.\nFiles that work: .zip, .rar, .7z, .rpf, .yft, "+SHARED}[k]); self.place(); drop.show(); drop.raise_(); e.acceptProposedAction()
    def dragLeaveEvent(self, e): self.drop.hide(); self.garage.drop.hide()
    def dropEvent(self, e):
        k = self.can_drop(e); self.drop.hide(); self.garage.drop.hide(); c = self.garage.car if self.browsing() else None; host = gamecars.host(c) if c and not c["no"] else None
        if k: f = self.dropped(e.mimeData().urls())[1]; QTimer.singleShot(0, lambda: self.take_file(f, host) if k == "car" else (self.go(P_LIVERIES), self.livery_take(f)))
    def copied(self): return QApplication.clipboard().mimeData().urls()
    def paste(self):
        """Ctrl+V: a car file that was copied in Explorer"""
        if self.job: return
        k, f = self.dropped(self.copied())
        if k != "car": return self.hint("Copy a car file first (in Explorer: Ctrl+C on it), then press Ctrl+V here.")
        c = self.garage.car if self.browsing() else None; self.take_file(f, gamecars.host(c) if c and not c["no"] else None)

    def set_up(self):
        """the window with the LMB folder and the first setup. True = everything is ready afterwards"""
        if self.job: self.trouble("One step is still running. Wait until it is done."); return False
        w = setupwin.SetUp(self); ok = bool(w.exec()); self.setup_state(); n = len(steps.installed())
        if ok and w.again and n: self.store(); self.start(lambda say: (self.job.hold(), steps.to_game(say)), lambda _: (self.fits.refresh(), self.hint("Your cars are in it again.")), "back"); return setupwin.ready()
        if ok and w.moved and n and self.question(f"This is another place than before. Put your {n} car{'s' if n > 1 else ''} into it now? The old one keeps its cars.", "Put them in", "Not now"): self.store(); self.start(lambda say: (self.job.hold(), steps.to_game(say, looks=True)), lambda _: (self.show_car(self.now()), self.hint("Your cars are in this LMB now.")), "back")
        return ok and setupwin.ready()
    def ready(self):
        """before anything goes into the game"""
        try: ok = setupwin.ready()
        except Exception: traceback.print_exc(); ok = True          # the build itself says what is wrong
        return ok or self.set_up()
    def setup_state(self):
        ok = setupwin.ready(); self.lmb_button.setText("Where I play" if ok else "Finish the setup"); self.lmb_button.setObjectName("flat" if ok else "main"); self.lmb_button.setStyle(self.lmb_button.style()); self.fits.refresh()
    def tell(self, text):
        w = QMessageBox(QMessageBox.NoIcon, APP, text, QMessageBox.Ok, self); w.exec()
    def update_look(self):
        """the button "Check for updates": is there a newer version on GitHub?"""
        if self.job: return
        def found(new):
            self.hint("Ready.")
            if not new: return self.tell(f"You have the newest version ({VERSION}).")
            if not updater.can():
                if self.question(f"Version {new['version']} is out. This copy was made from the source, so it can't update itself.", "Open the download page"): QDesktopServices.openUrl(QUrl(new["page"]))
                return
            if self.question(f"Version {new['version']} is out. You have {VERSION}.\n\nThe download is {max(new['size']/1e6, 1):.0f} MB. After it the launcher closes and opens again by itself, that takes up to a minute. Your cars and settings stay.", "Update now", "Not now"): self.start(lambda say: updater.download(new, say), self.update_go, "update")
        self.start(updater.newest, found, "update look")
    def update_go(self, exe):
        try: updater.begin(exe)
        except Problem as e: return self.trouble(str(e))
        self.status.setText("The launcher opens again in a moment…"); self.close()
    def first_look(self):
        """right after the start"""
        self.setup_state(); self.guide.look_back()
        if not self.guide.first() and not setupwin.ready(): self.set_up()          # on a new PC the guide opens first and leads to the setup

    def add(self, host=None):
        """host = the GTA 6 car whose Variants list the new model goes into"""
        if self.job: return
        f, _ = QFileDialog.getOpenFileName(self, "Choose a GTA 5 or FiveM car", memory().get("files") or str(Path.home()/"Downloads"), f"Car files (*.zip *.rar *.7z *.rpf *.yft *{SHARED})")
        if f: remember("files", str(Path(f).parent)); self.take_file(f, host)
    def take_file(self, f, host=None):
        if not f or not self.ready(): return
        if Path(f).suffix.lower() == SHARED: return self.take_shared(f, host)
        self.store(); new = steps.DOWN/steps.free_name(steps.DOWN, steps.slug(Path(f).stem))      # the folder that take_in will make: it was not there before
        def work(say):
            dl, ok = steps.take_in(f, say); say("Looking for cars in the file"); return dl, ok, steps.models(dl)
        def undone():       # the copy that this step made
            shutil.rmtree(new, ignore_errors=True)
        self.start(work, lambda r: self.name_it(f, *r, host), "file", undone)
    def name_it(self, f, dl, ok, models, host=None):
        w = AddCar(self, models[:12], "", f, gamecars.name_of(host) if host else "", self.names(), None if host else self.garage.count())
        if ok is None: self.hint("The virus check did not run on this file.")
        if not w.exec(): self.hint("Not added."); return
        m, name, maker, year = w.value(); host = host or w.host; new = CARS/steps.free_name(CARS, steps.slug(name))
        def work(say):
            car = steps.convert(dl, m, name, maker, year, "", say)
            if host: steps.save(Path(car)/"launcher.json", dict(steps.load(Path(car)/"launcher.json"), host=host))
            return car
        def done(car):
            self.refresh(car); self.picked(self.list.currentItem()); self.garage.choose(host["hash"], car) if host else None
            self.welcome = f"The model is in the Variants list of the {gamecars.name_of(host)}. Open it to check and build it." if host else "The car is ready to look at. Now choose its GTA 6 car."; self.hint(self.welcome)      # still there when the picture has loaded
        def undone(): shutil.rmtree(new, ignore_errors=True) if new.is_dir() and not (new/"launcher.json").is_file() else None
        self.start(work, done, "convert", undone)
    def names(self): return {" ".join(self.list.item(i).text().split("\n")[0].lower().split()) for i in range(self.list.count())}

    # ---- a car for others, and one from somebody else ----
    def take_shared(self, f, host=None):
        """a shared car file: first what it is, then the question, then the copy"""
        self.store(); self.start(lambda say: (say("Looking at the car file"), share.look(f))[1], lambda info: self.ask_shared(f, info, host), "look")
    def ask_shared(self, f, info, host):
        w = SharedCar(self, info, gamecars.name_of(host) if host else "", self.names())
        if not w.exec(): return self.hint("Not added.")
        name = w.value()
        def work(say):
            car = share.take(f, name, say)
            if host: steps.save(Path(car)/"launcher.json", dict(steps.load(Path(car)/"launcher.json"), host=host))
            return car
        def done(car):
            self.refresh(car); self.picked(self.list.currentItem()); h = (self.doc or {}).get("host"); self.garage.choose(host["hash"], car) if host else None
            self.welcome = "The car is added. Look at it, then press \"Build and put into the game\"." if h else "The car is added. Now choose its GTA 6 car."; self.hint(self.welcome)
        self.start(work, done, "take")
    def share_car(self):
        if self.job or not self.doc or self.hand(): return
        self.store(); car, doc = self.car, json.loads(json.dumps(self.doc)); name = " ".join(x for x in (doc.get("maker"), doc["name"]) if x and x != "Car") or "car"
        about = share.about(car, doc)
        left = [say for k, say in share.LEFT_OUT.items() if doc.get(k)]
        if left: about["extra"] = f"Not in the file: {' and '.join(left)}. Everything else goes with it."
        w = ShareCar(self, name, about)
        if not w.exec(): return
        author, lic = w.value(); start = Path(memory().get("shared") or Path.home()/"Downloads")
        f, _ = QFileDialog.getSaveFileName(self, "Save the car file", str(start/(steps.slug(name)+SHARED)), f"Shared car (*{SHARED})")
        if not f: return
        target = Path(f if f.lower().endswith(SHARED) else f+SHARED); was = target.exists(); remember("shared", str(target.parent))
        def done(path):
            self.hint("The car file is saved.")
            self.card.say("The car file is saved", f"Give it to somebody with {APP}. They add it with \"Add a car file\", or drop it on the window.", "", [button("Show the file", lambda: self.reveal(path)), button("Close", self.card.hide)])
        def undone(): target.unlink(missing_ok=True) if not was else None
        self.start(lambda say: share.export(car, doc, target, author, lic, say), done, "share", undone)
    def reveal(self, path): subprocess.Popen(["explorer", "/select,", str(path)])

    def ask_before(self):
        """problems first. True = go on"""
        try: gaps = self.view.gap_report() if self.view.scene and not self.limited() else None
        except Exception: gaps = None
        found = checks.problems(self.car, self.doc, self.liveries, gaps, "" if self.hand() else self.pick.clip_say, optional="" if self.hand() else self.pick.opt.note())+[x for x in self.tool_problems() if x[0]]
        if not found: return True
        w = BeforeBuild(self, found)
        if w.exec(): return True
        if w.page == "out": self.choose_out()
        elif w.page == "optional": self.go(P_PARTS); self.pick.opt.show_all()
        elif w.page is not None: self.show_problem(w.page)
        return False
    def install(self):
        now = self.now()
        if self.job or not now: return
        if not self.ready(): return
        if not now[2] and not now[3]: return self.put_back(now)
        if not self.doc: return
        self.store()
        if not self.ask_before(): return
        car, doc, hand = self.car, self.doc, self.hand()
        def work(say):
            aside = progress.Aside(car)
            try: notes = (steps.build_hand if hand else steps.build)(car, doc, say); self.job.hold()
            except BaseException: aside.back(); raise
            aside.away(); (steps.install_hand if hand else steps.install)(car, doc, say); return notes
        def done(notes):
            if not hand: remember("built", {**memory().get("built", {}), car.name: print_of(doc, self.liveries, car)})
            extra = [n for n in (notes.get("notes", []) if isinstance(notes, dict) else notes or []) if isinstance(n, str)]; self.refresh(car); self.fill(); self.car_notes(); self.pick.fill_notes(); self.buttons(); self.finished(doc, hand, extra); self.stale = set(self.tool_at); self.fill_build() if self.pages.currentIndex() == P_BUILD else None; self.fill_logs() if self.pages.currentIndex() == P_LOGS else None
        self.start(work, done, "build-hand" if hand else "build", safe="Nothing was changed in the game. Your car and all your choices are as before.")
    def finished(self, doc, hand, extra=()):
        """the card that says what to do now"""
        name = " ".join(x for x in (doc.get("maker"), doc["name"]) if x and x != "Car"); h = (doc.get("host") or {}).get("hash") or gamecars.host_of(self.car, doc["model"], None); at = gamecars.car(h); at = f"{'an' if at['name'][0] in 'AEIOUÜ' else 'a'} {at['name']}" if at else "its GTA 6 car"; self.hint(f"Done. {name} is in the game.")
        more = []; car = self.car
        if hand and hasattr(steps, "hand_twins") and steps.hand_twins(car): more = [button("Same for the other Trackhawks…", lambda: self.give_twins(car, doc))]
        self.stage(None); self.card.say(f"{name} is in the game", f"1.  Start GTA 6.\n2.  Drive {at} into a car mod shop.\n3.  Open \"Variants\" and choose {name}."+("\n4.  Your pictures: \"Custom Livery\" and \"Custom Brand Logo\"." if self.liveries else ""), " ".join(extra[:2]), [*more, button("Show its Variants list", lambda: (self.card.hide(), self.browse(True), self.garage.choose(h, self.car) if h else None)), button("Close", self.card.hide)])
    def give_twins(self, car, doc):
        others = steps.hand_twins(car)
        if not others or not self.question(f"Give the same colors, parts, wheels and pictures to the other {len(others)} Trackhawks? Then build each of them again.", "Give it to them"): return
        self.card.hide(); self.start(lambda say: (say("Copying the choices"), steps.hand_give(car, doc, others)), lambda _: (self.refresh(car), self.hint("The other Trackhawks have the same choices now. Build each one to see it in the game.")), "give")
    def put_back(self, now):
        """a car made by hand that was taken out"""
        if not self.ready(): return
        def done(_): self.refresh(now[0]); self.show_car(self.now()); self.hint("The car is back in the game.")
        self.start(lambda say: (self.job.hold(), steps.put_back(Path(now[0]), say)), done, "back")
    def take_out(self, now=None):
        now = now or self.now()
        if not now or self.job: return
        if steps.game_running(): return self.trouble("GTA 6 is running.")
        if not self.ready(): return
        if not self.question(f"Take {self.row_of(now[0]).text().split(chr(10))[0]} out of the game? Its files stay here, so you can put it back.", "Take it out"): return
        self.store(); self.start(lambda say: (self.job.hold(), steps.take_out(Path(now[0]), now[1], say)), lambda _: (self.refresh(now[0]), self.show_car(self.now()), self.hint("The car is out of the game.")), "out")

    # ---- "Remove this car" ----
    def remove_car(self, folder=None):
        if self.job: return self.trouble("One step is still running. Wait until it is done.")
        car = Path(folder) if folder else self.car
        if not car or not car.is_dir(): return
        info = removecar.what_goes(car)
        if info["inside"]:
            if steps.game_running(): return self.trouble("GTA 6 is running.")
            if not self.ready(): return
        if not self.question(removecar.sentence(info), "Remove it"): return
        self.store(); shown = self.car == car; keep = None if shown else self.car
        if shown: self.quiet = True; self.list.setCurrentRow(-1); self.quiet = False; self.show_car(None)
        def done(_):
            self.refresh(keep)
            if not self.browsing(): self.show_home()
            self.hint(f"The {info['name']} is removed. Under \"Removed cars\" you can bring it back for {removecar.KEEP_DAYS} days.")
        self.start(lambda say: (self.job.hold(), removecar.remove(car, say))[1], done, "remove", lambda: self.refresh(car if shown else keep))
    def show_removed(self):
        if self.job: return
        w = RemovedCars(self)
        if not w.exec() or not w.value: return
        folder = w.value; name = next((x["name"] for x in removecar.removed() if x["folder"] == folder), "car")
        def done(car):
            self.refresh(car)
            if self.row_of(car) is None: return self.hint(f"The {name} is back in your files. It is not in the game.")
            self.show_car(self.now()); self.open_view(); self.hint(f"The {name} is back. It is not in the game yet: press the yellow button to put it there.")
        self.store(); self.start(lambda say: (say("Bringing the car back"), removecar.restore(folder))[1], done, "restore")

    # ---- the search (Ctrl+K) ----
    def open_finder(self):
        if self.job: return
        self.finder.open(self.find_entries())
    def open_page(self, i):
        if self.browsing(): self.browse(False)
        if self.car and self.tabs.button(i).isEnabled(): self.set_mode("car"); self.go(i); self.place()
    def find_entries(self):
        """(title, small line, more words, kind, what to do): kind 0 = page, 1 = a setting on a page, 2 = a car, 3 = a command"""
        out = []
        if self.car and self.doc:
            for i in self.MENU:
                m = self.tabs.button(i)
                if not m.isEnabled(): continue
                words = BUILTIN[i][3] if i < P_TOOLS else " ".join(self.classes[i-P_TOOLS].WORDS)
                out.append((m.text(), f"Page of the {self.car_title()}", words, 0, lambda i=i: self.open_page(i)))
                if i >= P_TOOLS: out += [(t[:1].upper()+t[1:], f"On the page {m.text()}", m.text(), 1, lambda i=i: self.open_page(i)) for t in self.classes[i-P_TOOLS].WORDS]
            for t, i in SETTINGS:
                if self.tabs.button(i).isEnabled(): out.append((t, f"On the page {BUILTIN[i][0]}", BUILTIN[i][0], 1, lambda i=i: self.open_page(i)))
            if self.view.scene and self.mode == "car": out += [("Crash preview", "In the 3D view", "damage dents destruction hit repair", 1, self.crashbar.open), ("Lights and laser preview", "In the 3D view", "lamps night beam brake turn signal dark", 1, lambda: self.set_night(True))]
        out += [("My cars", "Page", "start home garage", 0, self.show_home), ("GTA 6 cars", "Page", "variants lists game original", 0, lambda: self.browse(True)),
                ("Add a car file", "Command", "import load new", 3, self.add), ("Get cars from LibertyCity", "Command", "download find models browser internet website libertycity", 3, self.find_cars), ("Removed cars", "Command", "restore bring back deleted", 3, self.show_removed),
                ("Full screen", "Command", "f11 window", 3, self.full_screen), ("Where I play", "Command", "setup settings game lmb tequila cnf runner folder", 3, self.set_up), ("Check for updates", "Command", "version new download github", 3, self.update_look),
                ("Guide", "Page", "help tutorial first car steps how trouble black screen missing not there", 0, self.guide.show_page), ("Report a bug", "Command", "crash error problem issue github send", 3, lambda: reportwin.bug(self)), ("Give feedback", "Command", "idea wish suggestion github", 3, lambda: reportwin.idea(self))]
        for i in range(self.list.count()):
            x = self.list.item(i); name, _, state = x.text().partition("\n"); out.append((name, state, "car", 2, lambda d=x.data(Qt.UserRole)[0]: self.open_car(d)))
        return out


def page_failed(name):
    """a page that does not work leaves a line for the maker, never a stopped window"""
    t = traceback.format_exc(); print(f"page {name}:\n{t}", file=sys.stderr)
    try:
        f = steps.LOGS/"launcher-error.log"
        if f.is_file() and f.stat().st_size > 200000: f.write_bytes(f.read_bytes()[-100000:])
        with open(f, "a", encoding="utf-8") as h: h.write(f"{datetime.datetime.now():%Y-%m-%d %H:%M} page {name}:\n{t}\n")
    except OSError: pass
def load_classes():
    """the classes of the pages in toolpages.MODULES; one that is missing or fails to load is left out"""
    out = []
    for name in toolpages.MODULES:
        file, cls = name.split(":")
        try: out.append(getattr(importlib.import_module(file), cls))
        except Exception: page_failed(name)
    return sorted(out, key=lambda c: c.ORDER)
def tool_face(cls):
    """(name, line drawing) of a page of its own"""
    icon = next((x for x in (cls.ICON, cls.__name__.lower(), cls.ID) if x in GLYPHS), "page"); return cls.TITLE or cls.__name__, icon


def same_icon(p):
    """an icon that keeps its colors when it is chosen"""
    i = QIcon(p); i.addPixmap(p, QIcon.Selected); return i
def only_one(key="RealCarBodies.CarLauncher", title=TITLE):
    """False = the launcher is open already (two windows would overwrite each other's choices): that window comes to the front"""
    if sys.platform != "win32": return True
    import ctypes
    from ctypes import wintypes
    k, u = ctypes.WinDLL("kernel32", use_last_error=True), ctypes.WinDLL("user32"); k.CreateMutexW.restype = wintypes.HANDLE; k.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]; only_one.lock = k.CreateMutexW(None, False, "Local\\"+key)
    if ctypes.get_last_error() != 183: return True
    found = []; kind = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def look(h, _):
        t = ctypes.create_unicode_buffer(200); u.GetWindowTextW(h, t, 200)
        if u.IsWindowVisible(h) and any(t.value == n or t.value.endswith(" % · "+n) for n in (title, "Car Launcher")): found.append(h)
        return True
    u.EnumWindows(kind(look), 0)
    for h in found[:1]: u.ShowWindow(h, 9) if u.IsIconic(h) else None; u.SetForegroundWindow(h)
    return not found
def shot(a):
    """a picture of the whole window, drawn without showing it"""
    app = QApplication.instance(); w = Window(); w.setAttribute(Qt.WA_DontShowOnScreen, True); w.show(); app.processEvents()
    for i in range(w.list.count()):
        if Path(w.list.item(i).data(Qt.UserRole)[0]) == Path(a[0]).resolve(): w.list.setCurrentRow(i)
    t = time.time()
    while time.time()-t < 30 and (w.view.scene is None or time.time()-t < 2): app.processEvents(); time.sleep(.02)
    if len(a) > 2: w.go(int(a[2]))
    for _ in range(30): app.processEvents(); time.sleep(.02)
    p = w.grab(); q = w.view.grab_picture(w.view.width(), w.view.height()); from PySide6.QtGui import QPainter
    from PySide6.QtCore import QPoint
    k = QPainter(p); k.drawImage(w.view.mapTo(w, QPoint(0, 0)), q); k.end(); p.save(a[1]); print("picture", a[1], p.size().toTuple(), w.status.text())


def keep_errors():
    """the start file has no console: errors, and what every thread did in a crash, go into tools/logs/launcher-crash.log (the last 200 KB)"""
    import faulthandler
    try:
        p = ROOT/"tools/logs/launcher-crash.log"; p.parent.mkdir(parents=True, exist_ok=True)
        if p.is_file() and p.stat().st_size > 400000: p.write_bytes(p.read_bytes()[-200000:])
        f = open(p, "a", encoding="utf8", errors="replace", buffering=1); f.write(f"\n--- started {datetime.datetime.now():%Y-%m-%d %H:%M:%S}\n"); faulthandler.enable(f)
        if sys.stderr is None: sys.stderr = f
        if sys.stdout is None: sys.stdout = f
    except OSError: pass


# the look: folder theme
import theme; theme.window(sys.modules[__name__])

if __name__ == "__main__":
    app = QApplication(sys.argv[:1]); app.setStyle("Fusion"); app.setFont(QFont("Segoe UI", 10))
    app.setWindowIcon(QIcon(str(HERE/"icon.ico")))
    if sys.platform == "win32": import ctypes; ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("RealCarBodies.CarLauncher")   # its own icon in the taskbar
    if "--shot" in sys.argv: shot(sys.argv[2:]); os._exit(0)
    if not only_one(): os._exit(0)
    keep_errors(); report.begin(); app.aboutToQuit.connect(report.closed); threading.Thread(target=updater.tidy, daemon=True).start()      # the setup program of the last update
    w = Window(); g = memory().get("window"); w.restoreGeometry(QByteArray.fromHex(g.encode())) if g else None; w.show(); QTimer.singleShot(0, w.open_last); QTimer.singleShot(300, w.first_look); sys.exit(app.exec())
