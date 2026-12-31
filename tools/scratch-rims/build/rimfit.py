"""rimfit.py: how large a model's rim must be for the game's tire of that car, and which rim size item (slot 39d5e253) opens that tire just inside the rim.
  python rimfit.py            prints the table for all cars in tools/scratch-rims/cut with the tires of plugin/modded_bodies.txt
fit(corners, game) -> dict(item, front=dict(radial, axial, shift, hub, share, opening), rear=...)
  item: "<item>", or "<item>:<rear item>" when the axles want different shares; also the size field of the plugin's rim| line
  corners: "corners" of the cutter's rims.json; game: {"front": (tire radius, tire width), "rear": (...)} in metres, see game_tires()
  radial: factor for up and ahead; axial: factor along the axle; shift: metres outward after that (only when axial would leave AXIAL)
The opening is a fixed share of the tire's radius (measured: tools/scratch-rims/rimsizes.txt; for the rear alone rimsizes-rear.txt, slot 8cbb1281, then 39d5e253 counts for the front only)."""
import sys, json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
UNDER, LIP, AXIAL = .002, .002, (.7, 1.15)                    # opening at least this much smaller than the rim; outer edge this far inside the tire's outer face; how much a rim may be pressed or stretched
LAST = {"13302f57", "2154cba0", "9ec7c688", "e611c63c"}         # rear items at .7000: only when nothing else fits
SHARE = .828                                                   # rim / tire of a usual car, for a model whose tire could not be measured
def sizes(rear=False):
    """[(opening / tire radius, item)], smallest first, without the capped ones"""
    rows = [l.split() for l in (ROOT/"tools/scratch-rims"/("rimsizes-rear.txt" if rear else "rimsizes.txt")).read_text().splitlines() if l.strip()]
    return sorted((float(r[3]), r[0].zfill(8)) for r in rows if float(r[3]) < .95)
def largest(room, rear=False):
    fits = [s for s in sizes(rear) if s[0] <= room]; good = [s for s in fits if s[1] not in LAST] or fits
    if not good: raise ValueError(f"no rim size item opens the tire by only {room:.3f} of its radius")
    return good[-1]
def game_tires(items):
    """tire radius and width per axle from the items of a body line; launcher/fit.py knows them"""
    sys.path.append(str(ROOT/"launcher")); import fit as F
    R, Q, W = F.STOCK_R, None, F.STOCK_W
    for i in items:
        i = i.lower().zfill(8); R = next((r for r, k in F.RADII.items() if k and k == i), R); Q = next((r for r, k in F.REAR_ONLY.items() if k == i), Q); W = next((w for w, k in F.WIDTHS.items() if k == i), W)
    return {"front": (R, W), "rear": (Q or R, W)}
def fit(corners, game):
    out = {}; room = []
    for axle, c in (("front", "lf"), ("rear", "lr")):
        a, (R, W) = corners[c], game[axle]; tire = a.get("tire_radius") or a["rim_radius"]/SHARE; k = R/tire; rim = a["rim_radius"]*k; goal = W/2-LIP
        x = min(max(goal/a["lip_x"], AXIAL[0]), AXIAL[1]) if a["lip_x"] > .02 else 1.; shift = goal-a["lip_x"]*x
        out[axle] = dict(radial=k, axial=x, shift=0. if abs(shift) < 1e-6 else shift, rim=rim, lip=goal, face=a["face_x"]*x+shift, hub=a["hub_back_x"]*x+shift, tire=(R, W)); room.append((rim-UNDER)/R)
    (front, item), (back, _) = largest(room[0]), largest(room[1]); same = abs(front-back) < .003
    if not same: back, other = largest(room[1], True); item += ":"+other
    out["item"] = item
    for axle, share in (("front", front), ("rear", front if same else back)): out[axle].update(share=share, opening=share*game[axle][0])
    return out
def items_of(model):
    """the items of a car's body line, by the car's settings"""
    sys.path.append(str(ROOT/"launcher")); import steps; h = steps.model_hash(model)
    return next((l.split("|")[3].split(",") for l in (ROOT/"plugin/modded_bodies.txt").read_text(encoding="utf-8").splitlines() if l.startswith(f"body|{h}|")), None)
if __name__ == "__main__":
    for f in sorted((ROOT/"tools/scratch-rims/cut").glob("*/rims.json")):
        s = ROOT/"cars"/f.parent.name/"body.vehicle"; it = items_of(json.loads(s.read_text(encoding="utf-8-sig"))["model"]) if s.is_file() else None
        if it is None: print(f"{f.parent.name:19} not in the game's list"); continue
        r = fit(json.loads(f.read_text(encoding="utf-8"))["corners"], game_tires(it)); say = lambda q: f"{q['tire'][0]:.4f}x{q['tire'][1]:.3f} radial {q['radial']:.3f} axial {q['axial']:.3f} rim {q['rim']:.4f} open {q['opening']:.4f} ({q['share']:.2f})"
        print(f"{f.parent.name:18} {r['item']:17} F {say(r['front'])} | R {say(r['rear'])}")
