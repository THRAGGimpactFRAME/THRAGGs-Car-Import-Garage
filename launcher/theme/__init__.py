"""theme: the look of the launcher in one place.
  look.py    colors, type, sizes, the style sheet, and the table old color -> new color
  icons.py   the line drawings (SVG path data)
  parts.py   new faces of the shared controls of ui.py
  frame.py   order of the window: menu in groups, top line, foot, start page
It comes over the launcher with two lines (put.py writes them): at the end of ui.py  `import theme; theme.controls()`, and in app.py under the class Window  `import theme; theme.window(sys.modules[__name__])`."""
import re, sys
from . import look

def controls():
    """ui.py's controls and colors in the new look. Runs at the end of ui.py, so everybody who takes something out of ui gets the new things"""
    ui = sys.modules["ui"]
    if getattr(ui, "dressed", False): return
    from . import parts
    for n, x in parts.NEW.items(): setattr(ui, n, x)
    ui.STYLE = look.style(); ui.dressed = True
    for n in parts.icons.ICONS: ui.GLYPHS.setdefault(n, [])
def window(app):
    from . import frame
    frame.put_over(app)

# ---- the code of the pages: colors that are written into it ----
KEEP = re.compile(r"^\s*(PAINTS|SHOW|AREA_SHOW|INSIDE|LIGHT|_SPARE|_PAINT)\s*=")      # lists of car colors: data, not the look
COLOR = re.compile(r"(?<=[\"' :{(])#[0-9a-fA-F]{6}\b")
MORE = {      # file: [(old text, new text)]; a text that is not there any more is passed over and reported
 "app.py": [("q.scaled(312, 176,", "q.scaled(464, 261,"), ("q.copy((q.width()-312)//2, (q.height()-176)//2, 312, 176)", "q.copy((q.width()-464)//2, (q.height()-261)//2, 464, 261)")],
 "view3d.py": [("vec3 c = mix(vec3(.185,.195,.215), vec3(.075,.078,.088), smoothstep(0.,1.05,length(q)))*(1.-.78*u_night)", "vec3 c = mix(vec3(.43,.43,.425), vec3(.16,.16,.158), smoothstep(0.,1.05,length(q)))*(1.-.9*u_night)")],
 "handlingpage.py": [("QColor(ACCENT)", "QColor(\"#9da09c\")"), ('f"{value:.1f}", ACCENT', 'f"{value:.1f}", TEXT'), ("14, 14)", "3, 3)")],
 "sizepage.py": [("10, 10)", "3, 3)")],
 "guidepage.py": [("8, 8)", "3, 3)"), ("9, 9)", "0, 0)")],
 "garage.py": [("q.drawRoundedRect(r, 8, 8)", "q.drawRoundedRect(r, 3, 3)"), ("q.drawRoundedRect(r, 7, 7)", "q.drawRect(r)"), ("addRoundedRect(p, 5, 5)", "addRect(p)"), ("QPen(QColor(ACCENT), 1) if on", "Qt.NoPen if on")],
 "dialogs.py": [("q.drawRoundedRect(r, 6, 6)", "q.drawRect(r)"), ("q.drawRoundedRect(r, 7, 7)", "q.drawRect(r)"), ('q.setPen(QColor("#e2552f") if on else Qt.NoPen)', "q.setPen(Qt.NoPen)")],
 "colors.py": [("q.drawEllipse(1, 1, size-2, size-2)", "q.drawRoundedRect(1, 1, size-2, size-2, 2, 2)")],
 "rigpages.py": [("border-radius: 8px", "border-radius: 3px")], "pick.py": [],
 "previewbar.py": [('self.cross = button("×", close, "flat", "Puts everything back.")', 'self.cross = button("", close, "flat", "Puts everything back."); self.cross.setIcon(glyph_icon("cross", DIM, 14))'), ("from ui import Latest, button, label\n", "from ui import DIM, Latest, button, glyph_icon, label\n"),
                   ('    def __init__(self, view, title, close):\n        super()', '    MOST = 99      # so many buttons in a line\n    def __init__(self, view, title, close):\n        super()'), ("self.items]; cols = len(need)\n", "self.items]; cols = min(self.MOST, len(need))\n"),
                   ('    LEVELS = ("Light"', '    MOST = 4      # where it is hit, and under that how hard\n    LEVELS = ("Light"'), ("Only a preview: the game bends it a little differently each time.", "A preview: the game bends it differently.")],
 "runnerbox.py": [("border: 1px solid #33353f; border-left: 3px solid {c}; border-radius: 8px;", "border: none; border-left: 3px solid {c};"), ("#fits {{ background: #1f2029;", "#fits {{ background: #363838;")],
}
def neutral(c):
    """a blue-gray of the old look that is not in the table (a page that came later): the same gray without the blue, a little lighter when it is a surface"""
    r, g, b = (int(c[i:i+2], 16) for i in (1, 3, 5)); gray = round(.3*r+.59*g+.11*b)
    if not (3 <= b-min(r, g) <= 22 and b == max(r, g, b) and abs(r-g) <= 6): return c
    return "#{0:02x}{0:02x}{0:02x}".format(min(255, gray+(16 if 24 <= gray < 70 else 6 if gray < 24 else 0)))
def paint(text): return "".join(l if KEEP.match(l) else COLOR.sub(lambda m: look.SWAP.get(m[0].lower()) or neutral(m[0]), l) for l in text.splitlines(True))
def convert(text, name):
    """-> (the code of this file in the new look, [what was not found])"""
    lost = []
    for a, b in MORE.get(name, ()):
        if a in b and b in text: continue      # done before
        if a in text: text = text.replace(a, b)
        elif b not in text and paint(b) not in text: lost.append(a[:70])
    text = text.replace("orange button", "yellow button"); return paint(text), lost
FILES = ("app.py", "ui.py", "view3d.py", "pick.py", "optional.py", "garage.py", "dialogs.py", "colors.py", "setupwin.py", "runnerbox.py", "runnercheck.py", "reportwin.py", "areaview.py", "rigpages.py", "liverymaker.py", "playhud.py", "guide.py", "hideparts.py", "viewextra.py", "updater.py", "toolpages.py")      # and every *page.py: none of them is a reason to build a car again (steps.WINDOW)
def window_code(text): return bool(re.search(r"^\s*(from ui import|import ui\b|from PySide6\.QtWidgets)", text, re.M))      # a file that came later and draws something
def mine(name): return name in FILES or name.endswith("page.py")
LINES = {"ui.py": "\n\n# the look: folder theme\nimport theme; theme.controls()\n", "app.py": "\n\n# the look: folder theme\nimport theme; theme.window(sys.modules[__name__])\n\n"}
def with_lines(text, name):
    """the two lines that switch the look on"""
    if name not in LINES or "theme." in text and "the look: folder theme" in text: return text
    return text.rstrip("\n")+LINES[name] if name == "ui.py" else text.replace('\n\nif __name__ == "__main__":\n    app = QApplication', LINES[name]+'if __name__ == "__main__":\n    app = QApplication', 1)
