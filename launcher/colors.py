"""colors.py: choosing a color: the game's own paints by name, the last ones, or any other."""
from pathlib import Path
from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QColorDialog, QDialog, QGridLayout, QLineEdit, QPushButton, QVBoxLayout, QWidget
from ui import button, label, memory, remember, row
_PAINT = [("Black", "2a13d29a"), ("Dark gray", "9f719151"), ("Silver", "a95fc669"), ("White", "a97ae068"), ("Red", "a93503bd"), ("Dark red", "2eac1bca"), ("Orange", "74d3e942"), ("Yellow", "23572607"), ("Lime green", "ff6b5507"), ("Dark green", "8eb40a0a"), ("Light blue", "22e39407"), ("Blue", "d4a7b41b"), ("Dark blue", "7f02b5ff"), ("Purple", "4ec91249"), ("Pink", "48fd1864"), ("Gold", "99fd08d1"), ("Turquoise", "e4e77c8b")]   # kZonePaints of the plugin
_SPARE = dict(zip([n for n, _ in _PAINT], "0d0d0d 404243 afafaf f0f0ee b01018 560a10 de560e e6b60e 7cc21e 0f2e1b 5a9ede 143fa6 0c1b42 58289a de589a b8923a 149e9e".split()))
INSIDE = [("Black", "0c0c0d"), ("Charcoal", "2a2b2e"), ("Gray", "6a6b6e"), ("Silver", "b0b1b5"), ("White", "ededea"), ("Cream", "e8dcc2"), ("Beige", "c6ab84"), ("Tan", "a87646"), ("Cognac", "8a4820"), ("Brown", "4c2c1a"), ("Red", "b01018"), ("Dark red", "560a10"), ("Orange", "de560e"), ("Yellow", "e6b60e"), ("Green", "1e6a32"), ("Dark green", "0f2e1b"), ("Turquoise", "149e9e"), ("Light blue", "5a9ede"), ("Blue", "143fa6"), ("Dark blue", "0c1b42"), ("Purple", "58289a"), ("Pink", "de589a")]    # kSeatColors
LIGHT = "ffffff ffffff e4f2ff cfe4ff ffe0b4 ffcb6b ffb818 fff000 ff9000 ff6000 ff3c00 ff0000 a80000 ff1080 ff6ab4 ff00ff 8000ff b060ff cdb0ff 4000ff 0010ff 2050ff 0080ff 40b0ff 90e0ff 00ffff 00e0c0 00a090 80ffc0 00c050 00ff00 80ff00 c0ff00".split()    # kLampColors, in the order of pick.LIGHTS

def paints():
    """[(name, rrggbb)]: the game's body colors as the shop calls them"""
    if not hasattr(paints, "now"):
        try: rgb = dict(l.split()[:2] for l in (Path(__file__).parent/"gamepaints.txt").read_text(encoding="utf-8").splitlines() if len(l.split()) > 1)
        except OSError: rgb = {}
        paints.now = [(n, rgb.get(h, _SPARE[n])) for n, h in _PAINT]
    return paints.now
def used(c): remember("colors", [c.name()]+[x for x in memory().get("colors", []) if x != c.name()][:9])
def unit(c): c = QColor(c if str(c).startswith("#") else "#"+str(c)); return c.redF(), c.greenF(), c.blueF()
def dot(color, size=22):
    p = QPixmap(size*2, size*2); p.setDevicePixelRatio(2); p.fill(Qt.transparent); q = QPainter(p); q.setRenderHint(QPainter.Antialiasing); q.setPen(QColor("#858885")); q.setBrush(QColor(color)); q.drawRoundedRect(1, 1, size-2, size-2, 2, 2); q.end(); return QIcon(p)


class Swatches(QWidget):
    """round color buttons with their names in the tooltip"""
    picked = Signal(object)
    def __init__(self, colors, cols=9, size=24):
        super().__init__(); g = QGridLayout(self); g.setContentsMargins(0, 0, 0, 0); g.setSpacing(4)
        for i, (n, c) in enumerate(colors): b = QPushButton(); b.setObjectName("flat"); b.setFixedSize(size+6, size+6); b.setStyleSheet("padding:0"); b.setIcon(dot("#"+c.lstrip("#"), size)); b.setIconSize(QSize(size, size)); b.setToolTip(n); b.setAccessibleName(n); b.setCursor(Qt.PointingHandCursor); b.clicked.connect(lambda _=0, c=c: self.picked.emit(QColor("#"+c.lstrip("#")))); g.addWidget(b, i//cols, i % cols)
        g.setColumnStretch(cols, 1)


class Picker(QDialog):
    def __init__(self, parent, title, start=None, named=None, head="Colors of the game"):
        super().__init__(parent); self.setWindowTitle(title); self.color = None; v = QVBoxLayout(self); v.setContentsMargins(18, 16, 18, 16); v.setSpacing(10); v.addWidget(label(head, "h2")); s = Swatches(named or paints()); s.picked.connect(self.take); v.addWidget(s); last = memory().get("colors", [])
        if last: v.addWidget(label("Last used", "h2")); s = Swatches([(c, c) for c in last]); s.picked.connect(self.take); v.addWidget(s)
        v.addWidget(label("Any other color", "h2")); self.hex = QLineEdit(start or "", placeholderText="For example #c01818"); self.hex.returnPressed.connect(self.typed); v.addLayout(row(self.hex, button("Use it", self.typed), button("Mix one…", self.mix))); v.addLayout(row(None, button("Cancel", self.reject)))
    def take(self, c): self.color = QColor(c); used(self.color); self.accept()
    def typed(self):
        c = QColor("#"+self.hex.text().strip().lstrip("#"))
        if c.isValid(): self.take(c)
        else: self.hex.setStyleSheet("border-color:#ffa15c"); self.hex.setToolTip("A color number has 6 characters, 0 to 9 and a to f.")
    def mix(self):
        c = QColorDialog.getColor(QColor(self.hex.text()) if QColor(self.hex.text()).isValid() else QColor("#808080"), self, "Mix a color", QColorDialog.DontUseNativeDialog)
        if c.isValid(): self.take(c)

def ask(parent, title, start=None, named=None, head="Colors of the game"):
    """a QColor, or None"""
    w = Picker(parent, title, start, named, head); return w.color if w.exec() else None
