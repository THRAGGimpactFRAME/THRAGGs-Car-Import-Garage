"""checks.py: what to look at before a car is built: [(stops the build?, sentence, button text, number of the page, "out" = the list of what is in the game, or "optional" = the optional parts on the page Parts)]"""
import shutil
import steps
CAR, COLORS, PARTS, WHEELS, LIVERIES, IDENTITY = range(6)      # the pages of the window; app.py counts the same way


def problems(car, doc, liveries, gaps=None, engine="", here=None, running=None, optional=""):
    out = []; hand = doc.get("hand"); here = steps.installed() if here is None else here; add = lambda *a: out.append(a)
    if steps.game_running() if running is None else running: add(True, "GTA 6 is running. Close the game first: building needs its memory.", "", None)
    try: room = shutil.disk_usage(steps.ROOT).free/1e9
    except OSError: room = 99
    if room < 2: add(True, f"Only {room:.1f} GB are free on the disk. Building a car needs 2 GB.", "", None)
    if doc.get("model") not in here and len(here) >= steps.MAX: add(True, f"All {steps.MAX} places in the game are taken. One model has to come out before a new one can go in.", "Choose what to take out", "out")
    if not hand:
        if not (doc.get("name") or "").strip(): add(True, "The car has no name yet.", "Give it a name", IDENTITY)
        if not doc.get("host"): add(True, "No GTA 6 car is chosen yet. Your car becomes a variant of it.", "Choose it", IDENTITY)
        if not doc.get("paint") and not any(e["do"] == "paint" for e in doc.get("edits", [])): add(True, "No part has the body color yet, so the car could not be painted in the mod shop.", "Open Colors", COLORS)
        if engine: add(False, engine, "Open the engine", PARTS)
        if optional: add(False, optional, "Open the optional parts", "optional")
        for end, name in (("f", "front"), ("r", "rear")):
            g = [v for k, v in (gaps or {}).items() if k.endswith(end) and v]; low = lambda k: min((x[k] for x in g if x.get(k) is not None), default=0)
            if low("inside") < -.015: add(False, f"The {name} wheels stick out {abs(low('inside'))*100:.0f} cm at the side.", "Open Wheels", WHEELS)
            if low("above") < -.02: add(False, f"The {name} wheels go {abs(low('above'))*100:.0f} cm into the body.", "Open Wheels", WHEELS)
    for l in liveries:
        if not (car/l["image"]).is_file(): add(True, f"The picture of \"{l.get('design') or 'a livery'}\" is missing. Remove it on the page and add it again.", "Open Liveries", LIVERIES)
    return out


NOTE_PAGE = (("the game's rims", WHEELS, "Open Wheels"), ("wheel", WHEELS, "Open Wheels"), ("tire", WHEELS, "Open Wheels"), ("livery", LIVERIES, "Open Liveries"), ("logo", COLORS, "Open Colors"), ("badge", COLORS, "Open Colors"), ("body color", COLORS, "Open Colors"), ("paint", COLORS, "Open Colors"), ("name", IDENTITY, "Open Identity"), ("brand", IDENTITY, "Open Identity"), ("year", IDENTITY, "Open Identity"), ("gta 6 car", IDENTITY, "Open Identity"))
def page_of(note, kinds):
    """(page, button text, id of the part or None): where a sentence of doc["notes"] belongs"""
    t = note.lower(); hit = max((k for k in kinds if k["name"].lower() in t), key=lambda k: len(k["name"]), default=None)
    if hit: return PARTS, f"Open \"{hit['name']}\"", hit["id"]
    for word, page, name in NOTE_PAGE:
        if word in t: return page, name, None
    return PARTS, "Open Parts", None
