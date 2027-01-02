"""parts.py: new faces for the shared small controls of ui.py. Same names, same functions, same signals: only how they look."""
from PySide6.QtCore import QPointF, QRect, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QSizePolicy, QStyle, QVBoxLayout, QWidget
import ui
from . import icons
from .look import *
LEFT, RIGHT = Qt.AlignLeft | Qt.AlignVCenter, Qt.AlignRight | Qt.AlignVCenter
def face(px, kind=TOOL):
    f = QFont(); f.setFamilies([x.strip("' ") for x in kind.split(",")]); f.setPixelSize(px); return f
def cut(f, text, w): return QFontMetrics(f).elidedText(text, Qt.ElideRight, int(w))
_old_glyph = ui.glyph
def glyph(q, name, rect, color, width=1.6): icons.draw(q, name, rect, color, width) if name in icons.ICONS else _old_glyph(q, name, rect, color, width)
def icon(name, color="#d4d6d2", size=16, off=OFF):
    kept = icon.__dict__.setdefault("now", {}); k = (name, color, size, off)
    if k not in kept:
        kept[k] = QIcon()
        for mode, c in ((QIcon.Normal, color), (QIcon.Disabled, off)): p = QPixmap(size*3, size*3); p.fill(Qt.transparent); q = QPainter(p); glyph(q, name, QRectF(0, 0, size*3, size*3), c, 1.8); q.end(); kept[k].addPixmap(p, mode)
    return kept[k]
def turn_icon(back=True): return icon("undo" if back else "redo", TEXT, 16)
def back_icon(): return icon("back", DIM, 14, "#4a4c4b")
def sign(tone, state=""):
    """(icon, color of the icon, color of the word): a good state is quiet, only what needs a hand has a color"""
    t = str(tone).lower()
    return ("tick", GOOD, DIM) if t == GOOD else ("warn", UNSURE, UNSURE) if t == UNSURE else ("cross", BAD, BAD) if t == BAD else (None, OFF, DIM)
def focus(w): return w.hasFocus() and w.window().focusWidget() is w


class PartRow(ui.PartRow):
    """a part: a chip in the color it has on the car, its name, and at the right what is known about it. Lines between the rows instead of boxes"""
    def __init__(self, name, color): super().__init__(name, color); self.setFixedHeight(34)
    def paintEvent(self, _):
        q = QPainter(self); q.setRenderHint(QPainter.Antialiasing); r = QRectF(self.rect()); on = self.isChecked(); ok = self.isEnabled(); ink = "#ffffff" if on else TEXT if ok and not self.faint else DIM if ok else OFF
        if on: q.fillRect(r, QColor(ON))
        elif self.underMouse() and ok: q.fillRect(r, QColor("#363838"))
        q.fillRect(QRectF(0, r.bottom()-1, r.width(), 1), QColor(LINE)); q.fillRect(QRectF(0 if on else 8, 0 if on else 11, 6 if on else 12, r.height()-1 if on else 12), self.color if self.tone != ui.MISSING else QColor(EDGE))
        name, c, word = sign(self.tone); f, s = face(15), face(14); w = QFontMetrics(s).horizontalAdvance(self.state); q.setFont(s); q.setPen(QColor("#ffffff" if on else word if ok else OFF)); q.drawText(r.adjusted(0, 0, -8, -1), RIGHT, self.state)
        if name: glyph(q, name, QRectF(r.right()-w-8-19, r.center().y()-7, 13, 13), "#ffffff" if on else c, 2)
        q.setFont(f); q.setPen(QColor(ink)); q.drawText(r.adjusted(30, 0, 0, -1), LEFT, cut(f, self.name, r.width()-w-70))
        if focus(self): q.setPen(QPen(QColor(TEXT), 1)); q.setBrush(Qt.NoBrush); q.drawRect(r.adjusted(.5, .5, -.5, -1.5))


class StepRow(ui.StepRow):
    """one line of "What to do next": a tick when it is done, the yellow mark at the one that is next"""
    def paintEvent(self, e):
        QPushButton.paintEvent(self, e); q = QPainter(self); q.setRenderHint(QPainter.Antialiasing); y = self.height()/2
        if self.done: glyph(q, "tick", QRectF(6, y-8, 16, 16), GOOD, 2.2)
        elif self.now: q.fillRect(QRectF(0, 0, 3, self.height()-1), QColor(MARK)); glyph(q, "right", QRectF(6, y-8, 16, 16), MARK, 2.4)
        else: q.setPen(QPen(QColor(EDGE), 1.4)); q.setBrush(Qt.NoBrush); q.drawRect(QRectF(9, y-5, 10, 10))


class Fold(ui.Fold):
    def set_more(self, text, color=DIM): super().set_more(text, color)
    def paint_head(self, e):
        QPushButton.paintEvent(self.head, e); q = QPainter(self.head); h = self.head.height(); glyph(q, "down" if self.open else "right", QRectF(1, h/2-5, 13, 13), DIM, 2)
        if self.more:
            f = face(14); q.setFont(f); q.setPen(QColor(self.color)); left = 30+QFontMetrics(self.head.font()).horizontalAdvance(self.title); r = self.head.rect().adjusted(left, 3, -2, 0); q.drawText(r, RIGHT, cut(f, self.more, r.width()))


class CarRow(ui.CarRow):
    """a car in a list: picture, name, how it stands"""
    def paint(self, q, o, i):
        q.save(); q.setRenderHint(QPainter.Antialiasing); q.setRenderHint(QPainter.SmoothPixmapTransform); r = QRectF(o.rect); on = bool(o.state & QStyle.State_Selected); q.fillRect(r.adjusted(0, 1, 0, -1), QColor(OVER if on else "#363838" if o.state & QStyle.State_MouseOver else "#00000000")); p = QRectF(r.x()+4, r.y()+6, 92, 52); pic = i.data(Qt.DecorationRole); q.fillRect(p, QColor(FLOOR))
        if pic and not pic.isNull(): px = pic.pixmap(QSize(464, 261)); k = max(p.width()/px.width(), p.height()/px.height()); q.setClipRect(p); q.drawPixmap(QRectF(p.center().x()-px.width()*k/2, p.center().y()-px.height()*k/2, px.width()*k, px.height()*k), px, QRectF(px.rect())); q.setClipping(False)
        name, _, state = (i.data(Qt.DisplayRole) or "").partition("\n"); f, s = face(15, HEAD), face(14); m = QFontMetrics(f); x = p.right()+12; w = r.right()-x-6; lines = self.split(m, name, w); h = m.height(); y = r.center().y()-(h*len(lines)+QFontMetrics(s).height()+2)/2; q.setFont(f); q.setPen(QColor(TEXT))
        for t in lines: q.drawText(QRectF(x, y, w, h), LEFT, cut(f, t, w)); y += h
        status(q, x, y+2, w, s, state, i.data(Qt.UserRole+1)); q.restore()
def status(q, x, y, w, f, state, tone):
    """the line under the name of a car: a small sign and a word"""
    name, c, word = sign(tone or ""); h = QFontMetrics(f).height(); q.setFont(f); q.setPen(QColor(word))
    if name: glyph(q, name, QRectF(x, y+h/2-6, 12, 12), c, 2.2); x += 18; w -= 18
    q.drawText(QRectF(x, y, w, h), LEFT, cut(f, state, w))


class CarTile(ui.CarTile):
    """a car on the start page: the picture is the tile, its name stands under it like a caption"""
    GAP, UNDER = 20, 62
    def paint(self, q, o, i):
        q.save(); q.setRenderHint(QPainter.Antialiasing); q.setRenderHint(QPainter.SmoothPixmapTransform); r = QRectF(o.rect).adjusted(0, 0, -self.GAP, 0); on = bool(o.state & QStyle.State_Selected); over = bool(o.state & QStyle.State_MouseOver); p = QRectF(r.x(), r.y()+2, r.width(), round(r.width()*9/16)); q.fillRect(p, QColor(RAIL)); pic = i.data(Qt.DecorationRole)
        if pic and not pic.isNull(): px = pic.pixmap(QSize(464, 261)); q.drawPixmap(p, px, QRectF(px.rect()))
        else: glyph(q, "car", QRectF(p.center().x()-34, p.center().y()-34, 68, 68), EDGE, .9)
        if over or (on and o.state & QStyle.State_HasFocus): q.setPen(QPen(QColor(TEXT), 2)); q.setBrush(Qt.NoBrush); q.drawRect(p.adjusted(1, 1, -1, -1))
        name, _, state = (i.data(Qt.DisplayRole) or "").partition("\n"); f = face(18, HEAD); h = QFontMetrics(f).height(); q.setFont(f); q.setPen(QColor(TEXT)); q.drawText(QRectF(p.x(), p.bottom()+6, p.width(), h), LEFT, cut(f, name, p.width())); status(q, p.x(), p.bottom()+6+h, p.width(), face(14), state, i.data(Qt.UserRole+1)); q.restore()

class HostRow(ui.QStyledItemDelegate):
    """a car of the game on the page "GTA 6 cars": the outline of its kind, its name, and how many models it has. Takes the place of garage.Card"""
    H = 58
    def sizeHint(self, o, i): return QSize(o.widget.gridSize().width() if o.widget.gridSize().width() > 0 else 240, self.H)
    def paint(self, q, o, i):
        import garage, gamecars
        c, n = i.data(garage.CAR), i.data(garage.CAR+1) or 0; no = bool(c["no"]); on = bool(o.state & QStyle.State_Selected); r = QRectF(o.rect).adjusted(0, 0, -14, 0); q.save(); q.setRenderHint(QPainter.Antialiasing)
        if on or o.state & QStyle.State_MouseOver: q.fillRect(r, QColor(OVER if on else "#282929"))
        q.fillRect(QRectF(r.x(), r.bottom(), r.width(), 1), QColor(LINE)); outline(q, garage.SHAPES[c["list"]], QRectF(r.x()+8, r.y()+9, 62, 36), "#5f6260" if no else TEXT if on else "#9b9e9a"); f, s = face(16, HEAD), face(14); x = r.x()+82; w = r.right()-x-6; q.setFont(f); q.setPen(QColor("#9b9e9a" if no else TEXT)); q.drawText(QRectF(x, r.y()+9, w, 20), LEFT, cut(f, c["name"], w))
        q.setFont(s); q.setPen(QColor(DIM if not no else "#9b9e9a")); t = "Can't take a model" if no else garage.kinds(c)
        if n: k = garage.number(n); z = QFontMetrics(s).horizontalAdvance(k); q.setPen(QColor(GOOD)); q.drawText(QRectF(x, r.y()+30, z, 18), LEFT, k); x += z+10; w -= z+10; q.setPen(QColor(DIM))
        q.drawText(QRectF(x, r.y()+30, w, 18), LEFT, cut(s, t, w))
        if on and o.state & QStyle.State_HasFocus: q.setPen(QPen(QColor(TEXT), 1)); q.setBrush(Qt.NoBrush); q.drawRect(r.adjusted(.5, .5, -.5, -.5))
        q.restore()
def outline(q, shape, r, color):
    """the kind of a car from the side, in one thin line"""
    body, glass, wheels = shape; k = min(r.width()/100, r.height()/48); at = lambda x, y: QPointF(r.x()+(r.width()-100*k)/2+x*k, r.bottom()-y*k); q.setPen(QPen(QColor(color), 1.3, Qt.SolidLine, Qt.FlatCap, Qt.MiterJoin)); q.setBrush(Qt.NoBrush); low = min(y for _, y in body); p = QPainterPath(at(*body[0])); [p.lineTo(at(*b)) for b in body[1:]]; p.closeSubpath(); z = 8 if len(glass) else 11; gone = QPainterPath(); [gone.addEllipse(at(x, 8), (z+2)*k, (z+2)*k) for x in wheels]; q.drawPath(p.subtracted(gone))
    if glass: g = QPainterPath(at(*glass[0])); [g.lineTo(at(*b)) for b in glass[1:]]; g.closeSubpath(); q.drawPath(g)
    for x in wheels: q.drawEllipse(at(x, 8), z*k, z*k)
class KindRow(ui.QStyledItemDelegate):
    """a list of cars in the left menu: its name and how many are in it. Takes the place of garage.Kind"""
    def sizeHint(self, o, i): return QSize(100, 29)
    def paint(self, q, o, i):
        import garage
        on = bool(o.state & QStyle.State_Selected) and not o.widget.property("search"); over = bool(o.state & QStyle.State_MouseOver); r = QRectF(o.rect); q.save()
        if on or over: q.fillRect(r, QColor(FLOOR if on else "#2a2b2b"))
        f = face(15, HEAD if on else TOOL); q.setFont(f); q.setPen(QColor(TEXT if on else "#d4d6d2")); q.drawText(r.adjusted(16, 0, -44, 0), LEFT, str(i.data(Qt.DisplayRole))); q.setFont(face(14)); q.setPen(QColor(DIM)); q.drawText(r.adjusted(0, 0, -12, 0), RIGHT, str(i.data(garage.CAR+1))); q.restore()

class CarGrid(ui.CarGrid):
    """fewer and larger pictures: the cars are what this page is about"""
    def widths(self):
        w = self.viewport().width()-2; n = max(1, round(w/340)); cell = max(200, w//n); g = QSize(cell, round((cell-CarTile.GAP)*9/16)+CarTile.UNDER+10)
        if g != self.gridSize(): self.setGridSize(g)


class MenuItem(ui.MenuItem):
    """a line of the left menu. The open page is a tab that runs into the tools beside it, with the yellow mark in front"""
    def paintEvent(self, _):
        q = QPainter(self); q.setRenderHint(QPainter.Antialiasing); r = QRectF(self.rect()); on = self.isChecked(); ok = self.isEnabled(); over = self.underMouse() and ok
        if on or over: q.fillRect(r, QColor(BENCH if on else "#2a2b2b"))
        if on: q.fillRect(QRectF(0, 0, 4, r.height()), QColor(MARK))
        glyph(q, self.glyph, QRectF(16, r.center().y()-8, 16, 16), "#5f6260" if not ok else TEXT if on or over else "#9b9e9a", 1.7)
        f = face(15, HEAD if on else TOOL); s = face(14); w = QFontMetrics(s).horizontalAdvance(self.more)+12 if self.more else 0; q.setFont(f); q.setPen(QColor("#6b6e6c" if not ok else TEXT if on or over else "#d4d6d2")); q.drawText(r.adjusted(42, 0, -8-w, 0), LEFT, cut(f, self.text(), r.width()-50-w))
        if self.more == "✓": glyph(q, "tick", QRectF(r.right()-27, r.center().y()-7, 14, 14), GOOD, 2.2)
        elif self.more: q.setFont(s); q.setPen(QColor(self.color)); q.drawText(r.adjusted(0, 0, -12, 0), RIGHT, self.more)
        if focus(self): q.setPen(QPen(QColor(TEXT), 1)); q.setBrush(Qt.NoBrush); q.drawRect(r.adjusted(.5, .5, -.5, -.5))

class MenuHead(QPushButton):
    """the name of a group of pages. When the window is too low for all pages, only one group is open"""
    def __init__(self, text, do): super().__init__(text); self.fold = False; self.open = True; self.more = ""; self.color = UNSURE; self.setFixedHeight(28); self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed); self.setFocusPolicy(Qt.NoFocus); self.clicked.connect(lambda *_: do())
    def sizeHint(self): return QSize(150, self.height())
    def paintEvent(self, _):
        q = QPainter(self); q.setRenderHint(QPainter.Antialiasing); r = QRectF(self.rect()); f = face(14); bright = self.fold and (self.underMouse() or self.open); q.setFont(f); q.setPen(QColor(TEXT if bright else DIM)); q.drawText(r.adjusted(16, 3, -8, 0), LEFT, self.text())
        if self.fold: glyph(q, "down" if self.open else "right", QRectF(r.right()-22, r.center().y()-4, 11, 11), DIM, 2)
        if self.more and self.more != "✓" and not self.open: s = face(14); q.setFont(s); q.setPen(QColor(self.color)); q.drawText(r.adjusted(0, 3, -30, 0), RIGHT, self.more)


class Mark(QWidget):
    """the sign of the garage: a car between the two posts of a lift"""
    def __init__(self, size=32): super().__init__(); self.setFixedSize(size, size)
    def paintEvent(self, _): q = QPainter(self); logo(q, QRectF(self.rect())); q.end()
def logo(q, r, ground=MARK, ink=INK):
    q.save(); q.setRenderHint(QPainter.Antialiasing); q.translate(r.x(), r.y()); q.scale(r.width()/32, r.height()/32); q.setPen(Qt.NoPen); q.setBrush(QColor(ground)); q.drawRoundedRect(QRectF(0, 0, 32, 32), 3, 3); c = QColor(ink); q.setBrush(c)
    for x in (4, 25.5): q.drawRect(QRectF(x, 5, 2.5, 22))
    q.drawRect(QRectF(3, 25, 5, 2.5)); q.drawRect(QRectF(24, 25, 5, 2.5)); q.drawRect(QRectF(6, 19.2, 20, 1.8))
    p = icons.path("M9 17.8V12.6L10.6 11.4L12.4 7H19.6L21.4 11.4L23 12.6V17.8Z"); p.addPath(icons.path("M12.6 11.2L13.6 8.6H18.4L19.4 11.2Z")); p.addRect(QRectF(10.6, 13.6, 2.8, 1.5)); p.addRect(QRectF(18.6, 13.6, 2.8, 1.5)); p.setFillRule(Qt.OddEvenFill); q.drawPath(p); q.restore()


class Banner(ui.QFrame):
    """the free bay at the top of the start page: a car file goes in here. With no car yet it fills the page"""
    def __init__(self):
        super().__init__(); self.none = None; h = self.h = QHBoxLayout(self); h.setContentsMargins(98, 10, 16, 10); h.setSpacing(18); h.addStretch(0); self.words = QWidget(); v = self.v = QVBoxLayout(self.words); v.setContentsMargins(0, 0, 0, 0); v.setSpacing(1); v.addStretch(); self.title = QLabel("Add a car"); self.title.setStyleSheet(f"font-family: {HEAD}; font-size: 18px;"); v.addWidget(self.title)
        self.say = QLabel("A GTA 5 or FiveM car file, or a car that somebody shared. You can also drop it on this window."); self.say.setObjectName("dim"); self.say.setWordWrap(True); v.addWidget(self.say); v.addStretch(); h.addWidget(self.words, 1); self.box = QWidget(); self.buttons = QHBoxLayout(self.box); self.buttons.setContentsMargins(0, 0, 0, 0); self.buttons.setSpacing(8); h.addWidget(self.box); h.addStretch(0); self.empty(False)
    def add(self, *widgets): [self.buttons.addWidget(w) for w in widgets[::-1]]      # the main button stands at the right end
    def setMaximumHeight(self, _): pass      # the window asks for the height of the old picture
    setMinimumHeight = setMaximumHeight
    def empty(self, on):
        if on == self.none: return
        self.none = on; QWidget.setMinimumHeight(self, 420 if on else 84); QWidget.setMaximumHeight(self, 16777215 if on else 84); self.h.setDirection(QHBoxLayout.TopToBottom if on else QHBoxLayout.LeftToRight); self.h.setContentsMargins(*((40, 210, 40, 20) if on else (98, 10, 16, 10))); [self.h.setStretch(i, x) for i, x in enumerate((1, 0, 0, 1) if on else (0, 1, 0, 0))]; a = Qt.AlignHCenter if on else Qt.AlignLeft
        for x in (self.title, self.say): x.setAlignment(a | Qt.AlignVCenter)
        self.title.setText("Put your first car in here" if on else "Add a car"); self.title.setStyleSheet(f"font-family: {HEAD}; font-size: {XL if on else 18}px;"); self.h.setAlignment(self.box, Qt.AlignHCenter if on else Qt.AlignVCenter); self.update()
    def paintEvent(self, _):
        q = QPainter(self); q.setRenderHint(QPainter.Antialiasing); r = QRectF(self.rect()); q.fillRect(r, QColor(RAIL)); q.setPen(QPen(QColor(EDGE), 1.5, Qt.CustomDashLine)); pen = q.pen(); pen.setDashPattern([6, 5]); q.setPen(pen); q.drawRect(r.adjusted(1, 1, -1, -1))
        plan(q, QRectF(r.center().x()-190, self.words.y()-232, 380, 190) if self.none else QRectF(20, r.center().y()-17, 62, 34), DIM if self.none else "#9b9e9a", self.none)
def plan(q, r, color, sizes=False):
    """a car from above in thin lines, as on a workshop drawing; sizes = with its measuring lines"""
    q.save(); k = min(r.width()/200, r.height()/100); q.translate(r.center().x()-100*k, r.center().y()-50*k); q.scale(k, k); q.setBrush(Qt.NoBrush); pen = QPen(QColor(color), 1.3/k); q.setPen(pen)
    for d in ("M12 50C12 30 17 20 28 17L62 12.5H150L176 15C187 18 190 32 190 50C190 68 187 82 176 85L150 87.5H62L28 83C17 80 12 70 12 50Z", "M68 50C68 36 71 26 75 21L97 25C94 33 93 42 93 50C93 58 94 67 97 75L75 79C71 74 68 64 68 50Z", "M141 27L163 22C166 30 167 40 167 50C167 60 166 70 163 78L141 73C143 66 144 58 144 50C144 42 143 34 141 27Z", "M80 19.5L100 22.5H138L156 20M80 80.5L100 77.5H138L156 80", "M76 12.3L72 5H80L83 12.3M76 87.7L72 95H80L83 87.7", "M28 17C33 26 36 38 36 50C36 62 33 74 28 83"): q.drawPath(icons.path(d))
    if sizes:
        q.setPen(QPen(QColor(EDGE), 1/k))
        for d in ("M12 50V108M190 50V108M12 104H190", "M150 12.5H212M150 87.5H212M208 12.5V87.5"): q.drawPath(icons.path(d))
        q.setPen(QPen(QColor(EDGE), 1.6/k)); [q.drawPath(icons.path(d)) for d in ("M9 107L15 101M187 107L193 101", "M205 15.5L211 9.5M205 90.5L211 84.5")]
    q.restore()


class ViewBar(ui.ViewBar):
    """the line under the car: views as tabs, then the switches; no boxes, so that it reads as the edge of the floor"""
    def __init__(self): super().__init__(); self.box.setContentsMargins(12, 4, 12, 6); self.box.setSpacing(2); self.tight = None
    def resizeEvent(self, e):
        tight = self.width() < 560
        if tight != self.tight:      # a narrow window: the words keep their room, the air between them gives way
            self.tight = tight; self.box.setContentsMargins(4 if tight else 12, 4, 4 if tight else 12, 6); [(b.setProperty("tight", tight), b.style().unpolish(b), b.style().polish(b)) for b in self.findChildren(QPushButton)]
        super().resizeEvent(e)


NEW = {c.__name__: c for c in (PartRow, StepRow, Fold, CarRow, CarTile, CarGrid, MenuItem, Mark, Banner, ViewBar)} | dict(glyph=glyph, glyph_icon=icon, turn_icon=turn_icon, back_icon=back_icon,
      ACCENT=MARK, GOOD=GOOD, UNSURE=UNSURE, MISSING="#9b9e9a", BG=FLOOR, MENU=RAIL, PANEL=BENCH, CARD="#343636", LINE=LINE, HOVER="#363838", CHOSEN=OVER, TEXT=TEXT, DIM=DIM)
