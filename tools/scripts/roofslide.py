"""roofslide.py <car folder>... [look]: the open sunroof lies on the roof behind it. A long glass pushed straight back would float where the roof falls away, so its tilt and its height
come from the roof's own curve there. Changes only the sunroof in lids.json (angle, slide), not the body; run it after moving_parts.py. "look": only says what it would write."""
import json, sys, numpy as np; from pathlib import Path
R = Path(__file__).resolve().parents[2]; sys.path[:0] = [str(R/"tools/scripts"), str(R/"tools/scratch-view"), str(R/"launcher")]; sys.path[1:1] = [str(R/"src/vehicle-forge"/k) for k in ("", "studio", "compiler", "research")]
import holes as H

def turn(f):
    from complex_drawable import scene_instances; from vehicle_scene import affine, compose; from reference_data import reference; from glb import Glb
    c = json.loads((f/"body.vehicle").read_text(encoding="utf-8-sig"))["config"]
    return np.array(compose(scene_instances(Glb(f/"body.glb").g, c, reference("phoenix_hi.zft")[1], placement_only=True), affine({"rotation": c["orientation"]})), float)

def heights(T, X, Y, top):
    """height of the triangles T (n,3,3) over the grid X x Y: the highest (top) or lowest one; nan = nothing there"""
    out = np.full((len(X), len(Y)), np.nan); lo, hi = T[:, :, :2].min(1), T[:, :, :2].max(1)
    for i, x in enumerate(X):
        A = T[(lo[:, 0] <= x) & (hi[:, 0] >= x)]; a, b = A[:, :, 1].min(1), A[:, :, 1].max(1)
        for j, y in enumerate(Y):
            t = A[(a <= y) & (b >= y)]
            if not len(t): continue
            p, u, v = t[:, 0], t[:, 1]-t[:, 0], t[:, 2]-t[:, 0]; d = u[:, 0]*v[:, 1]-u[:, 1]*v[:, 0]; ok = np.abs(d) > 1e-9; p, u, v, d = p[ok], u[ok], v[ok], d[ok]
            s = ((x-p[:, 0])*v[:, 1]-(y-p[:, 1])*v[:, 0])/d; w = (u[:, 0]*(y-p[:, 1])-u[:, 1]*(x-p[:, 0]))/d; on = (s >= -1e-6) & (w >= -1e-6) & (s+w <= 1+1e-6)
            if on.any(): z = p[on, 2]+s[on]*u[on, 2]+w[on]*v[on, 2]; out[i, j] = z.max() if top else z.min()
    return out

def lay(glass, roof, gap=.004, thick=0.):
    """(angle in degrees around x, slide) for the glass (n,3,3) of a sunroof that goes back onto the roof (m,3,3); None = no roof to lie on. The user wants it to go back, not up (2026-12-26): its top stays 4 mm above the skin, no more. It goes under roof bars and stops before an aerial."""
    lo, hi = glass.min((0, 1)), glass.max((0, 1)); mid, half, long = (lo[0]+hi[0])/2, (hi[0]-lo[0])/2, hi[1]-lo[1]; X = mid+np.linspace(-.7, .7, 7)*half; roof = roof[(roof[:, :, 2].max(1) > lo[2]-.6) & (roof[:, :, 1].min(1) < hi[1])]
    Z = np.arange(lo[1]-.95*long, lo[1]-.01, .03); z = heights(roof, X, Z, True); flat = z.copy()
    for a, row in zip(z, flat):                                # the skin alone: the middle one of the neighbours, where something stands on it
        for j in range(len(a)):
            w = a[max(0, j-6):j+7]; w = w[~np.isnan(w)]
            if len(w) and not np.isnan(a[j]): row[j] = min(a[j], np.median(w)+.008)
    with np.errstate(invalid="ignore"): up = z-flat > .018
    stands = up.any(0) & (up.sum(0) <= 4); back = .85*long      # over the whole width = a bar, in one place = an aerial
    if stands.any(): free = lo[1]-Z[stands].max()-.035; back = min(back, free) if free > .3*long else back
    Y = np.arange(lo[1]+.02, hi[1]-.02, .03); own = heights(glass, X, Y, True)-thick; under = np.full(own.shape, np.nan)
    for r, row in enumerate(flat): q = ~np.isnan(row); under[r] = np.interp(Y-back, Z[q], row[q], left=np.nan, right=np.nan) if q.sum() > 3 else np.nan
    ok = ~np.isnan(own) & ~np.isnan(under)
    if ok.sum() < 12: return None
    y = np.broadcast_to(Y, own.shape)[ok]; k = np.polyfit(y, (under-own)[ok], 1)[0]; angle = float(np.clip(np.degrees(np.arctan(k)), -9, 9)); a = np.radians(angle)
    c = (lo+hi)/2; r = np.c_[y-c[1], own[ok]-c[2]]; low = r[:, 0]*np.sin(a)+r[:, 1]*np.cos(a)+c[2]; return round(angle, 2), [0., -round(float(back), 3), round(float(np.percentile(under[ok]-low, 97)+gap), 3)]

def main():
    look = "look" in sys.argv; card = None
    for f in map(Path, [a for a in sys.argv[1:] if a != "look"]):
        L = json.loads((f/"lids.json").read_text(encoding="utf-8")); s = next((l for l in L if l["role"] == "sunroof"), None)
        if not s: print(f.name, "no sunroof"); continue
        nodes = set(json.loads((f/"body.vehicle").read_text(encoding="utf-8-sig"))["config"]["moving_parts"]["extra"]["sunroof"]["nodes"]); b = H.Body(f/"body.glb")
        try: A = turn(f); P = np.array(b.P, float)@A[:3, :3].T+A[:3, 3]; P = np.c_[P[:, 0], -P[:, 2], P[:, 1]]
        except KeyError:                                       # no wheels in the file: the joint lies in the middle of the sunroof, so that says where the car is
            P = np.array(b.P, float); P = np.c_[P[:, 0], -P[:, 2], P[:, 1]]; v = P[b.F[np.isin(b.N, [i for i, p in enumerate(b.parts) if p in nodes])]]; P += np.array(s["hinge"])-(v.min((0, 1))+v.max((0, 1)))/2
        on = np.isin(b.N, [i for i, p in enumerate(b.parts) if p in nodes]); T = P[b.F]; main = max(nodes, key=lambda n: np.isin(b.N, [i for i, p in enumerate(b.parts) if p == n]).sum()); G = T[np.isin(b.N, [i for i, p in enumerate(b.parts) if p == main])]      # the glass; its blind goes along, hidden in the roof
        lo, hi = G.min((0, 1)), G.max((0, 1)); new = lay(G, T[~on])
        if new is None: print(f.name, "nothing to lie on: stays", s["slide"]); continue
        c = (lo+hi)/2; h = np.array(s["hinge"]); a = np.radians(new[0]); d = h-c; turned = np.array([d[0], d[1]*np.cos(a)-d[2]*np.sin(a), d[1]*np.sin(a)+d[2]*np.cos(a)])+c; slide = [0., round(float(new[1][1]+turned[1]-h[1]), 3), round(float(new[1][2]+turned[2]-h[2]), 3)]      # the plugin turns it around its joint
        print(f"{f.name}: length {hi[1]-lo[1]:.2f} m, tilt {new[0]} degrees, slide {s['slide']} -> {slide}")
        if not look: s.update(axis=[1., 0., 0.], angle=new[0], slide=slide); (f/"lids.json").write_text(json.dumps(L, indent=1), encoding="utf-8")

if __name__ == "__main__": main()
