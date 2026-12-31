"""holes.py <car>... : finds places where one looks through the skin of a car body. Reads cars/<car>/body.glb, changes nothing.
  --body <file>     another body.glb instead (one car), for example a copy after closeholes.py
  --out <folder>    where the pictures and holes-<car>.json go (tools/scratch-holes)
  --after <file>    a second file (after closeholes.py) counted too and shown next to the first; {car} in it = the car's name
  --quick           numbers only, no pictures
The game draws only the front side of every triangle (Forge ignores "doubleSided"). So the car is drawn here twice from about 700
places: as the game does it, and with both sides. A pixel where only the second picture has something, is a hole:
  "through": one sees the world behind the car; "inner": one sees another part of the car lying behind the missing side.
A pixel with nothing in both pictures where vehicle.glb (the car as converted) had something, is a "gap" (part cut out);
"left out" when that material is nowhere on the body, so it was taken out on purpose. "roof glass": the view down through a glass roof
into the car, past the one-sided ceiling; "window design": a livery on a window or a head-up display, open from behind. Both belong to the look of the car and stay.
Places: under the car, in the wheel arches, low around it, normal walking views, and the heads of the people inside.
Wheels are drawn as plain drums (the game puts its own there). Glass counts as an opening."""
import ctypes, json, os, sys, time
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT/"launcher")]
from glb import Glb
os.environ.setdefault("PYOPENGL_PLATFORM", "win32" if os.name == "nt" else "")
import OpenGL
OpenGL.ERROR_CHECKING = False
from OpenGL import GL as g

BACK = "vehicle_mesh inner side chassis"    # name of the material closeholes.py makes ("chassis": lightglass.py leaves it alone)
HINGED = ("door_", "bonnet", "boot", "hood", "trunk")
S = 448                                     # pixels of one look, square, 90 degrees wide
NEAR, FAR = .02, 60.


# ---------------------------------------------------------------- the car as one list of triangles
class Body:
    """P points, F triangles, M material, N part of each triangle; rows: (primitive, matrix, first triangle, count, part name)"""
    def __init__(self, path, exclude=(), solid_only=False):
        self.glb = Glb(path); d = self.glb.g; P, F, M, N, R = [], [], [], [], []; at = n = 0; self.parts = []
        for x, m, wheel in self.glb.walk():
            nm = x.get("name", "")
            if "mesh" not in x or wheel or nm.startswith("wheel_") or nm in exclude: continue
            self.parts.append(nm)
            for q in d["meshes"][x["mesh"]]["primitives"]:
                if q.get("mode", 4) != 4 or "indices" not in q: continue
                f = self.glb.acc(q["indices"]).reshape(-1, 3).astype(np.int64)
                if not len(f): continue
                v = self.glb.points(q, m)
                if np.linalg.det(m[:3, :3]) < 0: f = f[:, ::-1]
                P.append(v.astype("f4")); F.append(f+at); M.append(np.full(len(f), q.get("material", -1), "i4")); N.append(np.full(len(f), len(self.parts)-1, "i4"))
                R.append((q, m, n, len(f), nm, x)); at += len(v); n += len(f)
        self.P, self.F, self.M, N = (np.concatenate(a) for a in (P, F, M, N)); self.rows = R; self.finish(self.parts, N)
    def finish(self, parts, N):
        self.parts, self.N = parts, N; d = self.glb.g; mats = d.get("materials", []); self.names = [m.get("name", "") for m in mats]
        clear = np.array([m.get("alphaMode") == "BLEND" or "KHR_materials_transmission" in m.get("extensions", {}) for m in mats]+[False])
        self.glass = clear[self.M]
        a, b, c = (self.P[self.F[:, i]].astype(float) for i in range(3)); k = np.cross(b-a, c-a)
        self.area = np.linalg.norm(k, axis=1)/2; self.normal = k/np.maximum(2*self.area, 1e-30)[:, None]; self.middle = (a+b+c)/3
        self.hinged = np.array([p.lower().startswith(HINGED) for p in self.parts]+[False])[self.N]


def drums(wheels, out=(0, 0)):
    """the game's wheels as plain drums: points and triangles. wheels: {lf: {center, radius, width}}"""
    P, F = [], []
    for k, w in wheels.items():
        x, y, z = w.get("center") or w["point"]; r, h = w["radius"]*.97, .13; s = 1 if x > 0 else -1; x += s*out[k[1] == "r"]
        t = np.linspace(0, 2*np.pi, 33)[:-1]; at = sum(map(len, P)); ring = np.stack([np.zeros(32), y+r*np.sin(t), z+r*np.cos(t)], 1)
        P.append(np.concatenate([ring+[x-h, 0, 0], ring+[x+h, 0, 0], [[x-h, y, z], [x+h, y, z]]]))
        i = np.arange(32); j = (i+1) % 32; F.append(np.concatenate([np.stack(a, 1) for a in ((i, j, i+32), (j, j+32, i+32), (i, j, i*0+64), (i+32, j+32, i*0+65))])+at)
    return (np.concatenate(P).astype("f4"), np.concatenate(F)) if P else (np.zeros((0, 3), "f4"), np.zeros((0, 3), int))


def drum_mesh(card, wheels, out=(0, 0)):
    if not wheels: return None
    P, F = drums(wheels, out); return card.mesh(P, F, np.zeros(len(F), int))

class Built(Body):
    """the finished game file of a car (its close version), put back to the place of body.glb"""
    def __init__(self, car, level="_hi"):
        os.environ.setdefault("LODBUILDS", str(ROOT/"appdata/Local/VehicleForge/Builds")); sys.path.append(str(ROOT/"tools/scripts"))
        import lodread as L, re
        log = (ROOT/f"tools/logs/c-{car}.log").read_text(encoding="utf-8", errors="replace"); build = Path(re.findall(r"^PACKAGE (.+)$", log, re.M)[-1].strip()).parent.name
        q = L.read(build, level); q = [x for x in q if x[0] == q[0][0]]; from complex_drawable import scene_instances; sys.path[1:1] = [str(ROOT/"src/vehicle-forge"/x) for x in ("", "studio", "compiler", "research")]; from reference_data import reference
        self.glb = Glb(ROOT/f"cars/{car}/body.glb"); cfg = json.loads((ROOT/f"cars/{car}/body.vehicle").read_text(encoding="utf-8"))["config"]
        T = np.linalg.inv(np.array(scene_instances(self.glb.g, cfg, reference(cfg.get("donor", "phoenix")+level+".zft")[1], placement_only=True), float))
        P, F, M, at = [], [], [], 0; k = len(self.glb.g["materials"])
        for _, m, _, p, t in q: p = np.stack([p[:, 0], p[:, 2], -p[:, 1]], 1); P.append(p@T[:3, :3].T+T[:3, 3]); F.append(t+at); M.append(np.full(len(t), m if 0 <= m < k else -1)); at += len(p)
        self.P, self.F, self.M = np.concatenate(P).astype("f4"), np.concatenate(F), np.concatenate(M); self.rows = []; self.finish(["car"], np.zeros(len(self.F), int))

# ---------------------------------------------------------------- the graphics card, without a window
_VS = "#version 330 core\nlayout(location=0) in vec3 p; uniform mat4 M; uniform vec4 Z; out float z; void main(){ gl_Position = M*vec4(p,1.); z = dot(Z, vec4(p,1.)); }"
_FS = "#version 330 core\nin float z; uniform int first; layout(location=0) out uint id; layout(location=1) out float far_; void main(){ id = uint(first+gl_PrimitiveID+1) | (gl_FrontFacing ? 0u : 0x80000000u); far_ = z; }"
_app = None

class Card:
    def __init__(self, size=S):
        global _app
        from PySide6.QtGui import QGuiApplication, QOffscreenSurface, QOpenGLContext, QSurfaceFormat
        _app = QGuiApplication.instance() or QGuiApplication(["holes"])
        f = QSurfaceFormat(); f.setVersion(3, 3); f.setProfile(QSurfaceFormat.CoreProfile)
        self.ctx = QOpenGLContext(); self.ctx.setFormat(f); assert self.ctx.create(), "The graphics card gives no OpenGL 3.3."
        self.sur = QOffscreenSurface(); self.sur.setFormat(self.ctx.format()); self.sur.create(); assert self.ctx.makeCurrent(self.sur)
        p = g.glCreateProgram()
        for kind, text in ((g.GL_VERTEX_SHADER, _VS), (g.GL_FRAGMENT_SHADER, _FS)):
            s = g.glCreateShader(kind); g.glShaderSource(s, text); g.glCompileShader(s); assert g.glGetShaderiv(s, g.GL_COMPILE_STATUS), g.glGetShaderInfoLog(s); g.glAttachShader(p, s)
        g.glLinkProgram(p); g.glUseProgram(p); self.at = {k: g.glGetUniformLocation(p, k) for k in ("M", "Z", "first")}
        self.size = 0; self.fbo = int(g.glGenFramebuffers(1)); self.tex = [int(x) for x in g.glGenTextures(3)]; self.resize(size)
        g.glEnable(g.GL_DEPTH_TEST); g.glDepthFunc(g.GL_LESS); g.glPixelStorei(g.GL_PACK_ALIGNMENT, 1); g.glFrontFace(g.GL_CCW); g.glCullFace(g.GL_BACK)
    def resize(self, n):
        if n == self.size: return
        self.size = n; g.glBindFramebuffer(g.GL_FRAMEBUFFER, self.fbo)
        for t, a, b, c, d in zip(self.tex, (g.GL_R32UI, g.GL_R32F, g.GL_DEPTH_COMPONENT32F), (g.GL_RED_INTEGER, g.GL_RED, g.GL_DEPTH_COMPONENT), (g.GL_UNSIGNED_INT, g.GL_FLOAT, g.GL_FLOAT), (g.GL_COLOR_ATTACHMENT0, g.GL_COLOR_ATTACHMENT1, g.GL_DEPTH_ATTACHMENT)):
            g.glBindTexture(g.GL_TEXTURE_2D, t); g.glTexImage2D(g.GL_TEXTURE_2D, 0, a, n, n, 0, b, c, None)
            g.glTexParameteri(g.GL_TEXTURE_2D, g.GL_TEXTURE_MIN_FILTER, g.GL_NEAREST); g.glTexParameteri(g.GL_TEXTURE_2D, g.GL_TEXTURE_MAG_FILTER, g.GL_NEAREST)
            g.glFramebufferTexture2D(g.GL_FRAMEBUFFER, d, g.GL_TEXTURE_2D, t, 0)
        g.glDrawBuffers(2, [g.GL_COLOR_ATTACHMENT0, g.GL_COLOR_ATTACHMENT1]); g.glViewport(0, 0, n, n)
    def mesh(self, P, F, groups):
        """groups: number per triangle; the triangles are sorted by it. Returns what draw() needs."""
        order = np.argsort(groups, kind="stable"); s = groups[order]; cut = {int(k): (int(np.searchsorted(s, k)), int(np.searchsorted(s, k, "right"))) for k in np.unique(s)}
        v = int(g.glGenVertexArrays(1)); a, b = (int(x) for x in g.glGenBuffers(2)); g.glBindVertexArray(v)
        d = np.ascontiguousarray(P, "f4"); g.glBindBuffer(g.GL_ARRAY_BUFFER, a); g.glBufferData(g.GL_ARRAY_BUFFER, d.nbytes, d, g.GL_STATIC_DRAW)
        i = np.ascontiguousarray(F[order], "u4"); g.glBindBuffer(g.GL_ELEMENT_ARRAY_BUFFER, b); g.glBufferData(g.GL_ELEMENT_ARRAY_BUFFER, i.nbytes, i, g.GL_STATIC_DRAW)
        g.glEnableVertexAttribArray(0); g.glVertexAttribPointer(0, 3, g.GL_FLOAT, False, 12, ctypes.c_void_p(0)); return dict(vao=v, bufs=(a, b), order=order, cut=cut)
    def free(self, m): g.glDeleteVertexArrays(1, [m["vao"]]); g.glDeleteBuffers(2, list(m["bufs"]))
    def draw(self, look, items):
        """items: [(mesh, groups, both sides?)]. Returns (triangle number or -1, seen from behind?, distance along the view) per pixel.
        Numbers of the second and later meshes start after those of the first."""
        eye, R, half = look; k = 1/half; A, B = (FAR+NEAR)/(NEAR-FAR), 2*FAR*NEAR/(NEAR-FAR)
        V = np.eye(4); V[:3, :3] = R; V[:3, 3] = -R@eye; C = np.array([[k, 0, 0, 0], [0, k, 0, 0], [0, 0, A, B], [0, 0, -1, 0]])@V
        g.glUniformMatrix4fv(self.at["M"], 1, True, C.astype("f4")); g.glUniform4fv(self.at["Z"], 1, (-V[2]).astype("f4"))
        g.glClearBufferuiv(g.GL_COLOR, 0, np.zeros(4, "u4")); g.glClearBufferfv(g.GL_COLOR, 1, np.full(4, FAR, "f4")); g.glClearBufferfv(g.GL_DEPTH, 0, np.ones(1, "f4")); base = 0
        for m, groups, both in items:
            (g.glDisable if both else g.glEnable)(g.GL_CULL_FACE); g.glBindVertexArray(m["vao"])
            for x in groups:
                if x in m["cut"]: a, b = m["cut"][x]; g.glUniform1i(self.at["first"], base+a); g.glDrawElements(g.GL_TRIANGLES, 3*(b-a), g.GL_UNSIGNED_INT, ctypes.c_void_p(12*a))
            base += len(m["order"])
        n = self.size; ids, z = np.empty((n, n), "u4"), np.empty((n, n), "f4")
        g.glReadBuffer(g.GL_COLOR_ATTACHMENT0); g.glReadPixels(0, 0, n, n, g.GL_RED_INTEGER, g.GL_UNSIGNED_INT, ids); g.glReadBuffer(g.GL_COLOR_ATTACHMENT1); g.glReadPixels(0, 0, n, n, g.GL_RED, g.GL_FLOAT, z)
        num = (ids & 0x7fffffff).astype(np.int64)-1; o = np.concatenate([m["order"]+s for (m, _, _), s in zip(items, np.cumsum([0]+[len(m["order"]) for m, _, _ in items]))]+[[-1]])
        return o[num], ids >> 31 > 0, z


# ---------------------------------------------------------------- where the player's eye can be
def turned(eye, to, half=1.):
    f = np.asarray(to, float)-eye; f /= np.linalg.norm(f); up = [0, 1, 0] if abs(f[1]) < .95 else [0, 0, -1]
    r = np.cross(f, up); r /= np.linalg.norm(r); return np.asarray(eye, float), np.stack([r, np.cross(r, f), -f]), half

def looks(body, wheels, turn=0.):
    """turn: 0 to 1, other places in between the usual ones. [(kind, look)]; kind: out = normal views, low = low around the car, under, arch, inside"""
    P = body.P[body.F[~body.glass].ravel()]; lo, hi = np.percentile(P, .02, 0), np.percentile(P, 99.98, 0); mid = (lo+hi)/2; half = (hi-lo)/2; L = []
    W = {k: np.array(w.get("center") or w["point"], float) for k, w in wheels.items()}
    ground = np.mean([W[k][1]-wheels[k]["radius"] for k in W]) if W else lo[1]-.12; ground = min(ground, lo[1]-.03)
    box = lambda t, out: mid+[np.clip(np.cos(t)*1.6, -1, 1)*(half[0]+out), 0, np.clip(np.sin(t)*1.6, -1, 1)*(half[2]+out)]
    for h, out, n in ((1.6, 2.2, 16), (1.6, .7, 20), (1., 1.4, 20), (2.6, 1.5, 12)):          # standing, sitting, the camera behind a car
        for t in (np.arange(n)+turn)*2*np.pi/n+.05: e = box(t, out); e[1] = ground+h; L.append(("out", turned(e, mid+(e-mid)*[.45, 0, .45]-[0, .1, 0], .85)))
    for h, out, n in ((.45, .9, 24), (.12, .45, 32), (.2, 1.6, 16)):
        for t in (np.arange(n)+turn)*2*np.pi/n+.03: e = box(t, out); e[1] = ground+h; L.append(("low", turned(e, mid+(e-mid)*[.4, 0, .5]+[0, .05, 0], .95)))
    for x in (-.8, -.4, 0, .4, .8):                                                          # lying under it, looking up and to all sides
        for z in np.linspace(-.97, .97, 11)+turn*.17-(turn > 0)*.08:
            e = mid+half*[x, 0, z]; e[1] = ground+.05
            for d in ((0, 1, 1e-3), (.8, .6, 0), (-.8, .6, 0), (0, .6, .8), (0, .6, -.8)): L.append(("under", turned(e, e+d)))
    for h in (.7, 1.8):                                                                      # lifted, on its side or on its roof
        for x in (-1.6, -.6, .6, 1.6):
            for z in (-1.3, -.8, -.3, .3, .8, 1.3): e = mid+half*[x, 0, z]; e[1] = lo[1]-h; L.append(("under", turned(e, mid+(e-mid)*[.4, 0, .6], .9)))
    for h in (.2, .5, 1.):                                                                   # below the bumpers, looking up behind them
        for z in (-1.12, -.97, -.8, -.62, .62, .8, .97, 1.12):
            for x in np.array((-.85, -.5, -.17, .17, .5, .85))+(turn-.5*(turn > 0))*.2:
                e = mid+half*[x, 0, z]; e[1] = lo[1]-h; to = mid+half*[x*.95, .15, np.sign(z)*(.93 if h > .2 else .85+.1*(abs(z) < .9))]; L.append(("under", turned(e, to, .8)))
    for k, w in W.items():
        s = np.sign(w[0]); r = wheels[k]["radius"]
        for e in (w+[-s*.02, -.1, 0], w+[-s*.1, -.25, 0], w+[0, -r*.8, r*.7], w+[0, -r*.8, -r*.7]):
            for d in ((0, 1, 1e-3), (1, .2, 0), (-1, .2, 0), (0, .2, 1), (0, .2, -1)): L.append(("arch", turned(e, e+np.array(d))))
        for y, z in ((-.1, 0), (-.25, .35), (-.25, -.35), (.3, 0)): e = w+[s*.75, y, z]; L.append(("arch", turned(e, w+[0, .1, 0], .7)))
    if W:                                                                                    # heads of the people inside, and leaning to the window
        y = ground+.62*(hi[1]-ground)+.12; f = np.mean([w[2] for k, w in W.items() if k[1] == "f"]); b = np.mean([w[2] for k, w in W.items() if k[1] == "r"])
        for x in (-.36, .36):
            for t in (.47, .56, .75):
                e = np.array([mid[0]+x, y, f+(b-f)*t])
                for d in ((1, -.1, 0), (-1, -.1, 0), (0, -.1, 1), (0, -.1, -1), (0, 1, 1e-3), (0, -1, 1e-3)): L.append(("inside", turned(e, e+np.array(d))))
    return L, dict(lo=lo, hi=hi, ground=ground)


# ---------------------------------------------------------------- measuring
def cm2(z, look, size):
    """what one pixel covers at each distance, square centimetres, seen straight on"""
    return (z*2*look[2]/size)**2*1e4

class Seen:
    """per triangle and kind of view: largest area (cm2) seen from behind in one look; through = world behind, inner = car behind"""
    def __init__(self, n): self.n = n; self.a = {}; self.best = {}
    def add(self, kind, what, tri, area, view):
        if not len(tri): return
        t = np.bincount(tri, area, self.n); a = self.a.setdefault((kind, what), np.zeros(self.n)); b = self.best.setdefault((kind, what), np.full(self.n, -1)); m = t > a; a[m] = t[m]; b[m] = view
    def get(self, what, kinds=("out", "low", "under", "arch", "inside")): return np.max([self.a.get((k, what), np.zeros(self.n)) for k in kinds], 0)

def step(z): return .004+.002*z                # a side lying this close to the skin's front is the same sheet

def survey(card, body, wheels, out=(0, 0), before=None, turn=0.):
    """looks from everywhere. before: the car as converted, for gaps. Returns (Seen, looks, info, gaps per view [(pixels..)])"""
    L, info = looks(before or body, wheels, turn); m = card.mesh(body.P, body.F, body.glass.astype(int)); w = drum_mesh(card, wheels, out)
    b = card.mesh(before.P, before.F, before.glass.astype(int)) if before else None; s = Seen(len(body.F)); gaps = Seen(len(before.F)) if before else None
    for i, (kind, look) in enumerate(L):
        rim = [(w, [0], True)] if w and kind != "arch" else []
        n1, _, z1 = card.draw(look, [(m, [0], False)]+rim); n2, back, z2 = card.draw(look, [(m, [0], True)]+rim)
        hole = back & (n2 >= 0) & (n2 < s.n) & (z1-z2 > step(z2)); px = cm2(z2, look, card.size)
        r = hole & (n1 < 0); s.add(kind, "through", n2[r], px[r], i); r = hole & (n1 >= 0); s.add(kind, "inner", n2[r], px[r], i)
        if b:
            n3, _, z3 = card.draw(look, [(b, [0], True)]+rim); r = (n2 < 0) & (n3 >= 0) & (n3 < gaps.n); px = cm2(z3, look, card.size); gaps.add(kind, "gap", n3[r], px[r], i)
    for x in (m, w, b): x and card.free(x)
    return s, L, info, gaps

def under_roof_glass(body, depth=.25, cell=.01, rim=1):
    """the ceiling right below a glass roof: one-sided, so that one looks into the car from above. That is how the car is meant to look,
    not a hole, and it stays so. The rim around the opening is not part of it."""
    P, F = body.P.astype(float), body.F; y = P[F, 1]; low, high = y.min(), y.max(); t = np.flatnonzero(body.glass & (np.abs(body.normal[:, 1]) > .97) & (body.middle[:, 1] > low+.88*(high-low)))
    r = np.zeros(len(F), bool)
    if not len(t): return r
    lo = P[F[t]].reshape(-1, 3)[:, [0, 2]].min(0)-.1; size = np.ceil((P[F[t]].reshape(-1, 3)[:, [0, 2]].max(0)+.1-lo)/cell).astype(int); top = np.full(size, -np.inf)
    k = 24; w = np.array([(i, j, k-i-j) for i in range(k+1) for j in range(k+1-i)])/k                # points spread over a triangle
    for q in t:
        x = w@P[F[q]]; c = ((x[:, [0, 2]]-lo)/cell).astype(int); np.maximum.at(top, (c[:, 0], c[:, 1]), x[:, 1])
    full = np.isfinite(top); grown = lambda m: m | np.roll(m, 1, 0) | np.roll(m, -1, 0) | np.roll(m, 1, 1) | np.roll(m, -1, 1)
    for _ in range(3):                                      # close the small spaces between those points, then take the rim off
        v = np.max([np.roll(np.where(full, top, -np.inf), d, a) for d, a in ((1, 0), (-1, 0), (1, 1), (-1, 1))], 0); full2 = grown(full); top = np.where(full, top, v); full = full2
    for _ in range(3+rim): full = ~grown(~full)
    if full.sum()*cell*cell < .05: return r                  # smaller than a sunroof
    u = np.flatnonzero(~body.glass & (np.abs(body.normal[:, 1]) > .1) & (body.middle[:, 1] > high-.6)); w = w[::7]; n = np.zeros(len(u))
    for a in w:
        x = np.einsum("i,nij->nj", a, P[F[u]]); c = ((x[:, [0, 2]]-lo)/cell).astype(int); ok = (c >= 0).all(1) & (c < size).all(1); d = np.zeros(len(u), bool)
        d[ok] = full[c[ok, 0], c[ok, 1]]; d[ok] &= (top[c[ok, 0], c[ok, 1]]-x[ok, 1] > -.01) & (top[c[ok, 0], c[ok, 1]]-x[ok, 1] < depth); n += d
    r[u] = n >= 1; return r

def clusters(body, area, least=2., reach=.06):
    """seen triangles that belong together: [(cm2, triangles)], the largest first"""
    t = np.flatnonzero(area > 0)
    if not len(t): return []
    c = np.floor(body.middle[t]/reach).astype(np.int64); c -= c.min(0)-1; w = c.max(0)+3; key = (c[:, 0]*w[1]+c[:, 1])*w[2]+c[:, 2]
    k, inv = np.unique(key, return_inverse=True); label = np.arange(len(k))
    pairs = [(np.flatnonzero(k[np.minimum(np.searchsorted(k, k+d), len(k)-1)] == k+d), d) for d in ((x*w[1]+y)*w[2]+z for x in (-1, 0, 1) for y in (-1, 0, 1) for z in (-1, 0, 1)) if d > 0]
    pairs = [(i, np.searchsorted(k, k[i]+d)) for i, d in pairs]
    while True:
        old = label.copy()
        for i, j in pairs: q = np.minimum(label[i], label[j]); np.minimum.at(label, i, q); np.minimum.at(label, j, q)
        label = label[label]
        if (label == old).all(): break
    lab = label[inv]; out = []
    for x in np.unique(lab):
        u = t[lab == x]; a = np.minimum(area[u], 1e9).sum()
        if a >= least: out.append((float(a), u))
    return sorted(out, key=lambda q: -q[0])

def place(p, info):
    """in words"""
    lo, hi = info["lo"], info["hi"]; x, y, z = (np.asarray(p)-lo)/(hi-lo)
    return " ".join((("front", "front third", "middle", "rear third", "rear")[int(np.clip(z*5, 0, 4))], "low" if y < .3 else "high" if y > .7 else "half height", "left" if x < .38 else "right" if x > .62 else "centre"))


# ---------------------------------------------------------------- pictures
SKY = np.array([255, 60, 230], "u1")         # what lies behind the car: a loud pink, so that every hole can be seen
def colors(body):
    import io, zlib
    from PIL import Image
    d = body.glb.g; C = np.zeros((len(body.names)+1, 3), "f4")+120
    for i, m in enumerate(d.get("materials", [])):
        p = m.get("pbrMetallicRoughness", {}); f = np.array(p.get("baseColorFactor", [1, 1, 1, 1])[:3], float); f = 255*np.clip(f, 0, 1)**(1/2.2)
        if "baseColorTexture" in p:
            try:
                im = d["images"][d["textures"][p["baseColorTexture"]["index"]]["source"]]; v = d["bufferViews"][im["bufferView"]]; o = v.get("byteOffset", 0)
                q = Image.open(io.BytesIO(bytes(body.glb.b[o:o+v["byteLength"]]))); q.draft("RGB", (32, 32)); f = f*np.asarray(q.convert("RGB").resize((8, 8))).reshape(-1, 3).mean(0)/255
            except Exception: pass
        C[i] = f*.8+34 if "carpaint" not in body.names[i] else (150, 175, 215)
        if body.names[i].startswith(BACK): C[i] = (26, 27, 30)
    return C[body.M]

_pic = {}
def picture(card, body, C, look, wheels, size=900, mark=None, both=False, cache=None, drum=True):
    """as the game draws it (one side), pink = one sees through the car"""
    old = card.size; card.resize(size)
    cache = _pic if cache is None else cache
    if cache.get("of") is not body: cache.clear(); cache.update(of=body, m=card.mesh(body.P, body.F, body.glass.astype(int)), w=drum_mesh(card, wheels))
    n, back, z = card.draw(look, [(cache["m"], [0], both)]+([(cache["w"], [0], True)] if cache["w"] and drum else [])); e, R, h = look; k = (np.arange(size)+.5)/size*2-1
    X, Y = np.meshgrid(k*h, k*h); d = np.stack([X, Y, -np.ones_like(X)], -1)@R; d /= np.linalg.norm(d, axis=-1)[..., None]
    C2 = np.r_[C, np.full((512, 3), (60, 95, 60), "f4"), [SKY]]; N2 = np.r_[body.normal, np.zeros((513, 3))]; q = np.where(n < 0, len(C2)-1, n)
    lum = .5+.5*np.abs((N2[q]*d).sum(-1)); lum[n >= len(C)] = .8; lum[n < 0] = 1; im = C2[q]*lum[..., None]
    if mark is not None: im[mark[np.where((n >= 0) & (n < len(C)), n, 0)] & (n >= 0) & (n < len(C))] = (255, 210, 0)
    card.resize(old); return im.clip(0, 255).astype("u1")[::-1]

def sheet(tiles, path, cols=4, w=460):
    from PIL import Image, ImageDraw
    rows = -(-len(tiles)//cols); im = Image.new("RGB", (cols*(w+6), rows*(w+26)), "white"); D = ImageDraw.Draw(im)
    for i, (t, a) in enumerate(tiles):
        x, y = i % cols*(w+6), i//cols*(w+26); im.paste(Image.fromarray(a).resize((w, w), Image.LANCZOS), (x, y+20)); D.text((x+3, y+3), t[:78], fill="black", font_size=13)
    im.save(path)

def zoomed(look, p, half):
    """the same eye, turned to point p, `half` metres around it"""
    e = look[0]; return turned(e, np.asarray(p, float), float(np.clip(half/max(np.linalg.norm(np.asarray(p)-e), .05), .12, 1.)))


def of_car(car):
    c = ROOT/"cars"/car; s = json.loads((c/"settings.json").read_text(encoding="utf-8")) if (c/"settings.json").is_file() else {}
    f = next((c/n for n in ("body.vehicle", "import.vehicle") if (c/n).is_file()), None); v = json.loads(f.read_text(encoding="utf-8-sig"))["config"] if f else {}
    o = v.get("axle_out", (0, 0)); return s, v.get("wheel_measurements", {}), (o, o) if isinstance(o, (int, float)) else o


def viewed(s, area, what, kinds):
    v = np.full(s.n, -1)
    for k in kinds:
        if (k, what) in s.a: a = s.a[k, what]; m = (a == area) & (a > 0); v[m] = s.best[k, what][m]
    return v

ALL = ("low", "out", "under", "arch", "inside")
SEEN_ON_PURPOSE = ("left out", "roof glass", "window design")
LISTS = (("through", ALL, 3.), ("inner", ("low", "under", "arch"), 10.), ("gap", ALL, 3.))

def report(s, body, L, info, gaps=None, before=None):
    """[{what, cm2, place, from, parts, eye...}], the largest first"""
    from collections import Counter
    out = []; low = [x.lower() for x in body.names]; film = np.array([p.lower().startswith("window") for p in body.parts]+[False])[body.N] & np.array([x.startswith(("carpaint livery", "carpaint zone", "vehicle_mesh livery")) for x in low]+[False])[body.M]
    kept = {"roof glass": under_roof_glass(body), "window design": film | np.array(["hud" in x for x in low]+[False])[body.M]}
    for what, kinds, least in LISTS:
        src, b = (gaps, before) if what == "gap" else (s, body)
        if src is None: continue
        area = src.get(what, kinds); view = viewed(src, area, what, kinds)
        for a, u in clusters(b, area, least):
            r, v = Counter(), Counter()
            for i in u: r[b.parts[b.N[i]], b.names[b.M[i]] if b.M[i] >= 0 else ""] += float(area[i]); v[int(view[i])] += float(area[i])
            # one opening is seen once at a time: its size is what the best single look shows
            k, best = v.most_common(1)[0]; w = u[view[u] == k]; p = np.average(b.middle[w], 0, area[w])
            if best < least: continue
            left = what == "gap" and not np.isin(b.M[w], np.unique(body.M)).any()     # the whole material was left out: on purpose (light drawings, decals, plates)
            why = [k for k, m in kept.items() if what != "gap" and area[w][m[w]].sum() > .5*area[w].sum()]
            out.append(dict(what="left out" if left else why[0] if why else what, cm2=round(best, 1), all_cm2=round(a, 1), triangles=len(u), place=place(p, info), at=[round(float(x), 2) for x in p], seen_from=L[k][0], view=k, parts=[(*q, round(x, 1)) for q, x in r.most_common(3)]))
    return sorted(out, key=lambda q: (q["what"] in SEEN_ON_PURPOSE, -q["cm2"]))

def tile(card, body, C, L, hole, wheels, cache):
    look = L[hole["view"]][1]; return picture(card, body, C, zoomed(look, hole["at"], max(.18, min(.6, (hole["cm2"]/1e4)**.5*2.2))), wheels, 700, cache=cache, drum=hole["seen_from"] != "arch")

def hidden(card, b, a, wheels, axle, L):
    """what the normal and low looks show less of since closeholes.py: {material now behind a dark side: cm2 in its best look}"""
    m, k, w = card.mesh(b.P, b.F, b.glass.astype(int)), card.mesh(a.P, a.F, a.glass.astype(int)), drum_mesh(card, wheels, axle); new = np.array([x.startswith(BACK) for x in a.names]+[False])[a.M]; r = {}; rim = [(w, [0], True)] if w else []; moved = 0; skin = 0.
    for kind, look in L:
        if kind not in ("out", "low"): continue
        n1, _, z1 = card.draw(look, [(m, [0], False)]+rim); n2, _, z2 = card.draw(look, [(k, [0], False)]+rim); on = (n2 >= 0) & (n2 < len(a.F)); on[on] = new[n2[on]]; px = cm2(z1, look, card.size); q = on & (n1 >= 0) & (n1 < len(b.F))
        moved = max(moved, int(((z1 != z2) & ~on & (np.abs(z1-z2) > 1e-4)).sum()))
        skin = max(skin, float(px[q & (z1-z2 < step(z2))].sum())); c = np.bincount(b.M[n1[q]], px[q], len(b.names)+1)
        for i in np.flatnonzero(c > 1): r[b.names[i] if i < len(b.names) else ""] = max(r.get(b.names[i] if i < len(b.names) else "", 0), float(c[i]))
    for x in (m, k, w): x and card.free(x)
    return dict(sorted(r.items(), key=lambda q: -q[1])), moved, skin

def in_wheel(p, wheels):
    """inside a wheel: the hub that was cut out there is behind the rim of the game"""
    return any(np.hypot(p[1]-w["center"][1], p[2]-w["center"][2]) < .7*w["radius"] and abs(p[0]-w["center"][0]) < .6*w["width"] for w in wheels.values())

def total(holes, what): return len([h for h in holes if h["what"] == what]), round(sum(h["cm2"] for h in holes if h["what"] == what))

def check(car, path=None, out=None, quick=False, card=None, other=None, show=12, say=print):
    """numbers and pictures of one car. other: a second file (after closeholes) shown next to the first"""
    c = ROOT/"cars"/car; s, wheels, axle = of_car(car); out = Path(out or ROOT/"tools/scratch-holes"); out.mkdir(exist_ok=True); card = card or Card()
    old = Body(c/"vehicle.glb", s.get("exclude", ())); r = {}
    for k, f in (("before", path or c/"body.glb"), ("after", other)):
        if not f: continue
        b = Body(f); q, L, info, gaps = survey(card, b, wheels, axle, old); h = [x for x in report(q, b, L, info, gaps, old) if not (x["what"] == "gap" and in_wheel(x["at"], wheels))]; r[k] = (b, h, L)
        say(f"{car} {k}: {len(b.F)} triangles; "+", ".join("%s %d (%d cm2)" % (w, *total(h, w)) for w in ("through", "inner", "gap", *SEEN_ON_PURPOSE)))
        for x in [y for y in h if y["what"] not in SEEN_ON_PURPOSE][:4]: say(f"   {x['what']} {x['cm2']} cm2, {x['place']}, seen from {x['seen_from']}: "+"; ".join(f"{p} / {m[:40]}" for p, m, _ in x["parts"][:2]))
    (out/f"holes-{car}.json").write_text(json.dumps({k: v[1] for k, v in r.items()}, indent=1), encoding="utf-8")
    if other:
        now, moved, skin = hidden(card, r["before"][0], r["after"][0], wheels, axle, r["before"][2]); keep = {k: round(v, 1) for k, v in now.items() if "carpaint" in k or "emissive" in k or "badge" in k.lower()}
        say(f"   normal looks: other pixels changed {moved}; dark sides lying on a visible side {skin:.1f} cm2; now behind a dark side (cm2 in the worst look): "+"; ".join(f"{k[:36]} {v:.0f}" for k, v in list(now.items())[:4])+" | paint, lamps, badges: "+("; ".join(f"{k[:44]} {v}" for k, v in list(keep.items())[:4]) or "none"))
    if quick: return r
    b, h, L = r["before"]; T = []; caches = [{}, {}]; chosen = sorted([x for x in h[:show//2] if x["what"] not in SEEN_ON_PURPOSE]+[x for x in h[show//2:] if x["what"] in ("through", "gap")][:show-show//2], key=lambda q: -q["cm2"])
    if other: chosen += [x for x in r["after"][1] if x["what"] in ("through", "gap")][:4]
    C = colors(b); C2 = colors(r["after"][0]) if other else None
    for x in chosen:
        t = f"{x['what']} {x['cm2']} cm2 {x['place']} ({x['seen_from']})"; T.append(("before: "+t, tile(card, b, C, L, x, wheels, caches[0])))
        if other: T.append(("after", tile(card, r["after"][0], C2, L, x, wheels, caches[1])))
    if T: sheet(T, out/f"holes-{car}.png", 8, 330); say(f"   pictures: {out/f'holes-{car}.png'}")
    for q in caches: [card.free(q[k]) for k in ("m", "w") if q.get(k)]
    return r

if __name__ == "__main__":
    a = sys.argv[1:]; opt = {}
    for k in ("--body", "--out", "--after"):
        if k in a: i = a.index(k); opt[k] = a[i+1]; del a[i:i+2]
    quick = "--quick" in a; cars = [x for x in a if x != "--quick"]; assert cars, __doc__; card = Card()
    for x in cars: check(x, opt.get("--body"), opt.get("--out"), quick, card, opt.get("--after", "").replace("{car}", x) or None)
