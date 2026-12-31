"""cockpitdata.py: where driver and passenger sit and where the steering wheel is. launcher.json: "cockpit": {"left": [side, forward, up], "right": [...], "wheel": [...], "sit": "suv"|"classic"}
in whole centimetres from where the build puts them by itself; "sit" = how people sit (no key: the build decides). Into the game through body.vehicle of the car (seat_preview, steering_target,
seating, headroom: what tools/scripts/seatfit.py and refit.py write), changed right after prepare(). No window code here.

    python cockpitdata.py <car folder> places            prints where seats and wheel are in the game's axes (x right, y forward, z up), for the window
    python cockpitdata.py <car folder> apply <cockpit>   writes body.vehicle"""
import json, os, sys
from pathlib import Path
import numpy as np

SEATS = {"left": "seat_dside_f", "right": "seat_pside_f"}
LIMIT = .60                                  # seat_group.py refuses a joint that is moved further from the game's own
MOST = {"left": (10, 15, 10), "right": (10, 15, 10), "wheel": (10, 10, 10)}      # cm: side, forward, up
LIVE = np.array([0, -.020, -.075])           # the game lowers a seat point so much when somebody sits there (seatfit.LIVE)


def offsets(doc):
    """{"left"|"right"|"wheel": [side, forward, up] in cm}: only what is not zero and only sane numbers"""
    out = {}; d = (doc or {}).get("cockpit") or {}
    for k, most in MOST.items():
        try: v = [min(max(int(x), -m), m) for x, m in zip(d.get(k) or (0, 0, 0), most, strict=True)]
        except (TypeError, ValueError): continue
        if any(v): out[k] = v
    return out

def sitting(doc):
    x = ((doc or {}).get("cockpit") or {}).get("sit"); return x if x in ("suv", "classic") else None


class Place:
    """T: from the car file's axes into the axes of the finished car"""
    def __init__(self, T, joints): self.T, self.joints = np.array(T, float), {k: np.array(v, float) for k, v in joints.items()}
    def game(self, p): q = self.T@np.r_[p, 1.]; return np.array([q[0], -q[2], q[1]])
    def source(self, g): return (np.linalg.inv(self.T)@np.array([g[0], g[2], -g[1], 1.]))[:3]
    def moved(self, p, cm, joint):
        """the place p (car file axes) shifted by cm; (new place in game axes, True when the game's limit cut it short)"""
        a = self.game(p); step = np.array(cm, float)/100.; k = 1.; b = a+step
        if joint in self.joints:
            while k > 0 and np.linalg.norm(b-self.joints[joint]) > LIMIT-.01: k = round(k-.05, 2); b = a+step*k
        return b, k < 1.


def auto_of(cfg, key, now):
    """where the build itself had put it: a value that this module wrote before is taken back first, so that building twice does not move it twice"""
    was = (cfg.get("cockpit_was") or {}).get(key)
    return was["auto"] if was and now == was["set"] else now

def change(cfg, place, off, sit=None):
    """body.vehicle's "config" with the choices in it; -> sentences for the user"""
    said, was = [], dict(cfg.get("cockpit_was") or {})
    def put(key, now, new):
        was[key] = {"auto": auto_of(cfg, key, now), "set": new}; return new
    seats = cfg.get("seat_preview") or {}; up = {}
    for side, joint in SEATS.items():
        seat = seats.get(side)
        if not seat: said.append(f"The {'driver' if side == 'left' else 'passenger'} seat was not found in this car, so it stays where the game has it.") if side in off else None; continue
        auto = auto_of(cfg, side, seat["position"]); cm = off.get(side, (0, 0, 0)); new, cut = place.moved(auto, cm, joint) if any(cm) else (place.game(auto), False)
        up[side] = float(new[2]-place.game(auto)[2])
        if cut: said.append(f"The {'driver' if side == 'left' else 'passenger'} seat went only as far as the game allows.")
        if any(cm) or side in was: seat["position"] = put(side, seat["position"], [round(float(v), 5) for v in place.source(new)] if any(cm) else auto)
    if "wheel" in off or "wheel" in was:
        now = cfg.get("steering_target"); base = auto_of(cfg, "wheel", now); cm = off.get("wheel", (0, 0, 0))
        start = base if base is not None else [round(float(v), 5) for v in place.source(place.joints["wheel"])]
        if any(cm):
            new, cut = place.moved(start, cm, "wheel"); cfg["steering_target"] = put("wheel", now, [round(float(v), 5) for v in place.source(new)])
            if cut: said.append("The steering wheel went only as far as the game allows.")
        elif base is None: cfg.pop("steering_target", None); was.pop("wheel", None)
        else: cfg["steering_target"] = put("wheel", now, base)
    if cfg.get("headroom") is not None and (any(up.values()) or "headroom" in was):      # room from the seat to the roof: a lower seat has more
        base = auto_of(cfg, "headroom", cfg["headroom"]); cfg["headroom"] = put("headroom", cfg["headroom"], round(min(max(base-max(up.values(), default=0.), .5), 1.6), 3))
    base = auto_of(cfg, "seating", cfg.get("seating") or "classic"); want = sit or base
    if sit or "seating" in was:
        put("seating", cfg.get("seating") or "classic", want); cfg.pop("seating", None)
        if want != "classic": cfg["seating"] = want
    if off.get("left") or off.get("right") or "wheel" in off: cfg["apply_seat_anchors"] = True
    if was: cfg["cockpit_was"] = was
    return said


def read_place(car):
    """the placement of the finished car (a few seconds: the whole body is read)"""
    sys.path.append(str(Path(__file__).resolve().parents[1]/"tools/scripts"))      # behind this folder; only ever in the script's own process
    import refit
    car = Path(car); cfg = json.loads((car/"body.vehicle").read_text(encoding="utf-8-sig"))["config"]; P = refit.Place(refit.Body(car/"body.glb"), cfg, car/"body.glb")
    return Place(P.M@P.O, {**{j: P.D[j] for j in SEATS.values()}, "wheel": P.D["steeringwheel"]})


def body(car, doc, say=print):
    """buildhooks: after prepare(), before the compiler"""
    off, sit = offsets(doc), sitting(doc)
    if not off and not sit: return None
    import steps
    text = steps.run(Path(__file__).resolve(), car, "apply", json.dumps(dict(off=off, sit=sit)), log=f"ck-{Path(car).name}.log")
    return [l[6:] for l in text.splitlines() if l.startswith("@note ")]


if __name__ == "__main__":
    car, what = Path(sys.argv[1]), sys.argv[2]
    if what == "places":
        P = read_place(car); print("@places "+json.dumps(dict(T=P.T.tolist(), joints={k: v.tolist() for k, v in P.joints.items()})))
    else:
        want = json.loads(sys.argv[3]); P = read_place(car); f = car/"body.vehicle"; j = json.loads(f.read_text(encoding="utf-8-sig"))
        for t in change(j["config"], P, want["off"], want["sit"]): print("@note "+t)
        t = f.with_name(f.name+".new"); t.write_text(json.dumps(j, indent=1), encoding="utf-8"); os.replace(t, f)
