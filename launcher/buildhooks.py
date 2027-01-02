"""buildhooks.py: what the tool pages add to a build. steps.py calls run(); each page's data stands under its own key in launcher.json. Contract: tools/notes/workshop.md"""
import importlib
# (file without .py, its key in launcher.json). The file has any of these functions; each does nothing when doc has no such key, so cars without it are built byte for byte as before:
#   body(car, doc, say)            after prepare(), before the compiler: may change body.glb, body.vehicle, settings.json of the car. Returns a list of plain sentences (notes) or None
#   more_edits(car, doc, say)      before the body is changed: returns more edits (as doc["edits"]) for this build only, never saved
#   package(folder, car, doc, say) after the compiler: may change files in the package folder (and must write the checksums in package.json again)
#   lines(car, doc, hash, folder)  returns extra lines for modded_bodies.txt, each "word|<hash>|..."
HOOKS = [("rigdata", "rig"), ("collisiondata", "collisions"), ("destructiondata", "destruction"), ("handlingdata", "handling"), ("upgradedata", "upgrades"), ("audiodata", "audio"), ("lightsdata", "lights"), ("stancedata", "stance"), ("cockpitdata", "cockpit"), ("materialsdata", "materials"), ("curated", "curated"), ("partcolordata", "partcolors")]
KEYS = tuple(k for _, k in HOOKS)       # they count in steps.state_of: a change means "Build it again"

def run(stage, doc, *args):
    out = []
    for file, key in HOOKS:
        if not (doc or {}).get(key) and not (stage == "lines" and file == "curated" and doc): continue      # curated designs stand in liveries.json
        f = getattr(importlib.import_module(file), stage, None)
        if f: out += f(*args) or []
    return out
