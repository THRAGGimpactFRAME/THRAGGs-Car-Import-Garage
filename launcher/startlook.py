"""startlook.py: how the lamps of a car look from the start (page "Parts"): goes into the plugin's own file of looks, modded_bodies_looks.txt = model, 12 numbers (0 headlight color, 1 lamp off, 2 tail tint, 3 front glass, 4 rear glass, 5 seats, 6 dashboard, 7 trim, 8 laser eye, 9 its color, 10 its transparency, 11 tint of the front lamps), 2 numbers of livery and logo; older lines have 8, 10 or 11 instead of 12. doc["look"]["no_livery"] = 1: the car starts without its first livery (page "Curated Liveries", the original paint)"""
from pathlib import Path
PLACE = dict(front=0, one=1, tail=2, laser=8, laser_color=9, laser_clear=10, front_tint=11); LASER = ("laser", "laser_color", "laser_clear"); COUNT = 12; NONE = "no_livery"      # laser_clear: 1 = solid, 2 = 10 % ... 10 = 90 %; 0 = never chosen, that is 50 %

def put(plugins, model, doc, again=()):
    """writes doc["look"] once: what was changed in the mod shop later stays until the launcher's choice changes. again: these ones even if they did not change here. True = something was written"""
    want = {k: int(doc.get("look", {}).get(k, 0)) for k in (*PLACE, NONE)}
    puts = doc.setdefault("look_put", {}); done = {**dict.fromkeys(want, 0), **puts.get(str(plugins), {})}      # for each LMB on its own
    new = [k for k in want if want[k] != done[k] or k in again]
    if not new: return False
    f = Path(plugins)/"modded_bodies_looks.txt"; rows = [l.split() for l in f.read_text(encoding="utf-8").splitlines() if l.strip()] if f.is_file() else []; key = format(int(model, 16), "x")
    row = next((r for r in rows if r[0].lstrip("0") == key.lstrip("0")), None)
    if row is None: row = [key]; rows.append(row)
    looks, last = (row[1:-2], row[-2:]) if len(row) > 3 else ([], ["0", "0"]); looks += ["0"]*(COUNT-len(looks))      # the last two are always livery and logo
    for k in new:
        if k == NONE: last[0] = "-1" if want[k] else "0"      # no livery on a new car (or again the first one)
        else: looks[PLACE[k]] = str(want[k])
    row[1:] = looks+last; f.write_text("\n".join(" ".join(r) for r in rows)+"\n", encoding="utf-8", newline="\n"); puts[str(plugins)] = want; return True
