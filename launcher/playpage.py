"""playpage.py: the page "Drive": one button, then the car is driven in the 3D view with the keyboard or a gamepad.
The drive itself is in playrun.py (motion: playphysics.py, the test area: playworld.py, its picture: playdraw.py, keys: viewplay.py).
Window code only: nothing here changes a car or takes part in a build."""
import os, sys

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QCheckBox, QVBoxLayout

from toolpages import ToolPage
from ui import button, grid, label, row


class Drive(ToolPage):
    ID, TITLE, ICON = "drive", "Drive", "play"
    HINT = "Take this car for a drive on a test area."
    WORDS = ("play", "preview", "test", "race", "gamepad", "controller", "night", "horn", "engine sound")
    ORDER = 90
    HAND = True
    OWNS_KEYS = True                # the window's own single keys stay quiet while this page is open

    def __init__(self, win):
        super().__init__(win)
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(8)
        self.go_button = button("Drive this car", self.toggle, "main", "Starts the drive in the picture. Esc ends it.")
        v.addWidget(self.go_button)
        self.state = label("", "dim")
        v.addWidget(self.state)
        v.addSpacing(6)
        v.addWidget(label("Camera", "h2"))
        import playrun
        self.cams = {}
        for name in playrun.CAMERAS:
            b = button(playrun.CAMERA_NAMES[name], lambda name=name: self.camera(name), "seg", key="C for the next one")
            b.setCheckable(True)
            self.cams[name] = b
        v.addLayout(grid(list(self.cams.values()), 2))
        v.addSpacing(6)
        v.addWidget(label("While driving", "h2"))
        self.acts = [button(text, lambda name=name: self.command(name), "seg", key=key) for text, name, key in
                     (("Lamps", "lights", "L"), ("Day or night", "night", "N"), ("Doors", "doors", "F"), ("Hood", "hood", "G"),
                      ("Trunk", "trunk", "T"), ("Back to the start", "reset", "R"))]
        v.addLayout(grid(self.acts, 2))
        self.sound_box = QCheckBox("Engine sound (a preview)")
        self.sound_box.setToolTip("Made by the launcher from the kind of engine on the page Audio: not the game's recording.\nKey: M")
        self.sound_box.setChecked(True)
        self.sound_box.toggled.connect(self.sound_switch)
        v.addWidget(self.sound_box)
        v.addSpacing(6)
        v.addWidget(label("How to drive", "h2"))
        v.addWidget(label("W or ↑ gas, S or ↓ brake and then backwards, A D or ← → steer, Space handbrake, H horn, Esc stop. "
                          "On a French keyboard the same places: Z Q S D.", "dim"))
        v.addWidget(label("Gamepad: right trigger gas, left trigger brake, left stick steer, right stick look around, A handbrake, Y camera.", "dim"))
        v.addWidget(label("Drag with the mouse to look around, turn the mouse wheel to come closer.", "dim"))
        v.addStretch()
        for b in [self.go_button, *self.cams.values(), *self.acts, self.sound_box]:
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)          # the keys stay with the car
        self.session = self.sound = self.hud = None
        self.driven = None
        self.hidden = []
        self.watching = False
        self.buttons()

    # ---------------------------------------------------------------- the window's calls
    def show_car(self):
        if self.session and self.win.car != self.driven:
            self.stop()
        self.buttons()

    def enter(self):
        if not self.watching:                   # the car may still be on its way into the view
            self.watching = True
            self.win.view.loaded.connect(lambda *_: self.buttons())
        self.buttons()

    def hideEvent(self, e):
        if not e.spontaneous():                 # the page went away (not: the window was minimised)
            self.stop()
        super().hideEvent(e)

    def leave(self):
        self.stop()

    # ---------------------------------------------------------------- start and end
    def toggle(self):
        if self.session:
            self.stop()
        else:
            self.start()

    def parts_of(self):
        """role -> numbers of the triangles of that part, as the page "Parts" knows them."""
        pick, scene = getattr(self.win, "pick", None), self.win.view.scene
        if pick is None or scene is None:
            return lambda role: []
        from pick import Choice

        def numbers(role):
            try:
                found = pick.parts(role)
                return Choice(scene, found).numbers() if found else []
            except Exception as e:
                print("playpage parts:", role, repr(e), file=sys.stderr)
                return []
        return numbers

    def start(self):
        view = self.win.view
        if self.session or view.scene is None or not hasattr(view, "play_start"):
            return
        import playrun, playsound, playpad, playhud
        voice, theirs = playsound.voice_for(self.win.doc, self.win.car)
        numbers, self.perf = playrun.car_numbers(self.win.car, self.win.doc)
        try:
            session = playrun.Session(view, self.win.car, self.win.doc, self.parts_of(), numbers, voice)
        except ValueError as e:
            self.state.setText(str(e))
            return
        except Exception as e:
            print("playpage:", repr(e), file=sys.stderr)
            self.state.setText("This car could not be set on the road.")
            return
        self.session, self.driven = session, self.win.car
        self.known = self.search_mark()
        # the window's own cards and view buttons would lie over the drive or do nothing
        self.hidden = [w for w in (getattr(self.win, n, None) for n in ("card", "info", "tip", "viewbar")) if w is not None and not w.isHidden()]
        for w in self.hidden:
            w.hide()
        view.play_start(session, self.key, self.tick)
        view._play_pad = playpad.Pad()
        if not view.lid_roles():
            self.own_lids()
        self.hud = playhud.Hud(view)
        self.sound = None
        if not os.environ.get("RCB_MUTE"):
            sound = playsound.Sound(voice)
            sound.muted = not self.sound_box.isChecked()
            self.sound = sound if sound.open() else None
        view.setFocus()
        self.state.setText(self.about(numbers))
        self.win.hint("Driving. Esc ends it.")
        self.buttons()

    def search_mark(self):
        pick = getattr(self.win, "pick", None)
        return id(pick.auto) if pick is not None else 0

    def own_lids(self):
        """Doors, when the page "Parts" has none to give."""
        try:
            import rigdata
            lids = rigdata.lids(self.win.car, self.win.doc, self.win.view.scene)
            self.win.view.play_own_lids(lids)
        except Exception as e:
            if not isinstance(e, (ModuleNotFoundError, AttributeError)):
                print("playpage lids:", repr(e), file=sys.stderr)

    def about(self, numbers):
        s = self.session.spec
        text = f"About {round(s.top)} km/h at most, "+f"{round(s.mass):,} kg".replace(",", " ")
        text += ", " + ("front" if s.front_share > .9 else "rear" if s.front_share < .1 else "all") + " wheels driven."
        return text + (" As set on the page Handling." if numbers else "")

    def stop(self):
        if not self.session:
            return
        view = self.win.view
        self.session = None
        if view.playing:
            view.play_stop()
        if self.sound:
            self.sound.close()
            self.sound = None
        if self.hud:
            self.hud.close()
            self.hud = None
        for w in self.hidden:
            w.show()
        self.hidden = []
        self.state.setText("")
        self.win.hint("")
        self.buttons()

    # ---------------------------------------------------------------- while driving
    def key(self, name):
        if name == "stop":
            self.stop()
        elif name == "mute":
            self.sound_box.toggle()
        elif name == "gone":                        # another car took the place in the view
            self.stop()

    def tick(self, dt):
        s = self.session
        if s is None or self.hud is None:
            return
        if self.sound:
            self.sound.set(**s.sound_numbers())
        if self.search_mark() != self.known:            # the search for lamps and seats ended while driving
            self.known = self.search_mark()
            s.parts_changed(self.parts_of(), self.win.doc)
        pad = self.win.view._play_pad
        if pad is not None and pad.which is not None and not self.hud.keys.pad:
            self.hud.keys.show_again(True)
        self.hud.tick(dt, s.info())
        if not self.cams[s.camera].isChecked():
            self.marks()

    def camera(self, name):
        if self.session:
            self.session.set_camera(name)
            self.win.view.setFocus()
            self.win.view.update()
        self.marks()

    def command(self, name):
        if self.session:
            self.win.view.play_command(name)
            self.win.view.setFocus()

    def sound_switch(self, on):
        if self.sound:
            self.sound.muted = not on

    def marks(self):
        for name, b in self.cams.items():
            b.setChecked(bool(self.session) and self.session.camera == name)

    def buttons(self):
        view, car = getattr(self.win, "view", None), getattr(self.win, "car", None)     # the pages are made before the window is whole
        ready = view is not None and view.scene is not None and car is not None and hasattr(view, "play_start")
        self.go_button.setEnabled(bool(self.session) or ready)
        self.go_button.setText("Stop (Esc)" if self.session else "Drive this car")
        for b in [*self.cams.values(), *self.acts]:
            b.setEnabled(bool(self.session))
        if not ready and not self.session:
            self.state.setText("Choose a car first." if car is None else "The car is still being read…")
        elif not self.session and self.state.text() in ("Choose a car first.", "The car is still being read…"):
            self.state.setText("")
        self.marks()
