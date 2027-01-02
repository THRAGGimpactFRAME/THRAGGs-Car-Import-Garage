"""icons.py: the one icon family of the launcher, our own drawings. SVG path data on a field of 24 x 24, line 1.6, square corners, no fill: drawn like a part in a workshop manual.
ICONS[name] = path data; "." in front of a path = filled. svg(name) gives the same drawing as an .svg text."""
import math, re
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
def C(x, y, r): return f"M{x-r} {y}A{r} {r} 0 1 1 {x+r} {y}A{r} {r} 0 1 1 {x-r} {y}Z"
CAR = "M2.5 16.5V12.5L6 11L9 7H15.5L19 11L21.5 12.5V16.5"
ICONS = {
 "home": ["M3 20.5V9L12 4L21 9V20.5", "M7 20.5V12.5H17V20.5", "M7 15.2H17M7 17.9H17"],
 "car": [CAR+"H19.3M14.7 16.5H9.3M4.7 16.5H2.5", C(7, 16.8, 2.2), C(17, 16.8, 2.2)],
 "overview": ["M4 4.5H20V19.5H4Z", "M7.5 9L9 10.5L11.5 7.8M14 9.2H17M7.5 15L9 16.5L11.5 13.8M14 15.2H17"],
 "identity": ["M2.5 7H21.5V17H2.5Z", "M6 7V17", "M9 14V10.2L10.8 12.4L12.6 10.2V14M15.5 10.2H18.5L16 14"],
 "colors": ["M8 10.5H16V20.5H8Z", "M9.5 10.5V7.5H14.5V10.5M12 7.5V5H14", "M17 4L19.5 2.8M17.2 5.6H20M17 7.2L19.5 8.4"],
 "partcolors": ["M3.5 4H13V20H3.5Z", "M3.5 9.3H13M3.5 14.6H13", "M13 8L17.5 6L21 18.5L13 20"],
 "parts": ["M4 20.5V11L9.5 4H20V20.5Z", "M7 11L10.8 6.5H17.2V11Z", "M14.5 14.2H17.5"],
 "wheels": [C(12, 12, 9), C(12, 12, 5.6), C(12, 12, 1.5), "M12 10.5V6.4M13.4 11.5L17.3 10.3M12.9 13.2L15.3 16.5M11.1 13.2L8.7 16.5M10.6 11.5L6.7 10.3"],
 "liveries": ["M3 15.5V12L8.5 7.5H21V15.5Z", "M10.5 15.5L15 7.5M14 15.5L18.5 7.5"],
 "curated": ["M4 7.5H17V20H4Z", "M7 7.5V4H20V17H17", "M7 16.5L10.5 11.5M10.5 16.5L14 11.5"],
 "size": ["M3 17.5V13L8 9H21V17.5", "M3 21H21M3 19.5V22.5M21 19.5V22.5", "M12 9V4.5M9.8 4.5H14.2"],
 "suspension": ["M7 3.5H17M7 20.5H17", "M12 3.5V5.5L16.5 7L7.5 9.5L16.5 12L7.5 14.5L16.5 17L12 18.5V20.5"],
 "modelparts": ["M3 20V13.5H10.5V20Z", "M13.5 20V13.5H21V20Z", "M8.2 10.5V4H15.8V10.5Z"],
 "structure": ["M4 4H11V8.5H4Z", "M12 10.5H20V14.5H12Z", "M12 17H20V21H12Z", "M6.5 8.5V19H12M6.5 12.5H12"],
 "pivots": ["M5 20.5V3.5", C(5, 7, 1.6), C(5, 17, 1.6), "M5 4.5H12.5V19.5H5", "M15.5 7A9 9 0 0 1 19.5 15.5M17.3 14.2L19.5 16L21 13.6"],
 "skeleton": ["M4 6H20M4 18H20M12 6V18", "M2.5 3.5H5.5V8.5H2.5ZM18.5 3.5H21.5V8.5H18.5ZM2.5 15.5H5.5V20.5H2.5ZM18.5 15.5H21.5V20.5H18.5Z"],
 "collisions": ["M12 3L20.5 7.5V16.5L12 21L3.5 16.5V7.5Z", "M3.5 7.5L12 12L20.5 7.5M12 12V21"],
 "destruction": ["M3 19.5V11L7.5 7L10.5 10L12.5 6.5L15 11L18 8.5L21 12V19.5Z", "M10.5 10L12 14L10.5 19.5M15 11L14 13.5"],
 "handling": ["M4.2 17.5A9 9 0 1 1 19.8 17.5", "M12 13L16.5 8", C(12, 13, 1.5), "M3.8 9.8L5.4 10.6M12 4V5.8"],
 "upgrades": ["M4 20.5H20", "M12 16.5V4M6.5 9.5L12 4L17.5 9.5"],
 "audio": ["M3 9.5H8L13 5V19L8 14.5H3Z", "M16 9A4.5 4.5 0 0 1 16 15M18.6 6.3A8.5 8.5 0 0 1 18.6 17.7"],
 "lights": ["M12.5 5H10A7 7 0 0 0 10 19H12.5Z", "M15.5 7H21.5M15.5 12H21.5M15.5 17H21.5"],
 "cockpit": [C(12, 12, 9), "M3.4 10.5H20.6M9.5 10.5L8.5 14.5L10.8 20.8M14.5 10.5L15.5 14.5L13.2 20.8M8.5 14.5H15.5"],
 "materials": [C(12, 12, 9), "M5.6 18.3L18.3 5.6M4 15.5L15.5 4M8.5 20L20 8.5"],
 "drive": ["M8.5 3.5L3.5 20.5M15.5 3.5L20.5 20.5", "M12 4V7M12 10.2V13.5M12 17V20.5"],
 "tests": ["M5 4.5H19V21H5Z", "M9 4.5V2.8H15V4.5", "M8.5 13L11 15.5L15.5 10"],
 "build": ["M14.5 5.5L19 10L20.8 8.2A5 5 0 0 0 14 3.2L16 5.2", "M13 7.5L16.5 11L7 20.5H3.5V17Z"],
 "logs": ["M5.5 3.5H18.5V20.5H5.5Z", "M8.5 8H15.5M8.5 12H15.5M8.5 16H12.5"],
 "search": [C(10.5, 10.5, 6), "M15 15L20.5 20.5"],
 "full": ["M4 9V4H9M15 4H20V9M20 15V20H15M9 20H4V15"],
 "left": ["M14.5 5.5L8 12L14.5 18.5"], "right": ["M9.5 5.5L16 12L9.5 18.5"], "down": ["M5.5 9L12 15.5L18.5 9"],
 "undo": ["M8.5 4.5L4 9L8.5 13.5", "M4 9H14.5A5 5 0 0 1 14.5 19H9"], "redo": ["M15.5 4.5L20 9L15.5 13.5", "M20 9H9.5A5 5 0 0 0 9.5 19H15"],
 "back": ["M4.5 5V10H9.5", "M4.5 10A8 8 0 1 1 4.6 14.5"],
 "removed": ["M4 7H20M9 7V4H15V7", "M6 7L7 20.5H17L18 7", "M10 11V16.5M14 11V16.5"],
 "guide": ["M3 5H10L12 6.5L14 5H21V19H14L12 20.5L10 19H3Z", "M12 6.5V20.5"],
 "page": ["M5.5 3.5H18.5V20.5H5.5Z", "M8.5 9H15.5M8.5 13H15.5"],
 "runner": ["M3.5 7.5H20.5V19H3.5Z", "M10 10.5L15 13.2L10 16Z", "M8 7.5V4.5H16V7.5"],
 "add": ["M12 5V19M5 12H19"], "tick": ["M4.5 12.5L9.5 17.5L19.5 6.5"], "cross": ["M6 6L18 18M18 6L6 18"],
 "warn": ["M12 3.5L21.5 20.5H2.5Z", "M12 9.5V14.5M12 16.8V18"], "dot": ["."+C(12, 12, 4)], "ring": [C(12, 12, 6)], "info": [C(12, 12, 9), "M12 11V16.5M12 7.2V8.8"],
}
_NUM = re.compile(r"[MLHVCAQZ]|-?\d*\.?\d+")
def _arc(p, x0, y0, rx, ry, rot, large, sweep, x1, y1):
    """an SVG arc (circles only) as a piece of a QPainterPath"""
    dx, dy = (x0-x1)/2, (y0-y1)/2; r = max(rx, math.hypot(dx, dy)); k = math.sqrt(max(0., r*r/(dx*dx+dy*dy)-1)) if dx or dy else 0
    if large == sweep: k = -k
    cx, cy = (x0+x1)/2+k*dy, (y0+y1)/2-k*dx; a = -math.degrees(math.atan2(y0-cy, x0-cx)); b = -math.degrees(math.atan2(y1-cy, x1-cx)); d = b-a
    if sweep and d > 0: d -= 360
    if not sweep and d < 0: d += 360
    p.arcTo(QRectF(cx-r, cy-r, 2*r, 2*r), a, d)
def path(text):
    p = QPainterPath(); t = _NUM.findall(text); i = 0; c = "M"; x = y = sx = sy = 0.
    def n(k):
        nonlocal i
        v = [float(a) for a in t[i:i+k]]; i += k; return v
    while i < len(t):
        if t[i].isalpha(): c = t[i]; i += 1
        if c == "M": x, y = sx, sy = n(2); p.moveTo(x, y); c = "L"
        elif c == "L": x, y = n(2); p.lineTo(x, y)
        elif c == "H": x, = n(1); p.lineTo(x, y)
        elif c == "V": y, = n(1); p.lineTo(x, y)
        elif c == "C": a = n(6); p.cubicTo(*a); x, y = a[4:]
        elif c == "Q": a = n(4); p.quadTo(*a); x, y = a[2:]
        elif c == "A": a = n(7); _arc(p, x, y, *a); x, y = a[5:]
        elif c == "Z": p.closeSubpath(); x, y = sx, sy
    return p
_KEPT = {}
def draw(q, name, rect, color, width=1.6):
    """draws one icon into rect"""
    if name not in _KEPT: _KEPT[name] = [(d.startswith("."), path(d.lstrip("."))) for d in ICONS[name]]
    q.save(); q.setRenderHint(QPainter.Antialiasing); q.translate(rect.x(), rect.y()); q.scale(rect.width()/24, rect.height()/24); c = QColor(color); pen = QPen(c, width, Qt.SolidLine, Qt.SquareCap, Qt.MiterJoin)
    for full, p in _KEPT[name]: q.setPen(Qt.NoPen if full else pen); q.setBrush(c if full else Qt.NoBrush); q.drawPath(p)
    q.restore()
def svg(name, color="#1d1e1e", width=1.6):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="{width}" stroke-linecap="square">'+"".join(f'<path d="{d.lstrip(".")}"'+(f' fill="{color}"' if d.startswith(".") else "")+"/>" for d in ICONS[name])+"</svg>"
