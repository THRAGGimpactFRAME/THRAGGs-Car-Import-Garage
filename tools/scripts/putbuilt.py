"""putbuilt.py: installs every car that tools/logs/buildcars.txt lists as built into the car set, then into the LMB in RCB_LMB (the test copy). Stops when a car failed or a game runs. Afterwards: incopy.sh's plugin and probe.dll"""
import json, os, re, subprocess, sys
from pathlib import Path
P = Path(__file__).resolve().parents[2]; os.chdir(P); L = os.environ.get("RCB_LMB", "")
if "rehearsal" not in L: raise SystemExit("set RCB_LMB to the test copy first")
if "larp.exe" in subprocess.run(["tasklist"], capture_output=True, text=True).stdout.lower(): raise SystemExit("a game is running: nothing done")
sys.path.insert(0, "launcher"); import steps
rows = [l.strip() for l in open("tools/logs/buildcars.txt", encoding="utf-8")]
if rows[-1] != "done": raise SystemExit("the builds are not finished")
bad = [r for r in rows[:-1] if "exit 0" not in r or "FAILED" in r]
if bad: raise SystemExit("not built: "+"; ".join(bad))
for r in rows[:-1]:
    car, pk = r.split()[0], r.split("| ", 1)[1]; m = json.loads(Path("cars", car, "body.vehicle").read_text(encoding="utf-8-sig"))["model"]
    print(car, m, steps.run(steps.FORGE_RUN, "install", pk, m, "later", log=f"i-{car}.log").strip().splitlines()[-1][:120], flush=True)
print(steps.to_game(lambda *a, **k: None)[-500:])
