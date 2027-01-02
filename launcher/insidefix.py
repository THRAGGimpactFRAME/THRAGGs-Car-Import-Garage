"""insidefix.py: the button "Sort the inside better" of the page Parts: what the search took for Seats, Dashboard and Trim, looked through once more.

The build sorts by shape alone (tools/scripts/lightglass.py). Here the parts that were found by now help: what lies inside a seat belongs to the seat; roof posts, door seals and pieces of the doors are no dashboard;
pedals and the glass of the inside mirror keep their own color; a small piece in the middle of the console takes the console's color. Only surfaces that have one of the three colors already are moved.
The result is kept as a choice by hand (doc["select"]), so the build takes it, and one Undo takes it back. better() knows no window."""
import re
import numpy as np
from ui import Latest, button

ZONES = ("color_seats", "color_dashboard", "color_trim"); NONE, SEATS, DASH, TRIM = range(4)
SEAT = ("seat_left", "seat_right", "seats_rear"); HELP = (*SEAT, "steering_wheel", "gauges", "screen")
NOSEAT = re.compile(r"carpet|floor(?!l)|belt|pillar|headliner|roof|buckle", re.I); OWN = re.compile(r"pedal|mirror|buckle|glass", re.I)


def better(s, zone, have):
    """zone: number of the color (0 none) of each triangle of the scene s; have: {role: triangles}; -> (new zones, how many pieces changed)"""
    on = np.flatnonzero(zone); new = zone.copy()
    if not len(on): return new, 0
    lab = np.zeros(len(s.tri), np.int64); names, at = [], 0
    for i, p in enumerate(s.pieces):
        if not zone[p.start:p.start+p.count].any(): continue
        l = np.asarray(s._island_labels(i)); k = int(l.max())+1; lab[p.start:p.start+p.count] = l+at; at += k; names += [(str(p.node), s.material(p.material).name)]*k
    used, L = np.unique(lab[on], return_inverse=True); n = len(used); names = [names[u] for u in used]; T = s.pos[s.tri[on]].astype(float); N = np.cross(T[:, 1]-T[:, 0], T[:, 2]-T[:, 0]); A = np.linalg.norm(N, axis=1)/2
    lo, hi = np.full((n, 3), 9e9), np.full((n, 3), -9e9); np.minimum.at(lo, L, T.min(1)); np.maximum.at(hi, L, T.max(1)); size, mid = hi-lo, (lo+hi)/2; area = np.bincount(L, A, n)+1e-12; back = np.bincount(L, np.abs(N[:, 2])/2, n)/area
    was = np.stack([np.bincount(L, A*(zone[on] == z), n) for z in range(4)], 1).argmax(1); to = was.copy(); word = lambda r, k=slice(None): np.array([bool(r.search(" ".join(x[k]))) for x in names])
    box = lambda t: (s.pos[s.tri[t]].reshape(-1, 3).min(0), s.pos[s.tri[t]].reshape(-1, 3).max(0)); door = np.array(["door" in x[0].lower() for x in names]); noseat = word(NOSEAT)
    to[door & (was == DASH)] = TRIM
    wheel = have.get("steering_wheel", ())
    if len(wheel):
        a, b = box(wheel); o = (a+b)/2; isw = np.zeros(n, bool); isw[L[np.isin(on, wheel)]] = True; d = mid-o; dash = (to == DASH) & ~isw
        to[dash & ((d[:, 1] > .27) | (hi[:, 1]-o[1] > .48) | (size[:, 1] > .5) & (np.abs(mid[:, 0]) > .55))] = TRIM                          # posts, frame of the windscreen, seals, mirror
        console = (to == TRIM) & (np.abs(mid[:, 0]) < .12) & (size[:, 0] < .6) & (size[:, 2] > .35) & (d[:, 1] < -.05) & (d[:, 2] > -.3)
        there = dash & (to == DASH) & (np.abs(mid[:, 0]) < .2) & (d[:, 1] < -.12) & (d[:, 2] > -.05)
        for i in np.flatnonzero(console):                                                      # all of what stands on it, or nothing: no patchwork
            fits = there & (lo > lo[i]-.02).all(1) & (hi[:, [0, 2]] < hi[i, [0, 2]]+.02).all(1) & (hi[:, 1] < hi[i, 1]+.15) & (size.max(1) < .3)
            if fits.any() and area[fits].sum() > .9*area[there].sum(): to[fits] = TRIM
        to[(was != SEATS) & ~isw & (np.abs(d[:, 0]) < .3) & (d[:, 1] > -.62) & (d[:, 1] < -.25) & (d[:, 2] > -.75) & (d[:, 2] < -.15) & (size.max(1) < .24) & (size[:, 0] < .14) & (size[:, 1] > .05)] = NONE      # pedals
        to[(np.abs(mid[:, 0]) < .16) & (size[:, 0] > .14) & (size[:, 0] < .34) & (size[:, 1] > .035) & (size[:, 1] < .12) & (size[:, 2] < .1) & (back > .85) & (d[:, 1] > .18) & (np.abs(d[:, 2]) < .4)] = NONE      # glass of the mirror
    ahead = mid[:, 2] < (o[2]+.1 if len(wheel) else -9e9); keep = np.zeros(n, bool); keep[L[np.isin(on, np.concatenate([np.asarray(have.get(r, ()), int) for r in ("steering_wheel", "gauges", "screen")]))]] = True
    for r in SEAT:
        t = have.get(r, ())
        if not len(t) or (zone[t] == SEATS).mean() < .4: continue
        p = s.pos[s.tri[t]].reshape(-1, 3); a, b = np.percentile(p, 1, 0)-.015, np.percentile(p, 99, 0)+.015; mine = np.zeros(n, bool); mine[L[np.isin(on, t)]] = True; flat = (size[:, 1] < .03) & (lo[:, 1] < a[1]+.05)
        to[~noseat & ~door & ~flat & ~ahead & ~keep & (was != NONE) & (area < .5) & (mine | (lo > a-.01).all(1) & (hi < b+.01).all(1))] = SEATS
    to[word(OWN)] = NONE; diff = to != was; m = diff[L]; new[on[m]] = to[L[m]]; return new, int(diff.sum())


class Sorter:
    """the button, and what it does; page: PickPage"""
    def __init__(self, page): self.p = page; self.job = Latest(); self.button = button("Sort the inside better", self.go, tip_="Looks through seats, dashboard and trim once more with the parts that were found: posts, pedals, seat pieces. One Undo takes it back.")
    def go(self):
        p = self.p; w = p.w; s = w.view.scene; d = w.doc
        if not s or not d: return
        if p.waiting(): return w.hint("The search is still running. Try it again when it is done.")
        import pick
        lists = {r: pick.Choice(s, p.parts(r)).numbers() for r in (*ZONES, *HELP)}; zone = np.zeros(len(s.tri), np.int8)
        for z, r in enumerate(ZONES, 1): zone[lists[r]] = z
        if not zone.any(): return w.hint("No seats, dashboard or trim were found in this car.")
        self.button.setEnabled(False); before = d.get("select")
        def done(r):
            self.button.setEnabled(True)
            if w.doc is not d or w.view.scene is not s: return
            if not isinstance(r, tuple): return w.hint("That did not work. Your car stays as it was.")
            new, n = r
            if not n: return w.hint("Seats, dashboard and trim are sorted well already.")
            sel = d.setdefault("select", {})
            for z, k in enumerate(ZONES, 1):
                if (zone[new != zone] == z).any() or (new[new != zone] == z).any(): sel[k] = dict(auto=False, parts=pick.Choice.of(s, np.flatnonzero(new == z)).parts())
            p.changed(); p.choose(p.role) if p.role else None; w.hint(f"{n} piece{'s' if n != 1 else ''} moved. Undo takes it back.")
        def work():
            try: return better(s, zone, lists)
            except Exception: import traceback; traceback.print_exc()
        self.job.ask(work, done)
