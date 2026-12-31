"""areaview.py: the window in which one chooses the color areas of a livery or logo picture (areas.py does the work).
test picture without a window on the screen: areaview.py --shot <picture> <out.png> [suggest]"""
import sys
from pathlib import Path

import numpy as np
sys.path.insert(0, str(Path(__file__).parent))
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QGuiApplication, QImage, QKeySequence, QPainter, QPainterPath, QPen, QPixmap, QPolygonF, QShortcut
from PySide6.QtWidgets import QButtonGroup, QCheckBox, QDialog, QFrame, QHBoxLayout, QLabel, QMessageBox, QPushButton, QSlider, QVBoxLayout, QWidget

import areas
from areas import ALT1, ALT2, ALT3, EDGE, KEEP, MAIN, OUT
from ui import APP, Task, button, grid, label, row, tip

SHOW = {MAIN: "#e2552f", EDGE: "#f2f2f0", ALT1: "#3aa0ff", ALT2: "#46c46a", ALT3: "#d65cf0", OUT: "#000000"}     # only for this window
TOOLS = (("color", "Same color", "Click a color: it is chosen everywhere in the picture."), ("spot", "One spot", "Click a color: only this connected spot is chosen."),
         ("lasso", "Outline by hand", "Draw a line around the part."), ("brush", "Brush", "Paint over the part."))


def image(a):
    a = np.ascontiguousarray(a)
    return QImage(a.data, a.shape[1], a.shape[0], a.shape[1]*4, QImage.Format_RGBA8888).copy()


class Sheet(QWidget):
    """The picture with its areas. Wheel: larger and smaller, with the brush its size; right button: move."""
    changed = Signal()
    brushed = Signal(int)                                   # the wheel changed the size of the brush

    def __init__(self, work=None, parent=None):
        super().__init__(parent)
        self.work, self.tool, self.number, self.like, self.size_ = None, "color", MAIN, 0, 24
        self.plain, self.undo, self.redo, self.line, self.hover, self.drag = False, [], [], [], None, None
        self.keep_color, self.both = False, False           # the brush stays on the color where it began; left and right half at once
        self.zoom, self.move_, self.glow, self.lit, self.only, self.before = 1., QPointF(0, 0), None, None, None, None
        self.setMouseTracking(True)
        self.setMinimumSize(420, 360)
        self.setCursor(Qt.CrossCursor)
        t = QPixmap(24, 24)                                 # a checkered ground: here the picture is see-through
        t.fill(QColor("#34373d"))
        q = QPainter(t)
        q.fillRect(0, 12, 12, 12, QColor("#2a2c31"))
        q.fillRect(12, 0, 12, 12, QColor("#2a2c31"))
        q.end()
        self.ground = QBrush(t)
        if work:
            self.set_work(work)

    def set_work(self, work):
        self.work = work
        self.own = image(work.pixels)
        self.mix = np.ascontiguousarray(work.pixels).copy()
        self.mixed = QImage(self.mix.data, self.mix.shape[1], self.mix.shape[0], self.mix.shape[1]*4, QImage.Format_RGBA8888)     # sees every change of self.mix
        self._pictures()

    # -- pictures --
    def _pictures(self, box=None):
        """Colors the areas anew, only inside box = (x0, y0, x1, y1) when only that part changed."""
        w = self.work
        x0, y0, x1, y1 = box or (0, 0, w.on.shape[1], w.on.shape[0])
        at = np.s_[y0:y1, x0:x1]
        mix, number, on = w.pixels[at].copy(), w.number[at], w.on[at]
        for n, c in SHOW.items():
            m = (number == n) & on
            if m.any():
                q = QColor(c)
                shade = .55+.45*w.lab[at][m][:, :1]/100     # a little of the picture's own light stays, so shapes can be told apart
                mix[m, :3] = (np.array([q.red(), q.green(), q.blue()])*shade).astype("u1")
                if n == OUT:
                    mix[m, 3] = 40
        self.mix[at] = mix
        self.glow = self.lit = None
        if box:
            r, k = self.frame()
            self.update(QRectF(r.x()+x0*k-3, r.y()+y0*k-3, (x1-x0)*k+6, (y1-y0)*k+6).toAlignedRect())
        else:
            self.update()

    def frame(self):
        W, H = self.own.width(), self.own.height()
        k = min((self.width()-24)/W, (self.height()-24)/H)*self.zoom
        return QRectF((self.width()-W*k)/2+self.move_.x(), (self.height()-H*k)/2+self.move_.y(), W*k, H*k), k

    def spot(self, p):
        r, k = self.frame()
        return (p.x()-r.x())/k, (p.y()-r.y())/k

    def paintEvent(self, _):
        q = QPainter(self)
        q.fillRect(self.rect(), QColor("#101114"))
        if not self.work:
            q.setPen(QColor("#a4a6ad"))
            q.drawText(self.rect(), Qt.AlignCenter, "Reading the picture…")
            return
        q.setRenderHints(QPainter.SmoothPixmapTransform | QPainter.Antialiasing)
        r, k = self.frame()
        q.save()
        q.setClipRect(r, Qt.IntersectClip)
        q.setBrushOrigin(r.topLeft())
        q.fillRect(r, self.ground)
        q.drawImage(r, self.own if self.plain else self.mixed)
        if self.glow is not None and not self.plain:
            q.drawImage(r, self.glow)
        q.restore()
        if self.both:
            q.setPen(QPen(QColor(255, 255, 255, 90), 1, Qt.DashLine))
            q.drawLine(QPointF(r.center().x(), max(r.top(), 0.)), QPointF(r.center().x(), min(r.bottom(), float(self.height()))))
        if self.line:
            q.setPen(QPen(QColor("#ffffff"), 2, Qt.DashLine))
            q.drawPolyline(QPolygonF(self.line))
        if self.tool == "brush" and self.hover:
            q.setPen(QPen(QColor("#ffffff"), 1.5))
            q.drawEllipse(self.hover, self.size_*k/2, self.size_*k/2)

    # -- mouse --
    def _light(self, p):
        """What a click here would choose."""
        k = self.work.key(*self.spot(p), self.like, self.tool == "spot") if self.tool in ("color", "spot") else None
        if k == self.lit and (k is None) == (self.glow is None):
            return
        self.lit, self.glow = k, None
        if k is not None:
            m = self._twin(self.work.pick(*self.spot(p), self.like, self.tool == "spot"))
            a = np.zeros((*m.shape, 4), "u1")
            a[m] = (255, 255, 255, 70)
            a[m & areas.grown(~m, 2)] = (255, 255, 255, 235)
            self.glow = image(a)
        self.update()

    def _twin(self, m):
        return m | m[:, ::-1] if self.both else m

    def _step(self):
        """The state before a change; _kept() makes it a step back when something really changed."""
        self.before = self.work.number.copy()

    def _kept(self):
        if self.before is not None and not np.array_equal(self.before, self.work.number):
            self.undo = self.undo[-39:]+[self.before]
            self.redo = []
        self.before = None
        self.changed.emit()

    def mousePressEvent(self, e):
        p = e.position()
        if not self.work:
            return
        if e.button() in (Qt.RightButton, Qt.MiddleButton):
            self.drag = p-self.move_
            return
        if e.button() != Qt.LeftButton:
            return
        self._step()
        if self.tool in ("color", "spot"):
            m = self.work.pick(*self.spot(p), self.like, self.tool == "spot")
            if m.any():
                self.work.set(self._twin(m), self.number)
                self._pictures()
            self._kept()
        elif self.tool == "lasso":
            self.line = [p]
        else:
            self.last = p
            self.only = self.work.pick(*self.spot(p), max(self.like, 10)).copy() if self.keep_color else None
            if self.only is not None:
                self.only = self._twin(areas.grown(self.only, 1))
            self._brush(p)

    def _brush(self, p):
        """One piece of a stroke, worked out only where the brush is."""
        (ax, ay), (bx, by) = self.spot(self.last), self.spot(p)
        H, W = self.work.on.shape
        rad = max(.6, self.size_/2)
        self.last = p
        x0, x1 = max(0, int(min(ax, bx)-rad)-1), min(W, int(max(ax, bx)+rad)+2)
        y0, y1 = max(0, int(min(ay, by)-rad)-1), min(H, int(max(ay, by)+rad)+2)
        if x0 >= x1 or y0 >= y1:
            return
        x, y = np.arange(x0, x1)+.5-ax, np.arange(y0, y1)[:, None]+.5-ay
        dx, dy = bx-ax, by-ay
        t = np.clip((x*dx+y*dy)/max(dx*dx+dy*dy, 1e-9), 0, 1)
        m = (x-t*dx)**2+(y-t*dy)**2 <= rad*rad
        for a, b, m in ((x0, x1, m), (W-x1, W-x0, m[:, ::-1])) if self.both else ((x0, x1, m),):
            at = np.s_[y0:y1, a:b]
            m = m & self.work.on[at]
            if self.only is not None:
                m = m & self.only[at]
            self.work.number[at][m] = self.number
            self._pictures((a, y0, b, y1))

    @staticmethod
    def _mask(im):
        return np.frombuffer(im.constBits(), "u1").reshape(im.height(), im.width(), 4)[..., 3] > 127

    def mouseMoveEvent(self, e):
        p, old = e.position(), self.hover
        if not self.work:
            return
        self.hover = p
        if self.drag is not None:
            self.move_ = p-self.drag
            self.update()
        elif e.buttons() & Qt.LeftButton and self.tool == "lasso" and self.line:
            self.line.append(p)
            self.update()
        elif e.buttons() & Qt.LeftButton and self.tool == "brush":
            self._brush(p)
        else:
            self._light(p)
        if self.tool == "brush":                            # only the ring moves
            d = self.size_*self.frame()[1]/2+3
            for c in (old, p):
                if c:
                    self.update(QRectF(c.x()-d, c.y()-d, 2*d, 2*d).toAlignedRect())

    def mouseReleaseEvent(self, e):
        if self.drag is not None or not self.work:
            self.drag = None
            return
        if self.tool == "lasso" and len(self.line) > 2:
            im = QImage(self.own.size(), QImage.Format_RGBA8888)
            im.fill(0)
            path = QPainterPath()
            path.addPolygon(QPolygonF([QPointF(*self.spot(p)) for p in self.line]))
            path.closeSubpath()
            q = QPainter(im)
            q.fillPath(path, QColor("#ffffff"))
            q.end()
            self.work.set(self._twin(self._mask(im)), self.number)
            self._pictures()
        self.line = []
        if self.before is not None:
            self._kept()
        self.update()

    def wheelEvent(self, e):
        up = e.angleDelta().y() > 0
        if not self.work:
            return
        if self.tool == "brush" and not e.modifiers() & Qt.ControlModifier:
            self.brushed.emit(min(200, max(3, round(self.size_*(1.15 if up else 1/1.15)+(.5 if up else -.5)))))
            return
        z = min(12., max(1., self.zoom*(1.2 if up else 1/1.2)))
        p, mid = e.position(), QPointF(self.width()/2, self.height()/2)
        self.move_ = (p-mid)-((p-mid)-self.move_)*(z/self.zoom) if z > 1 else QPointF(0, 0)
        self.zoom = z
        self.update()

    def leaveEvent(self, _):
        self.glow = self.hover = self.lit = None
        self.update()

    def back(self):
        if self.undo:
            self.redo.append(self.work.number)
            self.work.number = self.undo.pop()
            self._pictures()
            self.changed.emit()

    def forth(self):
        if self.redo:
            self.undo.append(self.work.number)
            self.work.number = self.redo.pop()
            self._pictures()
            self.changed.emit()

    def all_to(self, numbers):
        self._step()
        self.work.number = numbers
        self._pictures()
        self._kept()

    def reshape(self, how):
        self._step()
        if self.work.reshape(self.number, how):
            self._pictures()
        self._kept()


class AreaWindow(QDialog):
    """AreaWindow(parent, picture, numbers file or None, logo).exec() -> .work holds the result"""

    def __init__(self, parent, picture, numbers=None, logo=False):
        super().__init__(parent)
        self.setWindowTitle("Color areas of the "+("logo" if logo else "livery"))
        room = QGuiApplication.primaryScreen().availableSize()
        self.resize(min(1120, room.width()-60), min(760, room.height()-80))
        self.work = None
        h = QHBoxLayout(self)
        h.setContentsMargins(14, 14, 14, 14)
        h.setSpacing(14)
        self.sheet = Sheet()
        h.addWidget(self.sheet, 1)
        side = QFrame()
        side.setFixedWidth(300)
        v = QVBoxLayout(side)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(7)
        h.addWidget(side)
        self.side = side
        v.addWidget(label("1. Choose a color group", "h2"))
        self.numbers = QButtonGroup(self)
        self.rows = {}
        for i, n in enumerate([MAIN, EDGE, ALT1, ALT2] + ([] if logo else [ALT3]) + [KEEP, OUT]):
            b = QPushButton(areas.AREAS[n])
            b.setObjectName("pick")
            b.setCheckable(True)
            b.setStyleSheet("text-align:left;padding:6px 10px;")
            b.setToolTip(tip({KEEP: "These parts stay as in the picture.", OUT: "These parts are cut away.", EDGE: "The line around the picture."}.get(n, "One color of its own in the mod shop."), str(i+1)))
            b.clicked.connect(lambda _=0, n=n: self._number(n))
            self.numbers.addButton(b, n)
            QShortcut(QKeySequence(str(i+1)), self, activated=b.click)
            t = label("", "small", False)
            t.setFixedWidth(38)
            s = QLabel()
            s.setFixedSize(18, 18)
            s.setStyleSheet(f"border-radius:9px;border:1px solid #777;background:{SHOW.get(n, 'transparent')}")
            v.addLayout(row(s, b, t, gap=8))
            v.itemAt(v.count()-1).layout().setStretch(1, 1)
            self.rows[n] = t
        self.numbers.button(MAIN).setChecked(True)
        v.addSpacing(4)
        v.addWidget(label("2. Click its parts in the picture", "h2"))
        self.tools = QButtonGroup(self)
        for i, (k, name, text) in enumerate(TOOLS):
            b = QPushButton(name)
            b.setObjectName("pick")
            b.setCheckable(True)
            b.setToolTip(tip(text, "CSLB"[i]))
            b.clicked.connect(lambda _=0, k=k: self._tool(k))
            QShortcut(QKeySequence("CSLB"[i]), self, activated=b.click)
            self.tools.addButton(b, i)
        self.tools.button(0).setChecked(True)
        v.addLayout(grid(self.tools.buttons()))
        self.slide_text = label("", "dim")
        v.addWidget(self.slide_text)
        self.slide = QSlider(Qt.Horizontal)
        self.slide.valueChanged.connect(self._slide)
        v.addWidget(self.slide)
        self.stay = QCheckBox("Stay on this color")
        self.stay.setToolTip("The brush only paints the color where you began, so it stops at edges.")
        self.stay.toggled.connect(lambda on: setattr(self.sheet, "keep_color", on))
        v.addWidget(self.stay)
        self.both = QCheckBox("Left and right half at once")
        self.both.setToolTip("For pictures that are the same on both sides.")
        self.both.toggled.connect(self._both)
        v.addWidget(self.both)
        self.group_text = label("", "dim")
        v.addWidget(self.group_text)
        v.addLayout(row(*[button(n, lambda k=k: self.sheet.reshape(k), "seg", t) for n, k, t in (("Grow", "grow", "A little more all around."), ("Shrink", "shrink", "A little less all around."), ("Smooth edge", "smooth", "Takes away small teeth at the edge."))]))
        v.addStretch()
        self.plain = QCheckBox("Show the picture as it is")
        self.plain.setToolTip(tip("Before and after.", "Space"))
        self.plain.toggled.connect(self._plain)
        v.addWidget(self.plain)
        QShortcut(QKeySequence("Space"), self, activated=self.plain.toggle)
        self.bundo = button("Undo", self.sheet.back, key="Ctrl+Z")
        self.bredo = button("Redo", self.sheet.forth, key="Ctrl+Y")
        for k, do in (("Ctrl+Z", self.sheet.back), ("Ctrl+Y", self.sheet.forth), ("Ctrl+Shift+Z", self.sheet.forth)):
            QShortcut(QKeySequence(k), self, activated=do)
        v.addLayout(grid([button("Auto", lambda: self.sheet.all_to(self.work.suggest()), tip_="Finds the color groups by itself."), button("Clear", lambda: self.sheet.all_to(np.zeros_like(self.work.number))), self.bundo, self.bredo]))
        v.addWidget(label("Each group gets its own color page in the mod shop. Mouse wheel: zoom, or the size of the brush. Right mouse button: move the picture.", "small"))
        no, yes = button("Cancel", self.reject), button("Done", self.accept, "main")
        for b in side.findChildren(QPushButton)+[no]:
            b.setAutoDefault(False)
        yes.setDefault(True)
        v.addLayout(row(no, yes))
        self.sheet.changed.connect(self._share)
        self.sheet.brushed.connect(self.slide.setValue)
        self._tool("color")
        self._number(MAIN)
        side.setEnabled(False)
        self.task = Task(lambda _: areas.Areas(picture, numbers), self._ready)

    def _ready(self, work):
        if work is None:
            QMessageBox.warning(self, APP, "This picture can't be read. Save it as a PNG file and add it again.")
            return self.reject()
        self.work = work
        self.sheet.set_work(work)
        self.side.setEnabled(True)
        self._share()

    def ready(self):
        return self.work is not None

    def _number(self, n):
        self.sheet.number = n
        self.group_text.setText(f"All of \"{areas.AREAS[n]}\":")

    def _both(self, on):
        self.sheet.both = on
        self.sheet.glow = self.sheet.lit = None
        self.sheet.update()

    def _tool(self, k):
        self.sheet.tool = k
        self.sheet.glow = self.sheet.lit = None
        self.sheet.update()
        self.slide.setVisible(k != "lasso")
        self.slide_text.setVisible(k != "lasso")
        self.stay.setVisible(k == "brush")
        self.slide.blockSignals(True)
        if k == "brush":
            self.slide.setRange(3, 200)
            self.slide.setValue(self.sheet.size_)
        else:
            self.slide.setRange(0, 100)
            self.slide.setValue(self.sheet.like)
        self.slide.blockSignals(False)
        self._slide(self.slide.value())

    def _slide(self, x):
        if self.sheet.tool == "brush":
            self.sheet.size_ = x
            self.slide_text.setText(f"Size of the brush: {x}")
        else:
            self.sheet.like = x
            self.slide_text.setText("Only this color" if x == 0 else f"Similar colors too: {x}")
        self.sheet.update()

    def _plain(self, on):
        self.sheet.plain = on
        self.sheet.update()

    def _share(self):
        w = self.work
        if not w:
            return
        total, n = max(1, w.on.sum()), np.bincount(w.number[w.on], minlength=16)
        for k, t in self.rows.items():
            s = n[k]/total
            t.setText("" if s == 0 else "<1%" if s < .01 else f"{s:.0%}")
        self.bundo.setEnabled(bool(self.sheet.undo))
        self.bredo.setEnabled(bool(self.sheet.redo))


if __name__ == "__main__":
    from PySide6.QtWidgets import QApplication
    app = QApplication(sys.argv[:1])
    app.setStyle("Fusion")
    from ui import STYLE
    a = sys.argv[2:] if "--shot" in sys.argv else sys.argv[1:]
    w = AreaWindow(None, a[0])
    w.setStyleSheet(STYLE)
    if "--shot" in sys.argv:
        w.setAttribute(Qt.WA_DontShowOnScreen, True)
        w.show()
        while w.task.isRunning():
            app.processEvents()
        if len(a) > 2:
            w.sheet.all_to(w.work.suggest())
            w.sheet.number = ALT3
            w._tool("spot")
            r, k = w.sheet.frame()
            w.sheet._light(QPointF(r.center().x(), r.center().y()))
        app.processEvents()
        w.grab().save(a[1])
        print("saved", a[1])
    else:
        w.exec()
