"""playsound.py: the engine sound while driving, through Windows' own sound output (waveOut, ctypes: QtMultimedia is not there, and winsound cannot
change the pitch of a running sound). The engine note comes from the page "Audio" (audiopage.engine_voice); a small one of its own when that is missing.
`Sound.set(rpm, load, horn, skid)` from the window; a thread of its own keeps the output filled."""
import ctypes, sys, threading, time
from ctypes import wintypes
import numpy as np

PIECE, PIECES = 512, 5          # samples per buffer (23 ms at 22050 Hz), buffers in the queue


class _Format(ctypes.Structure):
    _fields_ = [("tag", wintypes.WORD), ("channels", wintypes.WORD), ("rate", wintypes.DWORD), ("per_second", wintypes.DWORD),
                ("align", wintypes.WORD), ("bits", wintypes.WORD), ("extra", wintypes.WORD)]


class _Header(ctypes.Structure):
    _fields_ = [("data", ctypes.c_void_p), ("length", wintypes.DWORD), ("recorded", wintypes.DWORD), ("user", ctypes.c_void_p),
                ("flags", wintypes.DWORD), ("loops", wintypes.DWORD), ("next", ctypes.c_void_p), ("reserved", ctypes.c_void_p)]


class Simple:
    """An engine note from a few overtones, for when the page Audio cannot give one."""
    rate, idle, top = 22050, 850, 7200

    def __init__(self):
        self.phase, self.rpm, self.load = 0., float(self.idle), 0.
        self.noise = np.random.default_rng(3)

    def block(self, rpm, load, n):
        r = np.linspace(self.rpm, rpm, n+1)[1:]
        l = np.linspace(self.load, load, n+1)[1:]
        self.rpm, self.load = float(rpm), float(load)
        p = self.phase+np.cumsum(r/60*4/self.rate)                      # a V8 fires four times a turn
        self.phase = float(p[-1] % 8)
        w = 2*np.pi*p
        a = np.sin(w)*.55+np.sin(w*.5)*.3+np.sin(w*2+1.3)*(.16+.2*l)+np.sin(w*3)*.12*l+np.sin(w*.25)*.1
        a = np.tanh(a*(1.2+1.5*l))+(self.noise.random(n)-.5)*.12*(.3+l)
        return (a*(2600+5200*l)).astype(np.int16)

    def horn(self, n):
        self._h = getattr(self, "_h", 0)
        t = (np.arange(n)+self._h)/self.rate
        self._h += n
        return ((np.sign(np.sin(2*np.pi*420*t))+np.sign(np.sin(2*np.pi*520*t)))*3200).astype(np.int16)


def voice_for(doc, car):
    """(the engine note, True when it is the one of the page Audio)."""
    try:
        import audiopage
        v = audiopage.engine_voice(doc, car)
        v.block(v.idle, 0., 16)
        return v, True
    except Exception as e:
        print("playsound:", repr(e), file=sys.stderr)
        return Simple(), False


class Mixer:
    """What is heard: the engine, the horn, sliding tires and knocks. No output here, so that a test can listen to it."""
    def __init__(self, voice):
        self.voice = voice
        self.rpm, self.load, self.horn, self.skid, self.bang = float(voice.idle), 0., False, 0., 0.
        self.volume = .8
        self._noise = np.random.default_rng(11)
        self._knock = 0.

    def piece(self, n=PIECE):
        a = self.voice.block(self.rpm, self.load, n).astype(np.float32)
        if self.horn:
            a = a*.6+self.voice.horn(n).astype(np.float32)
        if self.skid > 0:                                               # tires: noise with a whine in it
            x = self._noise.random(n+6)-.5
            x = np.convolve(x, np.ones(7)/7, "valid")
            a += (x*2.6*9000*min(self.skid, 1.)).astype(np.float32)[:n]
        if self.bang > 0:
            self._knock, self.bang = max(self._knock, self.bang), 0.
        if self._knock > .01:
            k = self._knock*np.exp(-np.arange(n)/(n*.7))
            a += ((self._noise.random(n)-.5)*k*22000).astype(np.float32)
            self._knock *= .35
        return np.clip(a*self.volume, -32767, 32767).astype(np.int16)


class Sound:
    """The output. open() False = this PC gives no sound; the driving goes on without."""
    def __init__(self, voice):
        self.mixer = Mixer(voice)
        self.muted = False
        self._stop = threading.Event()
        self._thread = None
        self._handle = ctypes.c_void_p()
        self.played = 0             # buffers handed to Windows

    def open(self):
        try:
            mm = ctypes.WinDLL("winmm")
            mm.waveOutOpen.argtypes = [ctypes.POINTER(ctypes.c_void_p), wintypes.UINT, ctypes.POINTER(_Format), ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD]
            for name in ("waveOutPrepareHeader", "waveOutUnprepareHeader", "waveOutWrite"):
                getattr(mm, name).argtypes = [ctypes.c_void_p, ctypes.POINTER(_Header), wintypes.UINT]
            mm.waveOutReset.argtypes = mm.waveOutClose.argtypes = [ctypes.c_void_p]
            rate = int(self.mixer.voice.rate)
            fmt = _Format(1, 1, rate, rate*2, 2, 16, 0)
            if mm.waveOutOpen(ctypes.byref(self._handle), 0xFFFFFFFF, ctypes.byref(fmt), None, None, 0):
                return False
        except (OSError, AttributeError):
            return False
        self._mm = mm
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        return True

    def _run(self):
        mm, h = self._mm, self._handle
        buffers = [ctypes.create_string_buffer(PIECE*2) for _ in range(PIECES)]
        heads = [_Header(data=ctypes.cast(b, ctypes.c_void_p), length=PIECE*2) for b in buffers]
        for head in heads:
            mm.waveOutPrepareHeader(h, ctypes.byref(head), ctypes.sizeof(head))
        sent = [False]*PIECES
        k = 0
        try:
            while not self._stop.is_set():
                head = heads[k]
                if sent[k] and not head.flags & 1:                      # WHDR_DONE: still playing
                    time.sleep(.004)
                    continue
                a = self.mixer.piece()
                if self.muted:
                    a = np.zeros_like(a)
                ctypes.memmove(buffers[k], a.tobytes(), PIECE*2)
                if mm.waveOutWrite(h, ctypes.byref(head), ctypes.sizeof(head)):
                    break
                sent[k] = True
                self.played += 1
                k = (k+1) % PIECES
        except Exception as e:
            print("playsound:", repr(e), file=sys.stderr)
        mm.waveOutReset(h)
        for head in heads:
            mm.waveOutUnprepareHeader(h, ctypes.byref(head), ctypes.sizeof(head))

    def set(self, rpm, load, horn=False, skid=0., bang=0.):
        m = self.mixer
        m.rpm, m.load, m.horn, m.skid = float(rpm), float(load), bool(horn), float(skid)
        if bang:
            m.bang = float(bang)

    def close(self):
        self._stop.set()
        if self._thread:
            self._thread.join(1.)
            self._thread = None
            self._mm.waveOutClose(self._handle)
