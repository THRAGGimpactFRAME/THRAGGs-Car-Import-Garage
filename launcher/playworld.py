"""playworld.py: the test area of the page "Drive": what stands where, how high the ground is, and its shapes for the picture.
World space: metres, x right, y up, z back (a car that starts looks towards -z). No window code, no graphics card."""
import math
import numpy as np

START = (0., 40.)                       # where the car stands at first (x, z), looking towards -z
EDGE = (-170., 170., -250., 110.)       # the wall around it all: x from, x to, z from, z to

# the road loop (only painted): a rounded rectangle around the middle of the area
ROAD = dict(x=0., z=-70., hx=128., hz=150., r=42., half=7.)


class Slab:
    """A piece of raised ground: from (x, z) `length` metres towards `yaw` (0 = -z), `width` wide, height h0 at the start and h1 at the end."""
    def __init__(self, x, z, yaw, length, width, h0, h1):
        a = math.radians(yaw)
        self.x, self.z, self.length, self.width, self.h0, self.h1 = x, z, length, width, h0, h1
        self.fx, self.fz = math.sin(a), -math.cos(a)                    # along
        self.sx, self.sz = math.cos(a), math.sin(a)                     # across
        far = math.hypot(length, width/2)
        self.box = (x-far, x+far, z-far, z+far)

    def place(self, u, v):
        return self.x+self.fx*u+self.sx*v, self.z+self.fz*u+self.sz*v


class Wall:
    """A solid box on the ground: middle (x, z), half sizes hx (along its own x) and hz, turned by yaw degrees, top height at its -z and +z end."""
    def __init__(self, x, z, hx, hz, top, yaw=0., top2=None, kind="wall", out=None):
        a = math.radians(yaw)
        self.x, self.z, self.hx, self.hz, self.kind = x, z, hx, hz, kind
        self.out = out                  # (own axis 0 = x or 1 = z, sign): it only stops a car whose middle is on that side
        self.c, self.s = math.cos(a), math.sin(a)                       # own x = (c, s), own z = (-s, c)
        self.top, self.top2 = top, top if top2 is None else top2
        self.far = math.hypot(hx, hz)

    def local(self, x, z):
        dx, dz = x-self.x, z-self.z
        return dx*self.c+dz*self.s, -dx*self.s+dz*self.c

    def turn(self, lx, lz):
        """A direction of its own space in the world."""
        return lx*self.c-lz*self.s, lx*self.s+lz*self.c

    def corner(self, sx, sz):
        x, z = self.turn(sx*self.hx, sz*self.hz)
        return self.x+x, self.z+z

    def top_at(self, lz):
        k = min(max(lz/(2*self.hz)+.5, 0.), 1.)
        return self.top+(self.top2-self.top)*k


BUMPS = (36., 50., -150., -40., .035, 2.6)      # rough road: x from, x to, z from, z to, height of a bump, length of one


class World:
    def __init__(self):
        self.slabs, self.walls, self.cones = [], [], []
        # two jump ramps, one behind the other, facing each other with room to fly
        self.slabs += [Slab(18., -20., 0, 9., 5., 0., 1.25), Slab(18., -92., 180, 9., 5., 0., 1.25)]
        # one small kicker on the other side
        self.slabs.append(Slab(-30., -110., 0, 6., 4., 0., .6))
        # the hill: up, along, down
        self.slabs += [Slab(-62., 24., 0, 34., 12., 0., 4.2), Slab(-62., -10., 0, 16., 12., 4.2, 4.2), Slab(-62., -26., 0, 24., 12., 4.2, 0.)]
        for s in self.slabs:
            self._sides(s)
        # walls around it all
        x0, x1, z0, z1 = EDGE
        cx, cz, hx, hz = (x0+x1)/2, (z0+z1)/2, (x1-x0)/2, (z1-z0)/2
        self.walls += [Wall(cx, z0-1, hx+2, 1, 1.3), Wall(cx, z1+1, hx+2, 1, 1.3), Wall(x0-1, cz, 1, hz+2, 1.3), Wall(x1+1, cz, 1, hz+2, 1.3)]
        # a wall to stop in front of, straight ahead
        self.walls.append(Wall(0., -188., 9., .8, 1.6))
        # blocks and posts to drive around
        for x, z, yaw in ((-34., -62., 20), (-44., -84., -35), (30., 18., 0), (-28., 30., 45)):
            self.walls.append(Wall(x, z, 1.6, .5, .9, yaw, kind="block"))
        for z in range(-200, 81, 40):
            for x in (-112., 112.):
                self.walls.append(Wall(x, float(z), .14, .14, 6.5, kind="post"))
        # cones: a slalom, two gates, a little group
        for i in range(8):
            self.cones.append((-13., 14.-i*9.))
        for x in (-4.2, 4.2):
            for z in (-60., -130.):
                self.cones.append((x, z))
        for i in range(4):
            for j in range(i+1):
                self.cones.append((-6.+j*1.1-i*.55, -150.-i*1.0))

    def _sides(self, s):
        """Its sides and ends are solid where they are too high to roll over."""
        yaw = math.degrees(math.atan2(s.fx, -s.fz))
        for side in (-1, 1):
            x, z = s.place(s.length/2, side*(s.width/2+.05))
            self.walls.append(Wall(x, z, .12, s.length/2, s.h1, yaw, s.h0, kind="side", out=(0, side)))     # its own -z is the far end
        for u, h, out in ((0., s.h0, -.14), (s.length, s.h1, .14)):
            here = s.place(u, 0)
            joined = any(math.dist(here, o.place(q, 0)) < .5 and abs(g-h) < .05
                         for o in self.slabs if o is not s for q, g in ((0., o.h0), (o.length, o.h1)))
            if h > .3 and not joined:
                x, z = s.place(u+out, 0)
                self.walls.append(Wall(x, z, s.width/2, .12, h, yaw, kind="end", out=(1, -1 if out > 0 else 1)))

    # ---------------------------------------------------------------- ground
    def height(self, x, z):
        """Height of the ground at a place."""
        h = 0.
        for s in self.slabs:
            b = s.box
            if x < b[0] or x > b[1] or z < b[2] or z > b[3]:
                continue
            dx, dz = x-s.x, z-s.z
            u, v = dx*s.fx+dz*s.fz, dx*s.sx+dz*s.sz
            if 0. <= u <= s.length and -s.width/2 <= v <= s.width/2:
                h = max(h, s.h0+(s.h1-s.h0)*u/s.length)
        x0, x1, z0, z1, a, wave = BUMPS
        if x0 < x < x1 and z0 < z < z1:
            fade = min(1., (x-x0)/2, (x1-x)/2, (z-z0)/4, (z1-z)/4)
            k = math.pi/wave
            h += a*fade*(math.sin(z*2*k)+.6*math.sin(x*2.7*k+z*.9*k))
        return h

    def slope(self, x, z, e=.12):
        """Rise per metre towards x and z; edges of raised ground do not count."""
        h = self.height
        mid = h(x, z)

        def one(a, b):
            l, r = (mid-a)/e, (b-mid)/e
            return l if abs(l) < abs(r) else r
        return one(h(x-e, z), h(x+e, z)), one(h(x, z-e), h(x, z+e))

    def normal(self, x, z):
        """(nx, ny, nz) of the ground."""
        gx, gz = self.slope(x, z)
        n = math.sqrt(gx*gx+gz*gz+1.)
        return -gx/n, 1./n, -gz/n


# ---------------------------------------------------------------- shapes for the picture
CONCRETE, STEEL, RAMP, BLOCK, POST, LAMP, ORANGE, WHITE, BASE, TRUNK, LEAF, HILL = range(12)     # what a surface is; the shader has the colors


class _Shape:
    def __init__(self):
        self.p, self.n, self.m = [], [], []

    def tri(self, a, b, c, mat):
        a, b, c = np.asarray(a, float), np.asarray(b, float), np.asarray(c, float)
        n = np.cross(b-a, c-a)
        n = n/max(np.linalg.norm(n), 1e-9)
        self.p += [a, b, c]
        self.n += [n, n, n]
        self.m += [mat]*3

    def quad(self, a, b, c, d, mat):
        self.tri(a, b, c, mat)
        self.tri(a, c, d, mat)

    def box(self, mid, half, yaw, mat, top=None):
        a = math.radians(yaw)
        x = np.array([math.cos(a), 0, math.sin(a)])*half[0]
        y = np.array([0, half[1], 0.])
        z = np.array([-math.sin(a), 0, math.cos(a)])*half[2]
        c = np.asarray(mid, float)

        def q(i, j, k):
            return c+x*i+y*j+z*k
        self.quad(q(-1, 1, 1), q(1, 1, 1), q(1, 1, -1), q(-1, 1, -1), mat if top is None else top)
        self.quad(q(-1, -1, 1), q(1, -1, 1), q(1, 1, 1), q(-1, 1, 1), mat)
        self.quad(q(1, -1, -1), q(-1, -1, -1), q(-1, 1, -1), q(1, 1, -1), mat)
        self.quad(q(1, -1, 1), q(1, -1, -1), q(1, 1, -1), q(1, 1, 1), mat)
        self.quad(q(-1, -1, -1), q(-1, -1, 1), q(-1, 1, 1), q(-1, 1, -1), mat)

    def arrays(self):
        a = np.zeros((len(self.p), 7), "f4")
        a[:, :3], a[:, 3:6], a[:, 6] = self.p, self.n, self.m
        return a


def shapes(world):
    """Everything that stands still: (n, 7) floats: place, normal, what it is."""
    s = _Shape()
    for r in world.slabs:
        w = r.width/2

        def P(u, v, h):
            x, z = r.place(u, v)
            return x, h, z
        mat = HILL if r.length > 14 else RAMP
        s.quad(P(0, -w, r.h0+.005), P(0, w, r.h0+.005), P(r.length, w, r.h1+.005), P(r.length, -w, r.h1+.005), mat)
        s.quad(P(0, w, 0), P(r.length, w, 0), P(r.length, w, r.h1), P(0, w, r.h0), CONCRETE)
        s.quad(P(r.length, -w, 0), P(0, -w, 0), P(0, -w, r.h0), P(r.length, -w, r.h1), CONCRETE)
        if r.h1 > .05:
            s.quad(P(r.length, w, 0), P(r.length, -w, 0), P(r.length, -w, r.h1), P(r.length, w, r.h1), CONCRETE)
        if r.h0 > .05:
            s.quad(P(0, -w, 0), P(0, w, 0), P(0, w, r.h0), P(0, -w, r.h0), CONCRETE)
    for w in world.walls:
        yaw = math.degrees(math.atan2(w.s, w.c))
        if w.kind == "wall":
            long = max(w.hx, w.hz)
            n = max(1, int(long/3))
            for i in range(n):                                          # in pieces, so that the joints give a feeling of speed
                t = -long+(2*i+1)*long/n
                off = w.turn(t, 0) if w.hx >= w.hz else w.turn(0, t)
                half = (long/n-.03, w.top/2, w.hz) if w.hx >= w.hz else (w.hx, w.top/2, long/n-.03)
                s.box((w.x+off[0], w.top/2, w.z+off[1]), half, yaw, CONCRETE, STEEL)
        elif w.kind == "block":
            s.box((w.x, w.top/2, w.z), (w.hx, w.top/2, w.hz), yaw, BLOCK)
        elif w.kind == "post":
            to = -math.copysign(1, w.x)                                 # the arm points to the middle of the area
            s.box((w.x, w.top/2, w.z), (.09, w.top/2, .09), 0, POST)
            s.box((w.x+to*.45, w.top, w.z), (.5, .06, .08), 0, POST)
            s.box((w.x+to*.85, w.top-.08, w.z), (.2, .04, .14), 0, LAMP)
    # behind the wall: trees and blocks far away, so that there is something to see move
    rng = np.random.default_rng(7)
    x0, x1, z0, z1 = EDGE
    for i in range(150):
        side = i % 4
        along = rng.random()
        off = 6+rng.random()*40
        x = x0+(x1-x0)*along if side < 2 else (x0-off if side == 2 else x1+off)
        z = z0+(z1-z0)*along if side >= 2 else (z0-off if side == 0 else z1+off)
        h = 3+rng.random()*4
        s.box((x, .7, z), (.22, .7, .22), 0, TRUNK)
        for k in range(3):                                              # a crown of three flat-sided cones
            y, wide, tall = 1.1+k*h*.22, (1.9-k*.45)*h/5, h*.42
            ring = [(x+wide*math.cos(t), y, z+wide*math.sin(t)) for t in np.linspace(0, 2*math.pi, 8)]
            for a, b in zip(ring[:-1], ring[1:]):
                s.tri(b, a, (x, y+tall, z), LEAF)
    for x, z, hx, hz, h in ((-215., -60., 12., 40., 16.), (215., -120., 14., 30., 22.), (40., -300., 45., 12., 14.), (-90., -310., 20., 14., 26.), (100., 165., 30., 12., 10.)):
        s.box((x, h/2, z), (hx, h/2, hz), 0, CONCRETE)
        for k in range(1, int(h/3)):
            s.box((x, k*3., z), (hx+.05, .35, hz+.05), 0, STEEL)
    return s.arrays()


def cone_shape():
    """One traffic cone, its middle at the middle of its foot."""
    s = _Shape()
    s.box((0, .02, 0), (.2, .02, .2), 0, BASE)
    levels = ((.04, .15, ORANGE), (.24, .105, WHITE), (.38, .075, ORANGE), (.56, .03, ORANGE))
    seg = 14
    for (y0, r0, mat), (y1, r1, _) in zip(levels[:-1], levels[1:]):
        for i in range(seg):
            a, b = 2*math.pi*i/seg, 2*math.pi*(i+1)/seg

            def p(t, r, y):
                return r*math.cos(t), y, r*math.sin(t)
            for tri in ((p(a, r0, y0), p(a, r1, y1), p(b, r0, y0)), (p(b, r0, y0), p(a, r1, y1), p(b, r1, y1))):
                for q in tri:
                    d = math.hypot(q[0], q[2])
                    s.p.append(np.array(q, float))
                    s.n.append(np.array([q[0]/d*.96, .28, q[2]/d*.96]))
                    s.m.append(mat)
    y, r = levels[-1][0], levels[-1][1]
    for i in range(seg):
        a, b = 2*math.pi*i/seg, 2*math.pi*(i+1)/seg
        s.tri((r*math.cos(a), y, r*math.sin(a)), (0, y+.01, 0), (r*math.cos(b), y, r*math.sin(b)), ORANGE)
    return s.arrays()
