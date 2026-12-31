"""bumpers.py <car>... [--to <folder>]: bumpers that come off, for finished cars (new ones get them from moving_parts.py). Splits them off in body.glb (loose_parts.py),
closes their backs, and writes their names into body.vehicle; nothing else in there changes. Old files: backups/2026-12-26_before-bumpers/<car>/. Can be run again."""
import json, shutil, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]; F = ROOT/"src/vehicle-forge"; sys.path[:0] = [str(F), str(F/"studio"), str(F/"compiler"), str(F/"research"), str(ROOT/"tools/scripts")]
KEEP = ROOT/"backups/2026-12-26_before-bumpers"


def run(car, to=None):
    import moving_parts as M, closeholes
    from loose_parts import pull_off
    from glb_geometry import read_geometry_source
    from reference_data import reference
    ref = reference("phoenix_hi.zft")[1]; d = ROOT/"cars"/car
    if to: d = Path(to)/car; d.mkdir(parents=True, exist_ok=True); [shutil.copy2(ROOT/"cars"/car/n, d) for n in ("body.glb", "body.vehicle")]
    elif not (KEEP/car/"body.glb").exists(): (KEEP/car).mkdir(parents=True, exist_ok=True); [shutil.copy2(d/n, KEEP/car) for n in ("body.glb", "body.vehicle")]
    v = d/"body.vehicle"; project = json.loads(v.read_text(encoding="utf-8-sig")); glb = d/project["source"]; config = project["config"]; print(car, flush=True)
    if not pull_off(glb, project, ref): print("    nothing new"); return
    doc, data = read_geometry_source(glb); _, moving, notes, _ = M.plan(doc, data, config, ref); [print("   ", n) for n in notes if n.startswith(("bumper", "fender"))]
    config["moving_parts"]["loose"] = moving["loose"]; new = Path(f"{v}.new"); new.write_text(json.dumps(project, indent=1), encoding="utf-8"); new.replace(v)
    closeholes.panels(d, only=("bumper_front", "bumper_rear")); print("    comes off:", ", ".join(moving["loose"]), flush=True)


if __name__ == "__main__":
    a = sys.argv[1:]; to = None
    if "--to" in a: i = a.index("--to"); to = a[i+1]; del a[i:i+2]
    for c in a: run(c, to)
