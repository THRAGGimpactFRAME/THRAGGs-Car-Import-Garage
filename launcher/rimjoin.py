"""rimjoin.py <car folder> <folder of the finished cut> <tools folder> <size items, with commas>: the last step of a build: puts the model's own rims (rims.npz, rims.json of rimcut.py) into body.glb, body.vehicle, settings.json and rims-game.npz.
The work is done by addrims.py in the tools folder, on a copy in a folder of its own: the car's files change only when all of it worked."""
import json, os, shutil, sys, tempfile
from pathlib import Path
car, cut, tools, items = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), Path(sys.argv[3]).resolve(), sys.argv[4].split(",")
sys.path.insert(0, str(tools)); import addrims
FILES = ("body.glb", "body.vehicle", "settings.json")
with tempfile.TemporaryDirectory(prefix="rims-") as t:
    t = Path(t); [shutil.copyfile(car/n, t/n) for n in FILES]; was = json.loads((t/"body.vehicle").read_text(encoding="utf-8-sig"))
    addrims.rimfit.items_of = lambda model: items               # the sizes this car gets, not those of the list in the game
    addrims.add(t, cut, was["model"], high="swap", keepname=True)
    p = json.loads((t/"body.vehicle").read_text(encoding="utf-8")); p.update({k: was[k] for k in ("model", "name", "modelName") if k in was}); (t/"body.vehicle").write_text(json.dumps(p, indent=1), encoding="utf-8")
    s = json.loads((t/"settings.json").read_text(encoding="utf-8")); s.pop("rim_of", None); (t/"settings.json").write_text(json.dumps(s, indent=1), encoding="utf-8")
    for n in ("rims-game.npz", *FILES): shutil.copyfile(t/n, car/(n+".new"))
for n in ("rims-game.npz", *FILES): os.replace(car/(n+".new"), car/n)
print("rims joined", s["rim_item"])
