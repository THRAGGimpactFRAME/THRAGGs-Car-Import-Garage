"""viewplay.py: the mixin of CarView for the page "Drive". While `playing`, the view shows a drive (playrun.Session): it draws the world around
the car, takes the keys and the mouse. play_start() saves what it changes, play_stop() puts the view back exactly as it was.
Keys are read by their place on the keyboard (scan code), so WASD works as ZQSD on a French one."""
import sys, time

from PySide6.QtCore import QEvent, Qt, QTimer, Signal

# place on the keyboard -> what it does (held = driving, the others once per press)
SCAN = {17: "gas", 31: "brake", 30: "steer_left", 32: "steer_right", 46: "camera", 38: "lights", 35: "horn", 33: "doors", 19: "reset",
        34: "hood", 20: "trunk", 16: "left", 18: "right", 45: "hazard", 49: "night", 50: "mute"}
KEYS = {Qt.Key.Key_Up: "gas", Qt.Key.Key_Down: "brake", Qt.Key.Key_Left: "steer_left", Qt.Key.Key_Right: "steer_right", Qt.Key.Key_Space: "hand",
        Qt.Key.Key_Escape: "stop"}
LETTERS = {"W": "gas", "S": "brake", "A": "steer_left", "D": "steer_right", "C": "camera", "L": "lights", "H": "horn", "F": "doors", "R": "reset",
           "G": "hood", "T": "trunk", "Q": "left", "E": "right", "X": "hazard", "N": "night", "M": "mute"}       # only when a key says no place
HELD = ("gas", "brake", "steer_left", "steer_right", "hand", "horn")


def key_name(e):
    k = e.key()
    if k in KEYS:
        return KEYS[k]
    scan = e.nativeScanCode()
    if scan:
        return SCAN.get(scan)
    return LETTERS.get(chr(k)) if 65 <= k <= 90 else None


class ViewPlay:
    playing = False
    _play = None
    _play_saved = None

    def play_start(self, session, on_key=None, on_tick=None):
        """session: playrun.Session. on_key(name): a key the view does not handle itself ("stop", "mute"); on_tick(seconds): once per frame."""
        if self.playing:
            self.play_stop()
        self._play = session
        self._play_keys = set()
        self._play_on_key, self._play_on_tick = on_key, on_tick
        self._play_saved = dict(lids={k: self.lid_open(k) for k in self.lid_roles()}, own_lids=False, hover=self._hover_on,
                                focus=self.focusPolicy(), pid=False)
        self._hover_at = None
        self._set_hovered(None)
        self._hover_on = False
        self.setCursor(Qt.CursorShape.ArrowCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._play_pad = None
        self._play_last = None
        self._play_frames = 0
        self._play_timer = QTimer(self)
        self._play_timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._play_timer.timeout.connect(self.play_tick)
        self.playing = True
        self._play_timer.start(15)
        # one picture per refresh of the screen: the next one is asked for when this one is on it
        self.frameSwapped.connect(self._play_swapped)
        self.update()

    def play_own_lids(self, lids):
        """Doors for a car whose page "Parts" has not found them (taken away again at the end)."""
        if self.playing and lids:
            self.set_lids(lids)
            self._play_saved["own_lids"] = True

    def play_stop(self):
        if not self.playing:
            return
        session, saved = self._play, self._play_saved
        self.playing = False
        self._play_timer.stop()
        self._play_timer.deleteLater()
        try:
            self.frameSwapped.disconnect(self._play_swapped)
        except (RuntimeError, TypeError):
            pass
        if self._r is not None and self.context() is not None:
            self.makeCurrent()
            try:
                session.close(self._r)
            except Exception as e:
                print("viewplay:", repr(e), file=sys.stderr)
            finally:
                self.doneCurrent()
        self._play = None
        if saved["own_lids"]:
            self.set_lids({})
        for k in self.lid_roles():
            self.open_lid(k, saved["lids"].get(k, 0.), animate=False)
        self._hover_on = saved["hover"]
        self.setFocusPolicy(saved["focus"])
        self._mix_marks()                                   # the lamps and marks of before
        if self._tint is None and self.scene is not None:
            import numpy as np
            self._tint = np.zeros(len(self.scene.tri), "u4")
        self._touch("shadow")

    def _play_swapped(self):
        if self.playing:
            self.play_tick(True)

    def play_tick(self, swapped=False):
        """Moves the drive on by the time that really passed, and asks for the next picture."""
        if not self.playing:
            return
        now = time.perf_counter()
        last = self._play_last
        if last is not None and not swapped and now-last < .012:            # the screen's own rhythm is at work
            return
        self._play_last = now
        dt = 0. if last is None else now-last
        pad = self._play_pad.read() if self._play_pad and self.window().isActiveWindow() else None
        if pad:
            self._play_pad_keys(pad["pressed"])
            if not self.playing:
                return
        self._play.tick(dt, self._play_keys, pad)
        self._play_frames += 1
        if self._play_on_tick:
            self._play_on_tick(dt)
        self.update()

    def _play_pad_keys(self, pressed):
        for bit, name in ((0x8000, "camera"), (0x4000, "lights"), (0x2000, "doors"), (0x20, "reset"), (0x10, "stop"), (4, "left"), (8, "right"),
                          (1, "night"), (2, "hazard")):
            if pressed & bit and self.playing:
                self.play_command(name)

    def play_command(self, name):
        if name in ("stop", "mute"):
            if self._play_on_key:
                self._play_on_key(name)
        elif self.playing:
            self._play.command(name)
            self.update()

    # ---------------------------------------------------------------- from view3d
    def play_frame(self, f):
        k = self.devicePixelRatio()
        if tuple(f["size"]) != (max(1, round(self.width()*k)), max(1, round(self.height()*k))):
            return                                          # a small picture for something else, not the screen
        self._play.frame(self, f)

    def play_input(self, kind, e):
        s = self._play
        if kind == "press":
            self.setFocus()
            s.drag = e.position()
        elif kind == "move":
            if s.drag is not None and e.buttons() != Qt.MouseButton.NoButton:
                p = e.position()
                s.turn_view(p.x()-s.drag.x(), p.y()-s.drag.y())
                s.drag = p
        elif kind == "release":
            s.drag = None
        elif kind == "wheel":
            s.wheel_turn(e.angleDelta().y()/120)
        return True

    def play_scene(self):
        """Another car was set: the drive is over."""
        cb = self._play_on_key
        self.play_stop()
        if cb:
            cb("gone")

    # ---------------------------------------------------------------- keys
    def event(self, e):
        if self.playing and e.type() == QEvent.Type.ShortcutOverride and key_name(e) and not e.modifiers() & (Qt.KeyboardModifier.ControlModifier |
                                                                                                             Qt.KeyboardModifier.AltModifier):
            e.accept()                                      # ours, not a shortcut of the window
            return True
        return super().event(e)

    def keyPressEvent(self, e):
        name = key_name(e) if self.playing and not e.modifiers() & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.AltModifier) else None
        if name is None:
            return super().keyPressEvent(e)
        e.accept()
        if name in HELD:
            self._play_keys.add(name)
        elif not e.isAutoRepeat():
            self.play_command(name)

    def keyReleaseEvent(self, e):
        name = key_name(e) if self.playing else None
        if name is None:
            return super().keyReleaseEvent(e)
        e.accept()
        if not e.isAutoRepeat():
            self._play_keys.discard(name)

    def focusOutEvent(self, e):
        if self.playing:
            self._play_keys.clear()                         # nothing stays pressed when the keys go elsewhere
        super().focusOutEvent(e)
