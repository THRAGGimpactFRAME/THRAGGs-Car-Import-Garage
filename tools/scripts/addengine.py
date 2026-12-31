"""addengine.py <car> <engine id> [look]: puts an engine of launcher/engines into the finished body of a hand-made car (cars/<car>/body.glb), as big as fits under the closed hood.
Loose boxes in its way go. "look": only says what it would do. Last step, after closeholes.py --bays; running it again replaces the engine."""
import json, sys; from pathlib import Path
R = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(R/"launcher")); import edits, engine
car, eid = sys.argv[1:3]; f = R/"cars"/car/"body.glb"; hood = {x["node"] for x in json.loads((R/"cars"/car/"body.vehicle").read_text(encoding="utf-8-sig"))["config"]["panels"]["hood"]}
g = edits.Glb(f); parts = [(x["name"], p.get("material", -1), None) for x in g.g["nodes"] if x.get("name") in hood and "mesh" in x for p in g.g["meshes"][x["mesh"]]["primitives"]]; print("hood", sorted(hood), len(parts))
room = engine.room(f, parts, own=[]); q = engine.fit(eid, room); print(q, engine.clip(eid, room, q["at"], q["scale"], q["turn"])[1]); away = engine.in_the_way(f, parts, eid, q["at"], q["scale"], q["turn"], [])
print("away", [(a["node"], g.g["materials"][a["mat"]]["name"], None if a["tris"] is None else sum(b-c+1 for c, b in a["tris"])) for a in away])
if len(sys.argv) < 4:
    keep = [a for a in away if "inner side" not in g.g["materials"][a["mat"]]["name"]]; tmp = f.with_name("body-engine.glb")
    if keep: edits.change(g, [dict(node=a["node"], mat=a["mat"], tris=a["tris"], do="hide") for a in keep], {}, [])
    edits.add_engine(g, dict(id=eid, at=q["at"], scale=q["scale"], turn=q["turn"])); g.save(tmp); tmp.replace(f); print("engine in")
