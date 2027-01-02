"""stancedata.py: how the finished car stands: height of the body, tilt of the wheels, how far out they are; each for front and rear. No window code (the page is stancepage.py).
launcher.json: "stance": {key of ITEMS: number}; only what differs from 0 is kept.
Into the game through one list line, stance|<model hash>|<height front>|<height rear>|<tilt front>|<tilt rear>|<out front>|<out rear>  (plugin/setup.hpp, setup.inc):
  height in mm (minus = lower), tilt in tenths of a degree (plus = the top leans in), out in mm on each side. It is how the car starts: the mod shop can change all six."""
import math

# key, name, lowest, highest: the limits are those of the shop (kItems in plugin/setup.hpp)
ITEMS = [("height_front", "Front", -120, 120), ("height_rear", "Rear", -120, 120), ("tilt_front", "Front", -80, 150), ("tilt_rear", "Rear", -80, 150), ("out_front", "Front", -40, 100), ("out_rear", "Rear", -40, 100)]
KEYS = tuple(k for k, *_ in ITEMS)


def values(doc):
    d = (doc or {}).get("stance"); out = {}
    for k, _, lo, hi in ITEMS:
        try: out[k] = min(max(int(round(float((d or {}).get(k) or 0))), lo), hi)
        except (TypeError, ValueError, AttributeError, OverflowError): out[k] = 0
    return out


def lines(car, doc, hash, folder=None):
    v = values(doc)
    if not any(v.values()): return []
    import steps
    return ["|".join(["stance", h, *(str(v[k]) for k in KEYS)]) for h in (hash, steps.WINGS.get(hash)) if h]      # a Trackhawk with the winged logo is a model of its own


# ---------- the picture ----------
def places(doc, at, scale):
    """the wheels of the 3D view where the stance puts them: the body stays, so a lower car has its wheels higher. at: {"lf": (x, y up, z)}; scale: metres of the game per metre of the model"""
    v = values(doc)
    if not any(v.values()): return at
    out = {}
    for k, (x, y, z) in at.items():
        e = "front" if k.endswith("f") else "rear"
        out[k] = (x+(-1 if x < 0 else 1)*v["out_"+e]/1000/scale, y-v["height_"+e]/1000/scale, z)
    return out


def tilt(view, doc):
    """leans the wheels set_wheels() has just placed"""
    import numpy as np
    v = values(doc); view._wheel_tilt = {}
    if not (v["tilt_front"] or v["tilt_rear"]) or not view._wheel_args: return
    new = []
    for (m, n, mirror, rim), (k, c, _, _, side) in zip(view._wheels, view._wheel_args):
        a = math.radians(v["tilt_front" if k.endswith("f") else "tilt_rear"]/10)*side; r = np.eye(3); r[:2, :2] = [[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]]
        if a:
            view._wheel_tilt[k] = r
            def lean(x): y = np.array(x, float); y[:3, :3] = r@y[:3, :3]; y[:3, 3] = c+r@(y[:3, 3]-c); return y
            m, n = lean(m), r@n
            if rim: rim = rim[0], lean(rim[1]), r@rim[2], rim[3]
        new.append((m, n, mirror, rim))
    view._wheels = new; view._touch("shadow", "sides")
