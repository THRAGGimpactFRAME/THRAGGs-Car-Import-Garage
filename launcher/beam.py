"""beam.py: a small picture of the "Laser Eye" beam as it looks at night, for the page "Parts": same strengths as the plugin (kClear in plugin/laser.hpp) and same shape as tools/scripts/laserbeam.py."""
import numpy as np
from PySide6.QtCore import QRect
from PySide6.QtGui import QImage, QPainter, QPainterPath
from PySide6.QtWidgets import QWidget
GLOW = (2500, 1100, 520, 270, 155, 90, 54, 32, 18, 9)          # 0 %, 10 % ... 90 % transparent

def picture(w, h, color, clear):
    """rgb picture: a road at night with its white lines, and the beam from the lamp (left) down to the ground (right)"""
    y, x = np.mgrid[0:h, 0:w].astype(float); u = x/w; rng = np.random.default_rng(3); road = np.repeat((1.1+.9*rng.random((h, w)))[..., None], 3, 2)*[1., .96, .88]
    for k in range(5): road[np.abs(x-(w*(.16+.19*k)+(h-y)*.45)) < w*.017] = (9., 9., 8.6)
    road[y < h*.2] *= .25; top, end = h*.27, h*.8; mid = top+(end-top)*u; wide = h*(.13+.03*u); d = np.abs(y-mid)/wide
    beam = .62*(.93*np.exp(-(d/.4)**2)+.07*np.clip(1-d, 0, 1))*(d < 1); fade = np.sqrt(.16+.84*(1-u)**1.5); c = np.array(color, float); c = np.where(c <= .04045, c/12.92, ((c+.055)/1.055)**2.4); c = c+.012*(1-c)
    a = (beam*fade)[..., None]; light = road*(1-a)+a*fade[..., None]*GLOW[clear]*c*max(1., float(c@(.2126, .7152, .0722))/.2126)**-1.35;   # bright colors weaker, as in the plugin
    v = 1-np.exp(-light/11.); return (255*np.where(v <= .0031308, 12.92*v, 1.055*v**(1/2.4)-.055)+.5).clip(0, 255).astype("u1")

class Beam(QWidget):
    def __init__(self): super().__init__(); self.setFixedHeight(76); self.how = ((1., 1., 1.), 5); self.setToolTip("How the beam looks at night. The stripes show how much you see through it."); self.setAccessibleName("Picture of the beam")
    def show_it(self, color, clear): self.how = (tuple(color), clear); self.update()
    def paintEvent(self, _):
        k = self.devicePixelRatioF(); w, h = max(8, round(self.width()*k)), max(8, round(self.height()*k)); a = np.ascontiguousarray(picture(w, h, *self.how)); i = QImage(a.data, w, h, 3*w, QImage.Format_RGB888); p = QPainter(self); p.setRenderHint(QPainter.Antialiasing); q = QPainterPath(); q.addRoundedRect(self.rect(), 6, 6); p.setClipPath(q); p.drawImage(QRect(0, 0, self.width(), self.height()), i); p.end()
