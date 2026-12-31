"""hatchglass.py <car>... [look]: the rear window of an SUV breaks and turns with the trunk, for finished cars (new ones get it from moving_parts.py).
Only body.vehicle changes: the window leaves the parts of the trunk and becomes "pane_rear", with "pane_on_trunk". "look": only says what it would do."""
import json, sys
from pathlib import Path
F = "src/vehicle-forge/"; sys.path[:0] = [F, F+"studio", F+"compiler", F+"research"]
import moving_parts as M
from glb_geometry import read_geometry_source
from reference_data import reference
look = "look" in sys.argv[1:]; ref = reference("phoenix_hi.zft")[1]
for car in (x for x in sys.argv[1:] if x != "look"):
    v = Path("cars")/car/"body.vehicle"; project = json.loads(v.read_text(encoding="utf-8-sig")); c = project["config"]; now = c.get("moving_parts", {})
    if now.get("pane_on_trunk"): print(car, "has it already"); continue
    doc, data = read_geometry_source(v.parent/project["source"]); panels, moving, notes, boxes = M.plan(doc, data, c, ref)
    if not moving.get("pane_on_trunk"): print(car, "| rear window:", "a part of the body" if "pane_rear" in moving["panes"] else "none of its own", "| trunk:", [k["node"] for k in c.get("panels", {}).get("trunk", [])][:9]); continue
    pane = moving["panes"]["pane_rear"]; old = [k["node"] for k in c["panels"]["trunk"]]; left = [n for n in old if n not in pane]
    print(car, "| window", pane, boxes["pane_rear"], "| trunk", left, "| was", old, "| hinge", now["hinges"].get("trunk"), "->", moving["hinges"].get("trunk"), "" if set(pane) <= set(old) else "  WINDOW WAS NOT IN THE TRUNK")
    if look or not left or not set(pane) <= set(old): continue
    c["panels"]["trunk"] = [{"node": n} for n in left]; now["panes"]["pane_rear"] = pane; now["pane_on_trunk"] = True      # hinge and all else as before
    new = Path(f"{v}.new"); new.write_text(json.dumps(project, indent=1), encoding="utf-8"); new.replace(v); print("   written")
