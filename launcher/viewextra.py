"""viewextra.py: the mixin of CarView for things that are only a look: parts that are hidden for the moment (hideparts.py), a dented car (crashpreview.py)
and the light on the ground and in the air (lampview.py). Nothing here changes the car, its roles or its files.

  view.set_veiled(mask or None)     these triangles are not drawn and can't be hit by clicks, boxes and brushes; what was chosen of them stays chosen
  view.veiled()                     bool per triangle, or None"""
import numpy as np

VEIL, GONE_DARK = "veiled", "broken lamp"


class ViewExtra:
    _veil = None
    _lamp_draw = None
    _crash = None
    _dent = 1.
    _dent_way = None

    def reset_extra(self):
        self._veil = None
        self._lamp_draw = None
        self._crash, self._dent, self._dent_way = None, 1., None

    # -- lamps -----------------------------------------------------------
    def set_lamp_draw(self, draw=None):
        """draw(renderer, f): light on the ground and in the air, drawn after the car; None = the two plain beams of set_night()"""
        self._lamp_draw = draw
        self.update()

    # -- hidden for the moment -------------------------------------------
    def set_veiled(self, mask=None):
        mask = None if mask is None or not self.scene or not mask.any() else mask.copy()
        if mask is None and self._veil is None:
            return
        self._veil = mask
        self._set_hovered(None)
        fresh, self._fresh = self._fresh, False                             # the camera stays where it is
        self._touch("state", "pid", "sides", "shadow")
        self._fresh = fresh

    def veiled(self):
        return self._veil

    def _veil_overs(self):
        """the last word on the looks: nothing lies over it"""
        gone = self._veil
        if self._crash is not None and self._crash["gone"].any():
            gone = self._crash["gone"] if gone is None else gone | self._crash["gone"]
        dark = [] if self._crash is None else self.scene.parts(np.flatnonzero(self._crash["dark"]))
        return [(n, m, np.asarray(t, int), GONE_DARK) for n, m, t in dark]+[(n, m, np.asarray(t, int), VEIL) for n, m, t in (self.scene.parts(np.flatnonzero(gone)) if gone is not None else ())]

    def _by_hand(self, what, how):
        """a choice made with the mouse: hidden triangles keep what they were"""
        new = self._as_mask(what)
        if self._veil is not None:
            new &= ~self._veil
            if how == "replace":
                new |= self.selection_mask() & self._veil
        self.set_selection(new, how)

    # -- room around the car ---------------------------------------------
    def set_fill(self, share=None):
        """how much of the view the whole car takes (None = as usual): smaller, so that the light on the ground is seen. A view that was turned or zoomed by hand stays"""
        if share is None:
            self.__dict__.pop("FILL", None)
        else:
            self.FILL = share
        if self._fresh:
            self._stale = True
        self.update()

    # -- a crash ---------------------------------------------------------
    def set_crash(self, way=None, turn=None, gone=None, dark=None):
        """way, turn: for every point of the car, from crashpreview.points(); gone: triangles that broke out; dark: lamps that went out. None = repaired.
        The points themselves stay: liveries stick to the metal, and nothing that is read from the car knows of it."""
        if way is None and self._crash is None:
            return
        none = np.zeros(len(self.scene.tri), bool) if self.scene else None
        self._crash = None if way is None else dict(way=way, turn=turn, gone=none if gone is None else gone, dark=none if dark is None else dark)
        fresh, self._fresh = self._fresh, False
        self._touch("state", "pid", "sides", "shadow")
        self._fresh = fresh
        if self._dent_way is None:
            from PySide6.QtCore import QTimer
            self._dent_way = QTimer(self, interval=12)
            self._dent_way.timeout.connect(self._dent_step)
        self._dent = 0. if way is not None and self.isVisible() else 1.
        self._dent_way.start() if self._dent < 1 else self._dent_way.stop()

    def crashed(self):
        return self._crash is not None

    def _dent_step(self):
        self._dent = min(1., self._dent+.14)
        self._dirty.add("shadow")
        if self._dent >= 1:
            self._dent_way.stop()
        self.update()

    def _send_dents(self, mesh):
        if self._crash is None:
            return mesh.set_dents()
        add = (lambda a: a) if self._more is None or not len(self._more) else lambda a: np.concatenate([a, a[self._more]])
        mesh.set_dents(*(np.ascontiguousarray(add(self._crash[k]), "f4") for k in ("way", "turn")))
