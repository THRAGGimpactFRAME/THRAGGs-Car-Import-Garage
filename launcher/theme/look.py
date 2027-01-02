"""look.py: the numbers of the design: colors, type, sizes, and the style sheet made from them. Nothing else in the launcher should hold a color of the window.

The idea: a paint shop judges color against neutral gray under even light. So the tools are neutral gray without any tint, flat and square like a tool cabinet; the car stands in a lit bay and is the only colorful thing.
Chrome yellow is the paint marker: it marks where you are and the one thing to press next, nothing else."""
from pathlib import Path
HERE = Path(__file__).resolve().parent
# surfaces, from the back to the front
FLOOR, RAIL, BENCH, RAISED, OVER = "#1c1d1d", "#232424", "#2c2d2d", "#3c3e3d", "#4a4c4b"
LINE, EDGE, ON = "#3b3d3c", "#5a5d5b", "#646765"      # ON = chosen, white writing on it (5.7 to 1)
TEXT, DIM, OFF = "#f2f2ee", "#b6b8b4", "#7f827f"      # on BENCH: 12.3, 6.9 and, only for things that are switched off, 3.5 to 1
MARK, MARK_OVER, MARK_OFF, INK = "#ffc61a", "#ffd65c", "#5c5233", "#1b1a12"      # the paint marker, and the writing on it (12 to 1)
GOOD, UNSURE, BAD, NEWS = "#8fce98", "#ffa15c", "#ff8a7c", "#9cc4e4"      # applied or tested, needs a look, error or removal, worth knowing
# type: Bahnschrift (DIN, the letters of number plates and technical drawings; on every Windows 10 and 11) for everything that is a name, a control or a number; Segoe UI for sentences
HEAD = "'Bahnschrift SemiBold SemiCondensed','Segoe UI Semibold'"; TOOL = "'Bahnschrift SemiCondensed','Segoe UI'"; READ = "'Segoe UI Variable Text','Segoe UI'"
XL, L_, M_, S_, XS = 27, 21, 15, 13, 12      # page title, name of the car, heading and control, sentence, remark
R = 3      # one small corner for things you can press, none for surfaces

# colors that stand in the code of single pages, old -> new (put.py and the test driver change them in one go)
SWAP = {"#e2552f": MARK, "#ff8a5c": MARK, "#ff9a6b": MARK, "#ffb199": MARK_OVER, "#c9451f": MARK, "#dc5430": MARK_OVER,
        "#15161c": FLOOR, "#12131a": FLOOR, "#141518": FLOOR, "#101114": FLOOR, "#101117": FLOOR, "#17181b": FLOOR, "#1b1c25": RAIL, "#181920": BENCH, "#1d1e28": BENCH, "#1d1f23": BENCH, "#1a1c20": FLOOR,
        "#22232e": "#343636", "#21232d": "#343636", "#26292e": "#363838", "#262833": "#363838", "#282a36": "#363838", "#2b2e34": LINE, "#2b2d39": RAISED, "#31333f": RAISED, "#37292a": OVER, "#3a2a25": OVER,
        "#2d2f3b": LINE, "#2f3140": LINE, "#393c4a": EDGE, "#494c5c": EDGE, "#5c5f6f": EDGE, "#33373f": RAISED, "#3a3e46": RAISED, "#55585f": EDGE, "#44474f": EDGE, "#6a6e77": "#858885",
        "#2a2521": "#343636", "#5a4a30": "#343636", "#2e2022": "#3d3230", "#7a3b34": "#3d3230",
        "#a6a8b3": DIM, "#a4a6ad": DIM, "#8b8e96": "#9b9e9a", "#85888f": "#9b9e9a", "#8a7a74": DIM, "#b9bcc6": "#c9cbc7", "#c4c6d0": "#d4d6d2", "#c4c6cc": "#d4d6d2", "#6d707c": OFF, "#43464e": "#5f6260", "#80838c": OFF,
        "#e9e7e3": TEXT, "#e8e6e1": TEXT, "#f2f0ec": TEXT, "#f3f1ed": TEXT, "#dcdad6": TEXT,
        "#6fc48a": GOOD, "#f0b45a": UNSURE, "#ef7a6a": BAD, "#ff9f8c": BAD, "#7db7e8": NEWS, "#78b4f0": NEWS}

def style():
    a = lambda n: (HERE/n).as_posix()
    return f"""
* {{ font-family: {READ}; font-size: {S_}px; color: {TEXT}; }}
QMainWindow, QDialog, QMessageBox {{ background: {BENCH}; }} #page {{ background: {FLOOR}; }}
#side {{ background: {RAIL}; }} #panel {{ background: {BENCH}; }} #bar, #topbar {{ background: {RAIL}; }} #panel #bar {{ background: {BENCH}; border-top: 1px solid {LINE}; }} #viewbar {{ background: {FLOOR}; }}
QLabel#h1 {{ font-family: {HEAD}; font-size: {XL}px; }} QLabel#h2 {{ font-family: {HEAD}; font-size: {M_}px; qproperty-indent: 0; }} #inner > QLabel#h2 {{ padding-top: 6px; }}
QLabel#dim {{ color: {DIM}; }} QLabel#small {{ color: {DIM}; font-size: {XS}px; }} QLabel#warn {{ color: {UNSURE}; }} QFrame#note QLabel#warn {{ color: {TEXT}; }}
QLabel#crumb {{ font-family: {HEAD}; font-size: {L_}px; }} QLabel#brand {{ font-family: {HEAD}; font-size: {M_}px; }} QLabel#stage {{ color: {DIM}; font-family: {TOOL}; font-size: {XS}px; }} QLabel#chip {{ font-family: {TOOL}; font-size: 14px; }}
QLabel#tip {{ background: {FLOOR}; border: 1px solid {EDGE}; border-radius: {R}px; padding: 5px 9px; }} QLabel#drop {{ background: rgba(28,29,29,235); border: 2px dashed {MARK}; font-family: {HEAD}; font-size: {XL}px; }}
QFrame#start {{ background: transparent; border: 2px dashed {EDGE}; }} QFrame#start:hover {{ border-color: {MARK}; }} QFrame#float, QFrame#finder {{ background: {BENCH}; border: 1px solid {EDGE}; border-radius: {R}px; }}
QFrame#note, QFrame#fits {{ background: #363838; border: none; border-left: 3px solid {UNSURE}; }} QFrame#note QPushButton#view, QFrame#card QPushButton#view {{ background: {OVER}; border-color: {OVER}; }} QFrame#card {{ background: #242525; border: none; border-radius: {R}px; }} #strip {{ background: #343636; border: none; }}
QPushButton {{ font-family: {TOOL}; font-size: {M_}px; background: {RAISED}; border: 1px solid {RAISED}; border-radius: {R}px; padding: 6px 13px; }} QPushButton:hover {{ background: {OVER}; border-color: {OVER}; }} QPushButton:pressed {{ background: {LINE}; }}
QPushButton:focus {{ border-color: {TEXT}; }} QPushButton:disabled {{ color: {OFF}; background: #313332; border-color: #313332; }}
QPushButton#main {{ font-family: {HEAD}; background: {MARK}; border-color: {MARK}; color: {INK}; padding: 6px 17px; }} QPushButton#main:hover {{ background: {MARK_OVER}; border-color: {MARK_OVER}; }} QPushButton#main:focus {{ border-color: {TEXT}; }} QPushButton#main:disabled {{ background: {MARK_OFF}; border-color: {MARK_OFF}; color: #b9ae8a; }}
#panel QPushButton#main {{ background: transparent; border-color: {MARK}; color: {MARK}; }} #panel QPushButton#main:hover {{ background: #47422c; }} #panel QPushButton#main:focus {{ border-color: {TEXT}; }} #panel QPushButton#main:disabled {{ background: #313332; border-color: #313332; color: {OFF}; }} #panel QPushButton#main[first="true"] {{ background: {MARK}; color: {INK}; }} #panel QPushButton#main[first="true"]:hover {{ background: {MARK_OVER}; }} #panel QPushButton#main[first="true"]:disabled {{ background: {MARK_OFF}; border-color: {MARK_OFF}; color: #b9ae8a; }}
QPushButton#danger {{ color: {BAD}; }} QPushButton#danger:hover {{ background: #55413e; border-color: #55413e; }} QPushButton#danger:disabled {{ color: {OFF}; }}
QPushButton#seg, QPushButton#pick {{ background: #353737; border-color: #353737; color: #d4d6d2; padding: 6px 8px; }} QPushButton#seg:hover, QPushButton#pick:hover {{ background: {RAISED}; border-color: {RAISED}; }} QPushButton#seg:focus, QPushButton#pick:focus {{ border-color: {TEXT}; }} QPushButton#seg:disabled {{ color: {OFF}; }}
QPushButton#seg:checked, QPushButton#pick:checked, QPushButton#view:checked {{ background: {ON}; border-color: {ON}; color: #ffffff; }} QPushButton#seg:checked:focus, QPushButton#pick:checked:focus {{ border-color: {TEXT}; }} QPushButton#seg:checked:disabled {{ background: {OVER}; border-color: {OVER}; color: #a5a8a4; }}
#topbar QPushButton#seg, QPushButton#undo {{ background: transparent; border-color: transparent; color: {TEXT}; padding: 5px 8px; }} #topbar QPushButton#seg:hover, QPushButton#undo:hover {{ background: {RAISED}; }} #topbar QPushButton#seg:focus, QPushButton#undo:focus {{ border-color: {TEXT}; }} #topbar QPushButton#seg:disabled, QPushButton#undo:disabled {{ color: {OFF}; }}
QPushButton#view {{ font-size: 14px; padding: 4px 9px; }} ReportWindow QLabel#h2 {{ padding-top: 4px; }} #viewbar QPushButton#view {{ background: transparent; border-color: transparent; color: {DIM}; }} #viewbar QPushButton#view:hover {{ color: {TEXT}; background: {RAIL}; }} #viewbar QPushButton#view:focus {{ border-color: {EDGE}; }} #viewbar QPushButton#view:disabled {{ color: {OFF}; }}
#viewbar QPushButton#view:checked {{ background: {ON}; color: #ffffff; }} #viewbar QPushButton#view[kind="tab"] {{ border-radius: 0; border: none; border-bottom: 2px solid transparent; padding: 5px 9px 4px 9px; }} #viewbar QPushButton#view[tight="true"] {{ padding: 4px 5px; }} #viewbar QPushButton#view[kind="tab"][tight="true"] {{ padding: 5px 6px 4px 6px; }} #viewbar QPushButton#view[kind="tab"]:checked {{ background: transparent; color: {TEXT}; border-bottom-color: {MARK}; }}
QPushButton#flat {{ background: transparent; border-color: transparent; padding: 4px 6px; color: {DIM}; font-size: 14px; }} QPushButton#flat:hover {{ color: {TEXT}; background: {RAISED}; }} QPushButton#flat:focus {{ border-color: {EDGE}; }} QPushButton#flat:disabled {{ color: #5f6260; }}
QPushButton#search {{ text-align: left; padding: 6px 9px; background: {FLOOR}; border-color: {FLOOR}; color: {DIM}; font-size: 14px; }} QPushButton#search:hover {{ border-color: {EDGE}; color: {TEXT}; }}
QPushButton#fold {{ font-family: {HEAD}; background: transparent; border: none; border-top: 1px solid {LINE}; border-radius: 0; padding: 12px 2px 9px 20px; text-align: left; }} QPushButton#fold:hover {{ color: #ffffff; }} QPushButton#fold:focus {{ border-top-color: {TEXT}; }}
QPushButton#task {{ text-align: left; padding: 9px 8px 9px 32px; background: transparent; border: none; border-bottom: 1px solid {LINE}; border-radius: 0; }} QPushButton#task:hover {{ background: #363838; }} QPushButton#task:focus {{ border-bottom-color: {TEXT}; }}
QPlainTextEdit, QLineEdit, QComboBox, QDoubleSpinBox, QSpinBox {{ background: #181919; border: 1px solid {LINE}; border-radius: {R}px; padding: 6px 9px; selection-background-color: {MARK}; selection-color: {INK}; }} QPlainTextEdit {{ padding: 6px; font-size: {XS}px; }}
QLineEdit:hover, QComboBox:hover, QDoubleSpinBox:hover, QSpinBox:hover {{ border-color: {EDGE}; }} QLineEdit:focus, QComboBox:focus, QDoubleSpinBox:focus, QSpinBox:focus, QPlainTextEdit:focus {{ border-color: {TEXT}; }} QDoubleSpinBox, QSpinBox, QComboBox {{ font-family: {TOOL}; font-size: {M_}px; }} QDoubleSpinBox, QSpinBox {{ padding: 2px 7px; }} QLineEdit:disabled, QComboBox:disabled, QDoubleSpinBox:disabled, QSpinBox:disabled {{ color: {OFF}; background: #282929; border-color: #282929; }}
QComboBox::drop-down {{ border: none; width: 26px; }} QComboBox::down-arrow {{ image: url("{a('down.png')}"); width: 12px; height: 12px; }} QComboBox QAbstractItemView {{ background: {RAIL}; border: 1px solid {EDGE}; outline: none; selection-background-color: {OVER}; selection-color: {TEXT}; }}
QListWidget {{ background: transparent; border: none; outline: none; }} QListWidget::item {{ border-radius: 0; padding: 6px; }} QListWidget::item:hover {{ background: #363838; }} QListWidget::item:selected {{ background: {OVER}; color: {TEXT}; }} QListWidget#box {{ background: {FLOOR}; border: 1px solid {FLOOR}; border-radius: {R}px; padding: 2px; }} QListWidget#box:focus {{ border-color: {EDGE}; }}
QTreeWidget {{ outline: none; }} QHeaderView::section {{ background: {RAIL}; color: {DIM}; border: none; padding: 5px; }}
QSlider:horizontal {{ min-height: 22px; }} QSlider::groove:horizontal {{ height: 2px; background: {EDGE}; }} QSlider::sub-page:horizontal {{ background: {DIM}; }} QSlider::handle:horizontal {{ width: 9px; height: 18px; margin: -8px 0; border-radius: 2px; background: {TEXT}; }} QSlider::handle:horizontal:hover {{ background: #ffffff; }} QSlider::handle:horizontal:focus {{ background: {MARK}; }} QSlider::handle:horizontal:disabled {{ background: {EDGE}; }} QSlider::sub-page:horizontal:disabled, #viewbar QSlider::sub-page:horizontal {{ background: {EDGE}; }}
Card, Picture, Table, Dials {{ font-family: {TOOL}; }}
QCheckBox {{ spacing: 9px; }} QCheckBox::indicator {{ width: 16px; height: 16px; border-radius: 2px; border: 1px solid {EDGE}; background: {FLOOR}; }} QCheckBox::indicator:hover {{ border-color: {DIM}; }} QCheckBox::indicator:checked {{ background: #dfe0db; border-color: #dfe0db; image: url("{a('check.png')}"); }} QCheckBox::indicator:checked:disabled {{ background: #6b6e6c; border-color: #6b6e6c; }} QCheckBox:disabled {{ color: {OFF}; }} QCheckBox:focus {{ color: #ffffff; }} QCheckBox::indicator:focus {{ border-color: {TEXT}; }}
QProgressBar {{ background: {FLOOR}; border: none; border-radius: 0; height: 6px; }} QProgressBar::chunk {{ background: {MARK}; }}
QScrollArea {{ border: none; background: transparent; }} #inner {{ background: transparent; }} QScrollBar:vertical {{ background: transparent; width: 8px; }} QScrollBar::handle:vertical {{ background: {RAISED}; min-height: 30px; margin: 0 1px 0 2px; }} QScrollBar::handle:vertical:hover {{ background: {EDGE}; }} QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }} QScrollBar:horizontal {{ background: transparent; height: 8px; }} QScrollBar::handle:horizontal {{ background: {RAISED}; min-width: 30px; }}
QMenu {{ background: {RAIL}; border: 1px solid {EDGE}; padding: 4px 0; }} QMenu::item {{ font-family: {TOOL}; font-size: {M_}px; padding: 6px 24px 6px 14px; }} QMenu::item:selected {{ background: {OVER}; }} QMenu::item:disabled {{ color: {OFF}; }} QMenu::separator {{ height: 1px; background: {LINE}; margin: 4px 0; }}
QToolTip {{ background: {FLOOR}; color: {TEXT}; border: 1px solid {EDGE}; padding: 5px; }}
"""
