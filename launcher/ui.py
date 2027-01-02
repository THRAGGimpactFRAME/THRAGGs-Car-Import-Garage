"""ui.py: the look of the launcher and the small controls that every page uses."""
import json, threading, traceback
from pathlib import Path
from PySide6.QtCore import QObject, QPointF, QRect, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QIcon, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QPolygonF, QRadialGradient
from PySide6.QtWidgets import QBoxLayout, QButtonGroup, QDoubleSpinBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QListWidget, QPushButton, QSizePolicy, QSlider, QStyle, QStyledItemDelegate, QStyleOptionButton, QVBoxLayout, QWidget
import steps
APP = "THRAGG's Car Import Garage"      # the name everywhere in the windows; the shared car files keep generator="Car Launcher" (share.py)
STAGE = "Early alpha"; TITLE = f"{APP} ({STAGE})"      # in the title bar and under the name in the menu
ACCENT, GOOD, UNSURE, MISSING = "#ffc61a", "#8fce98", "#ffa15c", "#9b9e9a"
# one place for the colors of the window: a calm dark blue-gray, our orange as the one strong color
BG, MENU, PANEL, CARD, LINE, HOVER, CHOSEN, TEXT, DIM = "#1c1d1d", "#232424", "#2c2d2d", "#343636", "#3b3d3c", "#363838", "#4a4c4b", "#f2f2ee", "#b6b8b4"
STYLE = """
* { font-family: 'Segoe UI Variable Text','Segoe UI'; font-size: 13px; color: #f2f2ee; }
QMainWindow, QDialog, QMessageBox, #page { background: #1c1d1d; }
#side { background: #232424; border-right: 1px solid #363838; } #panel { background: #2c2d2d; border-right: 1px solid #363838; } #bar { background: #232424; border-top: 1px solid #363838; } #topbar { background: #232424; border-bottom: 1px solid #363838; } #viewbar { background: #232424; border-top: 1px solid #363838; }
QLabel#h1 { font-size: 20px; font-weight: 600; } QLabel#h2 { font-weight: 600; } QLabel#dim { color: #b6b8b4; } QLabel#warn { color: #ffa15c; } QLabel#small { color: #b6b8b4; font-size: 12px; } QLabel#crumb { font-weight: 600; } QLabel#stage { color: #ffc61a; font-size: 11px; font-weight: 600; } QLabel#brand { font-size: 14px; font-weight: 700; } QLabel#carname { color: #b6b8b4; font-size: 12px; font-weight: 700; padding: 10px 14px 4px 14px; }
QLabel#tip { background: #363838; border: 1px solid #5a5d5b; border-radius: 6px; padding: 4px 8px; } QLabel#drop { background: rgba(21,22,28,225); border: 2px dashed #ffc61a; border-radius: 14px; font-size: 19px; font-weight: 600; }
QFrame#start { background: rgba(21,22,28,120); border: 2px dashed #5a5d5b; border-radius: 14px; } QFrame#start:hover { border-color: #ffc61a; } QFrame#float { background: #232424; border: 1px solid #5a5d5b; border-radius: 10px; }
QFrame#finder { background: #2c2d2d; border: 1px solid #5a5d5b; border-radius: 12px; }
QPushButton { background: #3c3e3d; border: 1px solid #5a5d5b; border-radius: 7px; padding: 7px 11px; } QPushButton:hover { background: #494949; } QPushButton:pressed { background: #373737; }
QPushButton:focus { border-color: #b8a49c; } QListWidget:focus { border-color: #5a5d5b; } QPushButton:disabled { color: #7f827f; background: #323232; border-color: #3d3d3d; }
QPushButton#main { background: #ffc61a; border-color: #ffc61a; color: #fff; font-weight: 600; } QPushButton#main:hover { background: #ffd65c; } QPushButton#main:focus { border-color: #ffd65c; } QPushButton#main:disabled { background: #46302c; border-color: #46302c; color: #a08a84; }
QPushButton#danger { color: #ff8a7c; border-color: #5c3a36; } QPushButton#danger:hover { background: #3d2a2b; } QPushButton#danger:disabled { color: #7f827f; border-color: #3d3d3d; }
QPushButton#pick:checked, QPushButton#view:checked, QPushButton#seg:checked { background: #4a4c4b; border-color: #ffc61a; }
QPushButton#undo { padding: 6px 9px; font-weight: 600; background: #424242; border-color: #4e4e4e; } QPushButton#undo:hover { background: #505050; } QPushButton#undo:focus { border-color: #b8a49c; } QPushButton#undo:disabled { color: #7b7b7b; background: #343636; border-color: #474747; }
QPushButton#view { padding: 5px 7px; font-size: 12px; } QPushButton#seg { padding: 6px 8px; } QPushButton#flat { background: transparent; border: none; padding: 4px 6px; color: #b6b8b4; } QPushButton#flat:hover { color: #fff; } QPushButton#flat:disabled { color: #484848; }
QPushButton#search { text-align: left; padding: 7px 10px; background: #1c1d1d; border-color: #434343; color: #b6b8b4; } QPushButton#search:hover { border-color: #5a5d5b; color: #f2f2ee; }
QPushButton#fold { background: transparent; border: none; border-top: 1px solid #3b3d3c; border-radius: 0; padding: 10px 2px 8px 20px; text-align: left; font-weight: 600; } QPushButton#fold:hover { color: #fff; }
QPushButton#task { text-align: left; padding: 8px 10px 8px 34px; background: #343636; border-color: #3b3d3c; } QPushButton#task:hover { background: #3c3e3d; }
QFrame#note { background: #343636; border: 1px solid #343636; border-radius: 8px; } QFrame#card { background: #343636; border: 1px solid #3b3d3c; border-radius: 9px; }
QPlainTextEdit { background: #1c1d1d; border: 1px solid #5a5d5b; border-radius: 6px; padding: 6px; font-size: 12px; } QLineEdit, QComboBox, QDoubleSpinBox, QSpinBox { background: #1c1d1d; border: 1px solid #5a5d5b; border-radius: 6px; padding: 6px 9px; selection-background-color: #ffc61a; } QLineEdit:focus, QComboBox:focus, QDoubleSpinBox:focus, QSpinBox:focus { border-color: #ffc61a; } QDoubleSpinBox, QSpinBox { padding: 3px 6px; } QLineEdit:disabled, QComboBox:disabled, QDoubleSpinBox:disabled, QSpinBox:disabled { color: #7f827f; background: #2a2a2a; border-color: #3d3d3d; }
QComboBox::drop-down { border: none; width: 28px; } QComboBox::down-arrow { image: url("DOWN"); width: 12px; height: 12px; } QComboBox QAbstractItemView { background: #232424; border: 1px solid #5a5d5b; selection-background-color: #4a4c4b; }
QListWidget { background: transparent; border: 1px solid transparent; outline: none; } QListWidget::item { border-radius: 7px; padding: 6px; margin: 1px 0; } QListWidget::item:hover { background: #363838; } QListWidget::item:selected { background: #4a4c4b; color: #fff; }
QListWidget#box { background: #1c1d1d; border: 1px solid #3b3d3c; border-radius: 8px; padding: 3px; }
QSlider::groove:horizontal { height: 4px; background: #5a5d5b; border-radius: 2px; } QSlider::handle:horizontal { width: 16px; height: 16px; margin: -6px 0; border-radius: 8px; background: #f2f2ee; } QSlider::handle:horizontal:focus { background: #ffd65c; } QSlider::sub-page:horizontal { background: #ffc61a; border-radius: 2px; } QSlider::handle:horizontal:disabled { background: #595959; } QSlider::sub-page:horizontal:disabled { background: #5a5d5b; }
QCheckBox { spacing: 8px; } QCheckBox::indicator { width: 17px; height: 17px; border-radius: 5px; border: 1px solid #5f5f5f; background: #1c1d1d; } QCheckBox::indicator:hover { border-color: #8e8e8e; } QCheckBox::indicator:checked { background: #ffc61a; border-color: #ffc61a; image: url("CHECK"); } QCheckBox::indicator:checked:disabled { background: #46302c; border-color: #46302c; } QCheckBox:disabled { color: #7f827f; }
QProgressBar { background: #1c1d1d; border: none; border-radius: 3px; height: 6px; } QProgressBar::chunk { background: #ffc61a; border-radius: 3px; }
QScrollArea { border: none; background: transparent; } #inner { background: transparent; } QScrollBar:vertical { background: transparent; width: 9px; } QScrollBar::handle:vertical { background: #4e4e4e; border-radius: 4px; min-height: 30px; } QScrollBar::handle:vertical:hover { background: #5a5a5a; } QScrollBar::add-line, QScrollBar::sub-line { height: 0; }
QScrollBar:horizontal { background: transparent; height: 9px; } QScrollBar::handle:horizontal { background: #4e4e4e; border-radius: 4px; min-width: 30px; }
QMenu { background: #232424; border: 1px solid #5a5d5b; padding: 4px; } QMenu::item { padding: 6px 22px 6px 12px; border-radius: 5px; } QMenu::item:selected { background: #4a4c4b; } QMenu::item:disabled { color: #7f827f; } QMenu::separator { height: 1px; background: #3b3d3c; margin: 4px 6px; }
QToolTip { background: #363838; color: #f2f2ee; border: 1px solid #5a5d5b; padding: 5px; }
""".replace("CHECK", (Path(__file__).parent/"check.png").as_posix()).replace("DOWN", (Path(__file__).parent/"down.png").as_posix())

# ---- what the window remembers between two starts: size, last colors, folds ----
KEEP = steps.LOGS/"launcher-window.json"
def memory():
    if not hasattr(memory, "now"):
        try: memory.now = steps.load(KEEP, {}) or {}
        except (ValueError, OSError): memory.now = {}
    return memory.now
def remember(k, v):
    if memory().get(k) == v: return
    memory()[k] = v
    try: steps.save(KEEP, memory())
    except OSError: pass            # only comfort: never a reason to stop


def back_icon():
    """a bent arrow: back to the first value. Drawn here, because not every Windows font has one"""
    if not hasattr(back_icon, "now"):
        back_icon.now = QIcon()
        for mode, c in ((QIcon.Normal, "#d4d6d2"), (QIcon.Disabled, "#5f6260")):
            p = QPixmap(42, 42); p.fill(Qt.transparent); q = QPainter(p); q.setRenderHint(QPainter.Antialiasing); q.setPen(QPen(QColor(c), 4.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)); q.drawArc(QRectF(8, 9, 26, 26), -120*16, 270*16); q.drawPolyline([QPointF(6, 8), QPointF(8.5, 19), QPointF(19, 17.5)]); q.end(); back_icon.now.addPixmap(p, mode)
    return back_icon.now
def turn_icon(back=True):
    """the bent arrow of Undo (back) and its mirror image for Redo, bright also when the button is off"""
    kept = turn_icon.__dict__.setdefault("now", {})
    if back not in kept:
        kept[back] = QIcon()
        for mode, c in ((QIcon.Normal, "#ffffff"), (QIcon.Disabled, "#7f827f")):
            p = QPixmap(48, 48); p.fill(Qt.transparent); q = QPainter(p); q.setRenderHint(QPainter.Antialiasing)
            if not back: q.translate(48, 0); q.scale(-1, 1)
            q.setPen(QPen(QColor(c), 4.6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)); w = QPainterPath(QPointF(9, 18)); w.lineTo(29, 18); w.cubicTo(45, 18, 45, 40, 29, 40); w.lineTo(19, 40); q.drawPath(w); q.drawPolyline([QPointF(17, 8), QPointF(7, 18), QPointF(17, 28)]); q.end(); kept[back].addPixmap(p, mode)
    return kept[back]
def label(text, name="", wrap=True):
    w = QLabel(text); w.setObjectName(name); w.setWordWrap(wrap); return w
def tip(text, key=""): return f"{text}\nKey: {key}" if text and key else f"Key: {key}" if key else text
def button(text, do, name="", tip_="", key=""):
    b = QPushButton(text); b.setObjectName(name); b.setCursor(Qt.PointingHandCursor); b.setToolTip(tip(tip_, key)); b.clicked.connect(lambda *_: do()); return b
def row(*items, gap=6):
    h = QHBoxLayout(); h.setSpacing(gap); h.setContentsMargins(0, 0, 0, 0)
    for i in items: h.addWidget(i) if isinstance(i, QWidget) else h.addLayout(i) if i is not None else h.addStretch()
    return h
def grid(items, cols=2, gap=6):
    g = QGridLayout(); g.setSpacing(gap)
    for i, b in enumerate(items): g.addWidget(b, i//cols, i % cols)
    for c in range(cols): g.setColumnStretch(c, 1)
    return g
def inner(gap=8, top=0):
    """an empty box and its layout"""
    w = QWidget(); w.setObjectName("inner"); v = QVBoxLayout(w); v.setContentsMargins(0, top, 0, 0); v.setSpacing(gap); return w, v


class Slide(QWidget):
    """name, number field, back to the start value, and a slider under them. slider: whole steps; the number shown = steps * by, or vals[step].
    exact(number): typed into the field, finer than the slider can show"""
    exact = Signal(float)
    def __init__(self, name, lo, hi, unit="", by=1., start=None, decimals=0, tip_="", big=True, vals=None):
        super().__init__(); self.by, self.start, self.vals = by, start, vals; v = QVBoxLayout(self); v.setContentsMargins(0, 0, 0, 0); v.setSpacing(3); self.slider = QSlider(Qt.Horizontal); self.slider.setRange(lo, hi); self.slider.setPageStep(max(1, (hi-lo)//10)); self.name = label(name, "h2" if big else "", False); self.name.setToolTip(tip_); self.slider.setAccessibleName(name)
        self.box = QDoubleSpinBox(); self.box.setButtonSymbols(QDoubleSpinBox.NoButtons); self.box.setDecimals(decimals); self.box.setRange(self.shown(lo), self.shown(hi)); self.box.setSuffix(unit); self.box.setSingleStep(by if not vals else 1); self.box.setFixedWidth(82); self.box.setAlignment(Qt.AlignRight); self.box.setKeyboardTracking(False); self.box.setToolTip("Type the exact number."); self.box.setAccessibleName(name)
        self.back = QPushButton(); self.back.setIcon(back_icon()); self.back.setIconSize(QSize(14, 14)); self.back.setObjectName("flat"); self.back.setFixedWidth(26); self.back.setCursor(Qt.PointingHandCursor); self.back.setToolTip("Back to the first value"); self.back.setAccessibleName(f"{name}: back to the first value"); self.back.clicked.connect(self.reset); v.addLayout(row(self.name, None, self.back, self.box)); v.addWidget(self.slider)
        self.slider.valueChanged.connect(self._slid); self.box.valueChanged.connect(self._typed); self.back.setVisible(start is not None); self._slid(self.slider.value())
        for w in (self.slider, self.box): w.installEventFilter(self); w.setFocusPolicy(Qt.StrongFocus)
    def shown(self, x): return self.vals[x] if self.vals else x*self.by
    def step(self, x): return min(range(len(self.vals)), key=lambda i: abs(self.vals[i]-x)) if self.vals else round(x/self.by)
    def eventFilter(self, w, e):
        if e.type() == e.Type.Wheel: e.ignore(); return True        # the page scrolls: a slider under the mouse must not change
        return False
    def _field(self, x): self.box.blockSignals(True); self.box.setValue(x); self.box.blockSignals(False); self._mark()
    def _slid(self, x): self._field(self.shown(x))
    def _typed(self, x):
        self.slider.setValue(self.step(x))
        if self.vals: self._slid(self.slider.value())
        else: self._field(x); self.exact.emit(x)
    def show_exact(self, x):
        """both controls show this number; nobody is told"""
        self.slider.blockSignals(True); self.slider.setValue(self.step(x)); self.slider.blockSignals(False); self._field(x)
    def _mark(self): self.back.setEnabled(self.start is not None and self.slider.value() != round(self.start))
    def set_start(self, x): self.start = x; self.back.setVisible(x is not None); self._mark()
    def reset(self): self.slider.setValue(round(self.start)) if self.start is not None else None; self._slid(self.slider.value())


class Choices(QWidget):
    """a row of buttons of which one is chosen; long names go below each other"""
    picked = Signal(object)
    def __init__(self, choices, cols=None):
        super().__init__(); long = max(len(n) for v, n in choices if v != "auto"); cols = cols or (1 if long > 32 else 2 if long > 13 or len(choices) > 3 else len(choices)); self.group = QButtonGroup(self); self.group.setExclusive(True); self.of = {}
        for i, (v, n) in enumerate(choices): b = QPushButton(n); b.setObjectName("seg"); b.setCheckable(True); b.setCursor(Qt.PointingHandCursor); b.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding); b.clicked.connect(lambda _=0, v=v: self.picked.emit(v)); self.group.addButton(b, i); self.of[v] = b
        g = grid(list(self.of.values()), cols, 4); g.setContentsMargins(0, 0, 0, 0); self.setLayout(g)
    def choose(self, v):
        if v in self.of: self.of[v].setChecked(True)
    def text(self, v, t):
        if v in self.of: self.of[v].setText(t)


class Fold(QWidget):
    """a title that opens and closes what is below it; it stays as it was left"""
    def __init__(self, title, key=None, open_=True):
        super().__init__(); self.title, self.key, self.more = title, key, ""; v = QVBoxLayout(self); v.setContentsMargins(0, 0, 0, 0); v.setSpacing(4); self.head = QPushButton(title); self.head.setObjectName("fold"); self.head.setCursor(Qt.PointingHandCursor); self.head.clicked.connect(lambda *_: self.set_open(not self.open)); v.addWidget(self.head)
        self.body, self.box = inner(4); v.addWidget(self.body); self.open = None; self.set_open(memory().get("folds", {}).get(key, open_) if key else open_, False)
    def set_open(self, on, keep=True):
        self.open = bool(on); self.body.setVisible(self.open); self.head.update()
        if self.key and keep: remember("folds", {**memory().get("folds", {}), self.key: self.open})
    def set_more(self, text, color="#b6b8b4"):
        """a short word at the right end of the title"""
        self.more, self.color = text, color; self.head.update()
    def paint_head(self, e):
        QPushButton.paintEvent(self.head, e); q = QPainter(self.head); q.setRenderHint(QPainter.Antialiasing); y = self.head.height()/2+1; q.setPen(QPen(QColor("#b6b8b4"), 1.8)); a = [(5, -2), (9, 2), (13, -2)] if self.open else [(7, -4), (11, 0), (7, 4)]
        q.drawPolyline([QPointF(x, y+d) for x, d in a])
        if self.more: q.setPen(QColor(self.color)); f = QFont(self.head.font()); f.setBold(False); f.setPixelSize(12); q.setFont(f); w = q.fontMetrics(); left = 28+self.head.fontMetrics().horizontalAdvance(self.title); r = self.head.rect().adjusted(left, 2, -4, 0); q.drawText(r, Qt.AlignVCenter | Qt.AlignRight, w.elidedText(self.more, Qt.ElideRight, r.width()))
    def showEvent(self, e): self.head.paintEvent = self.paint_head; super().showEvent(e)


class PartRow(QPushButton):
    """one part in the list: its color on the car, its name, and how sure the search is"""
    def __init__(self, name, color):
        super().__init__(name); self.name, self.color, self.state, self.tone, self.faint = name, QColor.fromRgbF(*color), "", MISSING, False; self.setObjectName("pick"); self.setCheckable(True); self.setCursor(Qt.PointingHandCursor); self.setFixedHeight(31); self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
    def set_state(self, state, tone, faint=False):
        if (state, tone, faint) != (self.state, self.tone, self.faint): self.state, self.tone, self.faint = state, tone, faint; self.setText(f"{self.name}\n{state}"); self.setAccessibleName(f"{self.name}: {state}"); self.update()
    def paintEvent(self, _):
        o = QStyleOptionButton(); self.initStyleOption(o); o.text = ""; q = QPainter(self); self.style().drawControl(QStyle.CE_PushButton, o, q, self); q.setRenderHint(QPainter.Antialiasing); h = self.height(); q.setPen(Qt.NoPen); q.setBrush(self.color if self.tone != MISSING else QColor("#5a5d5b")); q.drawEllipse(QPointF(15, h/2), 4.5, 4.5)
        f = QFont(self.font()); small = QFont(f); small.setPixelSize(12); q.setFont(small); w = q.fontMetrics().horizontalAdvance(self.state); q.setPen(QColor(self.tone)); q.drawText(QRectF(0, 0, self.width()-10, h), Qt.AlignVCenter | Qt.AlignRight, self.state); q.setFont(f); q.setPen(QColor("#b6b8b4" if self.faint else "#f2f2ee")); q.drawText(QRectF(28, 0, self.width()-w-46, h), Qt.AlignVCenter | Qt.AlignLeft, q.fontMetrics().elidedText(self.name, Qt.ElideRight, max(10, self.width()-w-46)))


class StepRow(QPushButton):
    """one line of "What to do next": a ring, filled with a tick when it is done"""
    def __init__(self, text, do): super().__init__(text); self.done = self.now = False; self.setObjectName("task"); self.setCursor(Qt.PointingHandCursor); self.clicked.connect(lambda *_: do())
    def set(self, done, now): self.done, self.now = done, now; self.setAccessibleName(self.text()+(": done" if done else "")); self.update()
    def paintEvent(self, e):
        super().paintEvent(e); q = QPainter(self); q.setRenderHint(QPainter.Antialiasing); c = QPointF(18, self.height()/2); q.setPen(QPen(QColor(GOOD if self.done else ACCENT if self.now else "#858885"), 1.8)); q.setBrush(QColor(GOOD) if self.done else Qt.NoBrush); q.drawEllipse(c, 7, 7)
        if self.done: q.setPen(QPen(QColor("#1c1d1d"), 2)); q.drawPolyline([c+QPointF(-3.2, .2), c+QPointF(-.8, 2.6), c+QPointF(3.4, -2.4)])
        elif self.now: q.setPen(Qt.NoPen); q.setBrush(QColor(ACCENT)); q.drawEllipse(c, 3, 3)


class CarRow(QStyledItemDelegate):
    """a car in the list: picture, name in up to two lines, how it stands. The item holds: text = name, new line, state; UserRole+1 = color of the state"""
    H = 64
    def sizeHint(self, o, i): return QSize(100, self.H)
    @staticmethod
    def split(m, name, w):
        if m.horizontalAdvance(name) <= w: return [name]
        a = ""
        for word in name.split():
            if m.horizontalAdvance((a+" "+word).strip()) > w: break
            a = (a+" "+word).strip()
        return [a, name[len(a):].strip()] if a else [name]
    def paint(self, q, o, i):
        q.save(); q.setRenderHint(QPainter.Antialiasing); q.setRenderHint(QPainter.SmoothPixmapTransform); r = QRectF(o.rect).adjusted(1, 2, -1, -2); on = bool(o.state & QStyle.State_Selected); over = bool(o.state & QStyle.State_MouseOver); q.setPen(QPen(QColor(ACCENT), 1) if on else Qt.NoPen); q.setBrush(QColor(CHOSEN if on else HOVER if over else "#00000000")); q.drawRoundedRect(r, 7, 7); icon = i.data(Qt.DecorationRole); p = QRectF(r.x()+6, r.y()+6, 84, 48); path = QPainterPath(); path.addRoundedRect(p, 5, 5); q.save(); q.setClipPath(path); q.fillRect(p, QColor("#1c1d1d"))
        if icon and not icon.isNull(): q.drawPixmap(p.toRect(), icon.pixmap(QSize(168, 96)))
        q.restore(); name, _, state = (i.data(Qt.DisplayRole) or "").partition("\n"); f = QFont(o.font); f.setWeight(QFont.DemiBold); q.setFont(f); m = QFontMetrics(f); x = p.right()+10; w = r.right()-x-6; lines = self.split(m, name, w)
        while m.horizontalAdvance(lines[-1]) > w and " " in name: name = name.split(" ", 1)[1]; lines = self.split(m, name, w)      # too long for two lines: without the first words, so that the end can be read
        small = QFont(o.font); small.setPixelSize(12); h = m.height(); s = QFontMetrics(small).height(); y = r.center().y()-(h*len(lines)+s+1)/2; q.setPen(QColor("#f2f2ee"))
        for t in lines: q.drawText(QRectF(x, y, w, h), Qt.AlignLeft | Qt.AlignVCenter, m.elidedText(t, Qt.ElideRight, int(w))); y += h
        q.setFont(small); q.setPen(QColor(i.data(Qt.UserRole+1) or MISSING)); q.drawText(QRectF(x, y+1, w, s), Qt.AlignLeft | Qt.AlignVCenter, QFontMetrics(small).elidedText(state, Qt.ElideRight, int(w))); q.restore()


# ---- the small line drawings of the menu, our own, on a field of 24 x 24 ----
# l = line through points, p = closed shape, c = circle (x, y, r), r = box (x, y, w, h, corner), a = arc (x, y, r, from, degrees), d = dot (x, y, r)
GLYPHS = {
 "home": [("l", 3, 11, 12, 4, 21, 11), ("l", 5.5, 10, 5.5, 20, 18.5, 20, 18.5, 10), ("l", 10, 20, 10, 14.5, 14, 14.5, 14, 20)],
 "car": [("p", 3, 16.5, 3, 12.5, 6, 11.5, 8.5, 7, 16, 7, 18.5, 11.5, 21, 12.5, 21, 16.5), ("l", 6, 11.5, 18.5, 11.5), ("c", 7.5, 17, 2), ("c", 16.5, 17, 2)],
 "overview": [("r", 3.5, 3.5, 7.5, 7.5, 1.5), ("r", 13, 3.5, 7.5, 7.5, 1.5), ("r", 3.5, 13, 7.5, 7.5, 1.5), ("r", 13, 13, 7.5, 7.5, 1.5)],
 "identity": [("r", 3, 5, 18, 14, 2.5), ("c", 8.5, 10.5, 2), ("a", 8.5, 16.5, 3.2, 20, 140), ("l", 13.5, 10, 18, 10), ("l", 13.5, 13.5, 18, 13.5)],
 "colors": [("p", 12, 3, 17.5, 10.5, 18.5, 14, 17.5, 17, 15, 19.5, 12, 20.5, 9, 19.5, 6.5, 17, 5.5, 14, 6.5, 10.5), ("a", 12, 14.5, 3.3, 200, 90)],
 "parts": [("p", 4, 7, 9.5, 7, 9.5, 5.5, 11, 3.5, 13, 3.5, 14.5, 5.5, 14.5, 7, 20, 7, 20, 12, 18.5, 12, 16.5, 13.5, 16.5, 15.5, 18.5, 17, 20, 17, 20, 20.5, 4, 20.5)],
 "wheels": [("c", 12, 12, 9), ("c", 12, 12, 2.3), ("l", 12, 3, 12, 9.7), ("l", 12, 14.3, 12, 21), ("l", 3, 12, 9.7, 12), ("l", 14.3, 12, 21, 12)],
 "liveries": [("r", 3, 5, 18, 14, 2.5), ("l", 7, 19, 14, 5), ("l", 12, 19, 19, 5)],
 "modelparts": [("p", 3, 6, 9, 6, 11, 8.5, 21, 8.5, 21, 19.5, 3, 19.5), ("l", 3, 11.5, 21, 11.5)],
 "structure": [("r", 8.5, 3.5, 7, 5, 1.2), ("r", 3, 15.5, 7, 5, 1.2), ("r", 14, 15.5, 7, 5, 1.2), ("l", 12, 8.5, 12, 12), ("l", 6.5, 15.5, 6.5, 12, 17.5, 12, 17.5, 15.5)],
 "pivots": [("c", 12, 12, 6), ("d", 12, 12, 1.8), ("l", 12, 2.5, 12, 6), ("l", 12, 18, 12, 21.5), ("l", 2.5, 12, 6, 12), ("l", 18, 12, 21.5, 12)],
 "skeleton": [("c", 5.5, 6, 2.3), ("c", 18.5, 7.5, 2.3), ("c", 10.5, 18, 2.3), ("c", 18.5, 17, 2.3), ("l", 7.7, 6.3, 16.2, 7.3), ("l", 6.5, 8.1, 9.7, 15.9), ("l", 12.8, 17.8, 16.2, 17.2), ("l", 18.5, 9.8, 18.5, 14.7)],
 "collisions": [("p", 12, 3, 20, 6, 19.5, 13, 17, 17.5, 12, 21, 7, 17.5, 4.5, 13, 4, 6), ("l", 8.5, 12, 11, 14.5, 15.5, 9.5)],
 "destruction": [("p", 13.5, 2.5, 5, 13.5, 11, 13.5, 10, 21.5, 19, 10, 13, 10)],
 "handling": [("a", 12, 13, 9, -20, 220), ("l", 12, 13, 16.5, 8.5), ("d", 12, 13, 1.7), ("l", 4.5, 18, 6, 18), ("l", 18, 18, 19.5, 18)],
 "upgrades": [("l", 6, 13, 12, 7, 18, 13), ("l", 6, 19, 12, 13, 18, 19), ("l", 6, 4, 18, 4)],
 "audio": [("p", 4, 9.5, 8, 9.5, 13, 5, 13, 19, 8, 14.5, 4, 14.5), ("a", 13, 12, 4, -55, 110), ("a", 13, 12, 7.5, -55, 110)],
 "lights": [("c", 12, 12, 4), ("l", 12, 2.5, 12, 5), ("l", 12, 19, 12, 21.5), ("l", 2.5, 12, 5, 12), ("l", 19, 12, 21.5, 12), ("l", 5.3, 5.3, 7, 7), ("l", 17, 17, 18.7, 18.7), ("l", 5.3, 18.7, 7, 17), ("l", 17, 7, 18.7, 5.3)],
 "cockpit": [("c", 12, 12, 9), ("c", 12, 12, 2.3), ("l", 3.2, 11, 9.7, 12), ("l", 14.3, 12, 20.8, 11), ("l", 12, 14.3, 12, 21)],
 "materials": [("c", 12, 12, 9), ("a", 12, 12, 5.5, 100, 80), ("a", 10.5, 13.5, 9, -35, 55)],
 "curated": [("p", 12, 3, 14.6, 8.8, 21, 9.5, 16.2, 13.8, 17.6, 20.2, 12, 16.8, 6.4, 20.2, 7.8, 13.8, 3, 9.5, 9.4, 8.8)],
 "drive": [("c", 12, 12, 9), ("p", 10, 8, 16.5, 12, 10, 16)],
 "tests": [("l", 3.5, 6, 5.3, 8, 8.5, 4.5), ("l", 3.5, 13, 5.3, 15, 8.5, 11.5), ("l", 3.5, 20, 8, 20), ("l", 12, 6.5, 20.5, 6.5), ("l", 12, 13.5, 20.5, 13.5), ("l", 12, 20, 20.5, 20)],
 "build": [("l", 12, 3, 12, 14.5), ("l", 7, 10, 12, 15, 17, 10), ("l", 4, 16, 4, 20.5, 20, 20.5, 20, 16)],
 "logs": [("c", 12, 12, 9), ("l", 12, 7, 12, 12.5, 15.5, 14.5)],
 "search": [("c", 10.5, 10.5, 6.5), ("l", 15.5, 15.5, 20.5, 20.5)],
 "full": [("l", 4, 9, 4, 4, 9, 4), ("l", 15, 4, 20, 4, 20, 9), ("l", 20, 15, 20, 20, 15, 20), ("l", 9, 20, 4, 20, 4, 15)],
 "left": [("l", 14.5, 5.5, 8, 12, 14.5, 18.5)], "right": [("l", 9.5, 5.5, 16, 12, 9.5, 18.5)],
 "removed": [("l", 4, 7, 20, 7), ("l", 9, 7, 9.5, 4, 14.5, 4, 15, 7), ("p", 6, 7, 7, 20.5, 17, 20.5, 18, 7), ("l", 10, 11, 10.3, 17), ("l", 14, 11, 13.7, 17)],
 "guide": [("c", 12, 12, 9), ("a", 12, 9.8, 2.9, -62, 242), ("l", 13.3, 12.3, 12, 13.6, 12, 14.4), ("d", 12, 17, 1.1)],
 "page": [("r", 5, 3.5, 14, 17, 2), ("l", 8.5, 9, 15.5, 9), ("l", 8.5, 13, 15.5, 13)],
}
def glyph(q, name, rect, color, width=1.7):
    """draws one line drawing into rect"""
    q.save(); q.setRenderHint(QPainter.Antialiasing); q.translate(rect.x(), rect.y()); q.scale(rect.width()/24, rect.height()/24); c = QColor(color); pen = QPen(c, width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    for kind, *v in GLYPHS.get(name, GLYPHS["page"]):
        q.setPen(pen); q.setBrush(Qt.NoBrush); pts = [QPointF(v[i], v[i+1]) for i in range(0, len(v)-1, 2)]
        if kind == "l": q.drawPolyline(pts)
        elif kind == "p": q.drawPolygon(pts)
        elif kind == "c": q.drawEllipse(QPointF(v[0], v[1]), v[2], v[2])
        elif kind == "d": q.setPen(Qt.NoPen); q.setBrush(c); q.drawEllipse(QPointF(v[0], v[1]), v[2], v[2])
        elif kind == "r": q.drawRoundedRect(QRectF(*v[:4]), v[4], v[4])
        elif kind == "a": q.drawArc(QRectF(v[0]-v[2], v[1]-v[2], 2*v[2], 2*v[2]), int(v[3]*16), int(v[4]*16))
    q.restore()
def glyph_icon(name, color="#d4d6d2", size=16):
    kept = glyph_icon.__dict__.setdefault("now", {}); k = (name, color, size)
    if k not in kept:
        kept[k] = QIcon()
        for mode, c in ((QIcon.Normal, color), (QIcon.Disabled, "#7f827f")):
            p = QPixmap(size*3, size*3); p.fill(Qt.transparent); q = QPainter(p); glyph(q, name, QRectF(0, 0, size*3, size*3), c); q.end(); kept[k].addPixmap(p, mode)
    return kept[k]


class MenuItem(QPushButton):
    """one line of the left menu: line drawing, name, and at the right end a small number or word. Grey with a reason when the page is not for this car"""
    def __init__(self, text, name, do=None, tip_="", checkable=True):
        super().__init__(text); self.glyph, self.more, self.color = name, "", "#ffa15c"; self.setCheckable(checkable); self.setCursor(Qt.PointingHandCursor); self.setFixedHeight(29); self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed); self.setToolTip(tip_); self.setFocusPolicy(Qt.TabFocus)
        if do: self.clicked.connect(lambda *_: do())
    def set_more(self, text="", color="#ffa15c"):
        if (text, color) != (self.more, self.color): self.more, self.color = text, color; self.update()
    def sizeHint(self): return QSize(150, self.height() if self.minimumHeight() == self.maximumHeight() else 29)
    def set_tall(self, h):
        if h != self.maximumHeight(): self.setFixedHeight(h); self.updateGeometry()
    def paintEvent(self, _):
        q = QPainter(self); q.setRenderHint(QPainter.Antialiasing); r = QRectF(self.rect()).adjusted(6, 1, -6, -1); on = self.isChecked(); ok = self.isEnabled(); over = self.underMouse() and ok; q.setPen(QPen(QColor("#b8a49c"), 1) if self.hasFocus() and self.window().focusWidget() is self else Qt.NoPen); q.setBrush(QColor(CHOSEN if on else HOVER if over else "#00000000")); q.drawRoundedRect(r, 7, 7)
        if on: q.setPen(Qt.NoPen); q.setBrush(QColor(ACCENT)); q.drawRoundedRect(QRectF(r.x(), r.y()+5, 3, r.height()-10), 1.5, 1.5)
        glyph(q, self.glyph, QRectF(r.x()+10, r.center().y()-8.5, 17, 17), "#5c5c5c" if not ok else "#ffc61a" if on else "#b7b7b7")
        f = QFont(self.font()); f.setWeight(QFont.DemiBold if on else QFont.Normal); q.setFont(f); q.setPen(QColor("#666666" if not ok else "#ffffff" if on else "#f2f2ee")); w = 0
        if self.more:
            small = QFont(self.font()); small.setPixelSize(12); w = QFontMetrics(small).horizontalAdvance(self.more)+10
        q.drawText(r.adjusted(36, 0, -6-w, 0), Qt.AlignLeft | Qt.AlignVCenter, QFontMetrics(f).elidedText(self.text(), Qt.ElideRight, int(r.width()-42-w)))
        if self.more: q.setFont(small); q.setPen(QColor(self.color)); q.drawText(r.adjusted(0, 0, -8, 0), Qt.AlignRight | Qt.AlignVCenter, self.more)


class CarTile(QStyledItemDelegate):
    """a car on the start page: picture above, name and how it stands below. Same data as CarRow"""
    def sizeHint(self, o, i): g = o.widget.gridSize() if o.widget is not None else QSize(); return g if g.width() > 0 else QSize(240, 190)
    def paint(self, q, o, i):
        q.save(); q.setRenderHint(QPainter.Antialiasing); q.setRenderHint(QPainter.SmoothPixmapTransform); r = QRectF(o.rect).adjusted(0, 0, -12, -12); on = bool(o.state & QStyle.State_Selected); over = bool(o.state & QStyle.State_MouseOver)
        shape = QPainterPath(); shape.addRoundedRect(r, 10, 10); q.fillPath(shape, QColor(HOVER if over else CARD)); ph = round(r.width()*9/16); p = QRectF(r.x(), r.y(), r.width(), ph); q.save(); q.setClipPath(shape); q.fillRect(p, QColor("#1c1d1d")); icon = i.data(Qt.DecorationRole)
        if icon and not icon.isNull():
            px = icon.pixmap(QSize(312, 176)); q.drawPixmap(p, px, QRectF(px.rect()))
        else: glyph(q, "car", QRectF(p.center().x()-28, p.center().y()-28, 56, 56), "#505050", 1.2)
        q.restore(); q.setPen(QPen(QColor(ACCENT if over or (on and o.state & QStyle.State_HasFocus) else "#3b3d3c"), 1)); q.setBrush(Qt.NoBrush); q.drawPath(shape)
        name, _, state = (i.data(Qt.DisplayRole) or "").partition("\n"); f = QFont(o.font); f.setPixelSize(14); f.setWeight(QFont.DemiBold); m = QFontMetrics(f); x = r.x()+12; w = r.width()-24; y = p.bottom()+9; q.setFont(f); q.setPen(QColor("#f2f2ee")); q.drawText(QRectF(x, y, w, m.height()), Qt.AlignLeft | Qt.AlignVCenter, m.elidedText(name, Qt.ElideRight, int(w)))
        small = QFont(o.font); small.setPixelSize(12); s = QFontMetrics(small); y += m.height()+4; c = QColor(i.data(Qt.UserRole+1) or MISSING); q.setPen(Qt.NoPen); q.setBrush(c); q.drawEllipse(QPointF(x+4, y+s.height()/2), 3.5, 3.5); q.setFont(small); q.setPen(c); q.drawText(QRectF(x+14, y, w-14, s.height()), Qt.AlignLeft | Qt.AlignVCenter, s.elidedText(state, Qt.ElideRight, int(w-14))); q.restore()


class Banner(QFrame):
    """the top of the start page: "Add a car", over our own drawing of a garage in the evening"""
    def __init__(self):
        super().__init__(); self.setMinimumHeight(150); self.setMaximumHeight(170); v = QVBoxLayout(self); v.setContentsMargins(24, 16, 24, 16); v.setSpacing(6); v.addStretch()
        self.title = QLabel("Add a car"); self.title.setStyleSheet("font-size: 24px; font-weight: 700; color: #ffffff; background: transparent"); v.addWidget(self.title)
        self.say = QLabel("A GTA 5 or FiveM car file, or a car that somebody shared. You can also drop it on this window."); self.say.setStyleSheet("color: #e4d9d4; background: transparent"); self.say.setWordWrap(True); self.say.setMaximumWidth(430); v.addWidget(self.say); self.buttons = QHBoxLayout(); self.buttons.setSpacing(8); v.addLayout(self.buttons); v.addStretch()
    def add(self, *widgets): [self.buttons.addWidget(w) for w in widgets]; self.buttons.addStretch()
    def paintEvent(self, _):
        q = QPainter(self); q.setRenderHint(QPainter.Antialiasing); r = QRectF(self.rect()); shape = QPainterPath(); shape.addRoundedRect(r, 12, 12); q.setClipPath(shape); W, H = r.width(), r.height()
        g = QLinearGradient(0, 0, W, 0); g.setColorAt(0, QColor("#2f2f2f")); g.setColorAt(.45, QColor("#2b2029")); g.setColorAt(1, QColor("#5a2a22")); q.fillRect(r, g)
        floor = H*.74
        # the light under a half open garage door on the right
        door = QRectF(W-min(430, W*.52), H*.08, min(400, W*.48), floor-H*.08); glow = QRadialGradient(QPointF(door.center().x(), floor), door.width()*.75); glow.setColorAt(0, QColor(255, 158, 92, 210)); glow.setColorAt(.55, QColor(226, 85, 47, 70)); glow.setColorAt(1, QColor(226, 85, 47, 0)); q.fillRect(QRectF(door.x()-90, door.y(), door.width()+180, H), glow)
        q.setPen(Qt.NoPen); q.setBrush(QColor(20, 16, 24, 190))
        for k in range(5): q.drawRect(QRectF(door.x(), door.y()+k*H*.078, door.width(), H*.064))
        q.fillRect(QRectF(0, floor, W, H-floor), QColor(14, 13, 19, 235)); q.setPen(QPen(QColor(226, 85, 47, 90), 1))
        for k in range(-7, 8): q.drawLine(QPointF(door.center().x()+k*26, floor+1), QPointF(door.center().x()+k*92, H))
        q.drawLine(QPointF(0, floor), QPointF(W, floor))
        # a low car seen from the side, dark against the light
        s = min(2.7, door.width()/130); ox, oy = door.center().x()-50*s, floor+4; at = lambda x, y: QPointF(ox+x*s, oy-y*s)
        body = [(1, 7), (3, 12), (18, 18), (30, 20), (47, 29), (59, 29), (80, 23), (98, 21), (99, 8), (86, 7), (85, 12), (80, 15), (73, 13), (71, 7), (30, 7), (28, 13), (21, 15), (15, 12), (14, 7)]
        q.setPen(QPen(QColor("#ffc61a"), 1.6)); q.setBrush(QColor("#181818")); q.drawPolygon(QPolygonF([at(*p) for p in body])); q.setPen(Qt.NoPen); q.setBrush(QColor(255, 170, 120, 90)); q.drawPolygon(QPolygonF([at(*p) for p in [(34, 20.5), (47.5, 27), (58, 27), (71, 22)]]))
        for x in (21.5, 79): c = at(x, 7); q.setPen(QPen(QColor("#6a5a5c"), 1.4)); q.setBrush(QColor("#111111")); q.drawEllipse(c, 7.2*s, 7.2*s); q.setBrush(Qt.NoBrush); q.setPen(QPen(QColor("#c9a89c"), 1.2)); q.drawEllipse(c, 4.3*s, 4.3*s); [q.drawLine(c, c+QPointF(4.3*s*a, 4.3*s*b)) for a, b in ((0, -1), (.95, -.31), (.59, .81), (-.59, .81), (-.95, -.31))]
        shade = QLinearGradient(0, 0, min(W, 520), 0); shade.setColorAt(0, QColor(25, 22, 33, 235)); shade.setColorAt(.75, QColor(25, 22, 33, 120)); shade.setColorAt(1, QColor(25, 22, 33, 0)); q.fillRect(QRectF(0, 0, min(W, 520), H), shade)


class Mark(QWidget):
    """the small sign of the launcher: a car seen from the front, in an orange square"""
    def __init__(self, size=32): super().__init__(); self.setFixedSize(size, size)
    def paintEvent(self, _):
        q = QPainter(self); q.setRenderHint(QPainter.Antialiasing); n = self.width(); g = QLinearGradient(0, 0, n, n); g.setColorAt(0, QColor("#f0764a")); g.setColorAt(1, QColor("#c23d17")); q.setPen(Qt.NoPen); q.setBrush(g); q.drawRoundedRect(QRectF(0, 0, n, n), n*.26, n*.26)
        k = n/24; P = lambda *v: QPolygonF([QPointF(v[i]*k, v[i+1]*k) for i in range(0, len(v), 2)]); q.setBrush(QColor("#ffffff")); q.drawPolygon(P(5, 17.5, 5, 12.5, 7, 11.5, 8.8, 6.5, 15.2, 6.5, 17, 11.5, 19, 12.5, 19, 17.5)); q.setBrush(QColor("#c94a22")); q.drawPolygon(P(8.6, 11.2, 9.8, 8, 14.2, 8, 15.4, 11.2)); q.drawRoundedRect(QRectF(6.4*k, 13.2*k, 3.4*k, 1.8*k), k, k); q.drawRoundedRect(QRectF(14.2*k, 13.2*k, 3.4*k, 1.8*k), k, k); q.setBrush(QColor("#ffffff")); q.drawRoundedRect(QRectF(6*k, 17*k, 3*k, 2.6*k), .8*k, .8*k); q.drawRoundedRect(QRectF(15*k, 17*k, 3*k, 2.6*k), .8*k, .8*k)



class CarGrid(QListWidget):
    """the cars of the start page, as many side by side as fit. keyed = an arrow key is moving the choice: then nothing opens"""
    def __init__(self):
        super().__init__(); self.keyed = False; self.setViewMode(QListWidget.IconMode); self.setMovement(QListWidget.Static); self.setResizeMode(QListWidget.Adjust); self.setUniformItemSizes(True); self.setMouseTracking(True); self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff); self.setVerticalScrollMode(QListWidget.ScrollPerPixel); self.setAccessibleName("Your cars"); self.setStyleSheet("QListWidget{background:transparent;border:none} QListWidget::item{padding:0;margin:0;background:transparent}"); self.verticalScrollBar().setSingleStep(24)
    def widths(self):
        w = self.viewport().width()-2; n = max(1, w//256); cell = max(200, w//n); g = QSize(cell, round((cell-12)*9/16)+56+12)
        if g != self.gridSize(): self.setGridSize(g)
    def resizeEvent(self, e): super().resizeEvent(e); self.widths()
    def showEvent(self, e): super().showEvent(e); self.widths()
    def keyPressEvent(self, e):
        self.keyed = e.key() in (Qt.Key_Left, Qt.Key_Right, Qt.Key_Up, Qt.Key_Down, Qt.Key_Home, Qt.Key_End, Qt.Key_PageUp, Qt.Key_PageDown)
        try: super().keyPressEvent(e)
        finally: self.keyed = False


class ViewBar(QFrame):
    """the line under the 3D view: the views (first) and the switches (second), side by side when there is room, else one over the other"""
    def __init__(self):
        super().__init__(); self.setObjectName("viewbar"); self.box = QBoxLayout(QBoxLayout.TopToBottom, self); self.box.setContentsMargins(10, 6, 10, 6); self.box.setSpacing(6); self.groups = []
        for _ in range(2):
            w = QWidget(); o = QHBoxLayout(w); o.setContentsMargins(0, 0, 0, 0); o.addStretch(); h = QHBoxLayout(); h.setSpacing(4); o.addLayout(h); o.addStretch(); self.box.addWidget(w); self.groups.append((w, h))
        self.first, self.second = self.groups[0][1], self.groups[1][1]
    def fit(self):
        want = sum(h.sizeHint().width() for _, h in self.groups)+40; d = QBoxLayout.LeftToRight if self.width() >= want else QBoxLayout.TopToBottom
        if d != self.box.direction(): self.box.setDirection(d)
    def resizeEvent(self, e): super().resizeEvent(e); self.fit()


class Note(QFrame):
    """one short sentence that needs a look, with a button that opens the right tool"""
    def __init__(self, text, name="", do=None):
        super().__init__(); self.setObjectName("note"); v = QVBoxLayout(self); v.setContentsMargins(10, 8, 10, 8); v.setSpacing(6); self.text = label(text, "warn"); v.addWidget(self.text)
        if do: b = button(name, do); b.setObjectName("view"); v.addLayout(row(b, None))


class Float(QFrame):
    """a card over the car: what to do when a build is done. It never blocks the window"""
    def __init__(self, parent):
        super().__init__(parent); self.setObjectName("float"); v = QVBoxLayout(self); v.setContentsMargins(18, 14, 18, 14); v.setSpacing(8); self.title = label("", "h1"); self.text = label(""); self.small = label("", "small"); [v.addWidget(x) for x in (self.title, self.text, self.small)]; self.box = QHBoxLayout(); self.box.setSpacing(6); v.addLayout(self.box); self.hide()
    def say(self, title, text="", small="", buttons=()):
        """buttons: made with button()"""
        self.title.setText(title); self.text.setText(text); self.text.setVisible(bool(text)); self.small.setText(small); self.small.setVisible(bool(small)); emptied(self.box); self.box.addStretch(); [self.box.addWidget(b) for b in buttons]; self.show(); self.place(); self.raise_()
    def place(self):
        r = self.parentWidget().rect(); w = min(460, r.width()-32); self.setFixedWidth(max(w, 200)); self.layout().activate(); h = self.layout().totalHeightForWidth(self.width()); self.setFixedHeight(max(h, 40)); self.move((r.width()-self.width())//2, max(8, r.height()-self.height()-18))


def emptied(layout):
    """takes everything out of a layout"""
    while layout.count():
        i = layout.takeAt(0)
        if i.widget(): i.widget().hide(); i.widget().deleteLater()
        elif i.layout(): emptied(i.layout())
def later(ms, do, parent): t = QTimer(parent, singleShot=True, interval=ms); t.timeout.connect(do); return t


# ---- names of the pieces as people say them ----
_WHERE = {"dside": "left", "pside": "right", "lf": "front left", "rf": "front right", "lr": "rear left", "rr": "rear right", "lm": "middle left", "rm": "middle right", "l": "left", "r": "right", "m": "middle", "f": "front"}
_THING = {"bodyshell": "Body", "bonnet": "Hood", "boot": "Trunk", "chassis": "Underbody and inside", "windscreen": "Windscreen", "windscreen_r": "Rear window", "bumper_f": "Front bumper", "bumper_r": "Rear bumper", "steeringwheel": "Steering wheel", "dials": "Dials", "engineblock": "Engine", "enginebay": "Engine room", "chrome": "Chrome", "exhaust": "Exhaust", "wing": "Spoiler", "door_dside_f": "Left front door", "door_pside_f": "Right front door", "door_dside_r": "Left rear door", "door_pside_r": "Right rear door", "interior": "Inside", "taillight": "Tail light", "headlight": "Headlight", "brakelight": "Brake light", "reversinglight": "Reverse light", "indicator": "Turn signal", "window": "Window", "wheel": "Wheel", "hub": "Wheel hub", "suspension": "Suspension", "misc": "Detail", "extra": "Extra part", "extralight": "Extra light", "bumper": "Bumper", "door": "Door", "mirror": "Mirror", "grill": "Grille", "grille": "Grille", "logo": "Logo", "badge": "Badge", "plate": "Plate", "belts": "Belts", "glass": "Glass", "gauges": "Dials"}
def spoken_node(n):
    k = n.lower().strip()
    if k in _THING: return _THING[k]
    a, _, b = k.rpartition("_")
    if a in _THING: return f"{_THING[a]}, {_WHERE[b]}" if b in _WHERE else f"{_THING[a]} {b}"
    return (n[:1].upper()+n[1:]).replace("_", " ")[:40]


# ---- plain words for what can go wrong: (part of the message, what to do next) ----
NEXT = [("GTA 6 is running", "Close GTA 6, then press the button again."), ("still running", "Wait until the step at the bottom of the window is done, or press \"Stop\"."), ("free memory", "Close the game and other big programs, then try again."), ("locked (encrypted)", "Look for an unlocked version of this car, or ask its maker."), ("no GTA 5 car", "Check that you chose the car itself. Packs with only pictures, sounds or scripts don't work."),
        ("can't be opened", "Download the file again: it may be damaged."), ("places are taken", "Choose a car in the list on the left and press \"Take out of the game\"."), ("wheels are missing", "Try another version of this car."), ("no visible shape", "Try another version of this car."), ("damaged", "Download the file again."), ("not there any more", "Choose the file again."), ("body color yet", "Open the page \"Colors\", click the body and press \"Body color\"."),
        ("built files of this car are gone", "Add its car file once more with \"Add a car file\"."), ("No space left", "Make some space on the disk, then try again."), ("being used by another process", "Close the game and other programs that may use this car, then try again.")]
def what_next(text): return next((n for k, n in NEXT if k.lower() in text.lower()), "")


# ---- slow work beside the window ----
class Task(QObject):
    """work(task) in the background; then done(result) or, when it broke, done(None). task.half(x) hands something over early"""
    _end, _half = Signal(object), Signal(object)
    def __init__(self, work, done, half=None):
        super().__init__(); self.work, self.done, self.early, self.on = work, done, half, True; self._end.connect(self._ended, Qt.QueuedConnection); self._half.connect(self._halved, Qt.QueuedConnection); threading.Thread(target=self._run, daemon=True).start()
    def _run(self):
        try: r = self.work(self)
        except Exception: traceback.print_exc(); r = None
        try: self._end.emit(r)
        except RuntimeError: pass           # the window is gone
    def half(self, x):
        try: self._half.emit(x)
        except RuntimeError: pass
    def _ended(self, r): self.on = False; self.done(r)
    def _halved(self, x): self.early(x) if self.early else None
    def isRunning(self): return self.on

class Latest:
    """many questions, slowly answered: only the newest one waits, and only its answer counts"""
    def __init__(self): self.now = self.next = None
    def ask(self, work, done):
        if self.now: self.next = (work, done); return
        def end(r):
            self.now = None; n, self.next = self.next, None
            if n: self.ask(*n)
            else: done(r)
        self.now = Task(lambda _: work(), end)
    def drop(self): self.next = (lambda: None, lambda _: None) if self.now else None
    def busy(self): return self.now is not None

# the look: folder theme
import theme; theme.controls()
