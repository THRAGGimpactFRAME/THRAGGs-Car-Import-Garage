"""playphysics.py: how the car of the page "Drive" moves. A rigid body on four sprung wheels, fixed step, plain Python numbers.

Car space (as vehicle.glb): x right, y up, z back. World: the same kind of axes; a car that starts looks towards -z.
The body's place is that of its middle of weight; `R` (3x3, rows) turns car space into world space.
No window code, no graphics card: the test drives it on its own."""
import math

STEP = 1/240.           # one step of the simulation
G = 9.81


def add(a, b): return (a[0]+b[0], a[1]+b[1], a[2]+b[2])
def sub(a, b): return (a[0]-b[0], a[1]-b[1], a[2]-b[2])
def mul(a, k): return (a[0]*k, a[1]*k, a[2]*k)
def dot(a, b): return a[0]*b[0]+a[1]*b[1]+a[2]*b[2]
def cross(a, b): return (a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0])
def length(a): return math.sqrt(a[0]*a[0]+a[1]*a[1]+a[2]*a[2])
def clamp(x, a, b): return a if x < a else b if x > b else x


def turned(R, v): return (R[0][0]*v[0]+R[0][1]*v[1]+R[0][2]*v[2], R[1][0]*v[0]+R[1][1]*v[1]+R[1][2]*v[2], R[2][0]*v[0]+R[2][1]*v[1]+R[2][2]*v[2])
def back(R, v): return (R[0][0]*v[0]+R[1][0]*v[1]+R[2][0]*v[2], R[0][1]*v[0]+R[1][1]*v[1]+R[2][1]*v[2], R[0][2]*v[0]+R[1][2]*v[1]+R[2][2]*v[2])


def matrix(q):
    w, x, y, z = q
    return ((1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)),
            (2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w)),
            (2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)))


class Spec:
    """The numbers of one car. wheels: {"lf","rf","lr","rr": ((x, y, z) of the middle, radius, width)} in car space; lo, hi: corners of the body."""
    # the page "Handling" may change these (see `handling`)
    mass = 1800.
    power = 420.            # kW
    top = 290.              # km/h
    gears = 7
    front_share = .4        # share of the drive force on the front wheels (0 = rear drive, 1 = front drive)
    grip = 1.12             # friction of the tires
    grip_back = 1.          # rear tires against front tires
    brake = 1.1             # hardest braking, in g
    lock = 36.              # degrees the front wheels turn at most
    stiff = 2.0             # suspension, beats per second
    damp = .62              # 1 = no swinging at all
    height = 0.             # metres the body sits higher (+) or lower (-)
    drag = 1.               # air drag against what the top speed asks for
    idle = 900.             # engine turns at rest and at most
    red = 7600.
    shift = .16             # seconds without pull while a gear is changed
    ratios = ()             # the gears against each other, first to last (empty = spread on their own)

    def __init__(self, wheels, lo, hi, handling=None):
        self.wheels = {k: (tuple(map(float, c)), float(r), float(w)) for k, (c, r, w) in wheels.items()}
        self.lo, self.hi = tuple(map(float, lo)), tuple(map(float, hi))
        for k, v in (handling or {}).items():
            if hasattr(type(self), k) and isinstance(v, (int, float)) and math.isfinite(v):
                setattr(self, k, type(getattr(type(self), k))(v))
        gears = [float(g) for g in (handling or {}).get("ratios") or () if isinstance(g, (int, float)) and g > 0][:10]
        if gears:
            self.ratios, self.gears = tuple(gears), len(gears)
        self.mass = clamp(self.mass, 500., 6000.)
        self.red = clamp(self.red, 3000., 20000.)
        self.idle = clamp(self.idle, 300., self.red*.4)
        self.power = clamp(self.power, 30., 2000.)
        self.top = clamp(self.top, 60., 500.)
        self.gears = int(clamp(self.gears, 1, 10))
        c = [w[0] for w in self.wheels.values()]
        self.ground = min(w[0][1]-w[1] for w in self.wheels.values())           # height of the road in car space
        zf = sum(w[0][2] for k, w in self.wheels.items() if k.endswith("f"))/max(sum(k.endswith("f") for k in self.wheels), 1)
        zr = sum(w[0][2] for k, w in self.wheels.items() if k.endswith("r"))/max(sum(k.endswith("r") for k in self.wheels), 1)
        self.base = abs(zr-zf) or 2.8
        self.track = max(x[0] for x in c)-min(x[0] for x in c) or 1.6
        tall = self.hi[1]-self.ground
        self.com = (0., self.ground+clamp(tall*.34, .34, .72), zf+(zr-zf)*.49)      # middle of weight, car space
        w, l, h = self.hi[0]-self.lo[0], self.hi[2]-self.lo[2], tall
        m = self.mass
        self.inertia = (m/12*(h*h+l*l)*.95, m/12*(w*w+l*l)*.95, m/12*(w*w+h*h)*1.25)        # about car x (nod), y (turn), z (lean)


class Wheel:
    def __init__(self, name, spec):
        c, r, w = spec.wheels[name]
        self.name, self.front, self.radius, self.width = name, name.endswith("f"), r, w
        self.at = sub((c[0], c[1]-spec.height, c[2]), spec.com)      # from the middle of weight, car space
        zs = [x[0][2] for k, x in spec.wheels.items() if k.endswith("f" if not self.front else "r")]
        other = sum(zs)/len(zs)-spec.com[2] if zs else -self.at[2]
        share = abs(other)/max(abs(other)+abs(self.at[2]), .1)          # share of the weight on this axle
        same = sum(1 for k in spec.wheels if k.endswith(name[-1]))
        self.load = spec.mass*G*share/max(same, 1)      # weight it carries at rest
        m = self.load/G
        self.k = m*(2*math.pi*spec.stiff)**2
        self.c = 2*spec.damp*math.sqrt(self.k*m)
        self.comp = 0.          # how far the spring is pressed in, from rest (+ = up into the body)
        self.spin = 0.          # angle, radians
        self.rate = 0.          # turns per second in radians
        self.slip = 0.          # how much the tire slides on the road, m/s
        self.contact = False
        self.force = 0.


class Flat:
    """An empty, level world: for measuring a car."""
    walls, cones = (), ()

    @staticmethod
    def height(x, z):
        return 0.

    @staticmethod
    def slope(x, z):
        return 0., 0.


def to_hundred(spec, most=30.):
    """Seconds from rest to 100 km/h, or None when it takes longer than `most`."""
    car = Car(spec, Flat(), (0., 0.))
    car.inputs.update(gas=1.)
    while car.clock < most:
        car._step(STEP*2)
        if car.kmh() >= 100:
            return car.clock
    return None


class Cone:
    def __init__(self, x, z, y=0.):
        self.home = (x, y, z)
        self.reset()

    def reset(self):
        self.p, self.v = self.home, (0., 0., 0.)
        self.tip, self.spin, self.yaw = 0., 0., 0.      # how far it has fallen over, radians
        self.moving = False
        self.hit = False


class Car:
    """One car in the world. Set `inputs` (gas, brake, steer -1..1 with + = right, hand), then call advance(seconds)."""
    def __init__(self, spec, world, start=(0., 40.)):
        self.spec, self.world, self.start = spec, world, start
        self.cones = [Cone(x, z, world.height(x, z)) for x, z in world.cones]
        self.hits = 0                   # walls hit (for the test and the sound)
        self.bang = 0.                  # strength of the last hit, fades
        self.reset()

    def reset(self, cones=True):
        s = self.spec
        x, z = self.start
        self.p = (x, self.world.height(x, z)+s.com[1]-s.ground+.02, z)
        self.q = (1., 0., 0., 0.)
        self.R = matrix(self.q)
        self.v, self.w = (0., 0., 0.), (0., 0., 0.)             # speed, turning speed (world)
        self.wheels = [Wheel(k, s) for k in s.wheels]
        self.inputs = dict(gas=0., brake=0., steer=0., hand=False)
        self.steer = 0.                 # angle of the front wheels now, radians, + = right
        self.gear, self.rpm, self.shift_wait = 1, 900., 0.
        self.idle, self.red = s.idle, s.red
        self.braking = self.reversing = False
        self.load = 0.                  # how hard the engine works, 0..1
        self.clock, self.left, self.flipped = 0., 0., 0.
        self.air = 0.                   # seconds without a wheel on the ground
        self.accel = (0., 0., 0.)
        if cones:
            for c in self.cones:
                c.reset()
        # first gear reaches about a fourth of the top speed, the last one the top speed
        top = s.top/3.6
        r = sum(w.radius for w in self.wheels)/len(self.wheels)
        last = self.red*.95*2*math.pi/60*r/top                 # engine turns per turn of the wheel
        first = last*(4.3 if s.gears > 4 else 3.0 if s.gears > 1 else 1.)
        self.ratios = [first*(last/first)**(i/max(s.gears-1, 1)) for i in range(s.gears)] if s.gears > 1 else [last]
        if s.ratios:
            self.ratios = [last*g/s.ratios[-1] for g in s.ratios]
        self.wheel_r = r
        p, roll = s.power*1000., .013*s.mass*G
        self.cda = max(2*(p*.99/top-roll)/(1.2*top*top), .25)*s.drag     # so that the car ends at its top speed

    # ---------------------------------------------------------------- what the driver sees
    def forward(self): return turned(self.R, (0., 0., -1.))
    def up(self): return turned(self.R, (0., 1., 0.))
    def speed(self): return dot(self.v, self.forward())                 # m/s, minus = backwards
    def kmh(self): return math.hypot(self.v[0], self.v[2])*3.6
    def yaw(self):
        f = self.forward()
        return math.atan2(f[0], -f[2])

    def origin(self):
        """World place of car space's zero point."""
        return sub(self.p, turned(self.R, self.spec.com))

    # ---------------------------------------------------------------- time
    def advance(self, seconds):
        """Simulate this long, in fixed steps (what is left over waits for the next call)."""
        self.left += min(max(seconds, 0.), .25)
        while self.left >= STEP:
            self.left -= STEP
            self._step(STEP)

    def _torque(self, rpm):
        """Share of the strongest pull at these engine turns."""
        x = rpm/self.red
        return clamp(.62+1.25*x-.95*x*x, .5, 1.) if x < 1 else max(0., 1-(x-1)*20)*.92

    def _drive(self, dt, vf):
        """The force the engine puts on the road (+ = forward), and which pedal brakes."""
        s, i = self.spec, self.inputs
        gas, brake = i["gas"], i["brake"]
        if self.gear >= 0 and brake > .1 and gas < .1 and vf < .6:          # stopped and still holding the brake: go backwards
            self.gear = -1
        elif self.gear < 0 and gas > .1 and vf > -.6:
            self.gear = 1
        if self.gear < 0:
            pull, stop = brake, gas
        else:
            pull, stop = gas, brake
        if i["hand"] and self.gear >= 0 and abs(vf) < 1.:
            stop = max(stop, .3)
        ratio = self.ratios[0]*1.0 if self.gear < 0 else self.ratios[self.gear-1]
        wheel_rpm = abs(vf)/self.wheel_r*ratio*60/(2*math.pi)
        launch = self.idle+pull*(self.red*.55-self.idle)                            # the clutch slips at walking pace
        want = max(wheel_rpm, self.idle if pull < .05 else min(launch, self.red))
        if i["hand"] and abs(vf) < 1:
            want = self.idle+pull*(self.red-self.idle-200)                  # revs while it is held
        self.rpm += (want-self.rpm)*min(1., dt*14)
        self.shift_wait = max(0., self.shift_wait-dt)
        if self.gear > 0 and self.shift_wait == 0 and any(w.contact for w in self.wheels):
            if wheel_rpm > self.red*.94 and self.gear < len(self.ratios) and pull > 0:
                self.gear, self.shift_wait = self.gear+1, clamp(s.shift, .03, .6)
            elif self.gear > 1:
                lower = wheel_rpm*self.ratios[self.gear-2]/ratio
                if lower < self.red*(.8 if pull > .8 else .55) and wheel_rpm < self.red*.55:
                    self.gear, self.shift_wait = self.gear-1, .12
        ratio = self.ratios[0] if self.gear < 0 else self.ratios[self.gear-1]
        peak = s.power*1000./(self.red*.8*2*math.pi/60)                     # pull of the engine, Nm
        torque = peak*self._torque(min(max(self.rpm, wheel_rpm), self.red*1.1))*pull
        if self.shift_wait > .05:
            torque *= .15
        force = torque*ratio/self.wheel_r*.9
        if self.gear < 0:
            force = -min(force, s.mass*3.5) if vf > -12 else 0.
        if wheel_rpm >= self.red:
            force = 0.
        self.load = pull
        self.reversing = self.gear < 0
        self.braking = stop > .05
        return force, stop

    def _steering(self, dt, speed):
        s, i = self.spec, self.inputs
        lock = math.radians(s.lock)
        most = lock/(1+(speed/17.)**1.35)
        most = max(most, math.radians(3.2))
        target = clamp(i["steer"], -1, 1)*most
        # sliding: the front wheels help to point where the car is going
        v = back(self.R, self.v)
        if speed > 6 and -v[2] > 3:
            beta = math.atan2(v[0], -v[2])                  # + = sliding towards the right of the nose
            if abs(beta) > .09:
                target = clamp(target+(beta-math.copysign(.09, beta))*.8, -lock, lock)
        rate = math.radians(95 if abs(target) > abs(self.steer) else 150)
        self.steer += clamp(target-self.steer, -rate*dt, rate*dt)

    def _step(self, dt):
        s, world = self.spec, self.world
        self.clock += dt
        R = self.R
        fwd, up, side = turned(R, (0., 0., -1.)), turned(R, (0., 1., 0.)), turned(R, (1., 0., 0.))
        vf = dot(self.v, fwd)
        speed = length(self.v)
        force, stop = self._drive(dt, vf)
        self._steering(dt, speed)
        hand = self.inputs["hand"]

        F = [0., -G*s.mass, 0.]
        T = [0., 0., 0.]

        def push(f, at):
            F[0] += f[0]
            F[1] += f[1]
            F[2] += f[2]
            t = cross(at, f)                    # at = from the middle of weight, world
            T[0] += t[0]
            T[1] += t[1]
            T[2] += t[2]

        # air
        if speed > .1:
            push(mul(self.v, -.5*1.2*self.cda*speed), (0., 0., 0.))
            F[1] -= min(.35*vf*vf, s.mass*3.)             # pressed down at speed
        # suspension
        found = []
        for w in self.wheels:
            rel = turned(R, w.at)
            pos = add(self.p, rel)
            h = world.height(pos[0], pos[2])
            rest = h+w.radius
            static = w.load
            comp = (rest-pos[1])/max(up[1], .5)
            wheel_up = up[1] > .35
            if not wheel_up or comp < -.11:
                w.contact, w.comp, w.force, w.slip = False, -.11, 0., 0.
                found.append((w, rel, pos, h, None, 0.))
                continue
            gx, gz = world.slope(pos[0], pos[2])
            vp = add(self.v, cross(self.w, rel))
            rise = gx*vp[0]+gz*vp[2]-vp[1]                                  # how fast the road comes up to the wheel
            f = static+w.k*comp+w.c*clamp(rise, -3., 3.)
            if comp > .085:
                f += w.k*7*(comp-.085)
            w.comp = clamp(comp, -.11, .13)
            w.contact = True
            found.append((w, rel, pos, h, (gx, gz), f))
        # bars between left and right keep the car flat in bends
        for a in (True, False):
            pair = [x for x in found if x[0].front == a]
            if len(pair) == 2 and all(x[4] is not None for x in pair):
                d = (pair[0][0].comp-pair[1][0].comp)*pair[0][0].k*.55
                i0, i1 = found.index(pair[0]), found.index(pair[1])
                found[i0] = (*pair[0][:5], pair[0][5]+d)
                found[i1] = (*pair[1][:5], pair[1][5]-d)
        front = clamp(s.front_share, 0., 1.)
        grounded = 0
        count = {a: max(sum(1 for w in self.wheels if w.front == a), 1) for a in (True, False)}
        total_load = s.mass*G
        for w, rel, pos, h, slope, f in found:
            driven = force*(front if w.front else 1-front)/count[w.front]
            if slope is None:
                # in the air: the wheel spins on
                w.rate += ((math.copysign(self.load*60, driven) if driven else 0.)-w.rate)*min(1., dt*(3 if driven else .15))
                w.spin += w.rate*dt
                continue
            grounded += 1
            Fz = clamp(f, 0., w.load*7)
            w.force = Fz
            gx, gz = slope
            k = 1/math.sqrt(gx*gx+gz*gz+1)
            n = (-gx*k, k, -gz*k)
            contact = (rel[0]-up[0]*w.radius, rel[1]-up[1]*w.radius, rel[2]-up[2]*w.radius)
            push(mul((0., 1., 0.), Fz), contact)
            # which way this tire points
            if w.front:
                c, sn = math.cos(self.steer), math.sin(self.steer)
                d = (fwd[0]*c+side[0]*sn, fwd[1]*c+side[1]*sn, fwd[2]*c+side[2]*sn)
            else:
                d = fwd
            d = sub(d, mul(n, dot(d, n)))
            d = mul(d, 1/max(length(d), 1e-6))
            r = cross(d, n)
            v = add(self.v, cross(self.w, contact))
            vl, vs = dot(v, d), dot(v, r)
            mu = s.grip*(1 if w.front else 1.06*s.grip_back)*clamp(1.07-.07*Fz/max(w.load, 1.), .8, 1.1)
            most = mu*Fz
            hold = w.load/G/dt*.22                              # the force that stops the sideways creep within a few steps
            if hand and not w.front:
                # held wheel: it drags against the way it moves
                m = math.hypot(vl, vs)
                k_ = min(most*.82, m*hold)/max(m, 1e-6)
                Fl, Fs = -vl*k_, -vs*k_
                w.rate = 0.
                w.slip = m
            else:
                slip = math.atan2(vs, abs(vl)+1.2)
                Fs = -most*math.sin(1.45*math.atan(9.5*slip))
                if abs(vl) < 3:
                    creep = clamp(-vs*hold, -most, most)
                    k_ = abs(vl)/3
                    Fs = Fs*k_+creep*(1-k_)
                brake = stop*s.brake*total_load*(.62 if w.front else .38)/count[w.front]
                rolling = .013*Fz
                resist = min(brake+rolling, abs(vl)*hold)
                Fl = driven-math.copysign(resist, vl) if abs(vl) > 1e-4 else driven
                if stop > 0 and abs(vl) < .25 and abs(driven) < 1:          # standing still with the brake: hold on a slope too
                    Fl = clamp(-vl*hold+d[1]*w.load, -brake, brake)
                # a tire can only give so much: what drives or brakes leaves a part for the side
                room = math.sqrt(max(most*most-(.75*min(abs(Fs), most))**2, 0.))
                spin = 0.
                if abs(Fl) > room:
                    spin = abs(Fl)/max(room, 1.)-1
                    Fl = math.copysign(room, Fl)
                total = math.hypot(Fl, Fs)
                if total > most > 0:
                    Fl, Fs = Fl*most/total, Fs*most/total
                extra = min(spin, 1.5)*14 if driven and not self.braking else 0.
                w.rate = vl/w.radius+math.copysign(extra, driven or 1)
                w.slip = math.hypot(extra*w.radius, vs if abs(slip) > .12 else 0.)
            w.spin += w.rate*dt
            # the side force acts a little above the road: less roll over, still a clear lean
            high = (contact[0]+up[0]*.14, contact[1]+up[1]*.14, contact[2]+up[2]*.14)
            push(mul(d, Fl), contact)
            push(mul(r, Fs), high)
        self.air = 0. if grounded else self.air+dt
        if grounded == 0:
            T[0] -= self.w[0]*s.inertia[0]*.25
            T[2] -= self.w[2]*s.inertia[2]*.25
        self._body_on_ground(push, up)

        # turn the pushes into motion
        a = mul(F, 1/s.mass)
        self.accel = a
        self.v = add(self.v, mul(a, dt))
        wb, tb = back(R, self.w), back(R, T)
        I = s.inertia
        gyro = cross(wb, (I[0]*wb[0], I[1]*wb[1], I[2]*wb[2]))
        wb = (wb[0]+(tb[0]-gyro[0])/I[0]*dt, wb[1]+(tb[1]-gyro[1])/I[1]*dt, wb[2]+(tb[2]-gyro[2])/I[2]*dt)
        if grounded >= 3 and not hand:
            wb = (wb[0], wb[1]*(1-dt*.6), wb[2])
        self.w = turned(R, wb)
        sp = length(self.w)
        if sp > 12:
            self.w = mul(self.w, 12/sp)
        old = self.p
        self.p = add(self.p, mul(self.v, dt))
        w0, x, y, z = self.q
        wx, wy, wz = self.w
        h = dt/2
        q = (w0-h*(wx*x+wy*y+wz*z), x+h*(wx*w0+wy*z-wz*y), y+h*(wy*w0+wz*x-wx*z), z+h*(wz*w0+wx*y-wy*x))
        n = math.sqrt(sum(k*k for k in q))
        self.q = tuple(k/n for k in q)
        self.R = matrix(self.q)
        # standing still really stands
        if grounded >= 3 and self.inputs["gas"] < .05 and self.inputs["brake"] < .05 and abs(dot(self.v, fwd)) < .12 and math.hypot(self.v[0], self.v[2]) < .15:
            self.v = (self.v[0]*.9, self.v[1], self.v[2]*.9)
        self._walls(old)
        self._cones(dt)
        self.bang = max(0., self.bang-dt*2)
        # never under the world
        low = world.height(self.p[0], self.p[2])+.12
        if self.p[1] < low:
            self.p = (self.p[0], low, self.p[2])
            self.v = (self.v[0], max(self.v[1], 0.), self.v[2])
        self.flipped = self.flipped+dt if self.up()[1] < .25 and length(self.v) < 4 else 0.
        if self.flipped > 1.2:
            self.stand_up()

    def stand_up(self):
        """Back on its wheels where it lies."""
        a = self.yaw()
        self.q = (math.cos(-a/2), 0., math.sin(-a/2), 0.)
        self.R = matrix(self.q)
        self.p = (self.p[0], self.world.height(self.p[0], self.p[2])+self.spec.com[1]-self.spec.ground+.25, self.p[2])
        self.v, self.w, self.flipped = (0., 0., 0.), (0., 0., 0.), 0.

    def _corners(self):
        """Points of the body that must stay above the road, from the middle of weight in car space."""
        s = self.spec
        low = s.ground+max(.19, (s.wheels and min(w[1] for w in s.wheels.values()))*.55)
        high = s.hi[1]-.06
        x, z0, z1 = (s.hi[0]-s.lo[0])/2*.92, s.lo[2]+.12, s.hi[2]-.12
        return [sub((sx*x, y, z), s.com) for sx in (-1, 1) for y, zs in ((low, (z0, s.com[2], z1)), (high, (s.com[2]-.6, s.com[2]+.9))) for z in zs]

    def _body_on_ground(self, push, up):
        s = self.spec
        if not hasattr(self, "_pts"):
            self._pts = self._corners()
        k = s.mass*90
        for at in self._pts:
            rel = turned(self.R, at)
            x, y, z = self.p[0]+rel[0], self.p[1]+rel[1], self.p[2]+rel[2]
            deep = self.world.height(x, z)-y
            if deep <= 0:
                continue
            deep = min(deep, .25)
            v = add(self.v, cross(self.w, rel))
            f = max(0., k*deep-s.mass*5*v[1])
            flat = math.hypot(v[0], v[2])
            drag = min((.45 if up[1] > .5 else .65)*f, flat*s.mass*3)          # on its side or roof it soon stops
            push((-v[0]/max(flat, 1e-6)*drag, f, -v[2]/max(flat, 1e-6)*drag), rel)

    # ---------------------------------------------------------------- things in the way
    def _outline(self):
        """Points around the body at bumper height, from the middle of weight (car space), close enough that no post slips between."""
        s = self.spec
        if not hasattr(self, "_line"):
            x, z0, z1 = (s.hi[0]-s.lo[0])/2*.93, s.lo[2]+.04, s.hi[2]-.04
            y = s.ground+.45
            nz, nx = max(int((z1-z0)/.45), 4), 4
            pts = [(sx*x, y, z0+(z1-z0)*i/nz) for sx in (-1, 1) for i in range(nz+1)]
            pts += [(-x+2*x*i/nx, y, z) for z in (z0, z1) for i in range(1, nx)]
            self._line = [sub(p, s.com) for p in pts]
            self._box2 = (x, z0-s.com[2], z1-s.com[2])
        return self._line

    def _near_walls(self):
        x, z = self.p[0], self.p[2]
        reach = max(self.spec.hi[2]-self.spec.lo[2], 5.)
        return [w for w in self.world.walls if abs(w.x-x) < w.far+reach and abs(w.z-z) < w.far+reach]

    def _walls(self, old):
        near = self._near_walls()
        if not near:
            return
        line = self._outline()
        x, z0, z1 = self._box2
        low = self.spec.ground+.3-self.spec.com[1]                          # underside, from the middle of weight
        for wall in near:
            if wall.out and wall.local(self.p[0], self.p[2])[wall.out[0]]*wall.out[1] < 0:
                continue                                    # a ramp's own face, and the car is up on the ramp
            for _ in range(3):
                worst = None                        # (depth, normal x, normal z, point from the middle of weight)
                for at in line:
                    rel = turned(self.R, at)
                    px, py, pz = self.p[0]+rel[0], self.p[1]+rel[1], self.p[2]+rel[2]
                    lx, lz = wall.local(px, pz)
                    if abs(lx) >= wall.hx or abs(lz) >= wall.hz:
                        continue
                    top = wall.top_at(lz)
                    if py > top+.18 or top-self.world.height(px, pz) < .22:
                        continue
                    # where it came from says which face it went through
                    qx, qz = wall.local(px-self.v[0]*STEP*3, pz-self.v[2]*STEP*3)
                    if abs(qx) >= wall.hx and abs(qz) < wall.hz:
                        side = "x"
                    elif abs(qz) >= wall.hz and abs(qx) < wall.hx:
                        side = "z"
                    else:
                        side = "x" if wall.hx-abs(lx) < wall.hz-abs(lz) else "z"
                        qx, qz = lx, lz
                    if side == "x":
                        sign = math.copysign(1., qx or lx or 1.)
                        deep, n = wall.hx-sign*lx, wall.turn(sign, 0)
                    else:
                        sign = math.copysign(1., qz or lz or 1.)
                        deep, n = wall.hz-sign*lz, wall.turn(0, sign)
                    if wall.out and wall.out[0] == (side == "z") and sign != wall.out[1]:
                        continue                            # came off the ramp itself: it never pulls the car back onto it
                    if worst is None or deep > worst[0]:
                        worst = (deep, n[0], n[1], rel)
                # an end of a wall between two points of the outline
                if worst is None and not wall.out:
                    for sx in (-1, 1):
                        for sz in (-1, 1):
                            cx, cz = wall.corner(sx, sz)
                            top = wall.top_at(sz*wall.hz)
                            rel = (cx-self.p[0], 0., cz-self.p[2])
                            bx, _, bz = back(self.R, rel)
                            if abs(bx) >= x or not z0 < bz < z1 or top < self.p[1]+low or top-self.world.height(cx, cz) < .22:
                                continue
                            deep, n = min((x-bx, (-1., 0., 0.)), (x+bx, (1., 0., 0.)), (bz-z0, (0., 0., 1.)), (z1-bz, (0., 0., -1.)), key=lambda t: t[0])
                            nw = turned(self.R, n)
                            if worst is None or deep > worst[0]:
                                worst = (deep, nw[0], nw[2], rel)
                if worst is None:
                    break
                self._bounce(*worst)

    def _bounce(self, deep, nx, nz, rel):
        s = self.spec
        k = math.hypot(nx, nz) or 1.
        nx, nz = nx/k, nz/k
        self.p = (self.p[0]+nx*(deep+.002), self.p[1], self.p[2]+nz*(deep+.002))
        v = add(self.v, cross(self.w, rel))
        vn = v[0]*nx+v[2]*nz
        if vn >= 0:
            return
        I = s.inertia[1]
        arm = rel[2]*nx-rel[0]*nz                                   # turn about up that a push along n makes
        j = -(1.18)*vn/(1/s.mass+arm*arm/I)
        tx, tz = -nz, nx
        vt = v[0]*tx+v[2]*tz
        arm_t = rel[2]*tx-rel[0]*tz
        jt = clamp(-vt/(1/s.mass+arm_t*arm_t/I), -.3*j, .3*j)
        jx, jz = nx*j+tx*jt, nz*j+tz*jt
        self.v = (self.v[0]+jx/s.mass, self.v[1], self.v[2]+jz/s.mass)
        self.w = (self.w[0]*.9, self.w[1]+(rel[2]*jx-rel[0]*jz)/I, self.w[2]*.9)
        if -vn > 2.5:
            self.hits += 1
            self.bang = max(self.bang, min(-vn/15, 1.))

    def _cones(self, dt):
        s = self.spec
        line = self._outline()
        x, z0, z1 = self._box2
        px, py, pz = self.p
        under = py+s.ground+.12-s.com[1]
        for c in self.cones:
            cx, cy, cz = c.p
            dx, dz = cx-px, cz-pz
            if dx*dx+dz*dz < 25 and under < cy+.55 and py > cy-1:
                bx, _, bz = back(self.R, (dx, 0., dz))
                if abs(bx) < x+.16 and z0-.16 < bz < z1+.16:
                    v = add(self.v, cross(self.w, (dx, 0., dz)))
                    sp = math.hypot(v[0], v[2])
                    out = 1. if bx >= 0 else -1.
                    n = turned(self.R, (out*.8, 0., -.4 if bz < 0 else .4))
                    if sp > .3 and (v[0]*dx+v[2]*dz > -.2 or not c.moving):
                        c.v = (v[0]*1.12+n[0]*(1.2+sp*.12), 1.2+sp*.13, v[2]*1.12+n[2]*(1.2+sp*.12))
                        c.spin = 4+sp*.35
                        c.yaw = math.atan2(v[0], v[2])
                        c.moving = True
                        c.hit = True
                        self.v = (self.v[0]*(1-3./s.mass), self.v[1], self.v[2]*(1-3./s.mass))
                    # pushed out of the body so that it can never sit inside it
                    gap = x+.17-abs(bx)
                    o = turned(self.R, (out*gap, 0., 0.))
                    c.p = (cx+o[0], cy, cz+o[2])
            if not c.moving:
                continue
            cx, cy, cz = c.p
            vx, vy, vz = c.v
            vy -= G*dt
            cx, cy, cz = cx+vx*dt, cy+vy*dt, cz+vz*dt
            floor = self.world.height(cx, cz)
            if cy <= floor:
                cy = floor
                vy = -vy*.3 if vy < -1.2 else 0.
                k = max(0., 1-dt*3.5)
                vx, vz = vx*k, vz*k
                c.spin *= k
                if math.hypot(vx, vz) > .8:
                    c.tip += (math.pi/2-c.tip)*min(1., dt*9)
            if cy > floor+.02:                                  # in the air it turns over
                c.tip += c.spin*dt
            else:                                               # on the ground it ends lying down or standing
                lean = math.remainder(c.tip, 2*math.pi)
                rest = math.copysign(math.pi/2, lean) if abs(lean) > .3 else 0.
                c.tip = lean+(rest-lean)*min(1., dt*8)
            x0, x1, za, zb = -169.6, 169.6, -249.6, 109.6
            if not x0 < cx < x1:
                cx, vx = clamp(cx, x0, x1), -vx*.4
            if not za < cz < zb:
                cz, vz = clamp(cz, za, zb), -vz*.4
            c.p, c.v = (cx, cy, cz), (vx, vy, vz)
            lean = math.remainder(c.tip, 2*math.pi)
            settled = abs(lean) < .05 or abs(abs(lean)-math.pi/2) < .05     # it lies or stands, nothing in between
            if math.hypot(vx, vz) < .05 and cy <= floor+1e-3 and c.spin < .3 and settled:
                c.moving = False
                c.v, c.spin = (0., 0., 0.), 0.
