"""gamecars.py: the cars of GTA 6, sorted into lists, which of them can take a model, and the "Variants" list of each one. No window code here.
gamecars.json is made from the game's own vehicle list by tools/scratch-view/hostdata.py; every rule that puts a car into a list or leaves it out stands here."""
import json, unicodedata
from pathlib import Path
import steps
# the game's own classes, in the order of the window: (id, name of the list, the game's classes in it)
CLASSES = [("sedan", "Sedans", ("SEDAN",)), ("suv", "SUVs", ("SUV",)), ("coupe", "Coupes", ("COUPE",)), ("sport", "Sports cars", ("SPORT",)), ("super", "Hypercars", ("SUPER",)), ("muscle", "Muscle cars", ("MUSCLE",)), ("classic", "Sports classics", ("SPORT_CLASSIC",)),
           ("compact", "Compacts", ("COMPACT",)), ("offroad", "Off-road", ("OFF_ROAD",)), ("truck", "Pickups and trucks", ("PICKUP", "COMMERCIAL")), ("van", "Vans", ("VAN",)), ("work", "Work and emergency", ("SERVICE", "EMERGENCY", "MILITARY", "INDUSTRIAL", "UTILITY")), ("bike", "Motorcycles", ("MOTORCYCLE", "OFF_ROAD", "INDUSTRIAL"))]
LUXURY = ("luxury", "Luxury cars")      # the game has no such class: see luxury(). These cars stand in the list of their class too
ALL, FULL = ("all", "All cars"), ("full", "With variants")
# five cars whose class in the game says something else than what they are
PLACE = {"montagne": "suv",       # MUSCLE in the game, its sisters Montagne XL and Montagne Pickup are SUV and PICKUP
         "patriot3": "suv",       # SEDAN in the game; the '92 Patriot stands with the military vehicles in the game's files
         "bison1800": "truck",    # a class without a known name; Bison and Bison 3800 are PICKUP
         "iota": "compact",       # COMMERCIAL in the game: a small car
         "trotter": "sedan"}      # SERVICE in the game: a car like the other Willards
WHY = {"COMMERCIAL": "A heavy truck", "SERVICE": "A bus", "EMERGENCY": "An emergency vehicle", "MILITARY": "A military vehicle", "INDUSTRIAL": "A work machine", "UTILITY": "A work machine"}


def place(c):
    """the list of a car"""
    if c["kind"] != "CAR": return "bike"
    return PLACE.get(c["model"]) or next(i for i, _, k in CLASSES if c["cls"] in k)
def luxury(c):
    """the game rates every car from 0 to 5 for how posh it is. Luxury = 4 or 5, a car of this century, and no hypercar (those have their own list)"""
    return c["posh"] >= 4 and not c["old"] and c["list"] not in ("super", "bike")
def why_not(c):
    """why a car can't take a model, or "". A model needs nothing measured from its GTA 6 car: body, wheels and handling come from the car it is built on. The GTA 6 car is the one you drive into a
    car mod shop to find the "Variants" page. So it has to be a car, and one that a mod shop is made for"""
    if c["kind"] != "CAR": return "Not a car, so it can't become one of yours."
    if c["model"] == "golfcarthotrod": return "A golf cart. Variants are only in the car mod shops, so it is left out."
    if c["list"] == "work" or c["list"] == "truck" and c["cls"] == "COMMERCIAL": return WHY[c["cls"]]+". Variants are only in the car mod shops, so it is left out."
    if not c["shop"]: return "The game's own list names no mod shop for this car, so its variants could not be reached."
    return ""
def plain(t): return "".join(x for x in unicodedata.normalize("NFKD", t.lower()) if not unicodedata.combining(x)).replace("'", "")
def cars():
    """all of them, by name; read once"""
    if not hasattr(cars, "all"):
        cars.all = json.loads((Path(__file__).parent/"gamecars.json").read_text(encoding="utf-8")); names = {i: n for i, n, _ in CLASSES}
        for c in cars.all: c["list"] = place(c); c["no"] = why_not(c); c["luxury"] = luxury(c); c["kind_name"] = names[c["list"]]; c["words"] = plain(f"{c['name']} {names[c['list']]} {'luxury ' if c['luxury'] else ''}{c['model']}")
        cars.all.sort(key=lambda c: plain(c["name"]).lstrip("0123456789 ")); cars.of = {c["hash"]: c for c in cars.all}
    return cars.all
def car(hash_): cars(); return cars.of.get(hash_)
def name_of(host): c = car((host or {}).get("hash")); return c["name"] if c else (host or {}).get("name", "")       # older settings hold a short name
def lists(): return [ALL, FULL, LUXURY, *[(i, n) for i, n, _ in CLASSES]]
def within(id_, count=None):
    """the cars of one list, those with variants first, then by name, then those that can't take a model. count = {hash: models in its Variants list}"""
    count = count or {}; r = [c for c in cars() if id_ == "all" and c["list"] not in ("work", "bike") or id_ == "full" and count.get(c["hash"]) or id_ == "luxury" and c["luxury"] or c["list"] == id_]
    return sorted(r, key=lambda c: (bool(c["no"]) and not count.get(c["hash"]), not count.get(c["hash"])))
def found(text, count=None):
    """the search looks into every list; every word has to be there"""
    t = plain(text).split(); count = count or {}; return sorted((c for c in cars() if all(x in c["words"] for x in t)), key=lambda c: (bool(c["no"]), not count.get(c["hash"])))
def host(c): return dict(hash=c["hash"], name=c["name"].replace("Ü", "U"), model=c["model"])       # what a model remembers of its car; the plugin's list has always had this name with a plain U


# ---------- the Variants list of a car ----------
BACK = {b: a for a, b in steps.WINGS.items()}          # the winged Trackhawks have no line of their own: they stand with the model they belong to
def groups(lines=None):
    """({hash of a GTA 6 car: its group}, {model hash: group}) of the game's list. The cars of one group share one Variants list"""
    rows = [l.split("|") for l in (steps.lines() if lines is None else lines)]; return {r[1]: r[2] for r in rows if r[0] == "host" and len(r) > 3}, {r[1]: r[2] for r in rows if r[0] == "body" and len(r) > 6}
def shared(hash_, lines=None):
    """the other GTA 6 cars with the same Variants list"""
    h, _ = groups(lines); return [x for x in h if x != hash_ and h[x] == h.get(hash_)]
def host_of(car_, model, own, lines=None):
    """hash of the GTA 6 car a model belongs to, or None. own = its launcher.json: what the user chose counts, also when it is not built yet"""
    if own: return (own.get("host") or {}).get("hash")
    h = steps.model_hash(model); h = BACK.get(h, h); hosts, bodies = groups(lines)
    if h not in bodies: hosts, bodies = groups((steps.load(car_/"put-back.json") or {}).get("lines", []))
    return next((x for x, g in hosts.items() if g == bodies.get(h)), None) if h in bodies else None
def slots(rows, lines=None):
    """rows: [(anything, hash of the GTA 6 car or None)] -> {hash: [anything]}: each model stands with its car and with those that share its list"""
    hosts, _ = groups(lines); out = {}
    for x, h in rows:
        if h: [out.setdefault(k, []).append(x) for k in ({k for k in hosts if hosts[k] == hosts[h]} if h in hosts else {h})]
    return out
