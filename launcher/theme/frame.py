"""frame.py: puts the finished window of app.py in order: groups in the menu, one title at the top, the car's name and how it stands, one line of small things at the foot.
It works on the widgets the window already has and makes none of its functions anew, so a new page shows up by itself."""
from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtWidgets import QBoxLayout, QHBoxLayout, QLabel, QLayout, QPushButton, QVBoxLayout, QWidget
import ui
from . import parts
from .look import *
# which group a page belongs to, by its name in the menu. A page that is not named here goes into "Body and chassis"
GROUPS = [("The car", ("Overview", "Identity")), ("Colors and looks", ("Colors", "Part colors", "Materials", "Liveries", "Curated Liveries", "Lights")), ("Body and chassis", ("Parts", "Wheels", "Stance", "Suspension", "Size", "Cockpit", "Model parts", "Structure", "Pivots", "Skeleton", "Collisions")),
          ("Driving", ("Handling", "Audio", "Engine sound", "Engine", "Destruction", "Crash", "Drive")), ("Into the game", ("Tests", "Build", "Logs"))]
GLYPH = {"Part colors": "partcolors", "Suspension": "suspension", "Stance": "suspension", "Engine sound": "audio", "Engine": "audio", "Crash": "destruction"}

def grouped(names):
    """{page name: number of its group}"""
    return {n: next((k for k, (_, have) in enumerate(GROUPS) if n in have), 2) for n in names}
def take(layout, w):
    """takes a widget out of its layout, wherever in it it stands"""
    for i in range(layout.count()):
        x = layout.itemAt(i)
        if x.widget() is w: layout.takeAt(i); return True
        if x.layout() and take(x.layout(), w): return True
    return False

def settle(win):
    """once, when the window is made"""
    names = {i: win.tabs.button(i).text() for i in win.MENU}; at = grouped(names.values()); rank = lambda i: (at[names[i]], GROUPS[at[names[i]]][1].index(names[i]) if names[i] in GROUPS[at[names[i]]][1] else 99); win.MENU = sorted(win.MENU, key=rank)
    b = win.carname.parentWidget().layout(); take(b, win.carname); win.carname.setParent(win.left); win.carname.setVisible(False); win.carname.hide(); [take(b, win.tabs.button(i)) for i in win.MENU]; win.heads = []; win.recent = [0]; n = 0; b.setSpacing(0)
    for k, (title, _) in enumerate(GROUPS):
        mine = [i for i in win.MENU if at[names[i]] == k]; h = parts.MenuHead(title, lambda k=k: open_group(win, k)); b.insertWidget(n, h); n += 1; win.heads.append((h, mine)); h.setVisible(bool(mine))
        for i in mine: m = win.tabs.button(i); m.glyph = GLYPH.get(names[i], m.glyph); b.insertWidget(n, m); n += 1
    win.pagebox.setFrameShape(win.pagebox.Shape.NoFrame)
    # the head of the menu
    win.brand.setText("THRAGG's\nCar Import Garage"); win.search_button.setText("Search pages and cars"); win.search_button.setIcon(parts.icon("search", DIM)); key = QLabel("Ctrl K", win.search_button); key.setObjectName("small"); key.setAttribute(Qt.WA_TransparentForMouseEvents); h = QHBoxLayout(win.search_button); h.setContentsMargins(0, 0, 9, 0); h.addStretch(); h.addWidget(key); win.search_key = key; win.search_button.setMinimumHeight(33)
    # the foot: every small button that stands there, in lines as full as they fit
    foot = win.update_button.parentWidget(); f = foot.layout(); flat = [x for x in foot.findChildren(QPushButton) if x.objectName() == "flat"]; [take(f, x) for x in flat]
    for i in reversed(range(f.count())):
        if f.itemAt(i).layout() and not f.itemAt(i).layout().count() or f.itemAt(i).layout() and all(f.itemAt(i).layout().itemAt(k).spacerItem() for k in range(f.itemAt(i).layout().count())): f.takeAt(i)
    first = [x for x in (getattr(win, "bug_button", None), getattr(win, "idea_button", None)) if x in flat]; rest = [x for x in flat if x not in first]; lines = [rest[i:i+2] for i in range(0, len(rest), 2)]+[first[i:i+2] for i in range(0, len(first), 2)]; f.setSpacing(0); f.setContentsMargins(10, 6, 2, 0); g = ui.QGridLayout(); g.setContentsMargins(0, 0, 0, 0); g.setHorizontalSpacing(4); g.setVerticalSpacing(0); g.setColumnStretch(0, 1); g.setContentsMargins(0, 0, 8, 0)
    for y, line in enumerate(lines):
        for x, w in enumerate(line): g.addWidget(w, y, x, 1, 2 if len(line) == 1 else 1, Qt.AlignLeft); w.setStyleSheet("padding: 3px 6px")
    f.addLayout(g); win.places.setContentsMargins(6, 0, 0, 5); win.places.setWordWrap(True)
    # the line at the top: the name of the car and how it stands, like the plate in its door
    top = win.headbar.layout(); top.setContentsMargins(16, 7, 12, 7); win.crumb.setSizePolicy(win.crumb.sizePolicy().Policy.Maximum, win.crumb.sizePolicy().Policy.Preferred); top.setStretch(top.indexOf(win.crumb), 0); win.chip_sign = QLabel(); win.chip = QLabel(); win.chip.setObjectName("chip"); k = top.indexOf(win.crumb)+1; top.insertSpacing(k, 12); top.insertWidget(k+1, win.chip_sign); top.insertWidget(k+2, win.chip); top.insertStretch(k+3, 1); win.headbar.setMinimumHeight(48)
    for x in (win.undo_button, win.redo_button, win.back_button, win.forward_button): x.setIconSize(QSize(15, 15)); x.ensurePolished(); x.setMinimumWidth(x.sizeHint().width()); q = x.sizePolicy(); q.setRetainSizeWhenHidden(True); x.setSizePolicy(q)      # the same place on every page
    win.saved.setMinimumWidth(1); win.chip.setMinimumWidth(1)      # in a narrow window these two give way, never a button
    for x in win.vb.values(): x.setProperty("kind", "tab"); x.style().unpolish(x); x.style().polish(x)
    # the start page: its title stands at the top already
    for x in win.home.findChildren(QLabel): x.hide() if x.objectName() == "h1" or x.objectName() == "h2" and x.text() == "Your cars" else None
    g = win.garage; g.add_button.setProperty("first", True); g.grid.setItemDelegate(parts.HostRow(g.grid)); g.lists.setItemDelegate(parts.KindRow(g.lists)); g.widths = lambda: host_widths(g); g.lists.setFrameShape(g.lists.Shape.NoFrame)
    v = win.home.layout(); v.setContentsMargins(16, 16, 8, 0); v.setSpacing(12); win.crumbs(); win.menu_fit(); win.room_line()

def open_group(win, k):
    if win.heads[k][0].fold: use(win, k); menu(win)
def use(win, k): win.recent = [k]+[x for x in win.recent if x != k]
def host_widths(g): w = g.grid.viewport().width()-4; n = max(1, w//230); g.grid.setGridSize(QSize(max(120, w//n), parts.HostRow.H))
def menu(win):
    """all groups open when the window is high enough, else the one that is in use and, as far as they fit, the ones used before it"""
    if not hasattr(win, "heads"): return
    win.search_key.setVisible(win.left.width() >= 210); low = win.height() < 720; n = sum(len(m) for _, m in win.heads); win.left.layout().activate(); room = win.pagebox.height() if win.pagebox.isVisible() else win.height()-300; fits = next(((a, b) for a, b in ((26, 28), (25, 26), (24, 24), (23, 23)) if n*a+sum(b+4 for _, m in win.heads if m)-4 <= room), None); every = bool(fits); tall, head = fits or ((24, 24) if low else (26, 28)); left = room-len(win.heads)*head; shown = set()
    for k in win.recent+[k for k in range(len(win.heads)) if k not in win.recent]:
        need = len(win.heads[k][1])*tall
        if need <= left or not shown: shown.add(k); left -= need
    for k, (h, mine) in enumerate(win.heads):
        h.fold = not every; h.open = every or k in shown; h.setFixedHeight(head+4 if every and k else head); more = [(win.tabs.button(i).more, win.tabs.button(i).color) for i in mine if win.tabs.button(i).more]; h.more, h.color = more[-1] if more else ("", UNSURE)
        for i in mine: m = win.tabs.button(i); m.setVisible(h.open); m.set_tall(tall)
        h.setCursor(Qt.ArrowCursor if every else Qt.PointingHandCursor); h.update()
    for m in (win.mine_button, win.game_button, *([win.guide_button] if hasattr(win, "guide_button") else [])): m.set_tall(tall+3)
def head(win):
    """after the window wrote its crumbs: only the name, and the state beside it"""
    if not hasattr(win, "chip"): return
    car = win.mode == "car"; win.carname.hide()
    if car: win.crumb.setText(win.car_title() if win.car else "")
    state, tone = win.car_state() if car and win.car and win.now() else ("", ""); name, c, word = parts.sign(tone); win.chip.setText(state); win.chip.setStyleSheet(f"color: {word}"); win.chip_sign.setPixmap(parts.icon(name, c, 14).pixmap(14, 14)) if name and state else win.chip_sign.clear(); win.chip_sign.setVisible(bool(name and state))

def tidy(box):
    """buttons are as wide as their words, not as wide as the page; what belongs side by side stays so"""
    lay = box.layout() if isinstance(box, QWidget) else box
    if lay is None: return
    for i in range(lay.count()):
        x = lay.itemAt(i); w = x.widget()
        if isinstance(lay, QVBoxLayout) and type(w) is QPushButton and w.objectName() in ("", "main", "danger") and not x.alignment(): lay.setAlignment(w, Qt.AlignLeft)
        elif x.layout(): tidy(x.layout())
        elif w is not None and w.layout() and type(w).__module__ not in ("ui",) and not isinstance(w, (ui.Slide, ui.Choices)): tidy(w)

def put_over(app):
    """changes the class Window of app.py; before the first window is made"""
    W = app.Window
    if getattr(W, "dressed", False): return
    W.dressed = True; old = {n: getattr(W, n) for n in ("__init__", "crumbs", "menu_fit", "go", "tool", "set_page", "refresh", "build_mark", "set_mode", "panel", "scene_ready", "fill_tests", "room_line")}
    def init(self, *a, **k): old["__init__"](self, *a, **k); settle(self); self.banner.empty(not self.list.count())
    def crumbs(self): old["crumbs"](self); head(self)
    def menu_fit(self): (menu(self) if hasattr(self, "heads") else old["menu_fit"](self)); self.places.setVisible(self.height() >= 720 and not self.browsing())
    def go(self, i):
        if hasattr(self, "heads"): use(self, next((k for k, (_, m) in enumerate(self.heads) if i in m), 0))
        old["go"](self, i); menu(self)
    def tool(self, i): new = i not in self.tool_at; t = old["tool"](self, i); tidy(t) if t is not None and new else None; return t
    def set_page(self, i=None):
        i = next(iter(self.unset), None) if i is None else i; q = self.unset[i][1] if i in self.unset else None; old["set_page"](self, i); tidy(q) if q is not None else None
    def refresh(self, *a, **k): old["refresh"](self, *a, **k); self.banner.empty(not self.list.count()); self.list.setVisible(bool(self.list.count()))
    def room_line(self):
        old["room_line"](self)
    def build_mark(self): old["build_mark"](self); head(self); menu(self) if hasattr(self, "heads") else None
    def set_mode(self, m): old["set_mode"](self, m); menu(self); QTimer.singleShot(0, lambda: menu(self))
    def scene_ready(self, s): old["scene_ready"](self, s); head(self)
    def fill_tests(self): old["fill_tests"](self); menu(self) if hasattr(self, "heads") else None
    for n, f in dict(__init__=init, crumbs=crumbs, menu_fit=menu_fit, go=go, tool=tool, set_page=set_page, refresh=refresh, build_mark=build_mark, set_mode=set_mode, scene_ready=scene_ready, fill_tests=fill_tests, room_line=room_line).items(): setattr(W, n, f)
