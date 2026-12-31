"""audiopage.py: the page "Audio": which car of the game this car sounds like (audiodata.py takes it into the game), and a preview.

The preview is a small synthesizer of our own: it builds an engine from the number of cylinders and when they fire. It is NOT the game's recording, the page says so.
engine_voice(doc, car) is also for the page "Drive": e.rate, e.idle, e.top; e.block(rpm, load, n) and e.horn(n) give int16 samples, phase carried on from call to call."""
import os, tempfile, wave
import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox, QFrame, QLineEdit, QListWidget, QListWidgetItem, QVBoxLayout
import audiodata, gamecars
from toolpages import ToolPage
from ui import button, label, row
try: import winsound
except ImportError: winsound = None

RATE = 22050
# kind: (idle rpm, top rpm, [(when a cylinder fires, as a part of two turns, how loud)], pipe tone in Hz, how long a bang rings in s, how rough)
def _even(n, gains=None): return [(i/n, gains[i % len(gains)] if gains else 1.) for i in range(n)]
ENGINES = {
    "v8": (750, 6800, _even(8, (1., .55, .6, .95, .6, 1., .9, .5)), 92, .012, .35),      # cross-plane: the two banks fire unevenly, that is the burble
    "v6": (750, 7000, _even(6, (1., .8)), 118, .010, .3),
    "i6": (750, 7200, _even(6), 132, .009, .2),
    "i4": (850, 7500, _even(4), 140, .009, .3),
    "flat": (800, 7500, [(0, 1.), (.27, .65), (.5, .95), (.77, .6)], 110, .011, .35),    # pipes of different length: every second bang comes late
    "v10": (900, 8500, _even(10, (1., .85)), 175, .007, .2),
    "v12": (900, 8800, _even(12), 215, .006, .12),
    "truck": (600, 2800, _even(6, (1., .9, .95)), 62, .020, .8),
    "bike": (1100, 11000, [(0, 1.), (.4375, .85)], 150, .008, .4),
    "other": (850, 7000, _even(4), 130, .009, .35),
    "electric": (0, 12000, [], 0, 0, 0)}


class Voice:
    rate = RATE
    def __init__(self, kind="v8"):
        self.kind = kind if kind in ENGINES else "other"; self.idle, self.top, fires, self.tone, self.ring, self.rough = ENGINES[self.kind]
        self.at = np.array([a for a, _ in fires]); self.loud = np.array([g for _, g in fires]); self.phase = 0.; self.rpm = float(self.idle); self.load = 0.; self.noise = np.random.default_rng(7); self.blown = 0

    def block(self, rpm, load, n):
        """n samples at this engine speed and load (0..1); both glide from where the last call ended"""
        n = int(n)
        if n <= 0: return np.zeros(0, "i2")
        rpm = float(np.clip(rpm, self.idle*.8, self.top*1.03)); load = float(np.clip(load, 0., 1.)); r = np.linspace(self.rpm, rpm, n+1)[1:]; l = np.linspace(self.load, load, n+1)[1:]; self.rpm, self.load = rpm, load
        if self.kind == "electric":      # phase = turns of the motor: a whine that follows the speed, louder under load
            p = self.phase+np.cumsum(r/60.)/RATE; self.phase = float(p[-1] % 1.); w = 2*np.pi*p; fade = np.clip(r/900., 0, 1)
            x = (np.sin(w*4)*.55+np.sin(w*9)*.25*(.4+l)+np.sin(w*18)*.12*l)*fade*(.25+.45*l)
        else:
            cycle = np.maximum(r, 200.)/120.; p = self.phase+np.cumsum(cycle)/RATE; self.phase = float(p[-1] % 1.); turn = 1./cycle      # seconds for two turns of the engine
            dt = ((p[:, None]-self.at[None, :]) % 1.)*turn[:, None]; dt = np.stack([dt, dt+turn[:, None]])                              # since each cylinder fired, and the time before
            fade = np.exp(-dt/self.ring)*self.loud; bang = (fade*(np.sin(2*np.pi*self.tone*dt)+(.25+.45*l[:, None])*np.sin(2*np.pi*self.tone*3.1*dt))).sum((0, 2))
            hiss = self.noise.uniform(-1, 1, n)*(np.exp(-dt[0]/(self.ring*.35))*self.loud).sum(1)*self.rough*(.35+l)
            x = np.tanh((bang+hiss*.8)*(.55+.5*l)/np.sqrt(max(1., len(self.at)/4)))*(.45+.4*l)
        return (np.clip(x, -1, 1)*24000).astype("i2")

    def horn(self, n):
        t = (self.blown+np.arange(int(n)))/RATE; self.blown = (self.blown+int(n)) % (RATE*5); two = np.tanh(3*np.sin(2*np.pi*415*t))+np.tanh(3*np.sin(2*np.pi*520*t))      # both tones are whole in 5 s: no click
        return (two*5200).astype("i2")


def host_of(car, doc):
    """the car of the game (entry of gamecars) that this car belongs to, or None"""
    d = doc or {}; h = (d.get("host") or {}).get("hash")
    if not h and car and d.get("model"):
        try: h = gamecars.host_of(car, d["model"], None)
        except (OSError, ValueError, IndexError): h = None
    return gamecars.car(h) if h else None

def engine_voice(doc, car=None):
    c = audiodata.chosen(doc) or host_of(car, doc)
    return Voice(audiodata.kind_of(c) if c else "v8")


def drive(voice):
    """a few seconds of it: idle, up through the revs, off the gas, idle"""
    out, step = [], 441; top = voice.top*.93; idle = max(voice.idle, 1)
    for seconds, a, b, load in ((1.0, idle, idle, .15), (1.5, idle, top, 1.), (.4, top, top, .8), (1.4, top, idle, 0.), (.8, idle, idle, .15)):
        k = int(seconds*RATE/step)
        for i in range(k): out.append(voice.block(a+(b-a)*((i+1)/k)**(1.4 if b > a else .7), load, step))
    x = np.concatenate(out).astype("f4"); fade = min(len(x), RATE//20); x[:fade] *= np.linspace(0, 1, fade); x[-fade:] *= np.linspace(1, 0, fade); return x.astype("i2")

def play(samples):
    """through the PC's speakers, beside the window. False = no sound here"""
    if winsound is None: return False
    path = os.path.join(tempfile.gettempdir(), f"carlauncher-preview-{os.getpid()}.wav")
    try:
        winsound.PlaySound(None, 0)      # a sound that still plays holds the file
        with wave.open(path, "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE); w.writeframes(samples.tobytes())
        winsound.PlaySound(path, winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
    except (OSError, RuntimeError): return False
    return True
def hush():
    if winsound:
        try: winsound.PlaySound(None, 0)
        except RuntimeError: pass


def card(title=""):
    """a box of the pages Audio, Lights and Cockpit"""
    f = QFrame(); f.setObjectName("card"); v = QVBoxLayout(f); v.setContentsMargins(12, 10, 12, 12); v.setSpacing(7)
    if title: v.addWidget(label(title, "h2"))
    return f, v
def page_box(page):
    v = QVBoxLayout(page); v.setContentsMargins(0, 0, 0, 0); v.setSpacing(10); return v


class Audio(ToolPage):
    ID = "audio"; TITLE = "Audio"; ICON = "audio"; HINT = "Which car of the game this car sounds like."
    WORDS = ("sound", "engine", "motor", "horn", "exhaust note", "v8", "electric")
    ORDER = 60

    def __init__(self, win):
        super().__init__(win); v = page_box(self); self.quiet = False
        f, c = card("Sound of this car"); self.now = label("", "h1"); self.how = label("", "dim"); c.addWidget(self.now); c.addWidget(self.how)
        self.blisten = button("Listen", self.listen, "main", "Plays a few seconds: idle, revs up, off the gas."); self.bhorn = button("Horn", self.horn, tip_="A short blow of a preview horn."); self.bstop = button("Stop", hush)
        c.addLayout(row(self.blisten, self.bhorn, self.bstop, None)); c.addWidget(label("Preview made by the launcher from the kind of engine. In the game you hear the game's own recording of that car.", "small")); v.addWidget(f)
        f, c = card("Choose a sound"); self.kind = QComboBox(); self.kind.setAccessibleName("Kind of engine"); self.kind.setMaxVisibleItems(14); self.kind.addItem("All kinds", "")
        for k, n in audiodata.KINDS:
            number = sum(audiodata.kind_of(x) == k for x in gamecars.cars())
            if number: self.kind.addItem(f"{n}  ({number})", k)
        self.kind.currentIndexChanged.connect(lambda _: self.refill()); c.addWidget(self.kind)
        self.search = QLineEdit(); self.search.setPlaceholderText("Search a car of the game"); self.search.setClearButtonEnabled(True); self.search.textChanged.connect(lambda _: self.refill()); c.addWidget(self.search)
        self.list = QListWidget(); self.list.setObjectName("box"); self.list.setMinimumHeight(260); self.list.setAccessibleName("Sounds"); self.list.currentItemChanged.connect(self.picked); c.addWidget(self.list, 1); v.addWidget(f, 1)
        v.addWidget(label("The engine sound brings that car's other sounds with it, such as its horn. It is in the game after the next build. The kinds are sorted by the real car each one looks like, so trust your ears.", "small"))

    # -- what stands there
    def usual(self): return host_of(self.win.car, self.win.doc)
    def refill(self):
        was, self.quiet = self.quiet, True; self.list.clear(); doc = self.win.doc; now = audiodata.chosen(doc); kind = self.kind.currentData(); words = gamecars.plain(self.search.text()).split(); names = dict(audiodata.KINDS)
        if doc and not kind and not words:
            h = self.usual(); self.add(f"Like its GTA 6 car\n{h['name'] + ' · ' + names[audiodata.kind_of(h)] if h else 'choose the GTA 6 car first'}", "", not now)
        for x in gamecars.cars() if doc else ():
            k = audiodata.kind_of(x)
            if (kind and k != kind) or not all(w in x["words"] for w in words): continue
            self.add(f"{x['name']}\n{names[k]}", x["model"], bool(now) and now["model"] == x["model"])
        self.quiet = was
        if self.list.currentItem(): self.list.scrollToItem(self.list.currentItem(), QListWidget.PositionAtCenter)
    def add(self, text, model, on):
        i = QListWidgetItem(text); i.setData(Qt.UserRole, model); self.list.addItem(i)
        if on: self.list.setCurrentItem(i)
    def say(self):
        doc = self.win.doc; c = audiodata.chosen(doc); h = self.usual() if doc else None; names = dict(audiodata.KINDS); x = c or h
        self.now.setText(x["name"] if x else "No car" if not doc else "Not chosen")
        self.how.setText("" if not doc else f"{names[audiodata.kind_of(x)]} · " + ("chosen by you" if c else "like its GTA 6 car") if x else "Choose the GTA 6 car or a sound.")
        for b in (self.blisten, self.bhorn, self.bstop, self.list, self.kind, self.search): b.setEnabled(bool(doc))

    # -- what the user does
    def picked(self, item, _=None):
        doc = self.win.doc
        if self.quiet or not item or not doc: return
        model = item.data(Qt.UserRole)
        if model == ((doc.get("audio") or {}).get("car") or ""): return
        if model: doc["audio"] = {"car": model}
        else: doc.pop("audio", None)
        self.say(); self.win.touched("audio")
    def listen(self):
        if self.win.doc and not play(drive(engine_voice(self.win.doc, self.win.car))): self.win.hint("The preview could not be played on this PC.")
    def horn(self):
        if self.win.doc and not play(Voice().horn(int(RATE*.7))): self.win.hint("The preview could not be played on this PC.")

    def show_car(self): self.say(); self.refill()
    def leave(self): hush()
