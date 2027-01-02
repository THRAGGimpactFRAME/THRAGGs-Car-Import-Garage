"""toolpages.py: the pages of the left menu that live in files of their own. app.py makes them; each page belongs to one file. Contract: tools/notes/workshop.md
The window draws TITLE and HINT above the page and puts the page into a scroll area (a column 340 to 430 px wide): a page draws neither, and has no scroll area of its own."""
from PySide6.QtWidgets import QWidget

class ToolPage(QWidget):
    ID = ""; TITLE = ""; ICON = ""; HINT = ""        # HINT = one short sentence under the title. ICON = a name out of ui.GLYPHS; left empty, the class name picks it
    WORDS = ()                                       # more words for the search (Ctrl+K)
    ORDER = 50                                       # place in the menu
    HAND = True                                      # also for the ready-made cars
    FILL = False                                     # True = the page takes the whole height of the column (a list that scrolls by itself)
    OWNS_KEYS = False                                # True = while this page is open the window's single keys (1 to 8, N, B, Delete) are off
    def __init__(self, win): super().__init__(); self.win = win
    # win.car (folder, Path), win.doc (launcher.json as a dict), win.view (CarView), win.touched(key) after EVERY change (saves, one step of undo), win.hint(text), win.question(text, yes, no)
    def show_car(self): pass                         # another car, or undo/redo, or a change on another page: read win.doc again and fill the controls (win.doc can be None)
    def enter(self): pass                            # the page was opened: put your marks into the 3D view
    def leave(self): pass                            # take ALL your marks out again
    def clicked(self, node, material, point, keys): return False    # a click on the car while this page is open; True = handled here
    def stage(self): return None                     # a widget that takes the place of the 3D view while the page is open (rating card), or None
    def notes(self): return []                       # for the page "Tests", after show_car(): sentences, or (True, sentence) for one that stops a build

# file:class, in any order; a file that is missing or fails to load is left out with a line in tools/logs/launcher-error.log
MODULES = ["sizepage:Size", "rigpages:ModelParts", "rigpages:Structure", "rigpages:Pivots", "rigpages:Skeleton", "collisionpage:Collisions", "destructionpage:Destruction", "handlingpage:Handling",
           "audiopage:Audio", "lightspage:Lights", "cockpitpage:Cockpit", "materialspage:Materials", "partcolorpage:PartColors", "liverymaker:Curated", "playpage:Drive", "stancepage:Stance"]
