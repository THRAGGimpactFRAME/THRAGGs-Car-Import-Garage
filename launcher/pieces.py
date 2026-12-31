"""Pieces of a car body that the plugin can switch on and off (pieces.hpp): livery layers and logo shapes in one model.

A piece = one or more materials that nothing else uses and whose names exist once; tag() sees to that. The builder writes
one material record per material into each of the three files (near, middle, far), in the same order and at the end of
the list, so "place counted from the end" (0 = last) is the same number in all three. The builder adds materials of its
own behind ours (lamps), so the numbers are known only after the build: numbers() reads them from its import.json.

  python -B pieces.py tag <car folder> <pieces.json>      before the build: changes body.glb, writes <car folder>/pieces.json
  python -B pieces.py untag <car folder>                  body.glb as it was before tag
  python -B pieces.py check <build folder> [<car folder>/pieces.json]   after the build: numbers, and is every piece there, alone, solid
  python -B pieces.py list <car folder>                   materials of body.glb with triangles and parts

pieces.json, a list: {"name": "Flames", "kind": "livery", "layers": ["a1", "a2"]}        ids of liveries.json
                     {"name": "Hawk", "kind": "logo", "materials": ["vehicle_mesh badge hawk"], "nodes": [optional node names]}
From Python: liveries(folder, sets) cuts all liveries into the car; tag, untag, numbers, check, plugin_lines."""
import json
import re
import struct
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from liveries import MARK, read_glb, write_glb  # noqa: E402

KEPT = re.compile(r"carpaint livery|carpaint zone |vehicle_mesh livery |vehicle_mesh .*(badge|logo|emblem)")   # kept in shape at every distance (shape_kind)
NEAR = ("_hi", "_mid", "")


def _uses(g):
    """(mesh, primitive, names of the nodes that show it) of the whole file"""
    nodes = {}
    for x in g["nodes"]:
        if "mesh" in x:
            nodes.setdefault(x["mesh"], []).append(x.get("name", ""))
    return [(i, k, nodes.get(i, [])) for i, m in enumerate(g["meshes"]) for k in range(len(m["primitives"]))]


def untag(folder, body="body.glb"):
    """Takes the work of tag() back. True if there was any."""
    path = Path(folder)/body
    g, b = read_glb(path)
    if not _untag(g):
        return False
    write_glb(path, g, b)
    return True


def _untag(g):
    note = g["asset"].get("extras", {}).pop("pieces", None)
    if not note:
        return False
    first, n = note["count"], len(note["copies"])           # later steps (rims, mesh, pipes) add materials behind ours: they move up
    mats = g["materials"]
    if len(mats) < first+n or any(" piece " not in m.get("name", "") for m in mats[first:first+n]):
        raise ValueError("materials were added or removed after tag(): put the untagged body.glb back instead")
    to, keep = {}, []                                       # old place -> place afterwards
    for i, m in enumerate(mats):
        if first <= i < first+n:
            stem, old = m["name"].rsplit(" piece ", 1)[0], note["copies"][i-first]
            if mats[old].get("name", "") == stem:
                to[i] = old                                 # the original comes before the copies: its place stays
                continue
            m["name"] = stem                                # the original was made into something else since (a lamp): the copy stays
        to[i] = len(keep)
        keep.append(m)
    g["materials"] = keep
    for mesh in g["meshes"]:
        for p in mesh["primitives"]:
            if "material" in p:
                p["material"] = to[p["material"]]
    if not g["asset"]["extras"]:
        del g["asset"]["extras"]
    return True


def tag(folder, pieces, body="body.glb"):
    """Gives every piece materials of its own, with names that exist once. Answers the pieces and notes."""
    folder = Path(folder)
    g, b = read_glb(folder/body)
    _untag(g)
    mats, count = g["materials"], len(g["materials"])
    names, copies, owner, notes = [m.get("name", "") for m in mats], [], {}, []
    uses = _uses(g)
    prim = lambda i, k: g["meshes"][i]["primitives"][k]
    for n, x in enumerate(pieces):
        wanted, layers, nodes, prims = set(x.get("materials", [])), set(x.get("layers", [])), x.get("nodes"), {tuple(q) for q in x.get("prims", [])}
        if x.get("kind") not in ("livery", "logo") or not (wanted or layers or prims):
            raise ValueError(f"{x.get('name')}: kind livery or logo, and layers or materials")
        for i, k, where in uses:
            p = prim(i, k)
            if "material" not in p or not ((i, k) in prims or p.get("extras", {}).get(MARK) in layers or (names[p["material"]] in wanted and MARK not in p.get("extras", {}))):
                continue
            if nodes and not set(where) & set(nodes):
                continue
            if owner.setdefault((i, k), n) != n:
                raise ValueError(f"{names[p['material']]}: in both {pieces[owner[i, k]]['name']} and {x['name']}")
        missing = {names[prim(i, k)["material"]] for (i, k), o in owner.items() if o == n}
        lost = [w for w in wanted if w not in missing]+[w for w in layers if not any(
            prim(i, k).get("extras", {}).get(MARK) == w for (i, k), o in owner.items() if o == n)]
        if lost:
            raise ValueError(f"{x['name']}: not on the car: {', '.join(lost)}")
    own = {}                                                # (piece, material) -> its material
    for (i, k), n in sorted(owner.items(), key=lambda e: (e[1], e[0])):
        old = prim(i, k)["material"]
        if (n, old) not in own:
            others = any("material" in prim(*u[:2]) and prim(*u[:2])["material"] == old and owner.get(u[:2]) != n for u in uses)
            if others or names.count(names[old]) > 1:       # something else shows it, or has its name: a copy only for this piece
                mats.append(dict(json.loads(json.dumps(mats[old])), name=f"{names[old]} piece {n}"))
                copies.append(old)
                own[n, old] = len(mats)-1
                if names[old].startswith("carpaint zone "):
                    notes.append(f"{pieces[n]['name']}: color area {names[old]!r} is shared; its copy {mats[-1]['name']!r} needs its own line in the paint settings")
            else:
                own[n, old] = old
    for (i, k), n in owner.items():
        prim(i, k)["material"] = own[n, prim(i, k)["material"]]
    out = []
    for n, x in enumerate(pieces):
        mine = [mats[m] for (p, _), m in sorted(own.items()) if p == n]
        for m in mine:
            if not KEPT.match(m["name"].lower()):
                notes.append(f"{x['name']}: {m['name']} is simplified with distance like any part; call it 'vehicle_mesh badge ...' or 'carpaint zone ...'")
            if x["kind"] == "livery" and ("glass" in m["name"].lower() or m.get("alphaMode") == "BLEND"):
                raise ValueError(f"{x['name']}: {m['name']} is see-through: windows would be drawn over it")
        out.append(dict(name=x["name"], kind=x["kind"], materials=[m["name"] for m in mine]))
    g["asset"].setdefault("extras", {})["pieces"] = {"count": count, "copies": copies}
    write_glb(folder/body, g, b)
    (folder/"pieces.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    return out, notes


def liveries(folder, sets, body="body.glb", say=lambda text: None):
    """sets: [{"name": "Flames", "layers": [layers as in liveries.json]}, ...]. All are cut into the car, each is one piece.
    Layers lie 1.5 mm above paint and door windows and are solid (see check()), so neither can cover them."""
    from liveries import apply
    layers, pieces = [], []
    for n, s in enumerate(sets):
        mine = [dict(x, id=f"s{n}-{x['id']}") for x in s["layers"]]
        layers += mine
        pieces.append(dict(name=s["name"], kind="livery", layers=[x["id"] for x in mine]))
    untag(folder, body)
    result = apply(folder, layers, body, body, say)
    return pieces, result


LOGO = re.compile(r"carpaint zone (?:logo|edge|white|alt2)_([fr])\b")


def place(path, end):
    """Middle (x, y) and width of the car's own logo at this end (f or r), the one closest to the middle of the car; None without one."""
    from liveries import accessor, read_glb, scene
    g, b = read_glb(path)
    found = []
    for i, x, m in scene(g):
        for p in g["meshes"][x["mesh"]]["primitives"]:
            hit = LOGO.match(g["materials"][p["material"]].get("name", "")) if "material" in p else None
            if hit and hit[1] == end:
                v = accessor(g, b, p["attributes"]["POSITION"]).astype(float)[accessor(g, b, p["indices"]).reshape(-1)] @ m[:3, :3].T+m[:3, 3]
                lo, hi = v.min(0), v.max(0)
                found.append((abs(lo[0]+hi[0])/2-(hi[0]-lo[0])/10, (lo+hi)/2, hi[0]-lo[0]))
    if not found:
        return None
    _, c, w = min(found, key=lambda f: f[0])
    return float(c[0]), float(c[1]), float(w)


def spot(path, end):
    """Height for a new logo on a car without one: a little below the edge of the hood (f) or of the trunk (r)."""
    from liveries import accessor, read_glb, scene
    g, b = read_glb(path)
    found = []
    for _, x, m in scene(g):
        for p in g["meshes"][x["mesh"]]["primitives"]:
            name = g["materials"][p["material"]].get("name", "").lower() if "material" in p else ""
            if not any(w in name for w in ("glass", "light", "inner side", "interior")):
                v = accessor(g, b, p["attributes"]["POSITION"]).astype(float)[accessor(g, b, p["indices"]).reshape(-1)]
                v = v.reshape(-1, 3, 3).mean(1) @ m[:3, :3].T+m[:3, 3]
                found.append(v[abs(v[:, 0]) < .12])
    v = np.concatenate(found)
    if not len(v):
        return None
    far = v[:, 2]*(-1 if end == "f" else 1)
    return float(v[far > far.max()-.3, 1].max())-(.1 if end == "f" else .13)


def badge(g, b, ends="fr"):
    """The car's own logos at the front (f) and the back (r): the color areas and everything that lies with them (rings, plates below them).
    Answers (set of (mesh, primitive), names of materials that are used for nothing else)."""
    from liveries import accessor, scene
    names, box, rows = [m.get("name", "") for m in g["materials"]], [], []
    for i, x, m in scene(g):
        for k, p in enumerate(g["meshes"][x["mesh"]]["primitives"]):
            if "material" not in p or MARK in p.get("extras", {}):
                continue
            v = accessor(g, b, p["attributes"]["POSITION"]).astype(float)[accessor(g, b, p["indices"]).reshape(-1)] @ m[:3, :3].T+m[:3, 3]
            if not len(v):
                continue
            lo, hi, name = v.min(0), v.max(0), names[p["material"]]
            hit = LOGO.match(name)
            if hit and hit[1] in ends:
                box.append((lo, hi))
            rows.append((x["mesh"], k, name, lo, hi, hit, len(v)//3))
    room = np.array([.02, .02, .03])
    inside = lambda r: r[6] > 7 and any((r[3] > a-room).all() and (r[4] < z+room).all() for a, z in box)   # within one single logo
    mine = lambda r: r[5][1] in ends if r[5] else not re.match(r"carpaint|vehicle_vehglass|vehicle_lights|vehicle_license|.*inner side", r[2]) and inside(r)
    prims = {(r[0], r[1]) for r in rows if mine(r)}
    return prims, sorted({r[2] for r in rows if mine(r)}-{r[2] for r in rows if (r[0], r[1]) not in prims})


def designs(layers, own=()):
    """What the mod shop offers: the livery designs and the logos of a car. layers: those of liveries.json, own: pieces (mesh, primitive) of the model's own logos.
    Layers with the same "design" belong together. The first livery and the first logo are on from the start."""
    out = []
    for kind in ("livery", "logo"):
        by = {}
        for l in layers:
            if l.get("kind", "livery") == kind: by.setdefault((l.get("design") or "").strip() or ("Custom Logo" if kind == "logo" else "Custom Livery"), []).append(l["id"])
        out += [dict(name=n.replace("|", " "), kind=kind, ids=ids) for n, ids in by.items()]
        if kind == "logo" and own: out.append(dict(name="Original Logo", kind=kind, prims=own))
    return out


def split_up(folder, layers, body="body.glb"):
    """designs() of a car whose liveries are cut already, each with materials of its own. Answers how many there are."""
    folder = Path(folder)
    g, b = read_glb(folder/body)
    marks = set()
    for i, k, _n in _uses(g):
        p = g["meshes"][i]["primitives"][k]
        mark = p.get("extras", {}).get(MARK)
        if mark is not None:
            marks.add(mark)
    ends = {"r" if l["side"] == "rear" or (l["side"] == "top" and l["center"][1] < 0) else "f" for l in layers if l.get("kind") == "logo"}
    own = sorted(badge(g, b, ends or "fr")[0])              # with a new logo only the car's own one at that end can be chosen: the other end keeps its logo
    out = []
    for x in designs(layers, own):
        if "ids" in x:
            x["layers"] = sorted(m for m in marks for i in x["ids"] if m == i or re.fullmatch(re.escape(i)+r"_\d", m))
            x.pop("ids")
        if x.get("layers") or x.get("materials") or x.get("prims"):
            out.append(x)
    if out:
        tag(folder, out, body)
    elif (folder/"pieces.json").is_file():
        (folder/"pieces.json").write_text("[]", encoding="utf-8")
    return len(out)


# ---------- the finished files ----------
def _load(path):
    d = path.read_bytes()
    vs, ps = (x & ~15 for x in struct.unpack_from("<II", d, 8))
    return d[16:16+vs]


def materials_of(path):
    """Per material record of a file: (kind of shader, mask, {level: triangles})"""
    V = _load(path)
    u = lambda o, f="Q": struct.unpack_from("<"+f, V, o)[0]
    p = lambda o: u(o)-0x50000000
    d = p(24)
    group = p(d+16)
    count, table = u(group+24, "H"), p(group+16)
    rows = [[u(p(table+8*i), "I"), u(p(table+8*i)+0x3C, "I"), {}] for i in range(count)]
    for l in range(4):
        if not u(d+0x50+8*l):
            continue
        L = p(d+0x50+8*l)
        for m in range(u(L+8, "H")):
            M = p(p(L)+8*m)
            for i in range(u(M+0x36, "H")):
                part = p(p(M+8)+8*i)
                t = rows[u(p(M+0x20)+2*i, "H")][2]
                t[l] = t.get(l, 0)+(u(p(part+0x40)+0xA, "I") & 0x7FFFFF)
    return rows


def _names(build):
    return [m.get("name", "") for m in json.loads((Path(build)/"resources/import.json").read_text(encoding="utf-8"))["sourceAppearance"]["materials"]]


def numbers(build, pieces):
    """The pieces with "numbers" for show_piece(). All materials of a name count: the builder can split off what it takes for a lamp."""
    names = _names(build)
    return [dict(x, numbers=[len(names)-1-i for i, n in enumerate(names) if n in x["materials"]]) for x in pieces]


def check(build, pieces=None):
    """Answers (problems, report lines) for a finished build (folder with resources/ and native/)."""
    build = Path(build)
    model, names = build.name[:-9], _names(build)
    files = [materials_of(build/"native"/f"{model}{s}.zft") for s in NEAR]
    bad, lines = [], []
    for s, rows in zip(NEAR, files):
        if len(rows) < len(names):
            bad.append(f"{s or 'far'}: {len(rows)} material records for {len(names)} materials")
    if bad:
        return bad, lines
    for x in numbers(build, pieces) if pieces else [dict(name=n, kind="", numbers=[len(names)-1-i]) for i, n in enumerate(names)]:
        if pieces and {names[len(names)-1-k] for k in x["numbers"]} != set(x["materials"]):
            bad.append(f"{x['name']}: not all of {x['materials']} are in the build")
        for k in x["numbers"]:
            name, got = names[len(names)-1-k], [rows[len(rows)-1-k] for rows in files]
            lines.append(f"{k:4d} {x['name']}: {name} | "+" | ".join(f"{s or 'far'} mask {r[1]:x} triangles {sorted(r[2].items())}" for s, r in zip(NEAR, got)))
            if pieces and not all(r[2] and all(r[2].values()) for r in got):
                bad.append(f"{x['name']}: {name} is missing in a file")
            if x["kind"] == "livery" and any(r[1] & 0xFF not in (1, 8) for r in got):
                bad.append(f"{x['name']}: {name} is not solid, windows would cover it")
            if pieces and "lamp" not in x["kind"] and got[0][0] == 0x5a693bbe and "light" not in name.lower():
                bad.append(f"{x['name']}: a part of {name} lies on a lamp and the builder made it glow")
    return bad, lines


def plugin_lines(model, pieces):
    """One line per piece (from numbers()) for a list beside the plugin: piece|<model hash>|<kind>|<name>|<numbers>"""
    return [f"piece|{model}|{x['kind']}|{x['name']}|{','.join(map(str, x['numbers']))}" for x in pieces]


if __name__ == "__main__":
    what, folder = sys.argv[1], Path(sys.argv[2])
    if what == "tag":
        out, notes = tag(folder, json.loads(Path(sys.argv[3]).read_text(encoding="utf-8")))
        print(*out, *notes, sep="\n")
    elif what == "untag":
        print("taken back" if untag(folder) else "nothing to take back")
    elif what == "check":
        f = Path(sys.argv[3]) if len(sys.argv) > 3 else None
        bad, lines = check(folder, json.loads(f.read_text(encoding="utf-8")) if f else None)
        print(*lines, *(["ALL GOOD"] if not bad else ["PROBLEM: "+x for x in bad]), sep="\n")
    elif what == "list":
        g, _ = read_glb(folder/"body.glb")
        for i, m in enumerate(g["materials"]):
            ps = [(w, g["accessors"][q["indices"]]["count"]//3) for a, k, w in _uses(g) for q in [g["meshes"][a]["primitives"][k]] if q.get("material") == i]
            print(m.get("name"), sum(t for _, t in ps), sorted({y for w, _ in ps for y in w})[:4])
