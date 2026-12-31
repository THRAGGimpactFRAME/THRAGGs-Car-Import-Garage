"""lodtry.py <car>... : counts triangles per zone and in total for each detail level, straight from cars/<car>/body.glb through parts() (no textures, seconds instead of minutes; lamps are thinned here but not in a real build)"""
import sys; sys.path[0].endswith("scripts") and sys.path.append(sys.path.pop(0))   # own folder last: a script here may be named like one of Python's own
import sys, os, time, json, itertools; from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]; F = ROOT/"src/vehicle-forge"; sys.path[:0] = [str(F), str(F/"studio"), str(F/"compiler"), str(F/"research")]
if os.environ.get("LODDEV"): sys.path.insert(0, os.environ["LODDEV"])   # a copy of the compiler files being worked on
import complex_drawable as C; from glb_geometry import read_geometry_source; from reference_data import reference
if __name__ == "__main__":
    for car in [a for a in sys.argv[1:] if a != "-z"]:
        d, b = read_geometry_source(ROOT/f"cars/{car}/body.glb"); cfg = json.loads((ROOT/f"cars/{car}/body.vehicle").read_text(encoding="utf-8"))["config"]
        for name, suffix, grid, level in (("_hi", "_hi", 0, 0), ("_mid 15 m", "_mid", .025, 0), ("_mid 30 m", "_mid", .025, 1), ("far", "", .08, 0)):
            ref = reference(cfg.get("donor", "phoenix")+suffix+".zft")[1]; t = time.time(); r = {}; n = points = 0
            for pts, ns, uv, ix, bone, slot in C.parts(d, b, cfg, ref, grid, level=level): r[slot] = r.get(slot, 0)+len(ix)//3; n += 1; points += len(pts)
            z = {d["materials"][k]["name"][14:]: v for k, v in r.items() if d["materials"][k]["name"].startswith(("carpaint zone", "carpaint liv"))}
            print(f"{car} {name:10} triangles {sum(r.values()):7} points {points:7} parts {n} ({time.time()-t:.0f} s)  zones {sum(z.values())}", z if "-z" in sys.argv else "", flush=True)
