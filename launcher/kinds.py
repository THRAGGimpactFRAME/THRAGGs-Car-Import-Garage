"""kinds.py: the table behind the page "Parts": which parts a car can have, in which group they are shown, their colors on the car, and what the search says about them.
The tables come from steps.py (PART_KINDS, find_parts, BODY_OPTIONS, body_found); without them the first launcher's own list is used."""
import colorsys, json, traceback
import steps
GROUPS = ["Openings", "Glass", "Lamps", "Inside", "Colors", "Outside", "Body kit"]
OLD = [("door_left", "Left door", "Openings", "left"), ("door_right", "Right door", "Openings", "right"), ("door_left_rear", "Left rear door", "Openings", "left"), ("door_right_rear", "Right rear door", "Openings", "right"), ("hood", "Hood", "Openings", ""), ("trunk", "Trunk", "Openings", ""), ("sunroof", "Sunroof", "Openings", ""),
       ("glass_front", "Glass over the front lamps", "Lamps", ""), ("glass_rear", "Glass over the rear lamps", "Lamps", ""), ("light_front", "Light of the front lamps", "Lamps", ""), ("light_rear", "Light of the rear lamps", "Lamps", ""), ("engine", "Engine", "Outside", "")]
LIDS = ("door_left", "door_right", "door_left_rear", "door_right_rear", "hood", "trunk", "sunroof", "roof")
COLOR = {"door_left": (.10, .65, 1.), "door_right": (.10, .65, 1.), "hood": (1., .62, .10), "trunk": (.72, .38, 1.), "sunroof": (.15, .85, .75), "roof": (.95, .40, .65), "door_left_rear": (.35, .85, .30), "door_right_rear": (.35, .85, .30), "engine": (1., .30, .25), "glass_front": (.20, .80, 1.), "light_front": (1., .88, .20), "glass_rear": (.20, .80, 1.), "light_rear": (1., .30, .70)}
HELP = {"glass_front": "The clear cover of the front lamps. The mod shop can tint it.", "light_front": "What glows inside the front lamps. Its color, and turning one side off, work in the mod shop.", "glass_rear": "The clear or red cover of the rear lamps. The mod shop can tint it.", "light_rear": "What glows red inside the rear lamps.", "engine": "The engine that comes with the file.",
        "sunroof": "The glass in the roof that slides open.", "roof": "The part of the roof that folds away.", "color_paint": "What gets the color you pick in the game's mod shop.", "color_paint2": "What does not take the body color. Picked parts keep a color of their own; the mod shop has no page for it yet.", "color_grille": "The main grille. Pick it by hand and the page \"Grille Color\" of the mod shop colors it. A picture on it is replaced by plain paint.", "color_mesh": "The mesh in the lower and side openings of the front bumper. The mod shop colors it on the page \"Front Bumper Grille Color\". It starts black.", "color_logo_front": "The logo at the front. Pick it by hand, or use the logo search, and the page \"Brand Logo\" colors it.", "color_logo_rear": "The logo at the back. Pick it by hand, or use the logo search, and the page \"Brand Logo\" colors it.", "seats_rear": "Picked parts get the color of the page \"Seats\".", "seat_left": "Where the driver sits.", "seat_right": "Where the passenger sits.", "steering_wheel": "It turns when you steer.", "handle_left": "Where the hand goes when somebody opens the door.", "handle_right": "Where the hand goes when somebody opens the door.", "exhaust_left": "Where the smoke comes out. The mod shop colors it on the page \"Exhaust Color\".", "exhaust_right": "Where the smoke comes out. The mod shop colors it on the page \"Exhaust Color\".", "color_seats": "What the page \"Seats\" of the mod shop colors.", "color_dashboard": "What the page \"Dashboard\" of the mod shop colors.", "color_trim": "What the page \"Trim\" of the mod shop colors."}
BODY = [dict(id="doors", name="Doors", help="How many doors open. With 2, the rear doors belong to the body.", choices=[("auto", "As in the car file"), ("2", "2 doors"), ("4", "4 doors")]),
        dict(id="rear_doors", name="Rear doors open", help="Which edge of the rear doors has the hinge.", choices=[("auto", "As in the car file"), ("normal", "The normal way"), ("back", "Backwards")]),
        dict(id="sunroof", name="Sunroof", help="A glass roof that slides open.", choices=[("auto", "As in the car file"), ("yes", "Opens"), ("no", "Stays closed")]),
        dict(id="roof", name="Roof", help="A roof that stays, that opens, or none.", choices=[("auto", "As in the car file"), ("fixed", "Fixed roof"), ("opens", "Convertible: the roof opens"), ("off", "No roof")])]


def _table():
    t = [dict(id=i, name=n, group=g, side=s, used=True, pick=True) for i, n, g, s in OLD]
    try:
        new = [dict(id=k["id"], name=k["name"], group=k.get("group") if k.get("group") in GROUPS else "Outside", side=k.get("side") or "", used=bool(k.get("used")), pick=bool(k.get("pick", k.get("used")))) for k in getattr(steps, "PART_KINDS", None) or ()]
        if new: t = new
    except (KeyError, TypeError): traceback.print_exc()
    if not any(k["id"] == "roof" for k in t):       # until the build knows a roof that opens, a choice is only kept
        known = "roof" in getattr(steps, "WORD", {}); at = max((i for i, k in enumerate(t) if k["group"] == "Openings"), default=-1)+1; t.insert(at, dict(id="roof", name="Roof", group="Openings", side="", used=known, pick=known))
    return t
KINDS = _table(); OF = {k["id"]: k for k in KINDS}; OPTIONS = getattr(steps, "BODY_OPTIONS", None) or BODY
def _color(i): h = (i*.381966) % 1.; return colorsys.hsv_to_rgb(h, .62 if i % 2 else .8, 1.)
for _i, _k in enumerate(KINDS): COLOR.setdefault(_k["id"], _color(_i))
NAMES = {k["id"]: k["name"] for k in KINDS}

def other(id):
    """the same part on the other side of the car, or None"""
    a = id.replace("left", "\0").replace("right", "left").replace("\0", "right"); return a if a != id and a in OF else None
def as_parts(x):
    """parts in every form a search may give them -> [{"node", "mat", "tris"}]"""
    out = []
    for p in (x.get("parts") or x.get("tris") or []) if isinstance(x, dict) else x or []:
        if isinstance(p, dict): out.append(dict(node=p["node"], mat=p["mat"], tris=p.get("tris")))
        elif len(p) == 3: out.append(dict(node=p[0], mat=p[1], tris=p[2]))
    return out

def body(doc):
    if hasattr(steps, "body_of"): return steps.body_of(doc)
    b = doc.get("body") or {}; return {o["id"]: b[o["id"]] if b.get(o["id"]) in [v for v, _ in o["choices"]] else o["choices"][0][0] for o in OPTIONS}
def set_body(doc, id, value):
    """one choice of the kind of body; -> a short line when it changed another one. A car has a sunroof or a roof that opens, not both"""
    b = body(doc); b[id] = value; say = ""
    if id == "sunroof" and value == "yes" and b.get("roof") in ("opens", "off"): b["roof"] = "fixed"; say = "The roof is fixed now: a car has a sunroof or a roof that opens, not both."
    if id == "roof" and value in ("opens", "off") and b.get("sunroof") != "no": b["sunroof"] = "no"; say = "The sunroof is off now: a car has a sunroof or a roof that opens, not both."
    first = {o["id"]: o["choices"][0][0] for o in OPTIONS}
    if b == first: doc.pop("body", None)
    else: doc["body"] = b
    return say
def body_now(doc, found):
    """what the car really gets: the choice, or what the search found"""
    b = body(doc); f = {k: v[0] if isinstance(v, (tuple, list)) else v for k, v in (found or {}).items()}; return {k: f.get(k, v) if v == "auto" else v for k, v in b.items()}
def summary(doc, found):
    b = body_now(doc, found); t = [{"2": "2 doors", "4": "4 doors"}.get(b.get("doors"), "")]
    if b.get("doors") != "2" and b.get("rear_doors") == "back": t.append("rear doors open backwards")
    t.append({"yes": "sunroof", "no": "no sunroof"}.get(b.get("sunroof"), "")); t.append({"fixed": "fixed roof", "opens": "convertible", "off": "no roof"}.get(b.get("roof"), "")); return ", ".join(x for x in t if x)
def left_out(doc, found):
    """the parts that this kind of body does not have"""
    b = body_now(doc, found); out = set()
    if b.get("doors") == "2": out |= {"door_left_rear", "door_right_rear", "window_left_rear", "window_right_rear"}
    if b.get("sunroof") == "no": out.add("sunroof")
    if b.get("roof") not in ("opens", "off"): out.add("roof")
    return out


def search(car, doc, first=None, live=lambda: True):
    """the automatic search: {"roles": {id: parts}, "hinges", "notes", "sure": {id: 0..1}, "say": {id: note}, "body": {...}}; first(result) is called as soon as doors and lamps are known; live() False = nobody waits for it any more"""
    if doc.get("hand"):                                      # a ready-made car: what it has is known, nothing is guessed
        import handcar
        out = handcar.search(car, doc); out["roles"] = {k: as_parts(v) for k, v in out["roles"].items() if k in OF}
        if first: first(json.loads(json.dumps(out)))
        return out if live() else None
    import detect
    plain = {k: v for k, v in doc.items() if k != "body"}
    big = steps.odd_size(doc)
    if big: return unmeasured(car, plain, big, live)
    def made(r): return dict(roles={k: as_parts(v) for k, v in r["roles"].items()}, hinges=r["hinges"], notes=list(r["notes"]), sure={k: 1. for k, v in r["roles"].items() if v}, say={}, body={}, paint=[], full=False, failed=bool(r.get("failed")), why=r.get("why", ""), odd=bool(r.get("turned")))
    r = detect.everything(car, plain, early=lambda r: first(made(r)) if first and live() else None, later=True)
    if not live(): return None
    parts, broke = {}, None
    if hasattr(steps, "find_parts"):
        try: parts = steps.find_parts(car, dict(plain, select={}), partial=True)
        except Exception as e: traceback.print_exc(); broke = e
    r.pop("engine")(); out = made(r)                          # the engine was looked for meanwhile
    if broke: out["failed"] = True; out["why"] = out["why"] or detect.why(broke, "other parts")   # the page says "search failed", not "not in this file"
    if parts:
        try:
            for k, x in parts.items():
                if k not in OF: continue
                p = as_parts(x)
                if p and not out["roles"].get(k): out["roles"][k] = p
                out["sure"][k] = float(x.get("sure", 1)) if isinstance(x, dict) else 1.; out["say"][k] = (x.get("note") or "") if isinstance(x, dict) else ""
        except Exception: traceback.print_exc(); out["failed"] = True
    if not doc.get("paint"):                                 # nothing has the body color yet: what the file itself calls paint
        try:
            out["paint"] = steps.body_paint(car, doc.get("exclude"))
            if out["paint"] and not out["roles"].get("color_paint"): out["roles"]["color_paint"] = paint_parts(car, doc, out["paint"]); out["sure"]["color_paint"] = .9
        except Exception: traceback.print_exc()
    if not live(): return None
    out["body"] = search_body(car, doc, out)
    if out["odd"]:                                         # front and back or left and right may be swapped: nothing found by shape is sure
        for k, v in out["roles"].items():
            if v and k != "color_paint": out["sure"][k] = min(out["sure"].get(k, .5), .5); out["say"][k] = TURNED
    out["full"] = True; return out
TURNED = "The car in this file seems turned or mirrored, so front and back or left and right may be swapped. Please check it."
def unmeasured(car, doc, why, live):
    """a car file of the wrong size: only what needs no measure, the lamps and the body color"""
    out = dict(roles={}, hinges={}, notes=[why], sure={}, say={}, body={}, paint=[], full=True, failed=True, why=why, odd=True)
    try:
        for k, v in steps.lamps(car, dict(doc, select={})).items():
            if k != "notes" and v: out["roles"][k] = as_parts(v); out["sure"][k] = .5; out["say"][k] = "Please check it: the size of this car file is wrong."
    except Exception: traceback.print_exc()
    try:
        mats = doc.get("paint") or steps.body_paint(car, doc.get("exclude"))
        if mats: out["paint"] = [] if doc.get("paint") else mats; out["roles"]["color_paint"] = paint_parts(car, doc, mats); out["sure"]["color_paint"] = .9
    except Exception: traceback.print_exc()
    return out if live() else None
def paint_parts(car, doc, mats):
    """every piece of the car with one of these materials, as parts"""
    import glb
    f = glb.Glb(steps.Path(car)/"vehicle.glb"); off = set(doc.get("exclude") or ()); seen = {(x.get("name"), p.get("material", -1)) for x, _, wheel in f.walk() if "mesh" in x and not wheel and x.get("name") not in off for p in f.g["meshes"][x["mesh"]]["primitives"]}; return [dict(node=n, mat=m, tris=None) for n, m in sorted(seen, key=str) if m in mats]
def search_body(car, doc, found):
    """what "as in the car file" means for this car: {id: (value, note)}, and the roof when it has to open"""
    r = {}
    if hasattr(steps, "body_found"):
        try: r = {k: tuple(v) for k, v in steps.body_found(car, doc).items()}
        except Exception: traceback.print_exc()
    have = found["roles"]; rear = bool(have.get("door_left_rear") or have.get("door_right_rear")); r.setdefault("doors", ("4" if rear else "2", "" if rear else "No rear doors were found in this car file.")); r.setdefault("sunroof", ("yes" if have.get("sunroof") else "no", "" if have.get("sunroof") else "No sunroof was found in this car file.")); r.setdefault("roof", ("fixed", "")); r.setdefault("rear_doors", ("normal", ""))
    if body(doc).get("roof") in ("opens", "off") or r["roof"][0] == "opens":
        try:
            x = steps.lids(car, dict(doc, select={})).get("roof")
            if x: found["roles"]["roof"] = as_parts(x); found["hinges"]["roof"] = {**{k: x.get(k) for k in ("hinge", "axis", "angle", "slide")}, "shrink": True}; s = x.get("sure", 1); found["sure"]["roof"] = float(s) if not isinstance(s, bool) else 1. if s else .5
        except Exception: traceback.print_exc()
    return r
def pick_works(id):
    """does a choice by hand change what is built"""
    return OF[id]["pick"]
