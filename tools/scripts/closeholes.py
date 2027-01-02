"""closeholes.py <car>... : closes the see-through places of cars/<car>/body.glb. Run it after bodyonly.py, livery.py, hoodpaint.py and
lampfix.py, before the launcher's liveries and before building. The second run does nothing (mark in the file).
  --body <file> [--to <file>]   another file instead (one car); --again = also when the mark is there
  --panels <car folder>  after moving_parts.py: doors, hood and trunk as they were found there (also parts with odd names), see panels()
  --bays <car folder>... [look]  after that: the engine room and the trunk, seen with the lid open, see bays(); look = only measure
From Python: run(car, say) or close(source, target, wheels, axle_out, exclude) -> numbers.
The game draws only the front side of a triangle. Wherever holes.py sees the back of a surface with the world behind it (or, from below,
other parts of the car behind it), that surface gets a dark inner side: the same triangles turned over, as a new piece of the
same part with a material of its own. They lie exactly on the skin: the game never draws both of a pair, so nothing flickers (the
Trackhawk's hood scoops have such pairs from their author and are clean in the game), and the builder's thinning, which moves points
of one place together, keeps them closed at every distance. Pushed in by .3 or 1 mm, holes came back in the medium
version. Doors, hood and trunk are also looked at alone, opened, from all sides.
Nothing that is there is changed: no point, no color, no material number (the new material is the last one)."""
import ctypes, io, os, re, sys
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
sys.path[:0] = [str(Path(__file__).resolve().parent)]
import holes as H
sys.path.append(str(H.ROOT/"src/vehicle-forge/compiler"))
import fastmesh as Q
from OpenGL import GL as g

TURNS, RINGS = (0., .5, .25), 1
THIN, SMALL = 1e-4, 1e-9                     # the builder refuses hair-thin triangles

def lamp(name):
    """outside lamps, logos and drawings; not the lights of the dashboard"""
    n = name.lower(); return "emissive" in n and "dash" not in n and "interior" not in n or n.startswith(("carpaint zone ", "carpaint livery", "vehicle_mesh livery ")) or bool(re.match("vehicle_mesh .*(badge|logo|emblem)", n))

def dark_material(glb):
    from PIL import Image
    a = np.random.default_rng(1).integers(10, 13, (64, 64, 1)).astype("u1").repeat(3, 2); o = io.BytesIO(); Image.fromarray(a).save(o, "PNG")
    glb.g["materials"].append(dict(name=H.BACK, pbrMetallicRoughness=dict(baseColorTexture=dict(index=glb.add_picture(o.getvalue())), metallicFactor=0., roughnessFactor=.6)))
    return len(glb.g["materials"])-1

def weld(P, size=1e-4):
    return np.unique(np.round(P/size).astype(np.int64), axis=0, return_inverse=True)[1].ravel()

def neighbours(body, at, chosen, allowed):
    """also the triangles touching a chosen one, in the same part"""
    near = np.zeros(int(at.max())+1, bool); near[at[chosen]] = True; return chosen | (near[at].any(1) & allowed)

def between(at, chosen, allowed, rounds=4):
    """also small triangles too narrow to be met by a pixel: those with at least two chosen ones along their edges"""
    n = int(at.max())+1; a, b = np.minimum(at, np.roll(at, -1, 1)), np.maximum(at, np.roll(at, -1, 1)); edge = np.unique(a.astype(np.int64)*n+b, return_inverse=True)[1].reshape(-1, 3)
    for _ in range(rounds):
        hot = np.zeros(int(edge.max())+1, bool); hot[edge[chosen]] = True; chosen = chosen | ((hot[edge].sum(1) >= 2) & allowed)
    return chosen

def surfaces(at, chosen):
    """number of the connected surface of each chosen triangle, -1 for the others"""
    t = at[chosen]; lab = np.arange(int(at.max())+1)
    while len(t):
        m = lab[t].min(1); new = lab.copy(); np.minimum.at(new, t.ravel(), np.repeat(m, 3)); new = new[new]
        if (new == lab).all(): break
        lab = new
    r = np.full(len(at), -1); r[chosen] = np.unique(lab[t[:, 0]], return_inverse=True)[1] if len(t) else -1; return r

class Card(H.Card):
    """Many looks one after the other: the graphics card draws the next ones while the last are still being read and counted (fastmesh.rs, on
    several threads). What is counted is the largest value over all looks, so their order does not matter."""
    AHEAD = 6
    def __init__(self, *a):
        super().__init__(*a); self.free_buffers, self.orders = [], {}; self.pool = ThreadPoolExecutor(max(2, min(8, Q.THREADS)))
    def free(self, m): self.orders.clear(); super().free(m)
    def shoot(self, look, items):
        """as draw(), but the pictures stay on the card for now"""
        eye, R, half = look; k = 1/half; A, B = (H.FAR+H.NEAR)/(H.NEAR-H.FAR), 2*H.FAR*H.NEAR/(H.NEAR-H.FAR)
        V = np.eye(4); V[:3, :3] = R; V[:3, 3] = -R@eye; C = np.array([[k, 0, 0, 0], [0, k, 0, 0], [0, 0, A, B], [0, 0, -1, 0]])@V
        g.glUniformMatrix4fv(self.at["M"], 1, True, C.astype("f4")); g.glUniform4fv(self.at["Z"], 1, (-V[2]).astype("f4"))
        g.glClearBufferuiv(g.GL_COLOR, 0, np.zeros(4, "u4")); g.glClearBufferfv(g.GL_COLOR, 1, np.full(4, H.FAR, "f4")); g.glClearBufferfv(g.GL_DEPTH, 0, np.ones(1, "f4")); base = 0
        for m, groups, both in items:
            (g.glDisable if both else g.glEnable)(g.GL_CULL_FACE); g.glBindVertexArray(m["vao"])
            for x in groups:
                if x in m["cut"]: a, b = m["cut"][x]; g.glUniform1i(self.at["first"], base+a); g.glDrawElements(g.GL_TRIANGLES, 3*(b-a), g.GL_UNSIGNED_INT, ctypes.c_void_p(12*a))
            base += len(m["order"])
        n = self.size; size = 4*n*n; buf = self.free_buffers.pop() if self.free_buffers else None
        if buf is None: buf = int(g.glGenBuffers(1)); g.glBindBuffer(g.GL_PIXEL_PACK_BUFFER, buf); g.glBufferData(g.GL_PIXEL_PACK_BUFFER, 2*size, None, g.GL_STREAM_READ)
        else: g.glBindBuffer(g.GL_PIXEL_PACK_BUFFER, buf)
        g.glReadBuffer(g.GL_COLOR_ATTACHMENT0); g.glReadPixels(0, 0, n, n, g.GL_RED_INTEGER, g.GL_UNSIGNED_INT, ctypes.c_void_p(0)); g.glReadBuffer(g.GL_COLOR_ATTACHMENT1); g.glReadPixels(0, 0, n, n, g.GL_RED, g.GL_FLOAT, ctypes.c_void_p(size))
        g.glBindBuffer(g.GL_PIXEL_PACK_BUFFER, 0); key = tuple(m["vao"] for m, _, _ in items)
        if key not in self.orders: self.orders[key] = np.concatenate([m["order"]+s for (m, _, _), s in zip(items, np.cumsum([0]+[len(m["order"]) for m, _, _ in items]))]).astype("<i8")
        return buf, self.orders[key]
    def fetch(self, shot):
        buf, order = shot; n = self.size*self.size; g.glBindBuffer(g.GL_PIXEL_PACK_BUFFER, buf); at = g.glMapBuffer(g.GL_PIXEL_PACK_BUFFER, g.GL_READ_ONLY); both = np.empty(2*n, "<u4")
        ctypes.memmove(both.ctypes.data, at if isinstance(at, int) else ctypes.cast(at, ctypes.c_void_p).value, both.nbytes); g.glUnmapBuffer(g.GL_PIXEL_PACK_BUFFER); g.glBindBuffer(g.GL_PIXEL_PACK_BUFFER, 0)
        self.free_buffers.append(buf); return both[:n], both[n:].view("<f4"), order
    def each(self, looks, items, count):
        """count(look number, pictures) for every look; items: what to draw for each picture of a look, or a function of the look number"""
        wait, jobs = deque(), deque()
        def take(): i, shots = wait.popleft(); jobs.append(self.pool.submit(count, i, [self.fetch(s) for s in shots])); len(jobs) > 24 and jobs.popleft().result()
        for i, look in enumerate(looks):
            wait.append((i, [self.shoot(look, x) for x in items])); len(wait) > self.AHEAD and take()
        while wait: take()
        while jobs: jobs.popleft().result()

def ready(card, *looks_):
    """can the quick way be taken? Else the loops below do the same with holes.Card alone"""
    return Q.LIB is not None and isinstance(card, Card)
def lens(card, look, n): return Q.Look(n, card.size**2, look[2], card.size)
def flags(a): return np.ascontiguousarray(a, "u1")
def behind(card, looks_, m, groups, area, far=np.inf, inside=None):
    """largest area (cm2) of each triangle seen from behind in one look, where nothing is behind it (or only something `far` away)"""
    n = len(area); mask = None if inside is None else flags(inside)
    def count(i, s): Q.LIB.fm_behind(lens(card, looks_[i], n), Q.shot(s[0]), Q.shot(s[1]), far, None if mask is None else mask.ctypes.data, area)
    card.each(looks_, [[(m, groups, False)], [(m, groups, True)]], count)
def covers(card, looks_, m, cover, reach, special=None, light=None, skin=None, part=None, film=None):
    """what the new sides (group 0) would hide of today's (0 and 1), lie on, or darken as a film on a window (3)"""
    n = len(cover); special, light, part = (None if x is None else k(x) for x, k in ((special, flags), (light, flags), (part, lambda x: np.ascontiguousarray(x, "<i8")))); at = lambda a: None if a is None else a.ctypes.data; dark = None if film is None else np.zeros(n, "u1")
    def count(i, s): Q.LIB.fm_cover(lens(card, looks_[i], n), Q.shot(s[0]), Q.shot(s[1]), reach, at(special), cover, at(light), at(skin), Q.shot(s[2]) if film is not None else None, at(part), 0 if part is None else int(part.max())+1, at(dark))
    card.each(looks_, [[(m, [0, 1], False)], [(m, [0], True)], *([[(m, [3], True)]] if film is not None else [])], count)
    if film is not None: film |= dark > 0
def survey(card, body, wheels, out, turn):
    """holes.survey without its gaps"""
    if not ready(card): s, L, info, _ = H.survey(card, body, wheels, out, turn=turn); return s, L
    L, _ = H.looks(body, wheels, turn); m = card.mesh(body.P, body.F, body.glass.astype(int)); w = H.drum_mesh(card, wheels, out); s = H.Seen(len(body.F))
    for arch in (False, True):
        some = [(k, x) for k, x in L if (k == "arch") == arch]; rim = [(w, [0], True)] if w and not arch else []
        for k in {k for k, _ in some}:
            for what in ("through", "inner"): s.a[k, what] = np.zeros(s.n)
        def count(i, x): k, look = some[i]; Q.LIB.fm_survey(lens(card, look, s.n), Q.shot(x[0]), Q.shot(x[1]), s.a[k, "through"], s.a[k, "inner"])
        card.each([x for _, x in some], [[(m, [0], False)]+rim, [(m, [0], True)]+rim], count)
    for x in (m, w): x and card.free(x)
    return s, L

def panel_looks(P):
    lo, hi = P.min(0), P.max(0); mid, r = (lo+hi)/2, max(np.linalg.norm(hi-lo)/2, .2); L = []
    for up, n in ((-.9, 5), (-.2, 10), (.45, 8), (1.2, 4)):
        for t in np.arange(n)*2*np.pi/n+.2: L.append(H.turned(mid+2.2*r*np.array([np.cos(up)*np.cos(t), np.sin(up), np.cos(up)*np.sin(t)]), mid, .55))
    return L

def alone(card, body):
    """opened doors, hood and trunk: each panel for itself, and the car without them. Area seen from behind per triangle"""
    n = len(body.F); area = np.zeros(n); names = sorted({body.N[i] for i in np.flatnonzero(body.hinged)})
    if not names: return area
    group = np.where(body.glass, -1, 0)
    for k, p in enumerate(names): group[(body.N == p) & ~body.glass] = k+1
    m = card.mesh(body.P, body.F, group)
    if ready(card):
        for k in range(1, len(names)+1):
            mine = body.F[group == k]
            if len(mine): behind(card, panel_looks(body.P[mine].reshape(-1, 3)), m, [k], area)
        behind(card, [L for kind, L in H.looks(body, {})[0] if kind in ("out", "low")], m, [0], area); card.free(m); return area
    def look(L, groups):
        n1, _, z1 = card.draw(L, [(m, groups, False)]); n2, back, z2 = card.draw(L, [(m, groups, True)]); r = back & (n2 >= 0) & (n1 < 0)
        np.maximum(area, np.bincount(n2[r], H.cm2(z2, L, card.size)[r], n), out=area)
    for k, p in enumerate(names):
        mine = body.F[group == k+1]
        if len(mine): [look(L, [k+1]) for L in panel_looks(body.P[mine].reshape(-1, 3))]
    [look(L, [0]) for kind, L in H.looks(body, {})[0] if kind in ("out", "low")]
    card.free(m); return area

def close(source, target, wheels, out=(0, 0), exclude=(), card=None, again=False, say=lambda text: None):
    body = H.Body(source, exclude); glb = body.glb; extras = glb.g["asset"].setdefault("extras", {})
    if extras.get("closeholes") and not again: say("already done"); return None
    if extras.get("liveries"): say("note: this file already has launcher liveries; run this before them next time")
    card = card or Card(); n = len(body.F)
    special = np.array([lamp(x) for x in body.names]+[False])[body.M]                  # lamps, logos, drawings
    badge = np.array([bool(re.search("badge|logo|emblem", p.lower())) for p in body.parts]+[False])[body.N]; special |= badge
    light = special | (H.colors(body).max(1) > 85)      # paint, logos, light seats and trims: a dark side lying on these would be seen to flicker (dark on dark is not)
    y = body.middle[:, 1]; a, b = body.P[body.F.ravel(), 1].min(), body.P[body.F.ravel(), 1].max()
    paint = np.array([x.startswith("carpaint") for x in body.names]+[False])[body.M] & (y < a+.45*(b-a))       # bumpers and sills
    e = [np.linalg.norm(body.P[body.F[:, i]].astype(float)-body.P[body.F[:, j]], axis=1) for i, j in ((0, 1), (1, 2), (2, 0))]
    fine = ~body.glass & (2*body.area > np.max(e, 0)*THIN) & (2*body.area > SMALL)
    at = weld(body.P); at = at*(body.N.max()+1); T = at[body.F]+body.N[:, None]; T = np.unique(T, return_inverse=True)[1].reshape(-1, 3)
    window = np.array([bool(re.match("window|windscreen|windshield", p.lower())) for p in body.parts]+[False])[body.N]
    chosen = np.zeros(n, bool); shut = window | badge | H.under_roof_glass(body);        # drawings and films on the windows stay one-sided
    show = np.array(["dash_emissive" in x.lower() or "hud" in x.lower() for x in body.names]+[False])[body.M]; k = surfaces(T, show)
    shut |= show & (np.bincount(k+1)[k+1] <= 12)            # loose cards of displays (head-up display): nothing but a picture in the air
    hole = alone(card, body); F0, G0 = body.F, body.glass; hides = np.zeros(n); below = np.zeros(n)
    for step, turn in enumerate(TURNS):                     # each time from other places, with what was closed so far
        body.F = np.r_[F0, F0[chosen][:, ::-1]]; body.glass = np.r_[G0, G0[chosen]]
        s, L = survey(card, body, wheels, out, turn); body.F, body.glass = F0, G0
        through = s.get("through")[:n]; hole = np.maximum(hole, through); hides = np.maximum(hides, s.get("inner", ("out", "low"))[:n]); below = np.maximum(below, s.get("inner", ("under", "arch"))[:n]); inner = s.get("inner", ("low", "under", "arch"))[:n]
        new = fine & ~shut & ~chosen & ((hole > .05) | ((inner > .3) & ~special))
        any_ = fine & ~special & ~shut & ((hole > 0) | (s.get("inner")[:n] > 0))              # the rest of a surface that is closed in part: no splinters
        now = chosen | new
        while True:
            more = neighbours(body, T, now, any_)
            if more.sum() == now.sum(): break
            now = more
        if step == len(TURNS)-1:                            # low painted panels: a bit more around it, other eyes see further behind the edge
            for _ in range(RINGS): now = neighbours(body, T, now, fine & ~special & ~shut & paint)
        rare = now & (hole > 1.5) & (hole > 5e4*body.area)               # very fine meshes: a pixel meets only some of the triangles, so take those around them too
        for _ in range(4): rare = neighbours(body, T, rare, fine & ~special & ~shut & (body.area < 6e-5))
        now = between(T, now | rare, fine & ~special & ~shut)
        # a dark side must never cover a lamp or a logo that shows today
        m = card.mesh(body.P, body.F, np.where(body.glass, 3, np.where(now, 0, 1))); cover = np.zeros(n); film = np.zeros(n, bool); skin = np.zeros(n)
        quick = ready(card)
        if quick: covers(card, [k for kind, k in L if kind in ("out", "low")], m, cover, .3, special, light, skin, body.N, film)
        for kind, k in () if quick else L:
            n1, _, z1 = card.draw(k, [(m, [0, 1], False)]); n2, back, z2 = card.draw(k, [(m, [0], True)])
            r = back & (n2 >= 0) & (n1 >= 0) & (z2 < z1+3e-4) & (z1-z2 < H.step(z2)); px = H.cm2(z2, k, card.size)[r]
            np.maximum(skin, np.bincount(n2[r], px*(4*(light[n1[r]] & (kind in ("out", "low")))), n), out=skin)
            if kind not in ("out", "low"): continue
            r = back & (n2 >= 0) & (n1 >= 0) & (z2 < z1-H.step(z2)) & (z1-z2 < .3); r[r] = special[n1[r]]
            np.maximum(cover, np.bincount(n2[r], H.cm2(z2, k, card.size)[r], n), out=cover)
            # an inner sheet lying all over a window must not make it black from outside
            n3, _, z3 = card.draw(k, [(m, [3], True)]); r = back & (n2 >= 0) & (n3 >= 0) & (np.abs(z2-z3) < .012)
            for x in np.unique(body.N[n3[r]]):
                w = n3 >= 0; w[w] = body.N[n3[w]] == x; q = r & w
                if w.sum() > 400 and q.sum() > .4*w.sum(): film[n2[q]] = True
        card.free(m); shut |= film & now
        shut |= now & (skin > .02) & (skin > np.max([hole, hides, below], 0))      # lies on a side one sees today (sheets that have both sides already): turned over it would flicker there
        # decided for a whole surface, never for single triangles: does it cover lamps, or does it only hide what one sees today from outside
        # (a radiator behind the intake) without closing any hole?
        k = surfaces(T, now); on = k >= 0; total = lambda v: np.bincount(k[on], v[on], k.max()+1) if on.any() else np.zeros(1); A, B, U, V = total(hole), total(hides), total(below), total(cover)
        lit = (V > .3) & (V > .25*A); idle = (B > 20) & (A < .1*B) & (U < B); shut[on] |= (lit | idle)[k[on]]
        shut |= now & (cover > 1) & (cover > hole); now &= ~shut
        say(f"round {step+1}: {now.sum()-chosen.sum()} triangles seen from behind; left open: {lit.sum()} surfaces with a lamp or logo behind, {idle.sum()} that close no hole"); chosen = now
    added = write(body, chosen); extras["closeholes"] = 1; glb.save(target)
    return dict(triangles=n, added=int(added))

def opening(c):
    """{role: names of its parts} of everything that opens, the rear doors and the sunroof (moving_parts.py: "extra") too"""
    return {**{r: {x["node"] for x in rows} for r, rows in c.get("panels", {}).items()}, **{r: set(x["nodes"]) for r, x in c.get("moving_parts", {}).get("extra", {}).items()}}

def panels(folder, say=print, card=None, only=()):
    """After moving_parts.py: the inner side of every door, hood and trunk lid it found, whatever the parts are called. alone() above knows them
    only by the usual names. A surface seen from behind over a third of its area is closed as a whole, so no torn edges stay."""
    import json
    f = Path(folder)/"body.glb"; c = json.loads((Path(folder)/"body.vehicle").read_text(encoding="utf-8-sig"))["config"]; body = H.Body(f); n = len(body.F)
    role = np.zeros(n, int); opens = {**opening(c), **{r: set(x) for r, x in c.get("moving_parts", {}).get("loose", {}).items()}}; names = [r for r in opens if not only or r in only]      # bumpers too: one that fell off is seen from behind
    for k, r in enumerate(names): role[np.isin(body.N, [i for i, p in enumerate(body.parts) if p in opens[r]])] = k+1
    if not role.any(): return 0
    special = np.array([lamp(x) or "emissive" in x.lower() for x in body.names]+[False])[body.M] | np.array([bool(re.search("badge|logo|emblem|^window|^windscreen|^windshield", p.lower())) for p in body.parts]+[False])[body.N]
    e = np.max([np.linalg.norm(body.P[body.F[:, i]].astype(float)-body.P[body.F[:, j]], axis=1) for i, j in ((0, 1), (1, 2), (2, 0))], 0)
    fine = ~body.glass & ~special & (2*body.area > e*THIN) & (2*body.area > SMALL) & (role > 0)
    at = weld(body.P); T = np.unique(at*(body.N.max()+1)+0, return_inverse=True)[1][body.F]; key = np.sort(at[body.F], 1).astype(np.int64); m = int(at.max())+1; key = (key[:, 0]*m+key[:, 1])*m+key[:, 2]
    twin = np.isin(key, key[np.array([x == H.BACK for x in body.names]+[False])[body.M]]); fine &= ~twin          # has its inner side already
    card = card or Card(); mesh = card.mesh(body.P, body.F, np.where(body.glass, -1, role)); area = np.zeros(n)
    for k in range(1, len(names)+1):
        mine = body.F[(role == k) & ~body.glass]
        if ready(card):
            if len(mine): behind(card, panel_looks(body.P[mine].reshape(-1, 3)), mesh, [k], area)
            continue
        for L in panel_looks(body.P[mine].reshape(-1, 3)) if len(mine) else ():
            n1, _, z1 = card.draw(L, [(mesh, [k], False)]); n2, back, z2 = card.draw(L, [(mesh, [k], True)]); r = back & (n2 >= 0) & (n1 < 0); np.maximum(area, np.bincount(n2[r], H.cm2(z2, L, card.size)[r], n), out=area)
    card.free(mesh); T = T*(len(body.parts)+1)+body.N[:, None]; T = np.unique(T, return_inverse=True)[1].reshape(-1, 3); chosen = fine & (area > .3)
    k = surfaces(T, fine); on = k >= 0
    if on.any():
        seen, size = np.bincount(k[on], area[on]), np.bincount(k[on], body.area[on]*1e4); whole = (seen > 40) & (seen > .33*size); chosen[on] |= whole[k[on]]
    if on.any():                                            # a fine grille of a bumper is dark from behind anyway: not twice the triangles
        many = np.bincount(k[on]); k2 = np.where(on, k, 0); chosen &= ~(on & (many[k2] > 400) & (np.bincount(k[on], body.area[on]*1e4)[k2]/np.maximum(many[k2], 1) < .5) & np.isin(role, [i+1 for i, r in enumerate(names) if r.startswith("bumper_")]) & ~np.array([x.startswith("carpaint") for x in body.names]+[False])[body.M])
    if area[chosen].sum() < 25: say("    doors, hood, trunk and bumpers: closed on the inside already"); return 0
    chosen = between(T, chosen, fine); added = write(body, chosen); body.glb.save(f)
    say("    inner sides of "+", ".join(f"{r} {np.sum(chosen & (role == k+1))}" for k, r in enumerate(names) if (chosen & (role == k+1)).any())+f" (triangles, {area[chosen].sum():.0f} cm2 were open)"); return int(added)

def bays(folder, say=print, card=None, look=False):
    """After panels(): the engine room and the trunk, looked into with the lid open. Liners with holes through which one sees the ground get
    their inner side. Only what lies under the lid; a surface is closed as a whole when a fifth of it is seen from behind.
    Then the trunk's real gaps get dark panels behind them, see tub(), and its thin slits dark strips, see skirt()."""
    import json
    f = Path(folder)/"body.glb"; c = json.loads((Path(folder)/"body.vehicle").read_text(encoding="utf-8-sig"))["config"]; body = H.Body(f); n = len(body.F)
    called = unique_names(body); part = lambda names: np.isin(body.N, [i for i, p in enumerate(called) if p in names]); opens = opening(c); extra = c.get("moving_parts", {}).get("extra", {}); lid = {r: part(opens.get(r, ())) for r in ("hood", "trunk", *extra)}; gone = np.zeros(n, bool)
    for r in opens: gone |= part(opens[r])
    special = np.array([lamp(x) or "emissive" in x.lower() for x in body.names]+[False])[body.M]
    e = np.max([np.linalg.norm(body.P[body.F[:, i]].astype(float)-body.P[body.F[:, j]], axis=1) for i, j in ((0, 1), (1, 2), (2, 0))], 0)
    at = weld(body.P); key = np.sort(at[body.F], 1).astype(np.int64); m = int(at.max())+1; key = (key[:, 0]*m+key[:, 1])*m+key[:, 2]
    twin = np.isin(key, key[np.array([x == H.BACK for x in body.names]+[False])[body.M]]); fine = ~body.glass & ~special & ~gone & ~twin & (2*body.area > e*THIN) & (2*body.area > SMALL)
    T = np.unique(at, return_inverse=True)[1][body.F]*(len(body.parts)+1)+body.N[:, None]; T = np.unique(T, return_inverse=True)[1].reshape(-1, 3)
    card = card or Card(); mesh = card.mesh(body.P, body.F, np.where(body.glass | gone, -1, 0)); chosen = np.zeros(n, bool); told = {}
    for r, mine in lid.items():
        if r == "sunroof" and mine.any(): solid = mine          # it is glass
        elif not (mine & ~body.glass).any(): continue
        else: solid = mine & ~body.glass
        Q = body.P[body.F[solid]].reshape(-1, 3); lo, hi = np.percentile(Q, 1, 0), np.percentile(Q, 99, 0); mid = (lo+hi)/2; mid[1] = hi[1]-.25; area = np.zeros(n)
        far = .8 if r == "trunk" else .05; inside = ((body.middle > lo-[.35, 1., far]) & (body.middle < hi+[.35, .05, far])).all(1)     # .35: the side walls next to the lid too, .8: up to the back seat (Challenger)
        side = 0
        if "door" in r:                                     # looked into from beside the car: the cabin up to its middle, the seats and the frame of the door
            side = np.sign((lo+hi)[0]); mid = np.array([side*(np.abs(Q[:, 0]).max()-.25), lo[1]+.45*(hi-lo)[1], (lo+hi)[2]/2]); a, b = lo-[.05, .1, .45], hi+[.05, .1, .45]
            if side < 0: b[0] = .3
            else: a[0] = -.3
            inside = ((body.middle > a) & (body.middle < b)).all(1)
        elif r == "sunroof": inside = ((body.middle > lo-[.35, 1.2, .5]) & (body.middle < hi+[.35, .03, .5])).all(1)
        eyes = []
        for up in (.45, .8, 1.2) if not side else (.0, .3, .65):
            for t in np.arange(12)*2*np.pi/12+up:
                if side and np.cos(t)*side < .3: continue
                L = H.turned(mid+1.5*np.array([np.cos(up)*np.cos(t), np.sin(up), np.cos(up)*np.sin(t)]), mid, .6)
                if ready(card): eyes.append(L); continue
                n1, _, z1 = card.draw(L, [(mesh, [0], False)]); n2, back, z2 = card.draw(L, [(mesh, [0], True)]); q = back & (n2 >= 0); q[q] = inside[n2[q]]; q &= (n1 < 0) | (z1 > z2+.6)   # nothing behind it, or something far away
                np.maximum(area, np.bincount(n2[q], H.cm2(z2, L, card.size)[q], n), out=area)
        if eyes: behind(card, eyes, mesh, [0], area, .6, inside)
        ok = fine & inside; now = ok & (area > .3); k = surfaces(T, ok); on = k >= 0; told[r] = area[ok].sum()
        if on.any(): seen, size = np.bincount(k[on], area[on]), np.bincount(k[on], body.area[on]*1e4); now[on] |= ((seen > 30) & (seen > .2*size))[k[on]]
        if area[now].sum() >= 40: chosen |= between(T, now, ok)
    card.free(mesh)
    if chosen.any():                                        # what one sees today from outside must stay to be seen
        two = card.mesh(body.P, body.F, np.where(body.glass, 3, np.where(chosen, 0, 1))); cover = np.zeros(n)
        if ready(card): covers(card, [L for kind, L in H.looks(body, {})[0] if kind in ("out", "low")], two, cover, .8)
        for kind, L in H.looks(body, {})[0]:
            if ready(card) or kind not in ("out", "low"): continue
            n1, _, z1 = card.draw(L, [(two, [0, 1], False)]); n2, back, z2 = card.draw(L, [(two, [0], True)]); q = back & (n2 >= 0) & (n1 >= 0) & (z2 < z1-H.step(z2)) & (z1-z2 < .8); np.maximum(cover, np.bincount(n2[q], H.cm2(z2, L, card.size)[q], n), out=cover)
        card.free(two); k = surfaces(T, chosen); on = k >= 0; bad = np.bincount(k[on], cover[on]) > 8; chosen[on] &= ~bad[k[on]]
    text = ", ".join(f"{r} {a:.0f} cm2" for r, a in told.items())
    if look or not chosen.any(): say(f"    under the lids, seen through: {text}")
    else: added = write(body, chosen); body.glb.save(f); say(f"    under the lids, seen through: {text}; {added} triangles closed")
    if not look: tub(folder, say, card); skirt(folder, say, card)
    return told

def unique_names(body):
    """part names as body.vehicle has them (compiler/glb_geometry.py): the second of a name is <name>__vf_<node>"""
    nodes = body.glb.g["nodes"]; at = {id(x): i for i, x in enumerate(nodes)}; reserved = {x.get("name") for x in nodes}; seen, new = set(), {}
    for i, x in enumerate(nodes):
        n = x.get("name", "")
        if not n.strip() or n in seen:
            k = f"{n or 'node'}__vf_{i}"
            while k in reserved: k += "_"
            reserved.add(k); n = k
        seen.add(n); new[i] = n
    parts = list(body.parts)
    for q, m, a, c, nm, x in body.rows:
        if c: parts[body.N[a]] = new[at[id(x)]]
    return parts

TUB = "tub_sheet"                           # the part with the dark panels of tub()
CELL = .09                                  # their size: small enough to dent with the skin

def hits(T, axis, sign, u, v):
    """all places where the line along `axis` through (u, v) meets triangles T (n,3,3): their coordinate on that axis, and whether the front faces a line going the `sign` way"""
    a, b = [i for i in range(3) if i != axis]
    m = (T[:, :, a].min(1) <= u) & (T[:, :, a].max(1) >= u) & (T[:, :, b].min(1) <= v) & (T[:, :, b].max(1) >= v); t = T[m]
    if not len(t): return np.zeros(0), np.zeros(0, bool)
    p = t[:, :, [a, b]]-(u, v); e = np.stack([p[:, i, 0]*p[:, (i+1) % 3, 1]-p[:, i, 1]*p[:, (i+1) % 3, 0] for i in range(3)], 1); area = e.sum(1)
    ok = (((e >= 0).all(1)) | ((e <= 0).all(1))) & (np.abs(area) > 1e-12); t, e, area = t[ok], e[ok], area[ok]
    at = (e[:, 1]*t[:, 0, axis]+e[:, 2]*t[:, 1, axis]+e[:, 0]*t[:, 2, axis])/area
    n = np.cross(t[:, 1]-t[:, 0], t[:, 2]-t[:, 0])[:, axis]; return at, n*sign < 0

def filled(d):
    """empty places of a grid take the middle value of their neighbours, then a 3x3 median smooths it"""
    d = d.copy()
    if not np.isfinite(d).any(): return d
    def around(x): q = np.pad(x, 1, constant_values=np.nan); return np.stack([q[i:i+x.shape[0], j:j+x.shape[1]] for i in range(3) for j in range(3)])
    while not np.isfinite(d).all():
        k = around(d); some = ~np.isfinite(d) & np.isfinite(k).any(0); d[some] = np.nanmedian(k[:, some], 0)
    return np.nanmedian(around(d), 0)

def around_car(sky):
    """the empty pixels joined to the picture's edge: outside the car's outline, not a hole in it"""
    o = np.zeros_like(sky); o[[0, -1]] = sky[[0, -1]]; o[:, [0, -1]] = sky[:, [0, -1]]
    while True:
        was = o.sum()
        for turn in (lambda a: a, lambda a: a[:, ::-1], lambda a: a.T, lambda a: a.T[:, ::-1]):
            a, b = turn(sky), turn(o); run = 2*np.cumsum(~a, 1); b[...] = a & (np.maximum.accumulate(run+b, 1) == run+1)
        if o.sum() == was: return o

def sheet(point, U, V, depth, inward):
    """a grid of triangles, each turned to face `inward` (a function of its middle)"""
    P = np.array([[point(u, v, depth[j][i]) for i, u in enumerate(U)] for j, v in enumerate(V)], float).reshape(-1, 3); k = len(U)
    i = (np.arange(len(V)-1)[:, None]*k+np.arange(k-1)).ravel(); F = np.r_[np.c_[i, i+1, i+k], np.c_[i+1, i+k+1, i+k]]
    t = P[F]; n = np.cross(t[:, 1]-t[:, 0], t[:, 2]-t[:, 0]); turn = (n*inward(t.mean(1))).sum(1) < 0; F[turn] = F[turn][:, ::-1]; return P, F

def candidates(body, lid, wheels):
    """a box of panels round the room under the trunk lid, each point as far out as the car allows: behind everything that is there"""
    Q = body.P[body.F[lid]].reshape(-1, 3).astype(float); lo, hi = np.percentile(Q, 1, 0), np.percentile(Q, 99, 0)
    other = body.middle[~lid, 2].mean(); way = 1. if (lo+hi)[2]/2 > other else -1.
    rear, inner = (hi[2], lo[2]) if way > 0 else (lo[2], hi[2]); length = max(abs(rear-inner)+.4, 1.1); front = rear-way*length
    half = max(-lo[0], hi[0]); xmax = half+.16; top = min(hi[1], lo[1]+.55)
    z0, z1 = sorted((front, rear+way*.08)); T = body.P[body.F[~lid & ~body.glass]].astype(float); mn, mx = T.min(1), T.max(1)
    T = T[(mx[:, 2] > z0-.5) & (mn[:, 2] < z1+.5) & (mx[:, 1] > lo[1]-1.) & (mn[:, 1] < top+.2)]
    n = lambda a, b: np.linspace(a, b, max(2, int(np.ceil(abs(b-a)/CELL))+1))
    X, Z = n(-xmax, xmax), n(z0, z1)
    # the floor: a little under the one that is there; where none is, a hand and a half below the lid
    got = []
    for x in n(-.6*half, .6*half):
        for z in n(inner, rear-way*.12):
            at, front_ = hits(T, 1, -1, x, z); at = at[front_ & (at < lo[1]+.12) & (at > lo[1]-.55)]
            if len(at): got.append(at.max())
    floor = np.clip(np.percentile(got, 10)-.03, lo[1]-.3, lo[1]-.08) if len(got) > 20 else lo[1]-.26
    Y = n(floor, top-.02)
    wz = [(np.array(w.get("center") or w["point"], float), w["radius"], w.get("width") or .28) for w in wheels.values()]
    def clear(x, y, z):                     # not into a wheel
        for c, r, wd in wz:
            if x*c[0] > 0 and np.hypot(y-c[1], z-c[2]) < r+.09: x = np.sign(x)*min(abs(x), abs(c[0])-wd/2-.09)
        return x
    parts = []; wall = {}
    for side in (-1, 1):
        d = np.full((len(Y), len(Z)), np.nan)
        for j, y in enumerate(Y):
            for i, z in enumerate(Z):
                at, _ = hits(T, 0, side, y, z); at = at*side; at = at[at > .35]
                if len(at): d[j, i] = min(at.max()-.035, xmax)
        wall[side] = filled(d) if np.isfinite(d).any() else np.full_like(d, half)
    d = np.full((len(Y), len(X)), np.nan); e = d.copy()
    for j, y in enumerate(Y):
        for i, x in enumerate(X):
            at, _ = hits(T, 2, way, x, y); s = at*way
            k = s[(s > (inner+rear)*way/2)]
            if len(k): d[j, i] = min(k.max()-.035, rear*way+.04)
            k = s[(s < inner*way) & (s > front*way)]
            if len(k): e[j, i] = k.min()-.012
    back = filled(d) if np.isfinite(d).any() else np.full_like(d, rear*way-.08)
    e = filled(e) if np.isfinite(e).any() else np.full_like(e, front*way)
    def within(x, z, j):                    # no panel reaches past another one: nothing stands out beyond a corner of the car
        return float(np.clip(x, -np.interp(z, Z, wall[-1][j]), np.interp(z, Z, wall[1][j])))
    def before(x, z, j): return min(z*way, float(np.interp(x, X, back[j])))*way
    for side in (-1, 1):
        parts.append(sheet(lambda z, y, q: (clear(side*q[0], y, z), y, before(side*q[0], z, q[1])), Z, Y, [[(wall[side][j, i], j) for i in range(len(Z))] for j in range(len(Y))], lambda m, s=side: np.array([-s, 0, 0.])))
    rows = lambda a: [[(a[j, i], j) for i in range(len(X))] for j in range(len(Y))]
    parts.append(sheet(lambda x, y, q: (within(x, q[0]*way, q[1]), y, q[0]*way), X, Y, rows(back), lambda m: np.array([0, 0, -way])))
    parts.append(sheet(lambda x, y, q: (clear(within(x, q[0]*way, q[1]), y, q[0]*way), y, q[0]*way), X, Y, rows(e), lambda m: np.array([0, 0, way])))
    def bottom(x, z, y): x = within(x, z, 0); z = before(x, z, 0); return (clear(x, y, z), y, z)
    parts.append(sheet(bottom, X, Z, [[floor]*len(X) for z in Z], lambda m: np.array([0, 1., 0])))
    P, F, at = [], [], 0
    for p, f in parts: P.append(p); F.append(f+at); at += len(p)
    P, F = np.concatenate(P), np.concatenate(F); t = P[F]; area = np.linalg.norm(np.cross(t[:, 1]-t[:, 0], t[:, 2]-t[:, 0]), axis=1)
    return P.astype("f4"), F[area > 2e-5], lo, hi, way, floor, front

def tub(folder, say=print, card=None, stem="body"):
    """After bays(): where one still sees through the car from above or behind into the open trunk, dark panels go behind what is there
    (walls, front wall, floor). They belong to the fixed body, are one-sided towards the trunk, and only those triangles stay that are
    seen through a gap, are not seen from outside with everything shut, and cover no trim. A second run does nothing."""
    import json
    folder = Path(folder); f = folder/f"{stem}.glb"; v = folder/f"{stem}.vehicle"; c = json.loads((v if v.is_file() else folder/"body.vehicle").read_text(encoding="utf-8-sig"))["config"]; body = H.Body(f)
    if TUB in body.parts: return 0
    names = unique_names(body); lidparts = opening(c).get("trunk", set()); lid = np.isin(body.N, [i for i, p in enumerate(names) if p in lidparts])
    if not (lid & ~body.glass).any(): return 0
    wheels = c.get("wheel_measurements", {}); P, F, lo, hi, way, low, front = candidates(body, lid & ~body.glass, wheels)
    card = card or Card(); old = card.size; card.resize(448); n = len(body.F); m = len(F)
    shut = card.mesh(body.P, body.F, np.where(lid, 1, np.where(body.glass, 2, 0))); opened = card.mesh(body.P, body.F, np.where(lid, -1, 0)); new = card.mesh(P, F, np.zeros(m, int))
    drum = H.drum_mesh(card, wheels); rim = [(drum, [0], True)] if drum else []
    # 1. with everything shut (glass looked through) a panel may show only where today one sees the back of something or the world through a hole in
    #    the car. Never past the car's outline (it would stick out) and never in front of anything that is drawn.
    keep = np.ones(m, bool)
    light = np.zeros(n+(len(drum["order"]) if drum else 0)+1, bool); light[:n] = (H.colors(body).max(1) > 85) | np.array([lamp(x) for x in body.names]+[False])[body.M]   # paint, lamps, seats: notice at once
    for kind, L in [x for turn in (0., .5) for x in H.looks(body, wheels, turn)[0]]:
        if kind == "under": continue
        r = [] if kind == "arch" else rim
        k, _, zc = card.draw(L, [(shut, [0, 1], False)]+r+[(new, [0], False)]); k = k-n-(len(drum["order"]) if r else 0); on = (k >= 0) & (k < m)
        if not on.any(): continue
        n1, _, z1 = card.draw(L, [(shut, [0, 1], False)]+r); _, back_, z2 = card.draw(L, [(shut, [0, 1, 2], True)]+r)
        px = H.cm2(zc, L, card.size)
        drawn = on & (n1 >= 0) & ~(back_ & (z1-z2 > .03)) & (z1-zc > .012); bright = drawn & light[n1]      # dark things deep behind a hole may be covered
        for q, least in ((bright, 3.), (drawn & ~bright, 12.), (on & around_car(z2 >= H.FAR-1) if (on & (n1 < 0)).any() else None, 1.)):
            if q is not None: keep &= np.bincount(k[q], px[q], m) <= least
    # 2. looked into from behind, the sides and above: which are seen through a gap, which would cover something
    mid = np.array([0., lo[1]+.1, (lo+hi)[2]/2]); eyes = []
    for x in (-1.3, -.8, -.35, 0, .35, .8, 1.3):
        for up, back in ((.18, 1.5), (.55, 1.25), (1., 1.0), (1.5, .45), (1.5, -.15)):
            if abs(x) > 1 and back < 0: continue
            eyes.append(H.turned(mid+[x, up, way*(back+.3)], mid, .62))
    for _ in range(3):
        show = card.mesh(P, F, np.where(keep, 0, -1)); need = np.zeros(m); cover = np.zeros(m); seen = np.zeros(m, bool)
        for L in eyes:
            n0, _, _ = card.draw(L, [(shut, [0, 1, 2], False)]+rim); inside = (n0 >= 0) & (n0 < n); inside[inside] = lid[n0[inside]]
            n1, _, z1 = card.draw(L, [(opened, [0], False)]+rim); n2, back_, z2 = card.draw(L, [(opened, [0], True)]+rim); k, _, z = card.draw(L, [(show, [0], False)])
            here = (k >= 0) & (z < z1-.004); px = H.cm2(z, L, card.size)
            g_ = (np.arange(card.size)+.5)/card.size*2-1; X, Y = np.meshgrid(g_*L[2], g_*L[2]); hit = L[0]+(np.stack([X, Y, -np.ones_like(X)], -1)@L[1])*z1[..., None]
            past = (hit[..., 1] < low-.02) | ((hit[..., 2]-front)*way < -.02) | (n1 >= n)        # the underside, the cabin or a wheel, seen from the trunk
            gap = (n1 < 0) | (back_ & (n2 >= 0) & (z1-z2 > .03)) | (n1 >= n) | (hit[..., 1] < low-.02)    # really seen through: only this is worth a panel
            through = gap | past
            under = (k >= 0) & (n1 < 0)
            q = (here | under) & gap & inside; need += np.bincount(k[q], px[q], m)
            q = (here & ~through & (n1 >= 0)) | (under & ~inside & around_car(n0 < 0)); cover += np.bincount(k[q], px[q], m)      # in front of trim, or hanging in the air
            q = (here | under) & inside; seen[k[q]] = True
        card.free(show)
        bad = keep & (cover > 10) & (cover > .4*need)
        keep &= ~bad
        if not bad.any(): break
    used = keep & (need > 4)                      # a gap worth a panel, not a pixel at an edge
    for x in (shut, opened, new, drum): x and card.free(x)
    card.resize(old)
    if need[used].sum() < 100: say("    trunk tub: nothing to add"); return 0
    at = weld(P); near = np.zeros(at.max()+1, bool); near[at[F[used]]] = True; used = keep & (used | ((near[at[F]].sum(1) >= 2) & (cover <= 2)))   # and their neighbours, for dents
    add_part(body, TUB, P, F[used]); body.glb.save(f); say(f"    trunk tub: {used.sum()} triangles of dark panels ({need[used].sum():.0f} cm2 of gaps behind them)"); return int(used.sum())

SKIRT = "tub_skirt"                         # the part with the narrow strips of skirt()

def in_opening(L, n, z2, lo, hi, way):
    """pixels whose line of sight goes into the trunk's own room (or first meets something there): a spoiler's outline or a gap on top of a
    rear fender, beside the opening, does not"""
    k = (np.arange(n)+.5)/n*2-1; X, Y = np.meshgrid(k*L[2], k*L[2]); ray = np.stack([X, Y, -np.ones_like(X)], -1)@L[1]; ray = np.where(np.abs(ray) < 1e-9, 1e-9, ray)
    half = max(-lo[0], hi[0]); rear, inner = (hi[2], lo[2]) if way > 0 else (lo[2], hi[2]); front = rear-way*max(abs(rear-inner)+.4, 1.1); top = lo[1]+.75*(min(hi[1], lo[1]+.55)-lo[1])
    a = np.array([-(half-.1), lo[1]-.4, min(front, rear-way*.05)]); b = np.array([half-.1, top, max(front, rear-way*.05)])
    t0, t1 = (a-L[0])/ray, (b-L[0])/ray; enter = np.minimum(t0, t1).max(-1); leave = np.maximum(t0, t1).min(-1)
    through = (leave > np.maximum(enter, 0)) & (enter < z2)
    hit = L[0]+ray*np.minimum(z2, 30.)[..., None]
    near = (z2 < H.FAR-1) & (np.abs(hit[..., 0]) <= half+.02) & (hit[..., 1] <= min(hi[1], lo[1]+.9)+.06) & (hit[..., 1] >= lo[1]-.4) & ((hit[..., 2]-front)*way >= 0) & ((hit[..., 2]-rear)*way <= .02) & ((hit[..., 1] < top+.03) | (np.abs(hit[..., 0]) < half-.1))
    return through | near

def trunk_eyes(lo, hi, way):
    """the five looks of trunkview.py and some between them"""
    mid = (lo+hi)/2; to = np.array([0., lo[1]+.25*(hi[1]-lo[1])-.1, mid[2]]); deep = .5*(hi[2]-lo[2]); up_ = .35*(hi[1]-lo[1])
    at = [(0, 1.0, 1.1), (0, .22, 1.45), (-1.0, .65, .75), (1.0, .65, .75), (0, 1.5, .3), (-.5, .35, 1.25), (.5, .35, 1.25), (-.5, 1.2, .7), (.5, 1.2, .7), (-1.2, 1.1, .3), (1.2, 1.1, .3), (0, .65, 1.35), (0, 1.35, -.1), (-.8, .15, 1.2), (.8, .15, 1.2)]
    return [H.turned(to+[x, up+up_, way*(back+deep)], to, .62) for x, up, back in at]

def borders(body, names, lidparts, lo, hi, way):
    """open edges of the fixed body round the trunk opening: their two points, the direction of the surface's front and the one leading off the surface"""
    lid = np.isin(body.N, [i for i, p in enumerate(names) if p in lidparts]); own = np.array([x == H.BACK for x in body.names]+[False])[body.M]
    use = np.flatnonzero(~lid & ~own); at = weld(body.P, 1e-3); T = at[body.F[use]]; m = int(at.max())+1
    e = np.stack([T, np.roll(T, -1, 1)], 2).reshape(-1, 2); key = np.minimum(e[:, 0], e[:, 1]).astype(np.int64)*m+np.maximum(e[:, 0], e[:, 1])
    _, back, count = np.unique(key, return_inverse=True, return_counts=True); one = np.flatnonzero(count[back.ravel()] == 1)
    t, i = use[one//3], one % 3; a = body.P[body.F[t, i]].astype(float); b = body.P[body.F[t, (i+1) % 3]].astype(float); c = body.P[body.F[t, (i+2) % 3]].astype(float)
    mid = (a+b)/2; half = max(-lo[0], hi[0]); rear, inner = (hi[2], lo[2]) if way > 0 else (lo[2], hi[2]); front = inner-way*.25
    ok = ~body.glass[t] & (np.abs(mid[:, 0]) < half+.08) & (mid[:, 1] > lo[1]-.35) & (mid[:, 1] < min(hi[1], lo[1]+1.0)+.08) & ((mid[:, 2]-front)*way > 0) & ((mid[:, 2]-rear)*way < .06) & (np.linalg.norm(b-a, axis=1) > .004)
    a, b, c, t = a[ok], b[ok], c[ok], t[ok]; d = b-a; d /= np.linalg.norm(d, axis=1)[:, None]; off = a-c; off -= d*(off*d).sum(1)[:, None]; off /= np.maximum(np.linalg.norm(off, axis=1), 1e-9)[:, None]
    return a, b, body.normal[t], off

def skirt(folder, say=print, card=None, stem="body"):
    """After tub(): the thin slits left round the opening (along the rear lip, beside a tailgate, at the rear window's sill) get narrow dark strips
    from the open edges of the body, behind them, down or on across the slit. Only strips that show through a slit into the open trunk and
    never show with everything shut stay. A second run does nothing; a car without such a slit is not written."""
    import json
    folder = Path(folder); f = folder/f"{stem}.glb"; v = folder/f"{stem}.vehicle"; c = json.loads((v if v.is_file() else folder/"body.vehicle").read_text(encoding="utf-8-sig"))["config"]; body = H.Body(f)
    if SKIRT in body.parts: return 0
    names = unique_names(body); lidparts = opening(c).get("trunk", set()); lid = np.isin(body.N, [i for i, p in enumerate(names) if p in lidparts]); solid = lid & ~body.glass
    if not solid.any(): return 0
    Q = body.P[body.F[solid]].reshape(-1, 3).astype(float); lo, hi = np.percentile(Q, 1, 0), np.percentile(Q, 99, 0); way = 1. if (lo+hi)[2]/2 > body.middle[~lid, 2].mean() else -1.
    a, b, nr, off = borders(body, names, lidparts, lo, hi, way)
    if not len(a): return 0
    a0, b0 = a-nr*.004, b-nr*.004; down = np.array([0, -1., 0])
    P, F = [], []; at = 0
    for d, sink in ((down*.06, 0), (-nr*.05, 0), (off*.04-nr*.012, 0), (off*.09-nr*.025, 0), (down*.07, .016), (off*.05, .022), (-down*.05, .012)):   # down, back behind the edge, on across a slit, the same set deeper, up
        p = np.stack([a0, b0, b0+d, a0+d], 1).reshape(-1, 3)-np.repeat(nr*sink, 4, 0); q = np.arange(len(a))*4+at; P.append(p); at += len(p)
        for f_ in ((0, 1, 2), (0, 2, 3), (0, 2, 1), (0, 3, 2)): F.append(q[:, None]+f_)            # both faces: each is judged for itself
    Pg, Fg = candidates(body, solid, c.get("wheel_measurements", {}))[:2]      # and what tub() had to leave open: its panels again, and a hand deeper
    for p in (Pg, Pg-(0, .08, 0)):
        P.append(p); F += [Fg+at, Fg[:, ::-1]+at]; at += len(p)
    P, F = np.concatenate(P).astype("f4"), np.concatenate(F); t = P[F]; F = F[np.linalg.norm(np.cross(t[:, 1]-t[:, 0], t[:, 2]-t[:, 0]), axis=1) > 4e-5]; m = len(F)
    wheels = c.get("wheel_measurements", {}); card = card or Card(); old = card.size; card.resize(600); n = len(body.F)
    old_tub = np.array([p == TUB for p in body.parts]+[False])[body.N]
    shut = card.mesh(body.P, body.F, np.where(lid, 1, np.where(body.glass, 2, 0))); opened = card.mesh(body.P, body.F, np.where(lid, -1, np.where(old_tub, 1, 0)))
    drum = H.drum_mesh(card, wheels); rim = [(drum, [0], True)] if drum else []; r_ = len(drum["order"]) if drum else 0
    light = np.zeros(n+r_+1, bool); light[:n] = (H.colors(body).max(1) > 85) | np.array([lamp(x) for x in body.names]+[False])[body.M]
    keep = np.ones(m, bool); views = [x for turn in (0., .5) for x in H.looks(body, wheels, turn)[0] if x[0] != "under"]
    views = [(k, L) for k, L in views if k == "inside" or (L[0][2]-(lo+hi)[2]/2)*way > -1.2]      # near the trunk: the rear half and the sides
    seen = []                                                                       # the looks into the trunk without strips, drawn once
    for L in trunk_eyes(lo, hi, way):
        n0, _, _ = card.draw(L, [(shut, [0, 1, 2], False)]+rim); inside = (n0 >= 0) & (n0 < n); inside[inside] = lid[n0[inside]]
        n1, _, z1 = card.draw(L, [(opened, [0, 1], False)]+rim); n2, back_, z2 = card.draw(L, [(opened, [0], True)]+rim)
        g_ = (np.arange(card.size)+.5)/card.size*2-1; X, Y = np.meshgrid(g_*L[2], g_*L[2]); y = L[0][1]+(np.stack([X, Y, -np.ones_like(X)], -1)@L[1])[..., 1]*z1
        gap = (n1 < 0) | (back_ & (n2 >= 0) & (z1-z2 > .03)) | (n1 >= n) | (y < lo[1]-.32)
        if (n1 < 0).any(): gap &= ~around_car(n1 < 0)
        gap &= inside & in_opening(L, card.size, z2, lo, hi, way)
        trim = (n1 >= 0) & (n1 < n) & ~(back_ & (z1-z2 > .03)) & (y >= lo[1]-.32); air = (n1 < 0) & ~inside & around_car(n0 < 0) if (n1 < 0).any() else n1 < -1
        seen.append((L, gap, trim, air, z1))
    def into():
        """2. what shows through a slit, what would cover something"""
        show = card.mesh(P, F, np.where(keep, 0, -1)); need = np.zeros(m); cover = np.zeros(m)
        for L, gap, trim, air, z1 in seen:
            k, _, z = card.draw(L, [(show, [0], False)]); here = (k >= 0) & (z < z1-.0008)
            if not here.any(): continue
            px = H.cm2(z, L, card.size); q = here & gap; need += np.bincount(k[q], px[q], m)
            q = (here & trim & (z1-z > .006)) | (here & air); cover += np.bincount(k[q], px[q], m)
        card.free(show); return need, cover
    for turn_ in range(6):
        need, cover = into(); bad = keep & (cover > 3) & (cover > .3*need); keep &= ~bad
        if os.environ.get("SKIRTDBG"): print("round", turn_, "kept", int(keep.sum()), "bad for trim", int(bad.sum()), "showing", int((keep & (need > 1.5)).sum()), "cm2", int(need[keep].sum()))
        if bad.any() and turn_ < 3: continue
        act = np.flatnonzero(keep & (need > 1.5))
        if not len(act): break
        new = card.mesh(P, F[act], np.zeros(len(act), int)); na = len(act); out = np.zeros(na, bool)
        for kind, L in views:                                                       # 1. with everything shut
            r = [] if kind == "arch" else rim
            k, _, zc = card.draw(L, [(shut, [0, 1], False)]+r+[(new, [0], False)]); k = k-n-(r_ if r else 0); on = (k >= 0) & (k < na)
            if not on.any(): continue
            n1, _, z1 = card.draw(L, [(shut, [0, 1], False)]+r); _, back_, z2 = card.draw(L, [(shut, [0, 1, 2], True)]+r); px = H.cm2(zc, L, card.size)
            drawn = on & (n1 >= 0) & ~(back_ & (z1-z2 > .03)); bright = drawn & light[n1]
            tests = [(bright, .3), (drawn & ~bright & (z1-zc > .012), 3.)]
            if (on & (n1 < 0)).any(): tests.append((on & around_car(z2 >= H.FAR-1), .3))
            for q, least in tests: out |= np.bincount(k[q], px[q], na) > least
        card.free(new); keep[act[out]] = False
        if os.environ.get("SKIRTDBG"): print("   seen from outside", int(out.sum()), "of", na)
        if not out.any(): break
    need, cover = into(); keep &= ~((cover > 3) & (cover > .3*need))
    for x in (shut, opened, drum): x and card.free(x)
    card.resize(old); used = keep & (need > 1.5)
    if need[used].sum() < 60: say("    trunk slits: nothing to add"); return 0
    add_part(body, SKIRT, P, F[used]); body.glb.save(f); say(f"    trunk slits: {used.sum()} triangles of dark strips ({need[used].sum():.0f} cm2 of slits behind them)"); return int(used.sum())

def add_part(body, name, P, F):
    """a new fixed part of the body, dark, in the place of the whole car"""
    glb, g = body.glb, body.glb.g; mat = next((i for i, x in enumerate(g["materials"]) if x.get("name") == H.BACK), None)
    if mat is None: mat = dark_material(glb)
    used, ix = np.unique(F, return_inverse=True); ix = ix.reshape(-1, 3); P = P[used].astype("<f4"); N = np.zeros((len(P), 3))
    t = P[ix].astype(float); n = np.cross(t[:, 1]-t[:, 0], t[:, 2]-t[:, 0])
    for i in range(3): np.add.at(N, ix[:, i], n)
    N[np.linalg.norm(N, axis=1) < 1e-12] = (0, 1, 0)      # two faces back to back: no direction of their own
    N = (N/np.linalg.norm(N, axis=1)[:, None]).astype("<f4"); uv = (np.stack([P[:, 0]+.37*P[:, 1], P[:, 2]+.61*P[:, 1]], 1)*.15+.5).astype("<f4")
    def put(a, kind):
        g["accessors"].append(dict(bufferView=glb.add_bytes(a.tobytes(), 34962), componentType=5126, count=len(a), type=kind, min=a.min(0).tolist(), max=a.max(0).tolist())); return len(g["accessors"])-1
    g["meshes"].append(dict(primitives=[dict(attributes=dict(POSITION=put(P, "VEC3"), NORMAL=put(N, "VEC3"), TEXCOORD_0=put(uv, "VEC2")), indices=glb.add_index(ix), material=mat)]))
    g["nodes"].append(dict(name=name, mesh=len(g["meshes"])-1)); g["scenes"][g.get("scene", 0)]["nodes"].append(len(g["nodes"])-1)

def flakes(folder, say=print, card=None):
    """The underside of a lid: a few painted triangles facing down between dark ones (Challenger) become dark too. Only triangles nobody sees from outside."""
    import json
    f = Path(folder)/"body.glb"; c = json.loads((Path(folder)/"body.vehicle").read_text(encoding="utf-8-sig"))["config"]; body = H.Body(f); n = len(body.F); glb, g = body.glb, body.glb.g
    lid = np.zeros(n, bool)
    for r in ("hood", "trunk"): lid |= np.isin(body.N, [i for i, p in enumerate(body.parts) if p in {x["node"] for x in c["panels"].get(r, [])}])
    paint = np.array([x.startswith("carpaint body") for x in body.names]+[False])[body.M] & lid; Q = body.P[body.F[paint]].reshape(-1, 3); card = card or Card(); mesh = card.mesh(body.P, body.F, np.where(lid & ~body.glass, 0, -1)); area = np.zeros((2, n))
    for L in panel_looks(Q): n1, _, z1 = card.draw(L, [(mesh, [0], False)]); q = n1 >= 0; k = int(L[0][1] > Q[:, 1].mean()+.1); np.maximum(area[k], np.bincount(n1[q], H.cm2(z1, L, card.size)[q], n), out=area[k])
    card.free(mesh); turn = paint & (area[0] > .3) & (area[1] < .3) & (body.normal[:, 1] < -.3); mat = next((i for i, m in enumerate(g["materials"]) if m.get("name") == H.BACK), None)
    if not turn.any() or mat is None: return 0
    for i, (q, m, a, k, nm, x) in enumerate(body.rows):
        t = turn[a:a+k]
        if not t.any(): continue
        ix = glb.acc(q["indices"]).reshape(-1, 3).astype(np.int64); new = {kk: v for kk, v in q.items()}; new.update(indices=glb.add_index(ix[t]), material=mat); prims = g["meshes"][x["mesh"]]["primitives"]
        if t.all(): q["material"] = mat
        else: q["indices"] = glb.add_index(ix[~t]); prims.append(new)
    glb.save(f); say(f"    {turn.sum()} painted flakes under the lids ({area[0][turn].sum():.0f} cm2) made dark"); return int(turn.sum())

def write(body, chosen):
    """the new inner sides, one piece per part"""
    glb, g = body.glb, body.glb.g; mat = None; added = 0; done = set(); node = np.full(len(body.F), -1)
    for i, (q, m, a, c, nm, x) in enumerate(body.rows): node[a:a+c] = x["mesh"]
    at = weld(body.P); N = np.zeros((at.max()+1, 3))
    for i in range(3):                                      # even direction of each place, over all parts
        for k in range(3): N[:, k] += np.bincount(at[body.F[:, i]], body.normal[:, k]*body.area, len(N))
    for i, (_, m, _, _, nm, x) in enumerate(body.rows):
        mesh = x["mesh"]
        if mesh in done: continue
        done.add(mesh); f = np.flatnonzero(chosen & (node == mesh) & np.isin(body.N, [body.N[body.rows[i][2]]]))
        if not len(f): continue
        own = np.zeros((len(N), 3))                         # inside one part: the direction of its own chosen triangles
        for a in range(3):
            for k in range(3): own[:, k] += np.bincount(at[body.F[f, a]], body.normal[f, k]*body.area[f], len(N))
        F = body.F[f][:, ::-1]; places, ix = np.unique(at[F], return_inverse=True); ix = ix.reshape(-1, 3); first = np.zeros(len(N), int); first[at[F].ravel()] = F.ravel()
        d = own[places]; size = np.linalg.norm(d, axis=1); d /= np.maximum(size, 1e-30)[:, None]; d[size < 1e-12] = (0, 1, 0)
        P = body.P[first[places]].astype(float); ix = ix[(ix[:, 0] != ix[:, 1]) & (ix[:, 1] != ix[:, 2]) & (ix[:, 0] != ix[:, 2])]
        t = P[ix]; n = np.cross(t[:, 1]-t[:, 0], t[:, 2]-t[:, 0]); s = np.linalg.norm(n, axis=1); e = np.max([np.linalg.norm(t[:, a]-t[:, a-1], axis=1) for a in range(3)], 0); ix = ix[(s > e*THIN) & (s > SMALL)]
        if not len(ix): continue
        used, ix = np.unique(ix, return_inverse=True); ix = ix.reshape(-1, 3); P, d = P[used], d[used]
        back = np.linalg.inv(m); V = (P@back[:3, :3].T+back[:3, 3]).astype("<f4"); D = -d@m[:3, :3]; D /= np.linalg.norm(D, axis=1)[:, None]
        if np.linalg.det(m[:3, :3]) < 0: ix = ix[:, ::-1]
        uv = np.stack([P[:, 0]+.37*P[:, 1], P[:, 2]+.61*P[:, 1]], 1)*.15+.5
        if mat is None: mat = dark_material(glb)
        def put(a, kind):
            a = np.ascontiguousarray(a, "<f4"); g["accessors"].append(dict(bufferView=glb.add_bytes(a.tobytes(), 34962), componentType=5126, count=len(a), type=kind, min=a.min(0).tolist(), max=a.max(0).tolist())); return len(g["accessors"])-1
        g["meshes"][mesh]["primitives"].append(dict(attributes=dict(POSITION=put(V, "VEC3"), NORMAL=put(D, "VEC3"), TEXCOORD_0=put(uv, "VEC2")), indices=glb.add_index(ix), material=mat)); added += len(ix)
    return added

def run(car, say=print, source=None, target=None, again=False, card=None):
    s, w, out = H.of_car(car); f = Path(source or H.ROOT/"cars"/car/"body.glb")
    r = close(f, target or f, w, out, (), card, again, say); 
    if r: say(f"{car}: {r['added']} triangles added to {r['triangles']} ({100*r['added']/r['triangles']:.1f} %)")
    return r

if __name__ == "__main__":
    a = sys.argv[1:]; opt = {}
    if a[:1] == ["--panels"]: panels(a[1], only=a[2:]); sys.exit()
    if a[:1] == ["--flakes"]: flakes(a[1]); sys.exit()
    if a[:1] == ["--bays"]: [print(Path(x).name, end=" ") or bays(x, look="look" in a) for x in a[1:] if x != "look"]; sys.exit()
    for k in ("--body", "--to"):
        if k in a: i = a.index(k); opt[k] = a[i+1]; del a[i:i+2]
    again = "--again" in a; cars = [x for x in a if x != "--again"]; assert cars and (len(cars) == 1 or not opt), __doc__
    for c in cars: run(c, source=opt.get("--body"), target=opt.get("--to") or opt.get("--body"), again=again)
