"""lightsdata.py: what the page "Lights" adds. launcher.json: "lights": {"glow": percent} = how bright the front lamps and their beam are (100 = as the car comes, no key).
Into the game through one list line, glow|<model hash>|<percent> (plugin/looks.inc). Which pieces are which lamp stands in doc["select"], their color and tint in doc["look"]: the build
and startlook.py take those already. No window code here."""
LOW, HIGH = 50, 200


def glow(doc):
    try: x = int(((doc or {}).get("lights") or {}).get("glow", 100))
    except (TypeError, ValueError): return 100
    return min(max(x, LOW), HIGH)


def lines(car, doc, hash, folder=None):
    x = glow(doc)
    if x == 100: return []
    import steps
    return [f"glow|{h}|{x}" for h in (hash, steps.WINGS.get(hash)) if h]      # a Trackhawk with the winged logo is a model of its own
