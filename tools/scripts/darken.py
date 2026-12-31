# darken.py <car> <part> <material>: a part that pokes through a lining gets the same dark material as the inner sides (Challenger: interior_secondawdawd "vehicle_mesh tc-alckb"). Run after closeholes.py --bays.
import sys, os; sys.path.insert(0, os.path.dirname(__file__)); import closeholes as C
from pathlib import Path
car, part, mat = sys.argv[1:4]; f = Path(__file__).parents[2]/"cars"/car/"body.glb"; glb = C.H.Body(f).glb; g = glb.g; n = 0
dark = next(i for i, m in enumerate(g["materials"]) if m.get("name") == C.H.BACK)
for x in g["nodes"]:
    if x.get("name") == part and "mesh" in x:
        for p in g["meshes"][x["mesh"]]["primitives"]:
            if g["materials"][p["material"]].get("name") == mat: p["material"] = dark; n += 1
if n: glb.save(f)
print(n, "pieces made dark")
