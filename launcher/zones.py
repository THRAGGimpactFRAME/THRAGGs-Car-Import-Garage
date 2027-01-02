"""zones.py: color areas of a finished body and the game's paints. The numbers must fit tools/scripts/forge.py (ZONES) and plugin/modded_bodies.cpp (kZonePart)."""
import json, struct
from functools import lru_cache
from pathlib import Path
import numpy as np
import areas
ROOT = Path(__file__).resolve().parents[1]
NAMES = [*(f"grille{i}" for i in range(1, 8)), "logo_f", "logo_r", *(f"fill{i}" for i in range(1, 8)), "edge_f", "edge_r", "edge_hawk", "white_f", "white_r",
         "livery_main", "livery_edge", "livery_alt1", "livery_alt2", "livery_alt3", "alt2_f", "alt2_r", "hawk", "rim", "mesh", "pipe",
         *(f"x{i}" for i in range(1, 13))]   # place in the list = bit in modded_bodies.txt; x1..x12 (bits 32..43): the color zones of partcolordata.py

def names(body):
    """the color areas that are really used in a body.glb"""
    d = Path(body).read_bytes(); g = json.loads(d[20:20+struct.unpack_from("<I", d, 12)[0]])
    used = {p.get("material") for m in g["meshes"] for p in m["primitives"]}
    return {g["materials"][i]["name"].split()[2] for i in used if i is not None and g["materials"][i].get("name", "").startswith("carpaint zone ")}

def bits(body):
    d = Path(body).read_bytes(); g = json.loads(d[20:20+struct.unpack_from("<I", d, 12)[0]]); rim = {"rim"} if any(m.get("name") == "carpaint zone rim" for m in g["materials"]) else set()   # the rims' shapes are not in body.glb (rims-game.npz), only their materials
    hawk = {"hawk"} if any(m.get("name", "").startswith("carpaint livery") for m in g["materials"]) else set()   # the Trackhawk's hawk is "carpaint livery", not a zone material
    return sum(1 << NAMES.index(n) for n in names(body) | rim | hawk if n in NAMES)

@lru_cache
def paints():
    """[(number of a paint, [r, g, b])]: plain colors the game has"""
    out = []
    for l in (Path(__file__).resolve().parent/"gamepaints.txt").read_text().splitlines():
        k, c = l.split()
        if k == "f39c13cb": continue      # 0,0,0: no light comes back from it, a rim or logo looks like a hole; 13,13,13 is a glossy black
        out.append((k, [int(c[i:i+2], 16) for i in (0, 2, 4)]))
    return out

def nearest(rgb):
    p = paints(); lab = areas._lab(np.array([c for _, c in p])); d = np.linalg.norm(lab-areas._lab(np.array(rgb)), axis=1); i = int(d.argmin()); return p[i][0], p[i][1], float(d[i])
