"""materialsdata.py: the finishes of the color areas. One table for the launcher and the plugin, the build step of the page Materials.

  python -B materialsdata.py make        writes finishes.json (beside this file) and plugin/paint_finishes.h from the game's paint list

Two kinds of finish (both ways into the game are the ones the color areas already use):
  paint    another paint record of the game in the same color (Solid, Metallic, Matte). Can also be bought in the mod shop.
  surface  another part number for the area: the game fixes how each number looks (Brushed metal). Set when the car is built.
Records without the two "flake" entries are solid paints, records with them metallic ones (read from the game's data,
tools/logs/paintdata.txt; the difference is not yet seen in the game).

Saved in launcher.json: "materials": {"areas": {zone name: {"color": color name, "finish": finish name}}}
Build (buildhooks.py): body() puts the paint and the part number into settings.json, lines() tells the plugin."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import areas  # noqa: E402
import zones  # noqa: E402

# the plugin's colors in its order (kZonePaints in plugin/modded_bodies.cpp)
COLORS = [("Black", "2a13d29a"), ("Dark gray", "9f719151"), ("Silver", "a95fc669"), ("Chrome", "19d9aba6"), ("White", "a97ae068"), ("Red", "a93503bd"), ("Dark red", "2eac1bca"),
          ("Orange", "74d3e942"), ("Yellow", "23572607"), ("Lime green", "ff6b5507"), ("Dark green", "8eb40a0a"), ("Light blue", "22e39407"), ("Blue", "d4a7b41b"),
          ("Dark blue", "7f02b5ff"), ("Purple", "4ec91249"), ("Pink", "48fd1864"), ("Gold", "99fd08d1"), ("Turquoise", "e4e77c8b")]
FINISHES = ["Standard", "Solid", "Metallic", "Matte"]   # column 0: the paint the color has had so far
MATTE = {"Black": "f39c13cb"}       # gives no light back (seen in the game, 28 Dec)
BRUSHED = "Brushed metal"           # a surface, not a paint
BRUSH_PARTS = list(range(225, 237)) # rough, grainy metal (white chart 25 Dec; they took every paint, white looked gray)
# the areas that can be brushed, one part number each (place = place in BRUSH_PARTS)
BRUSH_AREAS = ["logo_f", "logo_r", "edge_f", "edge_r", "livery_main", "livery_edge", "livery_alt1", "livery_alt2", "livery_alt3", "mesh", "pipe", "rim"]
NO_COLOR = "No color"           # outlines only: hidden at the start, can be bought back in the mod shop
OUTLINES = ["edge_f", "edge_r", "edge_hawk", "livery_edge"]
# rgb of the standard paint of each color (chrome has none of its own)
CHROME_RGB = "c8ccd2"


def make(data=ROOT/"tools/logs/paintdata.txt"):
    """the table from the game's paint list"""
    import numpy as np
    rows = {t[0]: t[1:] for t in (l.split() for l in Path(data).read_text().splitlines())}
    rgb = dict(l.split() for l in (HERE/"gamepaints.txt").read_text().split("\n") if len(l.split()) == 2)
    flake = lambda r: r[9] != "ffffffff"
    order = list(rows)
    first = order.index("2a13d29a"), order.index("2a13d29a")+250     # the game's own list of metallic paints
    pools = {"Solid": [k for k in rgb if k in rows and rows[k][3] == "ffffffff" and not flake(rows[k]) and k not in ("f39c13cb",)],
             "Metallic": [k for k in order[first[0]:first[1]] if k in rgb and flake(rows[k])]}
    lab = lambda h: areas._lab(np.array([int(h[i:i+2], 16) for i in (0, 2, 4)]))
    table = []
    for name, kind in COLORS:
        line = [kind, "0", "0", MATTE.get(name, "0")]
        here = rgb.get(kind, CHROME_RGB)
        if name != "Chrome":
            for col, want in ((1, "Solid"), (2, "Metallic")):
                if flake(rows[kind]) == (want == "Metallic"):
                    continue                        # the standard paint already is one
                family = [k for k in pools[want] if rows[k][6] == rows[kind][6]] or pools[want]
                best = min(family, key=lambda k: float(np.linalg.norm(lab(rgb[k])-lab(here))))
                if float(np.linalg.norm(lab(rgb[best])-lab(here))) < 22:
                    line[col] = best
        table.append(dict(name=name, rgb=here, kinds=line, standard="Metallic" if name != "Chrome" and flake(rows[kind]) else "Solid" if name != "Chrome" else "Chrome",
                          shades=[rgb.get(k, "") if k != "0" else "" for k in line]))
    out = dict(finishes=FINISHES, colors=table)
    (HERE/"finishes.json").write_text(json.dumps(out, indent=1), encoding="utf-8", newline="\n")
    h = ["// made by launcher/materialsdata.py make: the finishes of the color areas. Do not edit; change the generator.",
         "// Color order = kZonePaints. Column 0 = the paint kZonePaints has; 0 = this color has no such finish.",
         "#pragma once", "#include <cstdint>",
         "constexpr const char* kFinishNames[] = {%s};" % ", ".join(f'"{n}"' for n in FINISHES),
         "constexpr int kFinishN = %d;" % len(FINISHES),
         "constexpr uint32_t kFinishKinds[%d][%d] = {" % (len(table), len(FINISHES))]
    h += ["    {%s},   // %s (standard: %s)" % (", ".join("0" if k == "0" else "0x"+k for k in c["kinds"]), c["name"], c["standard"]) for c in table]
    h += ["};"]
    (ROOT/"plugin/paint_finishes.h").write_text("\n".join(h)+"\n", encoding="utf-8", newline="\n")
    return out


def table():
    if not hasattr(table, "now"):
        table.now = json.loads((HERE/"finishes.json").read_text(encoding="utf-8"))
    return table.now


def color(name):
    return next((c for c in table()["colors"] if c["name"] == name), None)


def finishes_of(name, zone=None):
    """the finishes a color can have (on this area)"""
    c = color(name)
    if not c:
        return []
    out = [f for f, k in zip(FINISHES, c["kinds"]) if k != "0"]
    if zone in BRUSH_AREAS and name != "Chrome":
        out.append(BRUSHED)
    return out


def paint_of(name, finish):
    """the paint record for a color in a finish (hex), the standard one when there is none"""
    c = color(name)
    k = c["kinds"][FINISHES.index(finish)] if finish in FINISHES else "0"
    return c["kinds"][0] if k == "0" else k


def shade(name, finish):
    """rrggbb as the preview shows it"""
    c = color(name)
    i = FINISHES.index(finish) if finish in FINISHES else 0
    return c["shades"][i] or c["rgb"]


def chosen(doc):
    """[(zone, color name, finish)] of a car, only entries that are whole"""
    out = []
    for z, v in sorted(((doc or {}).get("materials") or {}).get("areas", {}).items()):
        if z in OUTLINES and isinstance(v, dict) and v.get("color") == NO_COLOR:
            out.append((z, NO_COLOR, "Standard"))
        elif z in zones.NAMES and isinstance(v, dict) and color(v.get("color")):
            f = v.get("finish")
            out.append((z, v["color"], f if f in finishes_of(v["color"], z) else "Standard"))
    return out


# ---------- the build (buildhooks.py) ----------
def body(car, doc, say):
    """after prepare(): the start paint of each chosen area, and the part number of a brushed one, go into settings.json"""
    car = Path(car)
    p = car/"settings.json"
    s = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    there = zones.names(car/"body.glb")
    kinds, parts, missing = dict(s.get("area_kinds", {})), {}, []
    for z, name, finish in chosen(doc):
        if z not in there and z != "rim":
            missing.append(z)
            continue
        if name == NO_COLOR:
            continue
        kinds[z] = paint_of(name, finish)
        if finish == BRUSHED:
            parts[z] = BRUSH_PARTS[BRUSH_AREAS.index(z)]
    s["area_kinds"] = kinds
    s.pop("zone_parts", None)
    if parts:
        s["zone_parts"] = parts
    p.write_text(json.dumps(s, indent=1), encoding="utf-8")
    return ["Materials: some color areas are not on this car any more."] if missing else []


def lines(car, doc, hash, folder):
    """finish|<hash>|<zone bit>|<finish or "No color">: the start finish. surface|<hash>|<zone bit>|<part number>: this car's area has another part number"""
    out = []
    there = zones.names(Path(car)/"body.glb")
    for z, name, finish in chosen(doc):
        if z not in there and z != "rim":
            continue
        bit = zones.NAMES.index(z)
        if name == NO_COLOR:
            out.append(f"finish|{hash}|{bit}|{NO_COLOR}")
        elif finish == BRUSHED:
            out.append(f"surface|{hash}|{bit}|{BRUSH_PARTS[BRUSH_AREAS.index(z)]}")
        elif finish != "Standard":
            out.append(f"finish|{hash}|{bit}|{finish}")
    return out


if __name__ == "__main__":
    if sys.argv[1:] == ["make"]:
        for c in make()["colors"]:
            print(f"{c['name']:11} standard {c['standard']:8} " + "  ".join(f"{f}:{k}({s})" for f, k, s in zip(FINISHES, c["kinds"], c["shades"]) if k != "0"))
    else:
        sys.exit(__doc__)
