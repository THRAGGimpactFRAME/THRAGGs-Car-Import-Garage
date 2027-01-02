"""playhud.py: what lies over the picture while driving: speed, gear and engine turns, and the keys (they fade after a moment)."""
import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget

KEYS = (("W  S", "gas, brake and back"), ("A  D", "steer"), ("Space", "handbrake"), ("C", "camera"), ("L", "lamps"), ("N", "day, night"),
        ("H", "horn"), ("F  G  T", "doors, hood, trunk"), ("Q  E  X", "turn lamps, warning"), ("R", "back to the start"), ("M", "sound"), ("Esc", "stop"))
PAD = (("RT  LT", "gas, brake and back"), ("Stick", "steer, look"), ("A", "handbrake"), ("Y  X  B", "camera, lamps, doors"), ("View", "back to the start"),
       ("Menu", "stop"))
SHOWN, FADE = 9., 1.5       # seconds the keys stay, and take to go


class _Over(QWidget):
    scale = 1.

    def fit(self, width, height, scale):
        """Drawn smaller in a small view."""
        self.scale = scale
        size = (round(width*scale), round(height*scale))
        if (self.width(), self.height()) != size:
            self.resize(*size)
            self.update()

    def __init__(self, view):
        super().__init__(view)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    @staticmethod
    def panel(q, rect, strength=1.):
        p = QPainterPath()
        p.addRoundedRect(rect, 10, 10)
        q.fillPath(p, QColor(14, 15, 20, int(168*strength)))


class Dials(_Over):
    W, H = 236, 112

    def __init__(self, view):
        super().__init__(view)
        self.resize(self.W, self.H)
        self.now = None

    def set(self, info):
        now = (round(info["kmh"]), info["gear"], round((info["rpm"]-0)/80), info["camera"])
        if now != self.now:
            self.now, self.info = now, info
            self.update()

    def paintEvent(self, e):
        if self.now is None:
            return
        i = self.info
        q = QPainter(self)
        q.setRenderHint(QPainter.RenderHint.Antialiasing)
        q.scale(self.scale, self.scale)
        self.panel(q, QRectF(0, 0, self.W, self.H))
        share = min(max(i["rpm"]/i["red"], 0.), 1.)
        # engine turns: a row of small bars
        for k in range(30):
            a = k/30
            on = a < share
            color = QColor("#ffc61a") if a >= .86 else QColor("#f2f2ee")
            color.setAlpha(235 if on else 45)
            q.fillRect(QRectF(14+k*7, 14+10*(1-a), 5, 8+10*a), color)
        f = QFont(self.font())
        f.setPixelSize(46)
        f.setWeight(QFont.Weight.DemiBold)
        q.setFont(f)
        q.setPen(QColor("#ffffff"))
        q.drawText(QRectF(10, 40, 108, 54), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, str(round(i["kmh"])))
        f.setPixelSize(12)
        f.setWeight(QFont.Weight.Normal)
        q.setFont(f)
        q.setPen(QColor("#b6b8b4"))
        q.drawText(QRectF(122, 68, 40, 20), Qt.AlignmentFlag.AlignLeft, "km/h")
        q.drawText(QRectF(14, 91, 100, 16), Qt.AlignmentFlag.AlignLeft, f"{round(i['rpm']/100)*100} rpm")
        ring = QRectF(174, 45, 48, 48)
        q.setPen(QPen(QColor("#ffc61a"), 2))
        q.drawEllipse(ring)
        f.setPixelSize(26)
        f.setWeight(QFont.Weight.Bold)
        q.setFont(f)
        q.setPen(QColor("#ffffff"))
        q.drawText(ring, Qt.AlignmentFlag.AlignCenter, i["gear"])


class Keys(_Over):
    W = 250

    def __init__(self, view):
        super().__init__(view)
        self.pad = False
        self.age = 0.
        self.strength = 1.
        self.room = True            # False = the view is too small for them: the page lists them
        self.resize(self.W, self.tall())

    def tall(self):
        return 22+len(PAD if self.pad else KEYS)*18

    def show_again(self, pad=None):
        if pad is not None:
            self.pad = pad
        self.age = 0.
        self.strength = 1.
        self.setVisible(self.room)
        self.update()

    def tick(self, dt):
        self.age += dt
        s = min(max(1-(self.age-SHOWN)/FADE, 0.), 1.)
        if s != self.strength:
            self.strength = s
            self.update()
        self.setVisible(self.room and s > 0)

    def paintEvent(self, e):
        q = QPainter(self)
        q.setRenderHint(QPainter.RenderHint.Antialiasing)
        q.scale(self.scale, self.scale)
        self.panel(q, QRectF(0, 0, self.W, self.tall()), self.strength)
        q.setOpacity(self.strength)
        f = QFont(self.font())
        f.setPixelSize(12)
        bold = QFont(f)
        bold.setWeight(QFont.Weight.Bold)
        for i, (k, what) in enumerate(PAD if self.pad else KEYS):
            y = 12+i*18
            q.setFont(bold)
            q.setPen(QColor("#ffffff"))
            q.drawText(QRectF(12, y, 70, 17), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, k)
            q.setFont(f)
            q.setPen(QColor("#d4d6d2"))
            q.drawText(QRectF(84, y, 160, 17), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, what)


class Word(_Over):
    """A short word at the top: what was just switched."""
    def __init__(self, view):
        super().__init__(view)
        self.resize(320, 34)
        self.text = ""
        self.hide()

    def set(self, text):
        if text != self.text:
            self.text = text
            self.setVisible(bool(text))
            self.update()

    def paintEvent(self, e):
        q = QPainter(self)
        q.setRenderHint(QPainter.RenderHint.Antialiasing)
        width = q.fontMetrics().horizontalAdvance(self.text)+36
        box = QRectF((self.width()-width)/2, 2, width, 30)
        self.panel(q, box)
        q.setPen(QColor("#ffffff"))
        q.drawText(box, Qt.AlignmentFlag.AlignCenter, self.text)


class Hud:
    def __init__(self, view):
        self.view = view
        self.dials, self.keys, self.word = Dials(view), Keys(view), Word(view)
        self.wait = 0.
        self.keys.pad = False
        self.place()
        self.dials.show()
        self.keys.show_again(False)

    def place(self):
        w, h = self.view.width(), self.view.height()
        d, k = self.dials, self.keys
        d.fit(d.W, d.H, min(1., max(.68, w/820)))
        d.move(w-d.width()-14, h-d.height()-14)
        room = min(1., (w-d.width()-42)/k.W, (h-60)/k.tall())
        k.room = room >= .62 and w >= 660           # else they would lie over the car
        if k.room:
            k.fit(k.W, k.tall(), room)
        k.move(14, max(h-k.height()-14, 8))
        self.word.move((w-self.word.width())//2, 12)

    def tick(self, dt, info):
        self.place()
        self.keys.tick(dt)
        self.wait -= dt
        if self.wait <= 0:                          # thirty times a second are enough for numbers
            self.wait = .03
            self.dials.set(info)
        self.word.set(info["message"])

    def close(self):
        for w in (self.dials, self.keys, self.word):
            w.hide()
            w.setParent(None)
            w.deleteLater()
