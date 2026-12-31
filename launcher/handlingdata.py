"""handlingdata.py: the driving numbers of a car: what it has from its GTA 6 car, what the player changed, and what that gives on a test track.
No window code (the page is handlingpage.py, the playable preview "Drive" reads values() too).

How it reaches the game: the start files hold a driving record of our own for every car (vehicle_runtime/host_handling.py, made at every install).
The changes of doc["handling"] = {"from": game car model (optional), "values": {id: number}, "gears": [ratios] (optional)} are written into that record only;
no car of the game changes and nothing has to be built again for it. Ids, units and limits: vehicle_runtime/handling_fields.py (FIELDS).
Cars without doc["handling"] drive as before."""
import destructiondata
import hashlib, importlib.util, json
from pathlib import Path
import steps

RUNTIME = steps.FORGE/"vehicle_runtime"
STOCK = "4d7adac9aba0ed0e68e7f182caefe062a41176b8456ab84312cb376aaef8becd"       # handling_catalog.STOCK: the game's own catalog, build 1.0.2.1
NOT_READ = "The game's driving data has not been read yet. Build any car once, then open this page again."


def _load(name):
    """a file of the builder's start step, loaded by its path (the launcher does not import the builder)"""
    spec = importlib.util.spec_from_file_location("rcb_"+name, RUNTIME/(name+".py")); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


F = _load("handling_fields")
FIELDS, DAMAGE = F.FIELDS, F.DAMAGE
_drive = _load("drivedata")


def catalog_file():
    return Path(steps.env()["LOCALAPPDATA"])/"VehicleForge/GameData/VerifiedInputs"/(STOCK+".handling")


def catalog():
    """(blocks, rows) of the game's driving data, read once; None when it has not been read from the game yet. Never written."""
    if catalog.now is None:
        try: data = catalog_file().read_bytes()
        except OSError: return None
        if hashlib.sha256(data).hexdigest() != STOCK: return None
        blocks = F.split(data); catalog.now = (blocks, F.rows(blocks))
    return catalog.now
catalog.now = None


def _row(model):
    c = catalog()
    return c[1].get(F.joaat(model)) if c else None


def game_record(model):
    """the numbers of a car of the game (model name), or None"""
    row = _row(model)
    if row is None: return None
    if model not in game_record.kept: game_record.kept[model] = F.read(catalog()[0], row)
    return game_record.kept[model]
game_record.kept = {}


def usable(model):
    """True = one of our cars can take this game car's record (most cars with four wheels; no bikes, boats or planes)"""
    row = _row(model)
    return bool(row is not None and F.usable(catalog()[0], row))


def choices():
    """[(model, name)] of the game's cars a car can start from, by name"""
    if choices.now is None:
        import gamecars
        if not catalog(): return []
        choices.now = [(c["model"], c["name"]) for c in gamecars.cars() if usable(c["model"])]
    return choices.now
choices.now = None


def name_of(model):
    if model == "phoenix": return "Imponte Phoenix"
    import gamecars
    return next((c["name"] for c in gamecars.cars() if c["model"] == model), model)


def _read(f):
    try: d = json.loads(f.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError): return {}
    return d if isinstance(d, dict) else {}


def usual(car, doc):
    """the game car this car's numbers come from when the player picks none ("phoenix" when there is none)"""
    model = (doc or {}).get("model") or _read(Path(car)/"body.vehicle").get("model")
    if not model: return "phoenix"
    try: m = _drive.car_of(model, [(_read(Path(car)/"driving.json").get("from"), ((doc or {}).get("host") or {}).get("hash"))], say=lambda *_: None)
    except Exception: m = None
    return m if m and usable(m) else "phoenix"


def source(car, doc):
    """the game car the numbers start from now: the one picked on the page, else usual()"""
    wish = ((doc or {}).get("handling") or {}).get("from")
    return wish if wish == "phoenix" or wish and usable(wish) else usual(car, doc)


def base(model):
    """what one of our cars gets from the game car `model`, before any change. The body keeps the Phoenix's ride height (it was fitted for it)."""
    own = game_record(model)
    if own is None: return None
    out = json.loads(json.dumps(own))
    for k in DAMAGE: out[k] = 1.          # our record takes no damage part from a game car
    phoenix = game_record("phoenix")
    for k in ("ride_height_f", "ride_height_r"): out[k] = phoenix[k]
    return out


def changes(doc):
    """{id: number, "gears": [...]} of the pages "Handling" and "Destruction", as the game gets them"""
    h = (doc or {}).get("handling") or {}; x = (doc or {}).get("destruction") or {}; out = {**(h.get("values") or {}), **{k: destructiondata.level(v) for k, v in (x.get("values") or {}).items()}}
    if h.get("gears"): out["gears"] = list(h["gears"])
    return {k: v for k, v in out.items() if k in ("gears", "reverse") or k in FIELDS}


def values(car, doc):
    """the car's numbers as it drives: game car plus the player's changes; None when the game's data has not been read.
    mass kg, drag, torque Nm, max_rpm, inertia, top_speed km/h, final_drive, gears [1st..], reverse, shift_up/down s, drive_front 0..1,
    brake, brake_bias 0..1, handbrake, steer_lock degrees, grip_front/rear, grip_slide_front/rear, traction_bias 0..1, launch_loss,
    susp_comp_f/_r, susp_rebound_f/_r, spring_f/_r, travel_up_f/_r m, travel_down_f/_r m (below 0), ride_height_f/_r m, antiroll_f/_r,
    collision_damage, weapon_damage, dents, engine_damage (1 = as the game), from (game car model)"""
    m = source(car, doc); out = base(m)
    if out is None: return None
    out.update(changes(doc)); out["from"] = m
    return out


def performance(v, radius=.35):
    """a small straight-line run with these numbers: {"top" km/h, "t100" s or None, "t400" s, "lat_g"}. Our own estimate, not the game's physics.
    The top speed is the car's own number (the game reaches it, measured); the drag makes the last part of the way there slower."""
    mass = max(v.get("mass", 1600), 100); torque = v.get("torque", 400); final = v.get("final_drive", 3.5); gears = v.get("gears") or [3., 2., 1.5, 1.15, .9]
    vmax = v.get("top_speed", 200)/3.6; lose = min(.92, v.get("drag", .0005)*900); front = v.get("drive_front", 0.)
    grip_f, grip_r = v.get("grip_front", 1.8), v.get("grip_rear", 1.8)
    load = 1. if .02 < front < .98 else .55 if front >= .98 else .65            # share of the weight on the driven wheels
    hold = (grip_r*(1-front)+grip_f*front)*.65*9.81*load*(1-min(v.get("launch_loss", 1.), 4)*.03)
    speed = x = t = wait = 0.; gear = 0; t100 = t400 = None; dt = .01
    while t < 90 and (t400 is None or t100 is None):
        if gear < len(gears)-1 and speed >= vmax*gears[-1]/gears[gear]*.985: gear += 1; wait = v.get("shift_up", .15)     # each gear ends where its ratio says, the last one at the top speed
        pull = 0. if wait > 0 or speed >= vmax else min(torque*gears[gear]*final*.85/radius/mass, hold)
        wait -= dt; speed = min(vmax, speed+pull*(1-lose*(speed/vmax)**2)*dt); x += speed*dt; t += dt
        if t100 is None and speed >= 100/3.6-1e-6: t100 = t
        if t400 is None and x >= 400: t400 = t
    return dict(top=vmax*3.6, t100=t100, t400=t400, lat_g=(grip_f+grip_r)/2*.73)


def rating(v, p=None):
    """0..10 for the card of the page: speed, acceleration, asphalt, offroad, strength. Our own estimate; the game's own card is not known."""
    p = p or performance(v); clip = lambda x: round(max(0., min(10., x)), 1)
    travel = sum(v.get(f"travel_{d}_{e}", .12*s)*s for e in "fr" for d, s in (("up", 1), ("down", -1)))/2
    awd = .02 < v.get("drive_front", 0) < .98
    hit = v.get("collision_damage", 1.)
    return dict(speed=clip(p["top"]/34), acceleration=clip(26/p["t100"] if p["t100"] else p["top"]/100),
                asphalt=clip(p["lat_g"]*3.9+v.get("brake", .4)*2),
                offroad=clip(travel*11+(1.8 if awd else 0)+(v.get("ride_height_f", 0)+v.get("ride_height_r", 0))*20+1.),
                strength=10. if hit <= .01 else clip((v.get("mass", 1600)/1000)*1.6/max(hit, .15)))
