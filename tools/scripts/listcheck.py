"""listcheck.py [list file]: do the lines of the plugin's list (look, inside, pane, laser) name the materials the BUILT cars of tools/logs/buildcars.txt really have? Exit 1 when not: then nothing may be installed (29 Dec: 21 cars built without the laser tube, every number behind it was off by some)"""
import json, os, subprocess, sys
from pathlib import Path
P = Path(__file__).resolve().parents[2]; os.chdir(P); sys.path.insert(0, "launcher"); import steps
L = [l.strip() for l in open(sys.argv[1] if len(sys.argv) > 1 else "plugin/modded_bodies.txt", encoding="utf-8")]; bad = 0; KIND = ("look|", "inside|", "pane|", "laser|")
for r in [l.strip() for l in open("tools/logs/buildcars.txt", encoding="utf-8")]:
    if r == "done": continue
    car = r.split()[0]
    if "exit 0" not in r or "| FAILED" in r: print(car, "NOT BUILT", r[:120]); bad += 1; continue
    pk = r.split("| ", 1)[1]; h = steps.model_hash(json.loads(Path("cars", car, "body.vehicle").read_text(encoding="utf-8-sig"))["model"])
    new = {l for l in steps.run("matroles.py", pk, Path("cars", car, "body.glb"), log=f"mr-{car}.log").splitlines() if l.startswith(KIND)}
    old = {l for l in L if l.startswith(KIND) and l.split("|")[1] == h}
    miss = old-new; ok = not miss and any(l.startswith("laser|") for l in new); bad += not ok
    print(car, "ok" if ok else "DIFFERENT", len(old), "lines", "" if ok else [m[:70] for m in sorted(miss)][:3], flush=True)
print("ALL OK" if not bad else f"{bad} BAD"); sys.exit(bool(bad))
