"""playpad.py: a gamepad through Windows' XInput (ctypes, no library)."""
import ctypes, time
from ctypes import wintypes

A, B, X, Y = 0x1000, 0x2000, 0x4000, 0x8000
LB, RB, BACK, START = 0x100, 0x200, 0x20, 0x10
UP, DOWN, LEFT, RIGHT = 1, 2, 4, 8


class _Gamepad(ctypes.Structure):
    _fields_ = [("buttons", wintypes.WORD), ("lt", ctypes.c_ubyte), ("rt", ctypes.c_ubyte),
                ("lx", ctypes.c_short), ("ly", ctypes.c_short), ("rx", ctypes.c_short), ("ry", ctypes.c_short)]


class _State(ctypes.Structure):
    _fields_ = [("packet", wintypes.DWORD), ("pad", _Gamepad)]


def _load():
    for name in ("xinput1_4", "xinput9_1_0", "xinput1_3"):
        try:
            f = ctypes.WinDLL(name).XInputGetState
            f.argtypes, f.restype = [wintypes.DWORD, ctypes.POINTER(_State)], wintypes.DWORD
            return f
        except (OSError, AttributeError):
            pass
    return None


def stick(v, dead=7849):
    """A stick value -32768..32767 as -1..1 with a still middle."""
    if abs(v) <= dead:
        return 0.
    return max(-1., min(1., (abs(v)-dead)/(32767-dead)*(1 if v > 0 else -1)))


class Pad:
    def __init__(self, get=None):
        self.get = get or _load()
        self.which = None
        self.looked = -10.
        self.held = 0

    def read(self):
        """None without a gamepad; else dict(gas, brake 0..1, steer, look_x, look_y -1..1, held buttons, pressed = new since the last read)."""
        if not self.get:
            return None
        s = _State()
        if self.which is None:
            now = time.monotonic()
            if now-self.looked < 2.:            # asking an empty place is slow
                return None
            self.looked = now
            self.which = next((i for i in range(4) if self.get(i, ctypes.byref(s)) == 0), None)
            if self.which is None:
                return None
        if self.get(self.which, ctypes.byref(s)) != 0:
            self.which, self.held = None, 0
            return None
        g = s.pad
        pressed = g.buttons & ~self.held
        self.held = g.buttons
        x = stick(g.lx)
        return dict(gas=max(0., (g.rt-30)/225), brake=max(0., (g.lt-30)/225), steer=x*abs(x)**.5 if x else 0.,
                    look_x=stick(g.rx, 8689), look_y=stick(g.ry, 8689), held=g.buttons, pressed=pressed)
