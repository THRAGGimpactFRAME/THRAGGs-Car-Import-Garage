"""playrun.py: one drive. Holds the car in motion, the camera, the lamps, smoke and tire marks, and says each frame how view3d shall draw.
The view calls frame(f) (see ViewPlay); the page calls tick(seconds, keys, pad)."""
import math, re, sys
import numpy as np

import playphysics as P
import playworld as W
import playdraw as D

CAMERAS = ("chase", "hood", "seat", "wheel", "orbit")
CAMERA_NAMES = {"chase": "Behind", "hood": "Hood", "seat": "Driver's seat", "wheel": "Wheel", "orbit": "Free"}
_LAMPISH = re.compile(r"light|lamp|glow|tail|brake|indicator|farol|phare", re.I)
_LENS = re.compile(r"(head|lamp|light)[ _]?(glass|lens)|(glass|lens)[ _]?(head|lamp)", re.I)


def car_numbers(car, doc):
    """The page "Handling" as numbers of playphysics.Spec ({} without that page or without a game car to take them from)."""
    try:
        import handlingdata
        v = handlingdata.values(car, doc)
    except Exception as e:
        if not isinstance(e, ModuleNotFoundError):
            print("playrun handling:", repr(e), file=sys.stderr)
        return {}, {}
    if not v:
        return {}, {}
    try:
        base = handlingdata.values(car, {k: x for k, x in (doc or {}).items() if k != "handling"}
                                   | ({"handling": {"from": doc["handling"]["from"]}} if (doc or {}).get("handling", {}).get("from") else {})) or v
    except Exception:
        base = v
    perf = {}
    try:
        perf = handlingdata.performance(v) or {}
    except Exception as e:
        print("playrun handling:", repr(e), file=sys.stderr)
    return numbers_from(v, base, perf), perf


def matched(wheels, lo, hi, numbers):
    """The numbers with the engine's strength set so that the car takes as long to 100 km/h as the page "Handling" says."""
    numbers = dict(numbers)
    want = numbers.pop("t100", None)
    if not want:
        return numbers
    power = numbers.get("power", P.Spec.power)
    for _ in range(4):
        numbers["power"] = power
        got = P.to_hundred(P.Spec(wheels, lo, hi, numbers), want*2+4)
        if got and abs(got-want) < want*.05:
            break
        power = min(max(power*min(max(((got or want*2)/want)**1.5, .6), 1.7), 30.), 2000.)
        numbers["power"] = power
    return numbers


def numbers_from(v, base, perf):
    """v: the car's effective handling numbers; base: the same without the player's changes; perf: handlingdata.performance(v)."""
    out = {}

    def num(k, d=None):
        x = v.get(k, d)
        return x if isinstance(x, (int, float)) and math.isfinite(x) else d

    def rel(*keys):
        """How much the player changed these, as a factor."""
        a = [v.get(k) for k in keys]
        b = [base.get(k) for k in keys]
        pairs = [(abs(x), abs(y)) for x, y in zip(a, b) if isinstance(x, (int, float)) and isinstance(y, (int, float)) and y]
        return sum(x/y for x, y in pairs)/len(pairs) if pairs else 1.

    if num("mass"):
        out["mass"] = num("mass")
    top = perf.get("top") or num("top_speed")
    if top:
        out["top"] = top
    if v.get("gears"):
        out["ratios"] = list(v["gears"])
    if num("shift_up") is not None:
        out["shift"] = .06+num("shift_up")*.5
    if perf.get("t100"):
        out["t100"] = perf["t100"]
    torque, rpm = num("torque"), num("max_rpm")
    if torque and rpm:
        out["power"] = torque*rpm*.85*2*math.pi/60/1000
    if num("drive_front") is not None:
        out["front_share"] = num("drive_front")
    if num("steer_lock"):
        out["lock"] = num("steer_lock")
    front, rear = num("grip_front"), num("grip_rear")
    if perf.get("lat_g"):
        out["grip"] = min(max(perf["lat_g"]*1.02, .5), 2.6)
    elif front:
        out["grip"] = 1.12*rel("grip_front", "grip_rear")
    if front and rear:
        b = (base.get("grip_rear") or rear)/(base.get("grip_front") or front)
        out["grip_back"] = min(max((rear/front)/b, .6), 1.5)
    out["brake"] = min(max(1.1*rel("brake"), .2), 2.5)
    out["stiff"] = min(max(2.0*math.sqrt(rel("spring_f", "spring_r")), .9), 4.)
    out["damp"] = min(max(.62*rel("susp_comp_f", "susp_comp_r", "susp_rebound_f", "susp_rebound_r")/math.sqrt(rel("spring_f", "spring_r")), .15), 1.4)
    high = [num("ride_height_f"), num("ride_height_r")]
    was = [base.get("ride_height_f"), base.get("ride_height_r")]
    if None not in high and None not in was:
        out["height"] = min(max((high[0]+high[1]-was[0]-was[1])/2, -.12), .15)
    return out


class Session:
    def __init__(self, view, car_dir=None, doc=None, parts=None, numbers=None, voice=None, handling=None):
        """view: the CarView with a car and its wheels. parts(role) -> numbers of triangles of that part (or []). numbers: playphysics.Spec values."""
        self.view = view
        self.scene = view.scene
        if self.scene is None:
            raise ValueError("Choose a car first. It is shown here as soon as it is read.")
        if not view._wheel_args or len(view._wheel_args) < 4:
            raise ValueError("The wheels of this car are not set yet. Wait until they show in the picture, then try again.")
        pts = view._shown_points()
        lo, hi = pts.min(0), pts.max(0)
        wheels = {k: (c, R, width) for k, c, R, width, _ in view._wheel_args}
        rims = max(abs(c[0])+width/2 for c, _, width in wheels.values())
        half = max(min(float(hi[0]-lo[0])/2, rims+.16), rims)           # the body, without things that stick far out
        mid = float(hi[0]+lo[0])/2
        self.lo, self.hi = np.array([mid-half, lo[1], lo[2]]), np.array([mid+half, hi[1], hi[2]])
        spec_numbers = dict(numbers or {})
        if voice is not None:
            spec_numbers.setdefault("idle", float(voice.idle))
            spec_numbers.setdefault("red", float(voice.top))
        self.spec = P.Spec(wheels, self.lo, self.hi, matched(wheels, self.lo, self.hi, spec_numbers))
        self.world = W.World()
        self.car = P.Car(self.spec, self.world, W.START)
        self.car.reset()
        self.painter = None
        self.night = bool(view.night())
        self.head = 1 if self.night else 0          # front lamps: 0 off, 1 on, 2 high
        self.blink = 0                              # -1 left, 1 right, 2 both
        self.camera = "chase"
        self.look = [0., 0.]                        # turned by the mouse or stick
        self.look_age = 10.
        self.zoom = 1.
        self.orbit = [math.radians(35), math.radians(14), 8.5]
        self.cam_yaw, self.cam_y = self.car.yaw(), self.car.p[1]
        self.fov = 50.
        self.keys_gas = self.keys_brake = 0.
        self.doors_open = False
        self.puffs = []                             # [x, y, z, vx, vy, vz, size, age, life]
        self.puff_wait = 0.
        self.mark_from = {}
        self.new_marks = []
        self.quads = []                             # tire marks not yet on the card
        self.wipe = False
        self.rng = np.random.default_rng(5)
        self.message, self.message_left = "", 0.
        self.time = 0.
        self.horn = False
        self.drag = None
        self._lamp_setup(parts or (lambda role: []), doc or {})
        self._posts = [(w.x+(-.85 if w.x > 0 else .85), w.top-.12, w.z, 0.) for w in self.world.walls if w.kind == "post"]
        ends = [parts(r) for r in ("exhaust_left", "exhaust_right")] if parts else []
        self.pipes = []
        for t in ends:
            if len(t):
                p = self.scene.pos[self.scene.tri[t]].reshape(-1, 3)
                p = p[p[:, 2] > p[:, 2].max()-.08]
                self.pipes.append(np.array(p.mean(0), float))
        if not self.pipes:
            self.pipes = [np.array([sx*half*.5, self.spec.ground+.32, self.hi[2]-.05]) for sx in (-1, 1)]
        self._eyes(parts or (lambda role: []))
        self._pose()
        self._step_camera(0.)

    # ---------------------------------------------------------------- lamps
    def _lamp_setup(self, parts, doc):
        s = self.scene
        def many(*roles):
            a = [np.asarray(parts(r), int) for r in roles]
            a = [x for x in a if len(x)]
            return np.unique(np.concatenate(a)) if a else np.zeros(0, int)
        head = many("light_front", "low_beam_left", "low_beam_right", "daytime_left", "daytime_right")
        high = many("high_beam_left", "high_beam_right")
        tail = many("light_rear", "tail_left", "tail_right")
        brake = many("brake_left", "brake_right", "brake_middle")
        back = many("reverse_left", "reverse_right")
        sides = [many(*(f"indicator_{a}_{b}" for a in ("front", "rear", "side", "mirror"))) for b in ("left", "right")]
        for e in doc.get("edits") or []:
            if e.get("do") == "glow" and e.get("node") != "*":
                p = s.piece(e.get("node"), e.get("mat"))
                if p:
                    t = np.arange(p.start, p.start+p.count)
                    if p.center[2] < 0:
                        head = np.union1d(head, t)
                    else:
                        tail = np.union1d(tail, t)
        if not len(head) or not len(tail):
            front, rear = [], []
            for p in s.pieces:
                name = s.material(p.material).name
                if not p.wheel and _LAMPISH.search(name+" "+p.node) and "plate" not in name.lower() and s.material(p.material).layer != 3:
                    (front if p.center[2] < 0 else rear).append(np.arange(p.start, p.start+p.count))
            if not len(head) and front:
                head = np.concatenate(front)
            if not len(tail) and rear:
                tail = np.concatenate(rear)
        # the front lamps' lenses: some cars draw them solid, then they have to shine themselves
        lens = [np.arange(p.start, p.start+p.count) for p in s.pieces
                if not p.wheel and p.center[2] < 0 and _LENS.search(s.material(p.material).name)]
        lens = np.concatenate(lens) if lens else np.zeros(0, int)
        x = s.pos[s.tri[:, 0], 0]
        for i, sign in enumerate((-1, 1)):
            if not len(sides[i]):                               # no own turn lamps: that half of the lamps blinks
                both = np.concatenate([head, tail])
                sides[i] = both[x[both]*sign > .45]
        self.lamp_parts = dict(head=head, high=high, tail=tail, brake=brake if len(brake) else tail, back=back, left=sides[0], right=sides[1],
                               cover=many("glass_rear"), lens=lens)          # the glass over the rear lamps shines through with the brake
        look = doc.get("look") or {}
        self.front_color = (1., .97, .9)
        try:
            import colors, pick
            n = min(look.get("front", 0), len(colors.LIGHT)-1)
            if n:
                self.front_color = tuple(colors.unit(colors.LIGHT[n]))
        except Exception:
            pass
        self._tints = {}

    def lamp_state(self):
        c = self.car
        on = (self.time*1.5) % 1 < .55
        return (self.head, bool(c.braking and c.inputs.get("brake" if c.gear >= 0 else "gas", 0) > .05), bool(c.reversing),
                on and self.blink in (-1, 2), on and self.blink in (1, 2))

    def lamp_tint(self):
        """One color per triangle for the card: what shines right now."""
        key = self.lamp_state()
        if key not in self._tints:
            head, braking, back, left, right = key
            a = np.zeros(len(self.scene.tri), "u4")

            def put(t, color):
                r, g_, b = (int(round(min(max(float(v), 0.), 1.)*255)) for v in color)
                a[t] = r | g_ << 8 | b << 16 | 100 << 24
            p = self.lamp_parts
            front = self.front_color
            if head:
                put(p["lens"], [v*.76 for v in front])
                put(p["head"], front)
                put(p["tail"], (.52, .02, .015))
            if head == 2:
                put(p["high"], front)
            if braking:
                put(p["cover"], (.66, .03, .02))
                put(p["brake"], (1., .055, .04))
            if back:
                put(p["back"], (.92, .94, 1.))
            if left:
                put(p["left"], (1., .45, .0))
            if right:
                put(p["right"], (1., .45, .0))
            self._tints[key] = a
        return self._tints[key]

    def parts_changed(self, parts, doc):
        self._lamp_setup(parts, doc or {})
        self._eyes(parts)

    # ---------------------------------------------------------------- where the eyes are (car space)
    def _eyes(self, parts):
        s, lo, hi = self.scene, self.lo, self.hi
        length = float(hi[2]-lo[2])
        mid = float(np.mean([c[2] for _, c, _, _, _ in self.view._wheel_args]))
        shown = np.ones(len(s.pieces), bool)
        for i, p in enumerate(s.pieces):
            shown[i] = not p.wheel and self.view.role_of(*p.key) != "hidden"
        v = s.pos[shown[s.pid]] if shown.any() else s.pos
        v = v[np.abs(v[:, 0]) < .5]

        def top(a, b, limit):
            y = v[(v[:, 2] > a) & (v[:, 2] < b) & (v[:, 1] < limit), 1]
            return float(np.percentile(y, 99.8)) if len(y) > 20 else None
        # over the hood, in front of the windshield
        y = top(lo[2]+length*.18, lo[2]+length*.30, hi[1]-.25)
        self.hood_eye = np.array([0., (y if y is not None else self.spec.ground+.95)+.22, lo[2]+length*.30])
        # the driver's eyes: in front of the left seat's head rest
        roof = top(mid-.25, mid+.55, hi[1]+1.)
        roof = roof if roof is not None else float(hi[1])
        seat = parts("seat_left")
        if len(seat):
            q = s.pos[s.tri[seat]].reshape(-1, 3)
            high = float(np.percentile(q[:, 1], 99.5))
            head = q[q[:, 1] > high-.14]
            self.seat_eye = np.array([float(head[:, 0].mean()), min(high-.07, roof-.14), float(head[:, 2].mean())-.2])
        else:
            self.seat_eye = np.array([-float(hi[0]-lo[0])*.19, roof-.2, mid+.16])

    # ---------------------------------------------------------------- commands
    def say(self, text, seconds=2.5):
        self.message, self.message_left = text, seconds

    def command(self, name):
        """One press: camera, lights, night, doors, hood, trunk, reset, left, right, hazard."""
        if name == "camera":
            self.set_camera(CAMERAS[(CAMERAS.index(self.camera)+1) % len(CAMERAS)])
        elif name == "lights":
            self.head = (self.head+1) % 3
            self.say(("Lamps off", "Lamps on", "High beam")[self.head])
        elif name == "night":
            self.night = not self.night
            self.head = max(self.head, 1) if self.night else 0
        elif name == "reset":
            self.car.reset()
            self.mark_from.clear()
            self.puffs = []
            self.wipe = True
            self.cam_yaw, self.cam_y = self.car.yaw(), self.car.p[1]
            self.say("Back at the start")
        elif name in ("doors", "hood", "trunk"):
            roles = [k for k in self.view.lid_roles() if (k.startswith("door") if name == "doors" else k == name)]
            if not roles:
                self.say({"doors": "No doors were found on this car", "hood": "No hood was found on this car", "trunk": "No trunk was found on this car"}[name])
                return
            to = 0. if any(self.view.lid_open(k) > .5 for k in roles) else 1.
            for k in roles:
                self.view.open_lid(k, to)
        elif name in ("left", "right"):
            side = -1 if name == "left" else 1
            self.blink = 0 if self.blink == side else side
        elif name == "hazard":
            self.blink = 0 if self.blink == 2 else 2

    def set_camera(self, name):
        self.camera = name
        self.look, self.zoom = [0., 0.], 1.
        if name == "orbit":
            self.orbit = [self.car.yaw()+math.radians(35), math.radians(14), 8.5]
        self._step_camera(0.)
        self.say(CAMERA_NAMES[name])

    def turn_view(self, dx, dy):
        """By the mouse, in dots."""
        if self.camera == "orbit":
            self.orbit[0] -= dx*.006
            self.orbit[1] = min(max(self.orbit[1]+dy*.005, -.05), 1.45)
        else:
            self.look[0] = min(max(self.look[0]-dx*.005, -3.14), 3.14)
            self.look[1] = min(max(self.look[1]+dy*.004, -.6), .9)
            self.look_age = 0.

    def wheel_turn(self, notches):
        k = .88**notches
        if self.camera == "orbit":
            self.orbit[2] = min(max(self.orbit[2]*k, 3.), 40.)
        else:
            self.zoom = min(max(self.zoom*k, .55), 2.2)

    # ---------------------------------------------------------------- time
    def tick(self, seconds, keys=frozenset(), pad=None):
        """keys: names held down ("gas", "brake", "steer_left", "steer_right", "hand", "horn"); pad: playpad.Pad.read() or None."""
        dt = min(max(seconds, 0.), .1)
        self.time += dt
        gas, brake = 1. if "gas" in keys else 0., 1. if "brake" in keys else 0.
        self.keys_gas += min(max(gas-self.keys_gas, -dt*9), dt*4.5)         # a key is not a pedal: it comes on over a moment
        self.keys_brake += min(max(brake-self.keys_brake, -dt*9), dt*6)
        steer = ("steer_right" in keys)-("steer_left" in keys)
        hand, horn = "hand" in keys, "horn" in keys
        gas, brake = self.keys_gas, self.keys_brake
        if pad:
            gas, brake = max(gas, pad["gas"]), max(brake, pad["brake"])
            steer = steer or pad["steer"]
            hand = hand or bool(pad["held"] & 0x1000)
            horn = horn or bool(pad["held"] & 0x100)
            if pad["look_x"] or pad["look_y"]:
                self.turn_view(pad["look_x"]*dt*520, -pad["look_y"]*dt*380)
        self.horn = horn
        self.car.inputs.update(gas=gas, brake=brake, steer=steer, hand=hand)
        self.car.advance(dt)
        self.message_left -= dt
        self._effects(dt)
        self._pose()
        self._step_camera(dt)

    def _effects(self, dt):
        car = self.car
        R, o = car.R, car.origin()
        fwd = car.forward()
        side = P.turned(R, (1., 0., 0.))
        # tire marks
        for w in car.wheels:
            sliding = w.contact and w.slip > 2.2 and (car.kmh() > 3 or abs(w.rate) > 8)
            if not sliding:
                self.mark_from.pop(w.name, None)
                continue
            rel = P.turned(R, (w.at[0], w.at[1]+w.comp-w.radius, w.at[2]))
            x, z = car.p[0]+rel[0], car.p[2]+rel[2]
            here = np.array([x, self.world.height(x, z)+.006, z])
            last = self.mark_from.get(w.name)
            strength = min((w.slip-2.2)/6, .62)
            if last is None:
                self.mark_from[w.name] = (here, strength, None)
                continue
            gone = here-last[0]
            d = math.hypot(gone[0], gone[2])
            if d < .12:
                continue
            across = np.array([-gone[2], 0., gone[0]])/max(d, 1e-6)*w.width*.42
            a0 = last[2] if last[2] is not None else across
            if d < 3.:
                q = [(last[0]-a0, -1, last[1]), (last[0]+a0, 1, last[1]), (here+across, 1, strength),
                     (last[0]-a0, -1, last[1]), (here+across, 1, strength), (here-across, -1, strength)]
                self.quads.append(np.array([[*p, u, 0., a] for p, u, a in q], "f4"))
            self.mark_from[w.name] = (here, strength, across)
        del self.quads[:-400]
        # smoke
        for p in self.puffs:
            p[0] += p[3]*dt
            p[1] += p[4]*dt
            p[2] += p[5]*dt
            k = max(0., 1-dt*1.8)
            p[3], p[4], p[5] = p[3]*k, p[4]*k+.35*dt, p[5]*k
            p[6] += p[8]*dt*0+dt*.55
            p[7] += dt
        self.puffs = [p for p in self.puffs if p[7] < p[8]]
        self.puff_wait -= dt
        if self.puff_wait > 0:
            return
        self.puff_wait = .035
        rnd = self.rng.random
        for w in car.wheels:
            if w.contact and w.slip > 4.5 and len(self.puffs) < D.SMOKE:
                rel = P.turned(R, (w.at[0], w.at[1]+w.comp-w.radius*.7, w.at[2]))
                self.puffs.append([car.p[0]+rel[0]+rnd()*.2-.1, car.p[1]+rel[1], car.p[2]+rel[2]+rnd()*.2-.1,
                                   car.v[0]*.15+rnd()-.5, .4+rnd()*.5, car.v[2]*.15+rnd()-.5, .16+rnd()*.1, 0., .5+min(w.slip, 20)*.045])
        if car.load > .55 and car.kmh() < 45 and len(self.puffs) < D.SMOKE-4:
            for at in self.pipes:
                rel = P.turned(R, tuple(at))
                out = (-fwd[0]*1.3+side[0]*(rnd()-.5)*.3, .12, -fwd[2]*1.3+side[2]*(rnd()-.5)*.3)
                self.puffs.append([o[0]+rel[0], o[1]+rel[1], o[2]+rel[2], car.v[0]*.7+out[0], out[1], car.v[2]*.7+out[2], .045, 0., .45+rnd()*.25])

    # ---------------------------------------------------------------- places
    def _pose(self):
        """Car space -> world, and the four wheels in car space."""
        c = self.car
        self.B = np.eye(4)
        self.B[:3, :3] = c.R
        self.B[:3, 3] = c.origin()
        self.toCar = np.linalg.inv(self.B)

    def wheel_places(self):
        """What view3d draws: for each of its wheels (matrix, normal matrix, mirrored, rim) in car space, turned, sprung and rolling."""
        v, c = self.view, self.car
        by = {w.name: w for w in c.wheels}
        out = []
        for (m, n, mirror, rim), (name, at, _, _, _) in zip(v._wheels, v._wheel_args):
            w = by.get(name)
            if w is None:
                out.append((m, n, mirror, rim))
                continue
            steer = -c.steer if w.front else 0.
            cs, sn = math.cos(steer), math.sin(steer)
            yaw = np.array([[cs, 0, sn], [0, 1, 0], [-sn, 0, cs]])
            a = -math.remainder(w.spin, 2*math.pi)
            ca, sa = math.cos(a), math.sin(a)
            lean = (getattr(v, "_wheel_tilt", None) or {}).get(name, np.eye(3))      # page Stance: the wheel turns around its leaning axle
            turn = yaw@lean@np.array([[1, 0, 0], [0, ca, -sa], [0, sa, ca]])@lean.T
            mid = np.array(at, float)
            mid[1] += w.comp-self.spec.height
            new, nn = np.eye(4), None
            new[:3, :3], new[:3, 3] = turn@m[:3, :3], mid
            nn = turn@n
            own = None
            if rim:
                corner, a4, b3, share = rim
                r4 = np.eye(4)
                r4[:3, :3], r4[:3, 3] = turn@a4[:3, :3], mid+turn@(a4[:3, 3]-np.array(at))
                own = corner, r4, turn@b3, share
            out.append((new, nn, mirror, own))
        return out

    def _step_camera(self, dt):
        c, car = self, self.car
        self.look_age += dt
        if self.camera != "orbit" and self.look_age > 1.6 and car.kmh() > 8:
            k = 1-math.exp(-dt*3)
            self.look = [a*(1-k) for a in self.look]
        # the view behind follows where the car goes, a moment later
        want = car.yaw()
        v = car.v
        if math.hypot(v[0], v[2]) > 6 and car.speed() > 0:
            going = math.atan2(v[0], -v[2])
            want += max(-.6, min(.6, math.remainder(going-want, 2*math.pi)))*.55
        k = 1-math.exp(-dt*4.5) if dt else 1.
        self.cam_yaw += math.remainder(want-self.cam_yaw, 2*math.pi)*k
        self.cam_y += (car.p[1]-self.cam_y)*(1-math.exp(-dt*9) if dt else 1.)
        fov = {"chase": 48.+min(car.kmh(), 320)*.045, "hood": 62.+min(car.kmh(), 320)*.04, "seat": 74., "wheel": 46., "orbit": 40.}[self.camera]
        self.fov += (fov-self.fov)*(1-math.exp(-dt*6) if dt else 1.)

    def view_of(self, aspect):
        """(world camera matrix, eye in the world) of the chosen camera."""
        car, spec = self.car, self.spec
        lo, hi, ground = self.lo, self.hi, spec.ground
        length = float(hi[2]-lo[2])
        eye = target = None
        local = False                       # places given in car space
        up = (0., 1., 0.)
        near = .12
        yaw, pitch = self.look
        if self.camera in ("chase", "orbit"):
            if self.camera == "chase":
                a, e, dist = self.cam_yaw+yaw, math.radians(11.5)+pitch, (length*.98+2.4)*self.zoom
                target = np.array([car.p[0], self.cam_y+.45, car.p[2]])
            else:
                a, e, dist = self.orbit
                target = np.array([car.p[0], car.p[1]+.15, car.p[2]])
            forward = np.array([math.sin(a), 0, -math.cos(a)])
            eye = target-forward*math.cos(e)*dist+np.array([0, math.sin(e)*dist, 0])
            eye[1] = max(eye[1], self.world.height(eye[0], eye[2])+.3)
            if self.camera == "chase":
                target = target+np.array([0, .12, 0])+forward*.4
            near = .3
        else:
            local = True
            if self.camera == "hood":
                eye = self.hood_eye
                d = self._dir(yaw, -.07-pitch*.6)
                near = .08
            elif self.camera == "seat":
                eye = self.seat_eye
                d = self._dir(yaw, -.13-pitch*.7)
                near = .04
            else:
                zf = min(c_[2] for _, c_, _, _, _ in self.view._wheel_args)
                eye = np.array([float(hi[0])+1.35*self.zoom, ground+.62, zf-1.5*self.zoom])
                d = np.array([float(hi[0])-.25, ground+.42, zf+.35])-eye
                d /= np.linalg.norm(d)
                cs, sn = math.cos(yaw), math.sin(yaw)
                d = np.array([[cs, 0, sn], [0, 1, 0], [-sn, 0, cs]])@d
                d[1] -= pitch*.5
            target = eye+d*4
        if local:
            vp = D.perspective(self.fov, aspect, near, 1200.)@D.look_at(eye, target, up)@self.toCar
            world_eye = self.B[:3, :3]@eye+self.B[:3, 3]
        else:
            if car.bang > .05:
                eye = eye+np.array([math.sin(self.time*90), math.cos(self.time*73), 0])*car.bang*.06
            vp = D.perspective(self.fov, aspect, near, 1200.)@D.look_at(eye, target, up)
            world_eye = eye
        return vp, world_eye

    @staticmethod
    def _dir(yaw, pitch):
        """A direction in car space: straight ahead turned by these angles."""
        return np.array([-math.sin(yaw)*math.cos(pitch), math.sin(pitch), -math.cos(yaw)*math.cos(pitch)])

    # ---------------------------------------------------------------- the picture
    def scene_now(self, vp, eye):
        car = self.car
        R, o = self.B[:3, :3], self.B[:3, 3]
        lo, hi, ground = self.lo, self.hi, self.spec.ground
        half = float(hi[0]-lo[0])/2

        def world(x, y, z):
            return R@np.array([x, y, z])+o
        heads = [(*world(sx*half*.66, ground+.68, lo[2]+.15), 1. if self.head else 0.) for sx in (-1, 1)]
        tails = [(*world(sx*half*.66, ground+.78, hi[2]+.1), 1. if self.head or car.braking or car.reversing else 0.) for sx in (-1, 1)]
        fwd = R@np.array([0, -.05 if self.head < 2 else .0, -1.])
        near = sorted(self._posts, key=lambda p: (p[0]-car.p[0])**2+(p[2]-car.p[2])**2)[:10]
        cones, places = [], []
        for c in car.cones:
            x, y, z = c.p
            ct, st, cy, sy = math.cos(c.tip), math.sin(c.tip), math.cos(c.yaw), math.sin(c.yaw)
            m = np.eye(4)
            m[:3, :3] = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])@np.array([[1, 0, 0], [0, ct, -st], [0, st, ct]])
            m[:3, 3] = x, y+.14*abs(st), z
            places.append(m)
            cones.append((x, y, z, 1. if not c.moving else .3))
        puffs = np.array([[p[0], p[1], p[2], p[6], (.15 if self.night else .3)*max(0., 1-p[7]/p[8])*min(1., p[7]*14)] for p in self.puffs], "f4").reshape(-1, 5)
        if len(puffs):
            puffs = puffs[np.argsort(-((puffs[:, :3]-eye)**2).sum(1))]
        # which way is right and up on screen: for the smoke
        m = vp
        right, upward = m[0, :3]/max(np.linalg.norm(m[0, :3]), 1e-9), m[1, :3]/max(np.linalg.norm(m[1, :3]), 1e-9)
        height = car.p[1]-self.world.height(car.p[0], car.p[2])-(self.spec.com[1]-self.spec.ground)
        return dict(vp=vp, eye=eye, night=self.night, rot=R, toCar=self.toCar, air=min(max((height-.15)*1.6, 0.), 1.),
                    brake=1. if car.braking else 0., back=1. if car.reversing else 0., beam=float(max(self.head, 1)),
                    headDir=(*(fwd/np.linalg.norm(fwd)), 0.), headColor=(*self.front_color, 1.), heads=heads, tails=tails,
                    lamps=np.array(near, "f4"), cones=np.array(cones[:24], "f4"), cone_places=places, puffs=puffs, right=right, upward=upward)

    def frame(self, view, f):
        """Called by the view for every picture, after it made its own numbers."""
        w, h = f["size"]
        vp, eye = self.view_of(w/h)
        now = self.scene_now(vp, eye)
        R, o = self.B[:3, :3], self.B[:3, 3]
        f["vp"] = vp@self.B
        f["eye"] = R.T@(eye-o)
        mid = (self.lo+self.hi)/2
        to = f["eye"]-mid
        f["toEye"] = to/max(np.linalg.norm(to), 1e-9)
        f["ortho"] = 0.
        f["night"] = 1. if self.night else 0.
        f["fill"] = .9 if self.camera == "seat" else 0.
        f["above"] = False
        f["ground"] = float(self.spec.ground)
        f["wheels"] = self.wheel_places()
        f["see"] = f["marks"] = f["wire"] = False
        f["selected"] = []
        f["ghost_hidden"] = f["ghost_wheels"] = 0
        f["show"] = 2 | (0 if view._wheels else 8)
        sun = R.T@(D.SUN_NIGHT if self.night else D.SUN_DAY)
        f["sunD"] = sun
        low = np.array([self.lo[0]-.5, self.spec.ground-1.3, self.lo[2]-.5])
        f["sunM"] = D.ortho_over(sun, low, self.hi+.5)
        view._tint = self.lamp_tint()
        view._dirty.add("shadow")

        def before(renderer, f_):
            if self.painter is None:
                self.painter = D.Painter(self.world)
            if self.wipe:
                self.painter.clear_marks()
                self.wipe = False
            if self.quads:
                self.painter.add_marks(self.quads)
                self.quads = []
            self.painter.before(renderer, f_, now)

        def after(renderer, f_):
            self.painter.after(renderer, f_, now)
        f["before"], f["after"] = before, after

    # ---------------------------------------------------------------- what the dials show
    def info(self):
        c = self.car
        return dict(kmh=c.kmh(), gear="R" if c.gear < 0 else str(c.gear), rpm=c.rpm, idle=c.idle, red=c.red,
                    message=self.message if self.message_left > 0 else "", night=self.night, camera=self.camera)

    def sound_numbers(self):
        c = self.car
        skid = max((w.slip for w in c.wheels if w.contact), default=0.)
        bang, c.bang_heard = (c.bang if c.bang > getattr(c, "bang_heard", 0.)+.05 else 0.), c.bang
        return dict(rpm=c.rpm, load=c.load if c.shift_wait == 0 else .2, horn=self.horn, skid=min(max((skid-3)/9, 0.), .8)*(c.kmh() > 8), bang=bang)

    def close(self, renderer):
        """Takes everything off the card (the context must be current)."""
        if self.painter:
            self.painter.free(renderer)
            self.painter = None
