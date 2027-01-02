"""bodykit.py: the parts of a body kit in vehicle.glb: bumpers, splitter, canards, skirts, diffuser, spoiler, fenders, flares, hood scoop, roof rails, trims outside. Names first, then shape and place.
Called by carparts.find() as its last search; c, out and add are explained there. What is found by shape is never surer than .6: the window asks the player to look at it.
An island belongs to one kind only: names first, then the narrow shapes (splitter, canards, arches, skirts, diffuser, spoiler, rails, scoop), and only then the bumpers and fenders, which are what is left there."""
import re
import numpy as np

KINDS = [("bumper_front", "Front bumper", ""), ("bumper_rear", "Rear bumper", ""), ("splitter", "Front splitter", ""), ("canard_left", "Left canards", "left"), ("canard_right", "Right canards", "right"), ("skirt_left", "Left side skirt", "left"), ("skirt_right", "Right side skirt", "right"), ("diffuser", "Diffuser", ""), ("spoiler", "Spoiler", ""),
         ("fender_left", "Left front fender", "left"), ("fender_right", "Right front fender", "right"), ("flare_left", "Left wide arches", "left"), ("flare_right", "Right wide arches", "right"), ("hood_scoop", "Hood scoop and vents", ""), ("roof_rails", "Roof rails", ""), ("trim_outside", "Trims outside", "")]
def _w(*t): return re.compile("|".join(t), re.I)
_N = {"bumper_front": _w(r"bump(er)?_?(f|front)(_|\d|$)", r"front_?bump", "parachoque_?d", "stossf.*vorn", "pare_?choc.*av"), "bumper_rear": _w(r"bump(er)?_?(r|b|rear|back)(_|\d|$)", r"rear_?bump", "parachoque_?t", "stossf.*hint", "pare_?choc.*arr"),
      "splitter": _w("splitter", r"front_?lip", r"lip_?f(ront)?\b"), "canard": _w("canard", "dive_?plane", r"\bflicks?\b"), "skirt": _w("skirt", "side_?sill", r"rocker", "saia", "schweller", "bas_?de_?caisse"), "diffuser": _w(r"diffuser", "difusor", "diffuseur", r"^misc_diff$"),
      "spoiler": _w("spoiler", r"^(rear_?)?wing$", r"wing_?(rear|back|gt)", "aerofolio", "aileron", "aillete", "ducktail", "heckfl"), "fender": _w(r"^wing_[lr]f", r"fender", "kotfl", "paralama", r"\baile_?av"), "flare": _w("flare", "wide_?body", "over_?fender", "arch_?(ext|trim|cover)"),
      "scoop": _w("scoop", "hood_?vent", "bonnet_?vent", "hutze"), "rails": _w("roof_?(rail|rack|bar)", "dachrel", "longarina"), "trim": _w("chrome_?trim", "window_?trim", "pillar_?trim", r"moulding", "molding", "friso", "zierleiste")}
NOTE = "Found by its shape and place. Please check it."

def find(c, car, doc, lids, lamps, out, add):
    w, h, d = c.size.T; wide = (w > 1.2*c.half) & (c.A > .1); mx = float(np.median(c.mid[wide, 0])) if wide.sum() > 4 else c.mx      # the middle of the car: a cap or an antenna on one side shifts the middle of all points
    x, y, z = (c.mid-[mx, 0, 0]).T; n = len(x); paint = c.of(lambda g: g["name"].startswith(("carpaint", "vehicle_paint")) or g["slot"] == 1 or g["now"] in (doc.get("paint") or ()), None); clear = c.of(lambda g: g["kind"] in ("glass", "lamp"), None)
    low, front, rear, half = float(c.a[1]), float(c.a[2]), float(c.b[2]), c.half; used = np.zeros(n, bool)
    def got(*ids):
        """islands that belong to these parts: with more than half of their area. A few triangles of a fender in the cut of a door do not make it a door"""
        t = [c.got[i] for i in ids if i in c.got and len(c.got[i])]
        if not t: return np.zeros(n, bool)
        t = np.unique(np.concatenate(t)); return np.bincount(c.L[t], c.area[t], n) > .5*c.A
    lid = got("hood", "trunk", "door_left", "door_right", "door_left_rear", "door_right_rear", "sunroof"); doors = got("door_left", "door_right", "door_left_rear", "door_right_rear"); other = got("plate_front", "plate_rear", "fuel_flap", "mirror_left", "mirror_right", "handle_left", "handle_right", "exhaust_left", "exhaust_right", "wipers", "engine", "color_logo_front", "color_logo_rear", "steering_wheel", "seat_left", "seat_right", "seats_rear", "gauges")
    taken = np.zeros(len(c.L), bool)                      # triangles of the doors and lids in an island that is no lid itself
    for i in ("hood", "trunk", "door_left", "door_right", "door_left_rear", "door_right_rear", "sunroof", "fuel_flap"):
        if i in c.got: taken[c.got[i]] = True
    taken &= ~(lid | other)[c.L]; free = ~clear & ~other & (c.A > 2e-4) & ~c.of(lambda g: str(g["node"]).startswith("tub_"), None); hull = seen(c)      # tub_sheet, tub_skirt: the panels closeholes.py puts into the trunk
    def put(id, m, sure=.55, note=NOTE, least=.01):
        m = m & ~used
        if id in out or c.A[m].sum() <= least: return
        t = c.tris(m); add(id, t[~taken[t]], sure, note); used[m] = True; return True
    def twins(m, near=.05):
        """only what has its mirror image among the same pieces"""
        i = np.flatnonzero(m); keep = np.zeros(n, bool)
        for a in (i[k:k+400] for k in range(0, len(i), 400)): q = np.abs(np.c_[-x[a], y[a], z[a]][:, None]-np.c_[x, y, z][i][None]).max(2); s = np.abs(c.size[a][:, None]-c.size[i][None]).max(2); keep[a[((q < near) & (s < near)).any(1)]] = True
        return keep
    sides = (("left", x < 0), ("right", x > 0))
    # ---- names
    def named(id, key, m=True):
        q = c.of(_N[key]) & free & m; return put(id, q, .95, "", .02)
    wing = c.of(_N["spoiler"]) & (z > c.zr-.6); node = np.array([str(g["node"]) for g in c.g])[c.k]; wide = wing & (w > .9*half)
    if wide.any(): wing &= np.isin(node, node[wide])          # next to a wing, small fins of a similar name are no spoiler
    named("splitter", "splitter", z < c.zf); named("diffuser", "diffuser", z > c.zr); named("spoiler", "spoiler", wing); named("hood_scoop", "scoop", z < c.front+.3); named("roof_rails", "rails", y > c.belt); named("trim_outside", "trim", (y > c.belt-.2) & (z < c.zr+.4) & (hull.vis[:3].max(0) > .35) & (c.A < .15) & (np.abs(x) > .5*half))
    for s, on in sides:
        named(f"canard_{s}", "canard", on & (z < c.zf)); named(f"skirt_{s}", "skirt", on); named(f"flare_{s}", "flare", on)
        q = c.of(_N["fender"]) & free & on & (z < c.front+.4)
        if q.any() and np.ptp(c.box(c.tris(q)), 0)[2] > .35: named(f"fender_{s}", "fender", q)      # not the sliver that is left when a lid has the rest
    bumps = []
    for id, key, here in (("bumper_front", "bumper_front", c.lo[:, 2] < c.zf), ("bumper_rear", "bumper_rear", c.hi[:, 2] > c.zr)):
        q = c.of(_N[key]) & free & here & ~used
        if c.A[q].sum() > .02 and c.lo[q, 1].min() < c.wy+.15: bumps.append((id, q)); used[q] = True; c.named = {**getattr(c, "named", {}), id: c.tris(q)}      # for bumpercut.show()
    # ---- shape and place. Only what one sees from outside
    see = free & hull.seen; V = hull.vis                  # V: how much of each island is outermost from left, right, above, below, front, rear
    nose = see & (c.lo[:, 2] < front+.35) & (c.A > .02) & (np.abs(x) < .8*half); foot = float(c.lo[nose, 1].min()) if nose.any() else low
    held = np.any([q for _, q in bumps]+[np.zeros(n, bool)], 0)
    def lip(m, sure):                                     # it may lie among the pieces that are named as the bumper
        used[held] = False
        if put("splitter", m, sure): bumps[:] = [(id, q & ~m) for id, q in bumps]
        for _, q in bumps: used[q] = True
    if "splitter" not in out:                             # the blade right at the bottom of the nose, at its very front
        flat = see & ~lid & (~used | held) & ~paint & (c.lo[:, 2] < front+.14) & (c.hi[:, 2] < c.zf+.1) & (c.lo[:, 1] < foot+.12) & (c.nx[:, 1] > .65) & ((h < .2) | (h < .36) & (c.nx[:, 1] > .88)) & (V[3] > .45) & (np.maximum(V[2], V[4]) > .015)
        if (flat & (w > .25*half)).any() and c.lo[flat, 2].min() < front+.05 and max(mx-c.lo[flat, 0].min(), c.hi[flat, 0].max()-mx) > .75*half and min(mx-c.lo[flat, 0].min(), c.hi[flat, 0].max()-mx) > .75*half:      # one blade, or halves and ends side by side
            # a node that is mostly this blade: all of it
            a, b = c.lo[flat].min(0)-.03, c.hi[flat].max(0)+.03; all_ = np.unique(node[flat]); own = np.isin(node, [q for q in all_ if c.A[flat & (node == q)].sum() > .4*c.A[node == q].sum()]); m = flat | (see & ~lid & ~paint & c.inside(a, b) & (c.lo[:, 1] < foot+.12) & (h < .25) & (V[3] > .3)) | (free & own & ~paint & c.inside(a, b) & (c.hi[:, 1] < foot+.22) & (c.nx[:, 1] > .35)); lip(m, .55)
    if "splitter" not in out:
        at = see & ~lid & (c.lo[:, 2] < front+.14) & (c.hi[:, 2] < c.zf+.1) & (c.lo[:, 1] < foot+.07) & (w > .9*half)
        m = at & (V[3] > .3) & ((h < .16) & (c.nx[:, 1] > .55) | ~paint & (h < .42) & (c.nx[:, 1] > .38) & (c.hi[:, 1] < foot+.45) & ((c.A < 1.4*w*d) | (h < .22) & (c.nx[:, 1] > .75)))
        if c.A[m & (~used | held)].sum() > .15 and c.lo[m, 2].min() < front+.05:
            a, b = c.lo[m].min(0)-.01, c.hi[m].max(0)+.01; m = m | (see & ~lid & ~paint & c.inside(a, b) & (c.hi[:, 1] < foot+.22) & (c.nx[:, 1] > .35))
            hang = see & ~lid & ~used & ~paint & (c.lo[:, 2] < front+.14) & (c.hi[:, 1] < foot+.25) & (w < .75*half) & (np.abs(x) < .5*half); on = hang & (c.lo[:, 2] < front+.02) & (c.lo[:, 1] < c.lo[m, 1].min()+.04)
            for _ in range(3):                            # a bar on struts that hangs right at the front, under the nose, belongs to it
                i = np.flatnonzero(on)
                if len(i): on = on | hang & ((c.lo[:, None] <= c.hi[i][None]+.025) & (c.hi[:, None] >= c.lo[i][None]-.025)).all(2).any(1)
            lip(m | on, .5)
    if "canard_left" not in out and "canard_right" not in out:      # small blades in pairs that stick out of the corners of the nose: seen from the side and from above
        m = twins(see & ~lid & ~used & (np.abs(x) > .7*half) & (z < c.zf-.3) & (y > foot+.08) & (y < c.wy+.34) & (d > .1) & (d < .5) & (h < .16) & (w < .3) & (c.nx[:, 1] > .45) & (d > 1.6*h) & (c.n > 7) & (np.where(x < 0, V[0], V[1]) > .3))
        for s, on in sides:                               # the upper blade of a stack is seen from above; the ones below it come with it
            if (V[2][m] > .35).any(): put(f"canard_{s}", m & on, .45, least=.008)
    # arches: what lies in a ring around a wheel, on the outer side
    ring = np.zeros(n)
    for axle in (c.zf, c.zr):
        r = np.hypot(c.C[:, 2]-axle, c.C[:, 1]-c.wy); ring = np.maximum(ring, np.bincount(c.L, c.area*((r > .3) & (r < .72) & (c.C[:, 1] > c.wy-.25)), n)/c.A)
    inner = np.where(x < 0, mx-c.hi[:, 0], c.lo[:, 0]-mx)
    kit = c.of(_w(r"^kit$")); near = np.full(n, 9.); np.minimum.at(near, c.L, np.minimum(*[np.hypot(c.C[:, 2]-q, c.C[:, 1]-c.wy) for q in (c.zf, c.zr)]))      # a vent in the fender lies further from the wheel than an arch
    for s, on in sides:
        if f"flare_{s}" not in out:
            at = see & ~lid & ~used & on & (np.abs(x) > .72*half) & (c.hi[:, 1] > c.wy+.22) & (V[0 if s == "left" else 1] > .3)
            m = at & kit & (ring > .5) & (np.abs(x) > .8*half) & (w < .5) & (np.maximum(d, h) > .3) & (c.hi[:, 1] < c.wy+.85)      # what the file calls "kit", around a wheel
            if m.any(): put(f"flare_{s}", m, .6)
            else: put(f"flare_{s}", at & (near < .52) & (ring > .85) & (inner > .62*half) & (np.abs(x) > .78*half) & (w < .4) & (np.maximum(d, h) > .3) & (c.A > .015) & (c.A < .32), .45, least=.05)
    for s, on in sides:                                   # long pieces low between the wheels
        if f"skirt_{s}" not in out:
            look = V[0 if s == "left" else 1]; place = see & ~used & on & (np.abs(x) > .65*half) & (c.lo[:, 2] > c.zf-.1) & (c.hi[:, 2] < c.zr+.25) & (y < c.wy+.16) & (h < .42); long = .42*(c.zr-c.zf)
            m = place & ~lid & (w < .6) & (d > long) & ((look > .25) | (look > .08) & (V[3] > .6))
            if not m.any():                               # cladding along the lower edge of both doors
                m = place & doors & ~paint & (w < .16) & (d > .3) & (look > .3) & (c.hi[:, 1] < c.wy+.25)
                if not m.any() or c.hi[m, 2].max()-c.lo[m, 2].min() < long: m[:] = False
            if m.any():
                a, b = c.lo[m].min(0)-[.03, .03, .08], c.hi[m].max(0)+[.03, .03, .08]; a[0] -= .1 if s == "left" else 0; b[0] += .1 if s == "right" else 0
                m = m | (see & (~lid | doors & ~paint) & on & c.inside(a, b) & (ring < .85) & ((np.maximum(look, V[3]) > .2))); put(f"skirt_{s}", m, .55, least=.05)
    if "diffuser" not in out:                             # the unpainted lower end of the tail
        at = see & ~lid & ~used & ~paint & (c.hi[:, 2] > rear-.32) & (c.lo[:, 2] > c.zr+.05)
        m = at & (y < c.wy+.2) & (w > .55*half) & (h < .45) & (np.abs(x) < .15) & (V[5] > .1)
        if m.any(): a, b = c.lo[m].min(0)-.02, c.hi[m].max(0)+.02; a[1] = low-.1; m = m | (see & ~lid & ~paint & c.inside(a, b)); put("diffuser", m, .5, least=.04)
    if "spoiler" not in out:                              # a wing or lip as wide as the trunk, or over the rear window
        at = see & ~used & ~doors & (z > c.zr-.45) & (h < .2) & (d < .66) & (c.lo[:, 1] > c.belt-.17) & (c.nx[:, 1] > .3) & (c.A > .05)
        m = at & (np.abs(x) < .1) & (w > .9*half) & (w > 2*d) & ((hull.above > .01) & (V[2] > .25) | (V[5] > .4) & (c.nx[:, 1] > .7) & (d > .15) & (h < .08)); m |= twins(at & (w > .55*half) & (w > 1.6*d) & (np.abs(x) < .6*half) & (hull.above > .08)); blade = m.copy()
        for i in np.flatnonzero(m):                           # what lies in the same place belongs to it, and the struts and end plates that touch a wing
            a, b = c.lo[i]-.03, c.hi[i]+.03; blade |= free & ~doors & ~got("window_rear") & c.inside(a, b)
            if hull.above[i] > .08: blade |= see & ~used & ~doors & ~got("window_rear") & (c.inside(a-[.06, .3, .1], b+[.06, .15, .1]) | (w < .1) & c.inside(a-[.06, .3, .22], b+[.06, .15, .22])) & (c.hi[:, 1] > c.lo[i, 1]-.02) & (w < .25) & (V.max(0) > .2)
        up = m & (hull.above > .08)
        if up.sum() > 1: blade |= free & ~doors & ~got("window_rear") & c.inside(c.lo[up].min(0)-.03, c.hi[up].max(0)+.03) & (hull.above > .08)      # what joins two halves
        if up.any(): blade |= at & np.isin(c.k, c.k[up]) & (w > .55*half) & (np.abs(x) < .1) & ~got("window_rear")      # a lip that lies flat on the roof, made of the same piece as the wing above it
        if m.any(): put("spoiler", blade, .5, least=.03)
    if "roof_rails" not in out:                           # two long bars that stand a little above the roof, and the bars across them
        high = see & ~doors & ~used & (c.lo[:, 1] > c.top-.3) & (y > c.top-.2)
        m = twins(high & (d > .75) & (w < .2) & (h < .22) & (np.abs(x) > .33*half) & (np.abs(x) < .85*half) & (hull.above > .012))
        if m.any(): m |= high & (w > .9*half) & (d < .2) & (h < .14) & (z > c.zf+.5) & (hull.above > .02); put("roof_rails", m, .55, least=.04)
    if "hood_scoop" not in out and "hood" in c.got:       # what lies on the hood and is no paint, or a painted piece of its own
        H = got("hood"); i = np.flatnonzero(H & paint); main = i[c.A[i].argmax()] if len(i) else -1; m = H & see & (np.arange(n) != main) & (np.abs(x) < .72*half) & (np.maximum(w, d) > .12) & (w < 1.1) & (h < .22) & (c.nx[:, 1] > .3) & (c.A > .004)
        if main >= 0: m &= (z > c.lo[main, 2]+.12) & (c.A < .4*c.A[main])
        put("hood_scoop", m, .5)
    # ---- bumpers and fenders: what is left there
    skin = see & ~lid
    for id, q in bumps:                                   # named: with the painted skin that lies in the same place
        a, b = c.lo[q].min(0)-.03, c.hi[q].max(0)+.03; more = skin & paint & ~used & c.inside(a, b) & (w < 1.9*half); used[q] = False
        big = c.A[more].sum() > c.A[q].sum(); put(id, q | more, .6 if big else .95, NOTE if big else "", .02)
    for id, lead, end, axle in (("bumper_front", -1, front, c.zf), ("bumper_rear", 1, rear, c.zr)):
        if id in out: continue
        far = np.where(lead < 0, end-c.lo[:, 2], c.hi[:, 2]-end); reach = c.hi[:, 2] < axle+.12 if lead < 0 else c.lo[:, 2] > axle-.12      # reaches the end of the car, stops before the axle
        at = skin & ~used & reach & (y < c.belt)
        at &= c.lo[:, 1] < c.wy+.3; big = at & paint & (far > -.3) & (w > 1.5*half) & (h > .12)      # a bumper reaches down and to both sides: a panel between the lamps or a trunk lid does not
        pair = at & paint & (far > -.3) & (w > .75*half) & (h > .12) & (V[4 if lead < 0 else 5] > .3) & (np.abs(x) > .2*half)
        if not big.any(): big = twins(pair)              # two halves that meet in the middle
        merged = see & paint & (far > -.2) & (c.lo[:, 1] < c.belt) & ~reach      # a painted bumper in one piece with the body: what is left of it is grilles, no bumper
        if not big.any() and c.A[merged].sum() < .3: big = at & (far > -.22) & (w > .8*2*half) & (h > .15) & (c.lo[:, 1] < foot+.12)
        if not big.any(): continue
        a, b = c.lo[big].min(0)-.02, c.hi[big].max(0)+.02; edge = twins(at & paint & (np.abs(x) > .6*half) & (np.maximum(V[0], V[1]) > .5) & (d < .8) & (c.lo[:, 1] < b[1]) & (c.hi[:, 1] > a[1]) & (c.lo[:, 1] < c.wy+.1) & (c.hi[:, 2] > a[2]) & (c.lo[:, 2] < b[2]) & (np.abs(x)-w/2 < max(b[0]-mx, mx-a[0])+.03))      # its corners, if they are pieces of their own
        if edge.any(): big = big | edge; top = b[1]; a, b = np.minimum(a, c.lo[edge].min(0)-.02), np.maximum(b, c.hi[edge].max(0)+.02); b[1] = top
        flap = paint & (np.abs(x) < .15) & (w > .7*half) & (w < 1.5*half) & (lead > 0) & ("trunk" not in c.got)      # an unknown trunk lid reaches down into the bumper
        put(id, big | (skin & reach & c.inside(a, b) & (w < 1.9*half) & ~flap), .6, least=.15)
    for s, on in sides:                                   # painted panels over a front wheel, before the door
        if f"fender_{s}" not in out:
            e = c.box(c.got[f"door_{s}"])[0][2] if f"door_{s}" in c.got else c.front; m = skin & paint & on & ~used & (np.abs(x) > .55*half) & (np.abs(x)+w/2 > .85*half) & (V[0 if s == "left" else 1] > .3) & (c.hi[:, 2] < e+.25) & (c.lo[:, 2] > c.zf-1.) & (c.lo[:, 2] < c.zf+.05) & (c.hi[:, 2] > c.zf+.1) & (h > .2) & (d > .35) & (w < .95*half); put(f"fender_{s}", m, .6, least=.08)
    if "trim_outside" not in out:                         # long thin strips and frames around the side windows
        a = np.sort(c.size, 1); at = see & ~paint & ~used & (V[:3].max(0) > .35) & (np.abs(x) > .5*half) & (y > c.belt-.2) & (y < c.top+.05) & (z > c.front-.35) & (z < c.zr+.8) & (c.A < .12)
        m = twins(at & ((a[:, 2] > .3) & (a[:, 2] > 4.5*a[:, 1]) & (a[:, 1] < .3) & (a[:, 0] < .09) | (d > .35) & (h > .15) & (w < .25) & (c.A < .3*d*h) & (c.lo[:, 1] > c.belt-.1)), .06); put("trim_outside", m, .5, least=.012)


def riders(c, car, doc, lids, lamps, out, add):
    """letters and badges that lie on a part of the kit belong to it too: they come off with it"""
    logo = [c.got[k] for k in ("color_logo_front", "color_logo_rear") if k in c.got]
    if not logo: return
    L = c.L[np.concatenate(logo)]; a = c.area[np.concatenate(logo)]; n = len(c.n); isl = np.flatnonzero(np.bincount(L, a, n) > .5*c.A); best = {}
    for id in ("bumper_front", "bumper_rear", "spoiler", "splitter", "diffuser"):
        if id not in out: continue
        t = c.got[id]; t = t[~np.isin(c.L[t], isl)]; lo, hi = c.box(t) if len(t) else (np.full(3, 9.), np.full(3, -9.)); T = c.T[t]; below, over_ = T.min(1), T.max(1)
        for i in isl[((c.mid[isl] > lo-.03) & (c.mid[isl] < hi+.03)).all(1)]:
            q = c.mid[i]; r = float(c.size[i].max())/2; near = T[((below < q+r+.03) & (over_ > q-r-.03)).all(1)]
            if not len(near): continue
            e, f = near[:, 1]-near[:, 0], near[:, 2]-near[:, 0]; N = np.cross(e, f); far = np.abs(((q-near[:, 0])*N).sum(1))/np.maximum(np.linalg.norm(N, axis=1), 1e-12); over = ((near.min(1)-.01 <= q) & (near.max(1)+.01 >= q)); over[:, int(np.argmax(np.abs(N).sum(0)))] = True
            d = float(far[over.all(1)].min()) if over.all(1).any() else 9.
            if d < .025 and d < best.get(i, (9., ""))[0]: best[i] = d, id
    for id in {v[1] for v in best.values()}:
        t = np.concatenate([c.got[id], c.tris(np.array([i for i, v in best.items() if v[1] == id]))]); x = out[id]; add(id, t, x["sure"], x.get("note", ""), **{k: v for k, v in x.items() if k not in ("parts", "sure", "note")})


def seen(c):
    """the view from outside of this car, worked out once"""
    if getattr(c, "hull", None) is None: c.hull = _Hull(c)
    return c.hull

class _Hull:
    """what one sees of the car from outside: from both sides, above, below, front and rear, in cells of 2.5 cm.
    vis: for each of these six, the share of each island that lies outermost. seen: at least a tenth of it from any of them. above: how far it stands above the rest of the car right below it (m)"""
    def __init__(self, c, cell=.025):
        T = c.T.astype("f4"); n = len(c.n); s = T.sum(1); k = np.ceil(c.area/(cell*cell/3)).astype(int).clip(4, 4000); big = np.flatnonzero(k > 4); i = np.repeat(big, k[big]); j = np.arange(len(i))-np.repeat(np.cumsum(k[big])-k[big], k[big]); u, v = (j*.7548777+.5) % 1, (j*.5698403+.5) % 1; f = u+v > 1; u, v = np.where(f, 1-u, u).astype("f4")[:, None], np.where(f, 1-v, v).astype("f4")[:, None]      # large triangles get as many points as they cover cells: else one sees through them
        few = np.flatnonzero(k == 4); P = np.concatenate([(s[few]+3*T[few, q])/6 for q in range(3)]+[s[few]/3, T[i, 0]+u*(T[i, 1]-T[i, 0])+v*(T[i, 2]-T[i, 0])]); t = np.r_[np.tile(few, 4), i]; L = c.L[t]; A = (c.area/k)[t]; lo = P.min(0)-.05; size = np.ceil((P.max(0)+.05-lo)/cell).astype(int)
        open_ = ~np.array([g["kind"] == "glass" for g in c.g])[c.K][t]; best = np.zeros(len(P), bool); all_ = np.bincount(L, A, n)+1e-12; vis = []      # one looks through glass
        G = ((P-lo)/cell).astype(np.int32)
        for ax, signs in ((0, (-1, 1)), (1, (1, -1)), (2, (-1, 1))):
            a, b = [q for q in range(3) if q != ax]; at = G[:, a]*size[b]+G[:, b]
            for sign in signs:
                v = np.where(open_, P[:, ax]*sign, np.float32(-9)); far = np.full(size[a]*size[b], -9, "f4"); np.maximum.at(far, at, v); top = open_ & (v > far[at]-.02); best |= top; vis.append(np.bincount(L, A*top, n)/all_)
        self.vis = np.array(vis); self.seen = np.bincount(L, A*best, n)/all_ > .1
        # above: per cell of 5 cm the highest point, and the highest point of another island under it
        g = ((P[:, [0, 2]]-lo[[0, 2]])/.05).astype(np.int64); at = g[:, 0]*(size[2]+2)+g[:, 1]; key = at*65536+np.clip(((P[:, 1].max()-P[:, 1])*1e4).astype(np.int64), 0, 65535); order = np.argsort(key, kind="stable"); at_, L_, y = at[order], L[order], P[order, 1]
        first = np.r_[True, at_[1:] != at_[:-1]]; start = np.flatnonzero(first); cellno = np.cumsum(first)-1; own = L_[start][cellno]; rest = np.where(L_ != own, y, np.float32(-9)); gap = np.clip(y[start]-np.maximum.reduceat(rest, start), 0, .5)
        self.above = np.bincount(L_[start], gap, n)/np.maximum(np.bincount(L_[start], minlength=n), 1)
