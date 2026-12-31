"""destructiondata.py: how much a car of ours can take. No window code (the page is destructionpage.py).

doc["destruction"] = {"values": {id: factor, 1 = as the game}, "stay": [parts that may not come off], "tyres": True, "wheels": True, "lamps": True}; only what differs is kept.
  one line for the plugin, "tough|<hash>|<stay mask>|<tyres>|<wheels>|<lamps>|<body>|<engine>": the switches, and the share of the health
    the game takes that stays taken (the plugin does it for the car the player sits in). The game reads no such number from the car's record.
  "No damage" (both at 0) also goes into the car's driving record: its damage part gets the damage-proof bit (handling_fields.py)."""

# the two healths of a car: id, name in the window. Crashes and bullets take from the same health, so they can't be told apart.
VALUES = [("collision_damage", "Damage to the body"), ("engine_damage", "Damage to the engine")]
WHOLE = tuple(k for k, _ in VALUES)
# Three levels, no more: the game sets a health only in coarse steps (10 % engine damage written = 50 % read back, seen 30 Dec 2026), so "half as much" can't be kept. These three were crashed at 94 km/h.
LEVELS = [("none", "No damage", 0.), ("normal", "As the game", 1.), ("fragile", "Double damage", 2.)]


def level(x):
    """the nearest of the three, for values from older or shared cars"""
    return float(round(min(2., max(0., float(x)))))
# parts that can be told to stay on: id (as the page Parts calls it), name, bit of the line
PARTS = [("door_left", "Left front door", 0), ("door_right", "Right front door", 1), ("door_left_rear", "Left rear door", 2), ("door_right_rear", "Right rear door", 3), ("hood", "Hood", 4), ("trunk", "Trunk", 5)]
SWITCHES = [("wheels", "Wheels can't come off"), ("tyres", "Tyres can't burst"), ("lamps", "Lamps can't break")]


def lines(car, doc, hash, folder):
    d = (doc or {}).get("destruction") or {}; mask = sum(1 << bit for k, _, bit in PARTS if k in (d.get("stay") or []))
    on = [int(bool(d.get(k))) for k in ("tyres", "wheels", "lamps")]
    body, engine = (level((d.get("values") or {}).get(k, 1.)) for k in WHOLE)
    return [f"tough|{hash}|{mask}|{on[0]}|{on[1]}|{on[2]}|{body:g}|{engine:g}"] if mask or any(on) or body != 1 or engine != 1 else []
