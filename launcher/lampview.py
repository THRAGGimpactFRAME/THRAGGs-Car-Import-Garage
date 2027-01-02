"""lampview.py: the lamps of the car switched on in the 3D view: what shines, in the colors chosen in the launcher, a soft glow around it, the light on the ground and the beam of the "Laser eye".
Only a picture. Places and shape of the laser are those of the plugin (plugin/laser.hpp: from the headlight's joint, it meets the road 6 m ahead) and of tools/scripts/laserbeam.py;
how a lamp that the car does not have is replaced is what the build does (tools/scripts/refit.py, lamp_joints). Glow and light on the ground are drawn by eye, not by the game's own numbers.

  LampView(window).put({"low", "tail", ...}, lit)   lit: False in the dark half of a blink
  Names: low high day tail brake reverse left right laser"""
import json, math, struct
import numpy as np
import beam, colors, lightsdata
from view3d import _Prog, g            # view3d first: it sets how OpenGL is used

NAMES = [("low", "Low beam"), ("high", "High beam"), ("day", "Daytime"), ("tail", "Tail"), ("brake", "Brake"), ("reverse", "Reverse"), ("left", "Turn left"), ("right", "Turn right"), ("laser", "Laser")]
USUAL = {"low", "day", "tail"}
AMBER, DIM_RED, RED, WHITE, PLATE = (.72, .34, .01), (.36, 0., 0.), (.66, .012, .012), (1., 1., 1.), (.85, .9, 1.)      # colored ones below full: the view adds white on top, full red would look pink
REACH, ROAD, INWARD, WIDTH, LONGEST = 6., .42, .5, .12, 11.        # plugin/laser.hpp, struct Tune
FRONT, REAR = ("light_front",), ("light_rear",)

_VS_SPOT = """#version 330 core
layout(location=0) in vec4 a; layout(location=1) in vec4 b; out vec2 q; out vec3 C; uniform mat4 u_vp; uniform vec3 u_eye, u_toEye, u_x, u_y; uniform float u_ortho;
void main(){ q = vec2(gl_VertexID&1, gl_VertexID>>1)*2.-1.; C = b.rgb; vec3 to = u_ortho>.5 ? u_toEye : normalize(u_eye-a.xyz);
  vec4 near = u_vp*vec4(a.xyz+to*b.a,1.), p = u_vp*vec4(a.xyz+(u_x*q.x+u_y*q.y)*a.w,1.); gl_Position = vec4(p.xy, near.z/near.w*p.w, p.w); }"""
_FS_SPOT = "#version 330 core\nin vec2 q; in vec3 C; out vec4 O; void main(){ float d = dot(q,q); O = vec4(C*(exp(-d*5.5)-exp(-5.5))*step(d,1.),0.); }"
_VS_POOL = """#version 330 core
uniform mat4 u_vp; uniform vec3 u_at; out vec3 P; void main(){ vec2 q = vec2(gl_VertexID&1, gl_VertexID>>1)*2.-1.; P = u_at+vec3(q.x,0.,q.y)*26.; gl_Position = u_vp*vec4(P,1.); }"""
_FS_POOL = """#version 330 core
in vec3 P; out vec4 O; uniform int u_n; uniform vec4 u_a[16], u_b[16], u_c[16];       // a: x, z, direction; b: width at the start, spread, fade per metre, where it is full; c: color
void main(){ vec3 s = vec3(0.); for(int i=0;i<u_n;i++){ vec2 d = P.xz-u_a[i].xy, k = u_a[i].zw; float z = dot(d,k), x = dot(d,vec2(-k.y,k.x))/(u_b[i].x+u_b[i].y*max(z,0.));
    s += u_c[i].rgb*exp(-x*x)*exp(-max(z,0.)*u_b[i].z)*smoothstep(-.12,u_b[i].w,z); }
  O = vec4(1.-exp(-s),0.); }"""
_VS_BEAM = """#version 330 core
uniform mat4 u_vp; uniform vec3 u_from, u_to, u_wide; out vec2 q; void main(){ q = vec2(float(gl_VertexID&1)*2.-1., float(gl_VertexID>>1)); gl_Position = u_vp*vec4(mix(u_from,u_to,q.y)+u_wide*q.x,1.); }"""
_FS_BEAM = """#version 330 core
in vec2 q; out vec4 O; uniform vec3 u_color; uniform float u_air;
void main(){ float d = abs(q.x); float a = .62*(.93*exp(-d*d/.16)+.07*max(0.,1.-d)), fade = sqrt(.16+.84*pow(1.-q.y,1.5));
  vec3 v = 1.-exp(-a*fade*fade*u_color/11.); v = mix(12.92*v, 1.055*pow(max(v,vec3(1e-6)),vec3(1./2.4))-.055, step(.0031308,v)); O = vec4(v, a*fade*u_air); }"""


def lamp_places(glb):
    """{"left": (x, y, z), "right": ...} of the joints of the headlights in a car file; {} when it has none"""
    try:
        with open(glb, "rb") as f: n, = struct.unpack_from("<I", f.read(20), 12); d = json.loads(f.read(n))
    except (OSError, ValueError, struct.error): return {}
    out = {}
    for x in d.get("nodes", []):
        k = {"headlight_l": "left", "headlight_r": "right"}.get((x.get("name") or "").lower()); p = (x.get("extras") or {}).get("pivot")
        if k and p and k not in out: out[k] = np.array(p, float)
    return out


class LampView:
    def __init__(self, window):
        self.w = window; self.on, self.lit, self.gl, self.data = set(), True, None, None; self.places = {}; self.kept = {}

    # -- which triangles are which lamp
    def numbers(self, role):
        """of the page Lights while it is open (it may have found them first), else of the page Parts"""
        from pick import Choice
        w = self.w; key = json.dumps(w.pick.parts(role)), id(w.view.scene)
        if self.kept.get(role, (None,))[0] != key: self.kept[role] = key, Choice(w.view.scene, w.pick.parts(role)).numbers()
        return self.kept[role][1]
    def known(self): return bool(self.w.pick.found.get("full") or self.w.pick.auto)
    def lamp(self, *roles, side=None):
        """the first of these roles that the car has; side: -1 left, 1 right, None both"""
        s = self.w.view.scene
        for r in roles:
            n = np.concatenate([self.numbers(x) for x in (r if isinstance(r, tuple) else (r,))])
            if len(n) and side: n = n[s.pos[s.tri[n]][:, :, 0].mean(1)*side > 0]
            if len(n): v = self.w.view; return n[~v._crash["dark"][n]] if v.crashed() else n           # broken in the crash preview: dark
        return np.zeros(0, int)
    def by_edit(self, front):
        """lamps that the player made on the page Colors"""
        from pick import Choice
        s, out = self.w.view.scene, [np.zeros(0, int)]
        for e in self.w.doc.get("edits") or []:
            if e["do"] != "glow" or e["node"] == "*": continue
            n = Choice(s, [e]).numbers()
            if len(n) and (s.pos[s.tri[n]][:, :, 2].mean() < 0) == front: out.append(n)
        return np.concatenate(out)

    # -- what shines
    def has_laser(self): return bool(((self.w.doc or {}).get("look") or {}).get("laser", 0))
    def put(self, on, lit=True):
        """switch on exactly these"""
        self.on, self.lit = set(on), lit; v = self.w.view; d = self.w.doc; s = v.scene; self.data = None
        if not d or not s or v.playing: return
        if not self.on: v.set_lamp_draw(None); return v.set_lights([], (0, 0, 0, 0., 0.))
        look = d.get("look") or {}; one = look.get("one", 0); tone = lambda i: colors.unit(colors.LIGHT[min(i, len(colors.LIGHT)-1)]); front = tone(look.get("front", 0)); power = lightsdata.glow(d)/100.; face = 1.-look.get("front_tint", 0)/10.; rear = 1.-look.get("tail", 0)/10.
        laser = look.get("laser", 0) if "laser" in self.on else 0; dark = {-1: one == 1 or bool(laser & 1), 1: one == 2 or bool(laser & 2)}; lamps, pools, beams = [], [], []; lo, hi = s.lo, s.hi; high = "high" in self.on
        def add(n, color, k=1., halo=.5):
            if len(n): lamps.append((n, tuple(min(x*k, 1.) for x in color), halo))
        def place(n): return s.pos[s.tri[n]].reshape(-1, 3).mean(0) if len(n) else None
        def pool(at, way, color, k, b): w = math.hypot(*way); pools.append(((at[0], at[2], way[0]/w, way[1]/w), b, [x*x*k for x in color]))      # squared: the numbers of the lamps are those of the screen
        lit = self.lit; where = self.joints()
        for side, name in ((-1, "left"), (1, "right")):
            if not dark[side]:
                if "day" in self.on: add(self.lamp("daytime_"+name, side=side), front, .55+.35*power*face, .4)
                if "low" in self.on or high:
                    n = np.union1d(self.lamp("low_beam_"+name, *FRONT, side=side), self.by_edit(True)); n = n[s.pos[s.tri[n]][:, :, 0].mean(1)*side > 0] if len(n) else n; add(n, front, power*(.55+.45*face), 1. if high else .7); at = where.get(name)
                    if at is not None and len(n): k = min(power, 1.6)*(.5+.5*face); pool((at[0], 0, lo[2]+.12), (side*.05, -1), front, .95*k, (.32, .22, .36, .5)); high and pool((at[0], 0, lo[2]+.12), (-side*.02, -1), front, 1.1*k, (.28, .12, .12, 1.6))
            if "tail" in self.on: add(np.union1d(self.lamp("tail_"+name, *REAR, side=side), self.by_edit(False)[:0]), DIM_RED, rear, .35)
            if "brake" in self.on: add(self.lamp("brake_"+name, "tail_"+name, *REAR, side=side), RED, rear, .9)
            if "reverse" in self.on:
                n = self.lamp("reverse_"+name, side=side); add(n, WHITE, 1., .7); at = place(n)
                if at is not None: pool((at[0], 0, hi[2]-.05), (side*.15, 1), WHITE, .22, (.34, .30, .75, .5))
            if name in self.on and lit:      # a car without turn signals of its own blinks with its daytime and brake lamps
                f, r = self.lamp("indicator_front_"+name, "daytime_"+name, "low_beam_"+name, *FRONT, side=side), self.lamp("indicator_rear_"+name, "brake_"+name, "tail_"+name, *REAR, side=side); add(f, AMBER, 1., .9); add(r, AMBER, 1., .9)
                for n, z in ((f, -1), (r, 1)):
                    at = place(n)
                    if at is not None: pool((at[0], 0, lo[2]+.15 if z < 0 else hi[2]-.1), (side*.8, z), AMBER, .34, (.42, .55, 1.5, .25))
        if "brake" in self.on: add(self.lamp("brake_middle"), RED, 1., .6)
        if "tail" in self.on:
            add(self.lamp("plate_light"), PLATE, .7, .15); add(self.by_edit(False), DIM_RED, rear, .35)
        if {"tail", "brake"} & self.on: pool((0, 0, hi[2]-.08), (0, 1), RED if "brake" in self.on else DIM_RED, .75*rear, (1.0, .25, 1.4, .4))
        for side, name, bit in ((-1, "left", 1), (1, "right", 2)):
            at = where.get(name)
            if laser & bit and at is not None and (not v.crashed() or len(self.lamp("low_beam_"+name, *FRONT, side=side))): beams.append(at)
        c = tone(look.get("laser_color", 0) or look.get("front", 0)) if look.get("laser_color", 0) or look.get("front", 0) else (.89, .95, 1.); clear = min(max((look.get("laser_clear", 0) or 6)-1, 0), 9)
        self.data = dict(spots=self.spots(lamps), pools=pools[:14], beams=beams, color=c, clear=clear); v.set_lamp_draw(self.draw)
        v.set_lights([(c, s.parts(n)) for n, c, _ in lamps], (*front, 0., 0.))
    def again(self):
        """the car's settings changed"""
        if self.on: self.put(self.on, self.lit)
    def joints(self):
        """where the headlights shine from: the joints of the car file; without them the middle of the lamp"""
        w = self.w; f = w.file3d(not w.hand()) if w.car else None
        if f is not None and self.places.get("file") != str(f): self.places = dict(file=str(f), at=lamp_places(f))
        out = dict(self.places.get("at") or {}); s = w.view.scene
        for side, name in ((-1, "left"), (1, "right")):
            if name not in out or not s.lo[2]-.3 < out[name][2] < s.lo[2]+1.6 or out[name][0]*side <= 0:
                n = self.lamp("low_beam_"+name, *FRONT, side=side); out.pop(name, None)
                if len(n): p = s.pos[s.tri[n]].reshape(-1, 3); out[name] = (p.min(0)+p.max(0))/2
        return out
    def spots(self, lamps):
        """soft lights along the lamps, closer together than they are wide: (places, radius, color, triangle)"""
        s = self.w.view.scene; P, R, C, T = [], [], [], []; rng = np.random.default_rng(5)
        for n, color, halo in lamps:
            for side in (-1, 1):
                t = s.pos[s.tri[n]].astype(float); on = t[:, :, 0].mean(1)*side >= 0; k = n[on]; t = t[on]
                if not len(t): continue
                a = np.linalg.norm(np.cross(t[:, 1]-t[:, 0], t[:, 2]-t[:, 0]), axis=1)+1e-12; m = 20; i = rng.choice(len(t), m, p=a/a.sum()); size = np.linalg.norm(t.reshape(-1, 3).max(0)-t.reshape(-1, 3).min(0)); c = np.array(color)**2*halo*.17
                P.append(t[i].mean(1)); R.append(np.full(m, .10+.16*halo+.12*min(size, 1.))); C.append(np.tile(c, (m, 1))); T.append(k[i])
        return [np.concatenate(x) for x in (P, R, C, T)] if P else None

    # -- drawing (called by the renderer, after the car)
    def draw(self, r, f):
        d = self.data
        if not d: return
        if self.gl is None or self.gl[0] is not r: self.gl = r, _Prog(_VS_SPOT, _FS_SPOT), _Prog(_VS_POOL, _FS_POOL), _Prog(_VS_BEAM, _FS_BEAM), int(g.glGenVertexArrays(1)), int(g.glGenBuffers(1))
        _, spot, pool, ray, vao, buf = self.gl; night = float(f["night"]); v = self.w.view
        g.glEnable(g.GL_DEPTH_TEST); g.glDepthMask(False); g.glEnable(g.GL_BLEND); g.glBlendFunc(g.GL_ONE, g.GL_ONE_MINUS_SRC_ALPHA); g.glDisable(g.GL_CULL_FACE); g.glBindVertexArray(r.empty); ground = f.get("ground", 0.)
        hits = [(at, np.array([at[0]*INWARD, ground, at[2]-REACH])) for at in d["beams"]]
        pools = list(d["pools"])+[((h[0], h[2], 0., -1.), (.55, .02, 1.1, .01), [x*x*.9 for x in d["color"]]) for _, h in hits]
        if f.get("above") and pools:
            pool.use(u_vp=f["vp"], u_at=(0., ground+.003, 0.)); g.glUniform1i(pool.loc("u_n"), len(pools)); k = .22+.78*night
            for name, rows in (("u_a", [p[0] for p in pools]), ("u_b", [p[1] for p in pools]), ("u_c", [[x*k for x in p[2]]+[0.] for p in pools])): a = np.array(rows, "f4"); g.glUniform4fv(pool.loc(name), len(a), a)
            g.glDrawArrays(g.GL_TRIANGLE_STRIP, 0, 4)
        c = np.array(d["color"], float); c = np.where(c <= .04045, c/12.92, ((c+.055)/1.055)**2.4); c = c+.012*(1-c); c = c*max(1., float(c@(.2126, .7152, .0722))/.2126)**-1.35*beam.GLOW[d["clear"]]      # bright colors weaker, as in the plugin
        for a, b in hits:
            way = b-a; to = np.asarray(f["toEye"], float) if f["ortho"] else np.asarray(f["eye"], float)-(a+b)/2; w = np.cross(way, to); w = w/max(np.linalg.norm(w), 1e-9)*WIDTH/2
            ray.use(u_vp=f["vp"], u_from=a, u_to=b, u_wide=w, u_color=c*(1.+1.5*(1-night)), u_air=1.); g.glDrawArrays(g.GL_TRIANGLE_STRIP, 0, 4)
        rows = d["spots"]; P, R, C = (rows[0], rows[1], rows[2]) if rows else (np.zeros((0, 3)), np.zeros(0), np.zeros((0, 3)))
        if rows and v._tri_lid is not None: m = v._lid_places()[v._tri_lid[rows[3]]]; P = np.einsum("nij,nj->ni", m[:, :3, :3], P)+m[:, :3, 3]
        if rows and v.veiled() is not None: on = ~v.veiled()[rows[3]]; P, R, C = P[on], R[on], C[on]
        if hits: P = np.concatenate([P, [a for a, _ in hits]]); R = np.r_[R, np.full(len(hits), .34)]; C = np.concatenate([C, [np.array(d["color"])**2*.9]*len(hits)])
        if not len(P): return
        look = np.asarray(f["toEye"], float); x = np.cross((0, 1, 0), look); x = x/np.linalg.norm(x) if np.linalg.norm(x) > 1e-4 else np.array([1., 0, 0]); y = np.cross(look, x)
        rows = np.c_[P, R, C*(.45+.55*night), np.full(len(P), .14)].astype("f4"); g.glBindVertexArray(vao); g.glBindBuffer(g.GL_ARRAY_BUFFER, buf); g.glBufferData(g.GL_ARRAY_BUFFER, rows.nbytes, rows, g.GL_STREAM_DRAW)
        import ctypes
        for i in (0, 1): g.glEnableVertexAttribArray(i); g.glVertexAttribPointer(i, 4, g.GL_FLOAT, False, 32, ctypes.c_void_p(16*i)); g.glVertexAttribDivisor(i, 1)
        spot.use(u_vp=f["vp"], u_eye=f["eye"], u_toEye=look, u_x=x, u_y=y, u_ortho=float(f["ortho"])); g.glDrawArraysInstanced(g.GL_TRIANGLE_STRIP, 0, 4, len(rows)); g.glBindVertexArray(r.empty)
