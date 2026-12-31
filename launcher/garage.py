"""garage.py: the page "GTA 6 cars": all cars of the game in lists, and for each one its "Variants" list: the original first, then every model that was added to it.
Which car stands where and which can take a model: gamecars.py. The cars of the user come from the list "My cars" of the window (app.py), so both always say the same."""
from pathlib import Path
from PySide6.QtCore import QAbstractListModel, QModelIndex, QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QIcon, QPainter, QPainterPath, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import QDialog, QFrame, QHBoxLayout, QLineEdit, QListView, QListWidget, QListWidgetItem, QSizePolicy, QStyle, QStyledItemDelegate, QVBoxLayout, QWidget
import gamecars, steps
from ui import ACCENT, GOOD, MISSING, UNSURE, CarRow, Note, button, emptied, inner, label, memory, remember, row
CAR = Qt.UserRole

# ---- a drawing for each list: the game's own pictures are locked in its files, so this shows the kind of car, not the car ----
# side view, nose to the left: outline and windows, x 0 to 100, y up from the ground; then the middles of the wheels
_LOW = [(3, 9), (3, 17), (8, 21), (30, 25)]
SHAPES = {"sedan": (_LOW+[(41, 35), (63, 36), (78, 26), (96, 24), (97, 10)], [(35, 26), (43, 33), (61, 33.5), (72, 26)], (20, 79)),
          "suv": ([(4, 10), (4, 24), (9, 28), (28, 30), (38, 42), (90, 42), (95, 28), (96, 11)], [(33, 30), (41, 39), (86, 39), (89, 30)], (21, 79)),
          "coupe": (_LOW+[(45, 34), (60, 34), (84, 25), (96, 23), (97, 10)], [(37, 25), (47, 32), (59, 32), (74, 25)], (20, 79)),
          "sport": ([(2, 8), (3, 15), (12, 20), (33, 22), (47, 31), (60, 31), (84, 24), (97, 22), (97, 9)], [(39, 22), (48, 29), (59, 29), (72, 23)], (20, 80)),
          "super": ([(1, 7), (3, 12), (18, 18), (30, 20), (47, 28), (57, 28), (80, 23), (98, 21), (98, 8)], [(35, 20), (48, 26), (56, 26), (68, 21)], (20, 81)),
          "muscle": ([(2, 10), (2, 20), (6, 24), (40, 26), (50, 35), (64, 35), (82, 27), (97, 26), (97, 11)], [(45, 26), (52, 33), (63, 33), (74, 26)], (20, 78)),
          "classic": ([(2, 11), (3, 19), (10, 24), (36, 25), (45, 35), (60, 35), (72, 26), (92, 24), (98, 17), (97, 11)], [(41, 25), (47, 33), (59, 33), (66, 26)], (20, 78)),
          "compact": ([(12, 9), (12, 19), (17, 23), (30, 26), (42, 37), (74, 37), (85, 27), (87, 10)], [(35, 27), (44, 35), (72, 35), (79, 27)], (26, 74)),
          "offroad": ([(8, 16), (8, 27), (12, 29), (35, 30), (43, 44), (72, 44), (76, 30), (92, 29), (92, 16)], [(41, 31), (46, 41), (69, 41), (71, 31)], (22, 79)),
          "truck": ([(3, 12), (3, 25), (8, 28), (28, 30), (37, 42), (58, 42), (61, 30), (97, 30), (97, 13)], [(33, 30), (40, 39), (55, 39), (57, 30)], (19, 79)),
          "van": ([(4, 10), (4, 22), (12, 27), (24, 43), (94, 43), (96, 40), (96, 11)], [(18, 28), (27, 40), (40, 40), (40, 28)], (20, 80)),
          "work": ([(4, 12), (4, 40), (7, 43), (28, 43), (30, 46), (96, 46), (96, 13)], [(7, 28), (8, 40), (25, 40), (25, 28)], (18, 78)),
          "bike": ([(24, 14), (30, 28), (36, 30), (50, 26), (72, 32), (74, 27), (60, 14), (44, 11)], [], (22, 76))}
def drawing(kind, faint=False):
    """the picture of a list, 168 x 96"""
    keep = drawing.__dict__.setdefault("keep", {})
    if (kind, faint) not in keep:
        p = QPixmap(168, 96); p.fill(QColor("#141518")); q = QPainter(p); q.setRenderHint(QPainter.Antialiasing); at = lambda x, y: QPointF(14+x*1.4, 82-y*1.4); body, glass, wheels = SHAPES[kind]; r = 11 if kind != "bike" else 14
        q.setPen(QPen(QColor("#3a3e46" if faint else "#6a6e77"), 2.4, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)); q.setBrush(QColor("#1d1f23" if faint else "#33373f")); q.drawPolygon(QPolygonF([at(*x) for x in body])); q.setPen(Qt.NoPen); q.setBrush(QColor("#17181b" if faint else "#1a1c20"))
        if glass: q.drawPolygon(QPolygonF([at(*x) for x in glass]))
        for x in wheels: c = at(x, 8); q.setBrush(QColor("#141518")); q.drawEllipse(c, r+2, r+2); q.setBrush(QColor("#2b2e34" if faint else "#55585f")); q.drawEllipse(c, r-1, r-1); q.setBrush(QColor("#141518")); q.drawEllipse(c, r-6, r-6)
        q.end(); keep[kind, faint] = p
    return keep[kind, faint]


def number(n, one="variant", many=None): return f"{n} {one if n == 1 else many or one+'s'}"
class Cars(QAbstractListModel):
    """the cars that are shown now; only the visible ones are ever drawn"""
    def __init__(self, parent): super().__init__(parent); self.rows, self.count = [], {}
    def show(self, rows, count): self.beginResetModel(); self.rows, self.count = rows, count; self.endResetModel()
    def rowCount(self, parent=QModelIndex()): return 0 if parent.isValid() else len(self.rows)
    def data(self, i, role=Qt.DisplayRole):
        if not i.isValid(): return None
        c = self.rows[i.row()]; n = self.count.get(c["hash"], 0)
        if role == CAR: return c
        if role == CAR+1: return n
        if role in (Qt.DisplayRole, Qt.AccessibleTextRole): return f"{c['name']}\n{kinds(c)}"+(f", {number(n)}" if n else "")+(", can't take a model" if c["no"] else "")
        if role == Qt.ToolTipRole: return c["name"]+(f"\n{c['no']}" if c["no"] else f"\n{number(n)} added" if n else "")
        return None
def kinds(c): return c["kind_name"]+(" · Luxury" if c["luxury"] else "")


class Card(QStyledItemDelegate):
    """one car of the game: drawing of its kind, name, list, and how many models it has"""
    H = 66
    def sizeHint(self, o, i): return QSize(o.widget.gridSize().width() if isinstance(o.widget, QListView) and o.widget.gridSize().width() > 0 else 240, self.H)
    def paint(self, q, o, i):
        c, n = i.data(CAR), i.data(CAR+1) or 0; no = bool(c["no"]); on = bool(o.state & QStyle.State_Selected); r = QRectF(o.rect).adjusted(2, 2, -4, -4); q.save(); q.setRenderHint(QPainter.Antialiasing); q.setRenderHint(QPainter.SmoothPixmapTransform)
        q.setPen(QPen(QColor(ACCENT if on else "#8a7a74" if o.state & QStyle.State_HasFocus else "#2b2e34"), 1)); q.setBrush(QColor("#3a2a25" if on else "#26292e" if o.state & QStyle.State_MouseOver else "#1d1f23")); q.drawRoundedRect(r, 8, 8); p = QRectF(r.x()+6, r.y()+7, 81, 46); path = QPainterPath(); path.addRoundedRect(p, 5, 5); q.save(); q.setClipPath(path); q.drawPixmap(p.toRect(), drawing(c["list"], no)); q.restore()
        f = QFont(o.font); f.setWeight(QFont.DemiBold); m = QFontMetrics(f); small = QFont(o.font); small.setPixelSize(12); s = QFontMetrics(small); x, w = p.right()+10, r.right()-p.right()-18; lines, rest = [], c["name"]
        while rest and len(lines) < 2:
            a = ""
            for word in rest.split():
                if a and m.horizontalAdvance(a+" "+word) > w or len(lines) == 0 and not a and m.horizontalAdvance(word) > w: break
                a = (a+" "+word).strip()
            a = a if a and not lines else rest; lines.append(a); rest = rest[len(a):].strip()
        y = r.center().y()-(m.height()*len(lines)+s.height()+1)/2; q.setFont(f); q.setPen(QColor("#85888f" if no else "#f2f0ec"))
        for t in lines: q.drawText(QRectF(x, y, w, m.height()), Qt.AlignLeft | Qt.AlignVCenter, m.elidedText(t, Qt.ElideRight, int(w))); y += m.height()
        q.setFont(small); q.setPen(QColor(GOOD if n else "#85888f" if no else "#a4a6ad")); q.drawText(QRectF(x, y+1, w, s.height()), Qt.AlignLeft | Qt.AlignVCenter, s.elidedText(number(n) if n else "Can't take a model" if no else kinds(c), Qt.ElideRight, int(w))); q.restore()


class Kind(QStyledItemDelegate):
    """a list on the left: its name, and how many cars are in it"""
    def sizeHint(self, o, i): return QSize(100, 33)
    def paint(self, q, o, i):
        q.save(); q.setRenderHint(QPainter.Antialiasing); r = QRectF(o.rect).adjusted(1, 1, -1, -1); on = bool(o.state & QStyle.State_Selected) and not o.widget.property("search"); q.setPen(QPen(QColor(ACCENT), 1) if on else Qt.NoPen); q.setBrush(QColor("#3a2a25" if on else "#26292e" if o.state & QStyle.State_MouseOver else "#00000000")); q.drawRoundedRect(r, 7, 7); small = QFont(o.font); small.setPixelSize(12)
        q.setPen(QColor("#f2f0ec")); q.setFont(o.font); q.drawText(r.adjusted(11, 0, -44, 0), Qt.AlignLeft | Qt.AlignVCenter, i.data(Qt.DisplayRole)); q.setFont(small); q.setPen(QColor("#a4a6ad")); q.drawText(r.adjusted(0, 0, -11, 0), Qt.AlignRight | Qt.AlignVCenter, str(i.data(CAR+1))); q.restore()


class Garage(QWidget):
    """the middle and the right of the page; .lists stands on the left side of the window"""
    def __init__(self, w):
        super().__init__(); self.w = w; self.car = None; self.of = {}; self.lines = []; self.quiet = False; h = QHBoxLayout(self); h.setContentsMargins(0, 0, 0, 0); h.setSpacing(0)
        self.lists = QListWidget(); self.lists.setItemDelegate(Kind(self.lists)); self.lists.setMouseTracking(True); self.lists.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff); self.lists.setAccessibleName("Lists of cars"); self.lists.itemClicked.connect(lambda _: self.find.clear())
        for id_, n in gamecars.lists(): i = QListWidgetItem(n); i.setData(CAR, id_); self.lists.addItem(i)
        self.lists.currentItemChanged.connect(self.list_picked)
        m = QWidget(); v = QVBoxLayout(m); v.setContentsMargins(16, 14, 10, 0); v.setSpacing(9); self.title = label("", "h1", False); self.about = label("", "dim"); self.find = QLineEdit(placeholderText="Search all GTA 6 cars, for example Buffalo or SUV"); self.find.setClearButtonEnabled(True); self.find.textChanged.connect(self.fill); self.find.installEventFilter(self)
        v.addWidget(self.title); v.addWidget(self.about); v.addWidget(self.find); self.none = label("", "warn"); v.addWidget(self.none); self.model = Cars(self); g = self.grid = QListView(); g.setModel(self.model); g.setItemDelegate(Card(g)); g.setViewMode(QListView.IconMode); g.setMovement(QListView.Static); g.setResizeMode(QListView.Adjust); g.setUniformItemSizes(True); g.setMouseTracking(True)
        g.setVerticalScrollMode(QListView.ScrollPerPixel); g.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff); g.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOn); bar = g.verticalScrollBar(); bar.rangeChanged.connect(lambda _, z: bar.setStyleSheet("" if z else "QScrollBar::handle:vertical { background: transparent; }")); g.setStyleSheet("QListView{background:transparent;border:none;outline:none}"); g.setAccessibleName("GTA 6 cars"); g.installEventFilter(self); g.selectionModel().currentChanged.connect(lambda i, _: self.show_car(i.data(CAR)) if i.isValid() and not self.quiet else None); v.addWidget(g, 1); h.addWidget(m, 1)
        # right: the chosen car and its Variants list
        p = self.panel = QFrame(); p.setObjectName("panel"); p.setFixedWidth(392); v = QVBoxLayout(p); v.setContentsMargins(16, 14, 16, 14); v.setSpacing(9); self.name = label("", "h1"); self.kind = label("", "dim"); v.addWidget(self.name); v.addWidget(self.kind); q, self.notes = inner(6); v.addWidget(q); self.head = label("Variants list", "h2"); v.addWidget(self.head); self.share = label("", "small"); v.addWidget(self.share)
        s = self.slots = QListWidget(); s.setObjectName("box"); s.setItemDelegate(CarRow(s)); s.setMouseTracking(True); s.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff); s.setVerticalScrollMode(QListWidget.ScrollPerPixel); s.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding); s.setAccessibleName("Variants list"); s.currentRowChanged.connect(self.slot_picked); s.itemActivated.connect(lambda *_: self.open()); v.addWidget(s, 1)
        self.open_button = button("Open this model", self.open, tip_="Shows it in 3D, with its colors, parts, wheels and liveries.", key="Enter"); self.move_button = button("Move to another car", self.move_, tip_="Puts this model into the Variants list of another GTA 6 car."); self.out_button = button("Take out of the game", self.out, tip_="Its files stay here, so you can put it back.", key="Delete"); v.addLayout(row(self.open_button, self.move_button)); v.addWidget(self.out_button)
        self.add_button = button("Add a model to this car", self.add, "main", "Takes a GTA 5 or FiveM car file. The new model goes into this list. You can also drop the file here.", "Ctrl+O"); v.addWidget(self.add_button); self.room = label("", "small"); v.addWidget(self.room); self.room_button = button("What can I take out?", w.choose_out, tip_="Shows every model that is in the game now."); v.addWidget(self.room_button); h.addWidget(p)
        self.drop = label("", "drop"); self.drop.setAlignment(Qt.AlignCenter); self.drop.setParent(self); self.drop.setAttribute(Qt.WA_TransparentForMouseEvents); self.drop.hide(); start = memory().get("game_list", "all"); self.lists.setCurrentRow(next((i for i, (k, _) in enumerate(gamecars.lists()) if k == start), 0))

    # ---- the cars of the game ----
    def id(self): i = self.lists.currentItem(); return i.data(CAR) if i else "all"
    def list_picked(self, *_):
        if self.quiet: return
        remember("game_list", self.id()); self.find.blockSignals(True); self.find.clear(); self.find.blockSignals(False); self.fill()
    def count(self): return {h: len(x) for h, x in self.of.items()}
    def fill(self, *_):
        """the cars of the chosen list, or what the search finds in all of them; the chosen car stays chosen when it is there"""
        t = self.find.text().strip(); n = self.count(); self.lists.setProperty("search", bool(t)); self.lists.viewport().update(); rows = gamecars.found(t, n) if t else gamecars.within(self.id(), n); can = sum(not c["no"] for c in rows); self.quiet = True; self.model.show(rows, n); self.quiet = False
        self.title.setText("Search" if t else self.lists.currentItem().text() if self.lists.currentItem() else ""); self.about.setText(f"{number(can, 'car')} can take your models."+(f" {len(rows)-can} can't." if can < len(rows) else "") if rows else ""); self.about.setVisible(bool(rows)); self.none.setVisible(not rows); self.none.setText("No GTA 6 car has this name. Try fewer letters." if t else "No GTA 6 car has a variant yet. Choose a car in another list and add a model to it.")
        i = next((k for k, c in enumerate(rows) if self.car and c["hash"] == self.car["hash"]), 0)
        if rows: self.grid.setCurrentIndex(self.model.index(i)); self.grid.scrollTo(self.model.index(i)); self.show_car(rows[i])
        self.widths()
    def widths(self):
        """as many columns as fit"""
        w = self.grid.viewport().width()-2; n = max(1, w//232); self.grid.setGridSize(QSize(max(120, w//n), Card.H))
    def resizeEvent(self, e): super().resizeEvent(e); self.panel.setFixedWidth(340 if self.width() < 900 else 392); self.widths(); self.drop.setGeometry(self.rect().adjusted(24, 24, -24, -24))
    def showEvent(self, e): super().showEvent(e); self.widths()
    def eventFilter(self, x, e):
        if e.type() not in (e.Type.KeyPress, e.Type.ShortcutOverride): return False
        typed = e.text().isprintable() and e.text().strip() and not e.modifiers() & (Qt.ControlModifier | Qt.AltModifier)
        if x is self.grid and typed:        # typing goes into the search, wherever one is
            if e.type() == e.Type.KeyPress: self.find.setFocus(); self.find.setText(e.text())
            else: e.accept()
            return True
        if e.type() != e.Type.KeyPress: return False
        if x is self.find and e.key() in (Qt.Key_Down, Qt.Key_Return, Qt.Key_Enter): self.grid.setFocus(); return True
        if x is self.find and e.key() == Qt.Key_Escape and self.find.text(): self.find.clear(); return True
        if x is self.grid and e.key() in (Qt.Key_Return, Qt.Key_Enter): self.slots.setFocus(); return True
        return False

    # ---- one car and its list ----
    def refresh(self):
        """after anything changed in "My cars": what belongs to which car"""
        rows = []; known = set()
        for k in range(self.w.list.count()): i = self.w.list.item(k); now = i.data(CAR); known.add(steps.model_hash(now[1])); rows.append((dict(now=now, text=i.text(), color=i.data(CAR+1), icon=i.icon()), i.data(CAR+2)))
        lines = steps.lines(); inside = {steps.model_hash(m) for m in self.w.here}; hosts, _ = gamecars.groups(lines)
        for h, g, name in steps.bodies():       # in the game, but its folder is not here
            if h in inside and h not in known: rows.append((dict(now=None, text=f"{name}\nIn the game, its files are not here", color=GOOD, icon=QIcon()), next((x for x in hosts if hosts[x] == g), None)))
        self.of = gamecars.slots(rows, lines); self.lines = lines; n = self.count(); self.quiet = True
        for k in range(self.lists.count()): i = self.lists.item(k); i.setData(CAR+1, len(gamecars.within(i.data(CAR), n)))
        self.quiet = False; self.fill()
    def show_car(self, c):
        same = self.car and self.car["hash"] == c["hash"]; was = self.slot(); self.car = c; mine = self.of.get(c["hash"], []); self.name.setText(c["name"]); self.kind.setText(kinds(c)); emptied(self.notes); [self.notes.addWidget(Note(t)) for t in [c["no"]] if t]; self.notes.parentWidget().setVisible(bool(c["no"])); names = [gamecars.car(h)["name"] if gamecars.car(h) else gamecars.groups(self.lines)[0][h] for h in gamecars.shared(c["hash"], self.lines)]
        self.share.setText(f"This list is shared with the {' and the '.join(names)}: a model you add here is in both." if len(names) == 1 else f"This list is shared with {', '.join(names)}." if names else ""); self.share.setVisible(bool(names)); self.head.setText(f"Variants list: the original and {number(len(mine), 'model')}" if mine else "Variants list: only the original so far")
        self.quiet = True; self.slots.clear(); i = QListWidgetItem(f"Original {c['name']}\nThe game's own car"); i.setIcon(QIcon(drawing(c["list"], bool(c["no"])))); i.setData(CAR+1, MISSING); self.slots.addItem(i)
        for x in mine: i = QListWidgetItem(x["text"]); i.setData(CAR, x["now"]); i.setData(CAR+1, x["color"]); i.setIcon(x["icon"]); i.setToolTip(x["text"]); self.slots.addItem(i)
        self.slots.setCurrentRow(next((k for k in range(1, self.slots.count()) if same and was and self.slots.item(k).data(CAR) and self.slots.item(k).data(CAR)[0] == was[0]), 1 if mine else 0)); self.quiet = False; self.slot_picked()
    def slot(self): i = self.slots.currentItem(); return i.data(CAR) if i else None
    def slot_picked(self, *_):
        if self.quiet or not self.car: return
        now = self.slot(); free = not self.w.job; self.open_button.setEnabled(bool(now) and free); self.move_button.setEnabled(bool(now) and free); self.out_button.setEnabled(bool(now) and free and (now[3] or not now[2])); self.out_button.setText("Put back into the game" if now and not now[3] and not now[2] else "Take out of the game"); self.add_button.setEnabled(not self.car["no"] and free)
        n = len(self.w.here); left = steps.MAX-n; self.room.setText(f"{n} of {steps.MAX} places in the game are taken, for all cars together." if left > 0 else f"All {steps.MAX} places in the game are taken, for all cars together. You can add and prepare a model, but to put it into the game one has to come out."); self.room.setObjectName("small" if left > 0 else "warn"); self.room.style().polish(self.room); self.room_button.setVisible(n > 0); self.room_button.setEnabled(free)
    def picture(self, d, icon):
        """a small picture of "My cars" has come"""
        for rows in self.of.values():
            for x in rows:
                if x["now"] and x["now"][0] == d: x["icon"] = icon
        for k in range(1, self.slots.count()):
            now = self.slots.item(k).data(CAR)
            if now and now[0] == d: self.slots.item(k).setIcon(icon)
    def choose(self, hash_, model=None):
        """shows this car, and this model (its folder) in its list"""
        c = gamecars.car(hash_)
        if not c: return
        if hash_ not in [x["hash"] for x in self.model.rows]: self.quiet = True; self.find.clear(); self.lists.setCurrentRow(next(k for k in range(self.lists.count()) if self.lists.item(k).data(CAR) == c["list"])); self.quiet = False
        self.car = c; self.fill()
        for k in range(1, self.slots.count()):
            now = self.slots.item(k).data(CAR)
            if now and model and Path(now[0]) == Path(model): self.slots.setCurrentRow(k)
    def lock(self, on): self.slots.setEnabled(not on); self.slot_picked()

    # ---- what can be done ----
    def add(self):
        if self.car and not self.car["no"]: self.w.add(gamecars.host(self.car))
    def open(self):
        now = self.slot()
        if now and not self.w.job: self.w.open_car(now[0])
    def move_(self):
        now = self.slot()
        if now and not self.w.job: self.w.move_car(now, self.car)
    def out(self):
        now = self.slot()
        if not now or self.w.job or not self.out_button.isEnabled(): return
        self.w.take_out(now) if now[3] else self.w.put_back(now)


class TakeOut(QDialog):
    """everything that is in the game now; .value = the car to take out"""
    def __init__(self, parent, rows):
        super().__init__(parent); self.setWindowTitle("Models in the game"); self.resize(500, 640); self.value = None; v = QVBoxLayout(self); v.setContentsMargins(16, 14, 16, 14); v.setSpacing(9); n = len(rows); v.addWidget(label(f"{n} of {steps.MAX} places are taken."+(" To put a new model into the game, take one of these out." if n >= steps.MAX else "")+" The files stay here, so you can put it back later.", "dim"))
        self.find = QLineEdit(placeholderText="Search"); self.find.setClearButtonEnabled(True); self.find.textChanged.connect(self.filter); v.addWidget(self.find); s = self.list = QListWidget(); s.setObjectName("box"); s.setItemDelegate(CarRow(s)); s.setMouseTracking(True); s.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff); s.setVerticalScrollMode(QListWidget.ScrollPerPixel); v.addWidget(s, 1)
        for now, name, under, icon in rows: i = QListWidgetItem(f"{name}\n{under}"); i.setData(CAR, now); i.setData(CAR+1, "#a4a6ad"); i.setIcon(icon); i.setToolTip(i.text()); s.addItem(i)
        self.yes = button("Take out of the game", self.take, "main"); v.addLayout(row(None, button("Close", self.reject), self.yes)); s.setCurrentRow(0); self.yes.setEnabled(bool(rows)); s.itemDoubleClicked.connect(lambda *_: self.take()); self.find.setFocus()
    def filter(self, t):
        first = None; t = gamecars.plain(t).split()
        for k in range(self.list.count()):
            i = self.list.item(k); on = all(x in gamecars.plain(i.text()) for x in t); i.setHidden(not on); first = k if on and first is None else first
        self.yes.setEnabled(first is not None); self.list.setCurrentRow(first) if first is not None else None
    def take(self):
        i = self.list.currentItem()
        if i and not i.isHidden(): self.value = i.data(CAR); self.accept()
