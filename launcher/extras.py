"""extras.py: the optional parts of a GTA 5 model (nodes extra_1 ... extra_12, extra_ten). GTA 5 switches them on and off per car; here each one is kept or left out.
facts(car, doc)  what each one is, where it sits, what the launcher would do and why > cars/<car>/view-optional.json. Read it through steps.optional_parts()
doc["extras"]    {node: {"on": true, "by": "auto" | "hand" | "old"}}, all of them or none. "old": a car from before this choice, it stays as it was
sync(doc)        writes the ones that are off into doc["exclude"], the list that everything else reads (edits, fit, search, view, build)
extras.py <download> <model>   what the car file itself says, one JSON line (run with -I)
extralight_* are real lamps and no optional parts."""
import json, os, re, sys
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent
NAME = re.compile(r"extra_?(\d{1,2}|ten|eleven|twelve)$", re.I)
WORDS = {"ten": 10, "eleven": 11, "twelve": 12}
def is_one(name): return bool(NAME.match(name or ""))
NOTE = re.compile(r"\bextra_|\bextra parts?\b", re.I)          # sentences of newcar.py about them: the page Parts says it better
def number(name): k = NAME.match(name)[1].lower(); return WORDS.get(k) or int(k)

# ---------- what is on ----------
def picked(doc):
    """the parts somebody chose by hand for something (a door, a lamp, the engine): they stay on"""
    return {p.get("node") for s in (doc.get("select") or {}).values() if isinstance(s, dict) and s.get("auto") is False for p in s.get("parts") or ()}
def is_on(doc, name):
    e = (doc.get("extras") or {}).get(name)
    if not e: return name not in (doc.get("exclude") or ())
    return e["on"] or (e["by"] == "auto" and name in picked(doc))
def sync(doc):
    """True when the list of the left out parts changed"""
    if doc.get("extras"): new = [n for n in doc["exclude"] if n not in doc["extras"]]+sorted((n for n in doc["extras"] if not is_on(doc, n)), key=number)
    elif "exclude_before" in doc: new = doc["exclude_before"]          # undone back to a car that never had this choice
    else: return False
    if set(new) == set(doc["exclude"]): return False
    doc["exclude"] = list(new); return True
def all_of(doc, names):
    """doc["extras"] as it is now, complete: a car from before gets its present look written down"""
    if doc.get("extras"): return {k: dict(v) for k, v in doc["extras"].items()}
    return {n: dict(on=n not in (doc.get("exclude") or ()), by="old") for n in names}
def change(doc, rows, name=None, on=None):
    """name + on: ticked by hand. name alone: this one back to Auto. nothing: all back to Auto"""
    if not doc.get("extras"): doc.setdefault("exclude_before", list(doc.get("exclude") or []))
    now = all_of(doc, [r["node"] for r in rows])
    for r in rows:
        if name in (None, r["node"]): now[r["node"]] = dict(on=r["on"], by="auto") if on is None else dict(on=bool(on), by="hand")
    doc["extras"] = now; return sync(doc)
def start(doc, rows):
    """a car that was just added: the automatic choice"""
    if rows: doc["extras"] = {r["node"]: dict(on=r["on"], by="auto") for r in rows}; sync(doc)
def doubtful(doc, rows):
    """the ones a person should look at: the rule is not sure, or a car from before has it another way than the rule"""
    e = doc.get("extras") or {}; by = lambda r: e.get(r["node"], {}).get("by", "old"); return [r for r in rows if by(r) == "auto" and r["doubt"] or by(r) == "old" and (r["doubt"] or r["on"] != is_on(doc, r["node"]))]
def line(doc, rows):
    n = len(rows); on = sum(is_on(doc, r["node"]) for r in rows)
    return f"This model has {n} optional parts, {on or 'none'} {'is' if on == 1 else 'are'} on. Please have a look." if n > 1 else f"This model has an optional part, it is {'on' if on else 'off'}. Please have a look."
def facts(car, doc, ask=None):
    """judge() for this car, or what it said last time. ask(model): what the car file says, see file_says()"""
    f, v = Path(car)/"view-optional.json", Path(car)/"vehicle.glb"; now = [v.stat().st_size, v.stat().st_mtime_ns, Path(__file__).stat().st_mtime_ns]
    try: old = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError): old = {}
    if old.get("of") == now: return old["rows"]
    m = Model(v, [n for n in doc.get("exclude") or () if not is_one(n)]); said = {}
    if m.parts:
        try: said = old["said"] if "said" in old else (ask(m.source) if ask and m.source else None) or {}
        except Exception: said = {}                          # a car file that can't be read any more says nothing
    rows = judge(m, said, list((doc.get("wheels") or {}).values()), lambda: own_plates(car, doc, list(m.parts))); t = f.with_name(f.name+".new"); t.write_text(json.dumps(dict(of=now, said=said, rows=rows), indent=1, ensure_ascii=False), encoding="utf-8"); os.replace(t, f); return rows
def own_plates(car, doc, parts):
    """{"front", "rear"}: where the body has a license plate of its own, with the search behind "Front plate" and "Rear plate" on the page Parts"""
    import carparts
    d = dict(doc, edits=[], select={}, exclude=[*(doc.get("exclude") or ()), *parts]); ends = set()
    try: c = carparts._Car(Path(car), d); c.got = {}; carparts._plates(c, car, d, None, None, {}, lambda id, t, *a, **k: ends.add(id[6:]) if len(t) else None)
    except Exception: import traceback; traceback.print_exc()          # not found: better two plates than a car without any
    return ends

# ---------- what they are ----------
CELL, STEP = .02, 8000                                       # m of a grid cell; sample points per square meter
WAYS = np.array([[x, y, z] for x in (-2, -1, 0, 1, 2) for y in (-1, 0, 1, 2) for z in (-2, -1, 0, 1, 2) if (x, y, z) != (0, 0, 0)], float); WAYS /= np.linalg.norm(WAYS, axis=1)[:, None]; WAYS = np.unique(WAYS.round(4), axis=0)
def _spread(t, n, rng):
    """n points on these triangles, evenly"""
    a = np.linalg.norm(np.cross(t[:, 1]-t[:, 0], t[:, 2]-t[:, 0]), axis=1); k = rng.choice(len(t), n, p=a/a.sum()) if a.sum() > 0 else rng.integers(0, len(t), n)
    u = rng.random((n, 2)); f = u.sum(1) > 1; u[f] = 1-u[f]; t = t[k]; return t[:, 0]+(t[:, 1]-t[:, 0])*u[:, :1]+(t[:, 2]-t[:, 0])*u[:, 1:]
def _area(t): return float(np.linalg.norm(np.cross(t[:, 1]-t[:, 0], t[:, 2]-t[:, 0]), axis=1).sum()/2)

class Model:
    """the car without its optional parts as points, and each optional part"""
    def __init__(self, path, exclude=()):
        from glb import Glb
        f = Glb(path); g = f.g; self.source = (g.get("extras") or {}).get("sourceModel") or ""; rng = np.random.default_rng(1); body, self.parts, self.hooks = [], {}, set(); names = [m.get("name", "") for m in g.get("materials", [])]; owner = {}; self.pictured = {names[i].lower() for i, m in enumerate(g.get("materials", [])) if "baseColorTexture" in m.get("pbrMetallicRoughness", {})}
        for i, x in enumerate(g["nodes"]):
            for k in x.get("children", []): owner[k] = i
        def optional(i):                                     # itself, or the optional part it hangs on
            while i is not None:
                if is_one(g["nodes"][i].get("name")): return g["nodes"][i]["name"]
                i = owner.get(i)
        at = {id(x): i for i, x in enumerate(g["nodes"])}
        for x, m, wheel in f.walk():
            n = x.get("name", ""); o = optional(at[id(x)])
            if o and re.match("attach|tow|hitch", n, re.I): self.hooks.add(o)
            if "mesh" not in x or wheel or (n in exclude and not o): continue
            for p in g["meshes"][x["mesh"]]["primitives"]:
                P = f.points(p, m); I = f.acc(p["indices"]).reshape(-1).astype(int) if "indices" in p else np.arange(len(P)); t = P[I[:len(I)//3*3].reshape(-1, 3)]; k = p.get("material", -1)
                if not len(t): continue
                if o: self.parts.setdefault(o, []).append((t, names[k].lower() if k >= 0 else "")); continue
                body.append(_spread(t, min(int(_area(t)*STEP), 300000)+20, rng))
        if not self.parts: return
        self.B, self.rng = np.concatenate(body).astype("f4"), rng
        self.lo, self.hi = np.percentile(self.B[::7], (.3, 99.7), axis=0); roof = self.B[self.B[:, 1] > self.hi[1]-.14]; self.roof = np.percentile(roof[:, 2], (3, 97))
        self.at = self.lo-1; self.dim = np.minimum((self.hi+1-self.at)/CELL, (300, 300, 900)).astype(int)+1; k = ((self.B-self.at)/CELL).astype(int); k = k[((k >= 0) & (k < self.dim)).all(1)]; self.grid = np.zeros(self.dim, bool); self.grid[tuple(k.T)] = True      # a stray piece far away must not make it huge
    def look(self, name):
        L = self.parts[name]; T = np.concatenate([t for t, _ in L]); P = _spread(T, 260, self.rng); a, b = T.min((0, 1)), T.max((0, 1)); area = _area(T); s = b-a; c = (a+b)/2
        near = self.B[((self.B > a-.45) & (self.B < b+.45)).all(1)]; d, away = np.full(len(P), 9.), np.zeros((len(P), 3))
        for i, p in enumerate(P.astype("f4")) if len(near) else ():
            r = np.sqrt(((near-p)**2).sum(1)); d[i] = r.min(); v = p-near[r < d[i]+.03].mean(0); away[i] = v/(np.linalg.norm(v) or 1)
        free = ((away@WAYS.T) > .15) | ~away.any(1)[:, None]       # only the side that looks away from the body: a thing behind a window is not outside. Nothing near: every side
        for q in np.arange(.03, 2.6, CELL):
            k = ((P[:, None]+WAYS*q-self.at)/CELL).astype(int); ok = ((k >= 0) & (k < self.dim)).all(2); h = np.zeros_like(free); h[ok] = self.grid[tuple(k[ok].T)]; free &= ~h
        return dict(lo=a, hi=b, size=s, c=c, area=area, d=d, seen=float((free.sum(1) >= 4).mean()), P=P, T=T, mats=[m for _, m in L], hook=name in self.hooks)

def _place(m, q):
    x, y, z = q["c"]; (_, y0, z0), (_, y1, z1) = m.lo, m.hi; low = (y-y0)/(y1-y0); a, b = m.roof
    if q["seen"] < .1:
        if y > y1-.3 and q["size"][2] > .5: return "under the roof"
        return "under the hood" if z < z0+.27*(z1-z0) else "in the trunk" if z > b+.1 or z > z1-1.15 else "in the cabin"
    if q["hi"][2] > z1+.25 and z > z1-.1: return "behind the car"
    if q["lo"][2] < z0-.25 and z < z0+.1: return "in front of the car"
    if y > y1-.16 and a-.1 < z < b+.1: return "on the roof"
    if low > .6 and b < q["hi"][2] and z > (a+b)/2 and q["lo"][2] > a: return "behind the roof"
    if z < z0+.45: return "front bumper" if low < .4 else "at the front"
    if z > z1-.55: return "rear bumper" if low < .35 else "at the back"
    if q["size"][0] > 1.2 and low < .3: return "on both sides"
    if abs(x) > .55: return "on the left side" if x < 0 else "on the right side"
    return "under the car" if low < .15 else "on the hood" if z < a else "in the middle"

def _kind(m, q):
    """a name only when the shape says it for sure, else None"""
    s, c, d = q["size"], q["c"], q["d"]; (x0, y0, z0), (x1, y1, z1) = m.lo, m.hi; low, high, wide = (q["lo"][1]-y0)/(y1-y0), (q["hi"][1]-y0)/(y1-y0), s[0]/(x1-x0); mid = np.abs(q["P"][:, 0]) < .3*(x1-x0)/2
    end = min(abs(q["lo"][2]-z0), abs(q["hi"][2]-z1)); plate = any("licenseplate" in t or "licenceplate" in t for t in q["mats"])
    if s[2] < .09 and .2 < s[0] < .62 and .08 < s[1] < .22 and 1.2 < s[0]/s[1] < 5.6 and abs(c[0]) < .3 and end < .35 and q["seen"] > .5:      # a flat plate in the middle of the front or the rear
        k = len(np.unique(((_spread(q["T"], 4000, m.rng)[:, :2]-q["lo"][:2])/(s[:2]+1e-6)*(10, 5)).astype(int), axis=0))
        if plate or k >= 46: return "plate"
    if q["seen"] < .1: return None
    if q["hook"]: return "tow"
    if 2*(s[0]*s[1]+s[1]*s[2]+s[0]*s[2])*.14 > q["area"] and np.percentile(d, 90) > .2: return "rod"
    if wide > .55 and s[2] < .55 and s[0] > 2.5*s[2] and c[2] > z1-.75 and low > .55 and s[1] < .4: return "wing" if np.median(d) > .07 else "spoiler"
    if any("paint" in t for t in q["mats"]) and s[0]*s[2] > .7 and wide > .6 and s[1] < .5 and c[2] < m.roof[0] and low > .4: return "hood"
    if wide > .8 and high < .45 and q["hi"][2] < z0+.95: return "lip"
    if wide > .7 and high < .45 and q["lo"][2] > z1-1.1: return "rear"
    if wide > .8 and high < .35 and s[2] > 1 and not mid.any(): return "skirts"
    if q["lo"][1] > y1-.2 and s[2] > .8 and wide > .4 and not mid.any(): return "rails"
KINDS = {"plate": "License plate", "tow": "Tow bar", "rod": "Rod", "wing": "Wing", "spoiler": "Spoiler", "hood": "Hood", "lip": "Front lip", "rear": "Lower trim, rear bumper", "skirts": "Side skirts", "rails": "Roof rails"}
PLAIN = {"hood", "lip", "rear", "skirts", "rails"}           # the name says the place already

def _best(m, n, q):
    """which of several license plates one keeps, the highest wins: it touches the body, it has the size of the plates in this game (American, not the long European one), it has a frame, something is printed on it"""
    L = m.parts[n]; (w, h, _), c, s = q["size"], q["c"], np.sign(q["c"][2]); G = np.stack(np.meshgrid(np.linspace(-.3, .3, 13)*w+c[0], np.linspace(-.2, .2, 5)*h+c[1]), -1).reshape(-1, 2); front, top = np.full(len(G), -9.), np.full(len(G), -1)
    for i, (t, _) in enumerate(L):                           # what one sees in the middle of it from the front: the plate itself, without its frame
        a, b, d = t[:, 0, :2], t[:, 1, :2]-t[:, 0, :2], t[:, 2, :2]-t[:, 0, :2]; k = b[:, 0]*d[:, 1]-b[:, 1]*d[:, 0]; ok = np.abs(k) > 1e-10
        for j, g in enumerate(G) if ok.any() else ():
            p = g-a[ok]; u, v = (p[:, 0]*d[ok, 1]-p[:, 1]*d[ok, 0])/k[ok], (b[ok, 0]*p[:, 1]-b[ok, 1]*p[:, 0])/k[ok]; f = (u >= 0) & (v >= 0) & (u+v <= 1)
            if f.any():
                T = t[ok][f]; z = ((T[:, 0, 2]+u[f]*(T[:, 1, 2]-T[:, 0, 2])+v[f]*(T[:, 2, 2]-T[:, 0, 2]))*s).max()
                if z > front[j]: front[j], top[j] = z, i
    a = np.ptp(L[np.bincount(top[top >= 0]).argmax()][0].reshape(-1, 3), 0) if (top >= 0).any() else q["size"]
    return bool(q["d"].min() < .04), bool(w/np.hypot(h, q["size"][2]) < 2.4), bool((q["size"]-a)[:2].min() > .004), bool(np.mean([i >= 0 and L[i][1] in m.pictured for i in top]) > .15)

def judge(m, said=None, wheels=(), own=None):
    """-> [{node, name, on, why, doubt, kind}], in the order of their numbers. said: what the car file says, see file_says(). wheels: the middle of each wheel. own(): the ends where the body has a license plate, see own_plates()"""
    if not m.parts: return []
    need = {number(n) for n in (said or {}).get("required", [])}; rows = []; Q = {}
    for n in sorted(m.parts, key=number):
        q = Q[n] = m.look(n); kind = _kind(m, q); place = "at the back" if kind in ("wing", "spoiler") else _place(m, q); d = q["d"]; off90, mid = np.percentile(d, 90), np.median(d); doubt = False
        if kind == "plate": place, on, why = "front" if q["c"][2] < 0 else "rear", False, "A second license plate"
        elif q["size"][0] < .34 and any(abs(q["c"][0]-w[0]) < .2 and np.hypot(max(abs(q["lo"][1]-w[1]), abs(q["hi"][1]-w[1])), max(abs(q["lo"][2]-w[2]), abs(q["hi"][2]-w[2]))) < .36 for w in wheels): on, why, kind, place = False, "Belongs to the wheels of the car file", None, "at a wheel"
        elif q["seen"] < .1:
            on = q["area"] > .5 and all("interior" in t for t in q["mats"]) and mid < .012 and off90 < .04; why = "Lining of the cabin" if on else "Can't be seen from outside"
        elif max(q["size"]) < .13 and all("lightsemissive" in t or "script_rt" in t for t in q["mats"]): on, why = False, "A tiny screen or light, no body part"; doubt = q["seen"] > .5
        elif kind == "tow": on, why = False, "Something to tow with, no body part"
        elif d.min() > .04: on, why = False, "Floats in the air, it does not touch the body"
        elif kind == "hood": on, why = True, "Without it there is a hole in the body"
        elif off90 > .25: on, why = False, "Sticks out far from the body"
        elif kind == "wing": on, why, doubt = False, "Stands high above the body", True
        elif place == "on the roof" and off90 > .1: on, why, doubt = False, "Something carried on the roof", True
        elif place in ("behind the car", "in front of the car") and mid > .1: on, why, doubt = False, "Sticks out from the body", True
        else: on, why = True, "Lies on the body"; doubt = kind is None and max(q["size"]) > .5 or mid > .06
        if number(n) in need and not on:                     # the car file switches it on. Many files only copied that line, so not for plates and things nobody sees
            if kind != "plate" and q["seen"] >= .1 and place != "at a wheel": on, why, doubt = True, "The car file says it belongs on", True
        rows.append(dict(node=n, kind=kind, on=bool(on), why=why, doubt=bool(doubt), name=f"{KINDS[kind]}{'' if kind in PLAIN else ', '+place}" if kind else f"Part {number(n)}, {place}"))
    for end in {"front", "rear"}-set(own() if own and any(r["kind"] == "plate" for r in rows) else ()):                   # one stays where the body has none: tools/scripts/platefit.py hangs the game's own plate in its place
        L = [(_best(m, r["node"], Q[r["node"]]), -i, r) for i, r in enumerate(rows) if r["kind"] == "plate" and (Q[r["node"]]["c"][2] < 0) == (end == "front")]
        if L: k, _, r = max(L); r.update(on=True, why="Keeps a license plate on the car", doubt=not k[0])
    for i, r in enumerate(rows):                             # two in the same place: the first stays
        for o in rows[:i]:
            a, b = Q[r["node"]], Q[o["node"]]; cut = np.clip(np.minimum(a["hi"], b["hi"])-np.maximum(a["lo"], b["lo"])+.02, 0, None).prod(); both = (a["size"]+.02).prod()+(b["size"]+.02).prod()-cut
            if r["on"] and o["on"] and cut/both > .55 and np.percentile(np.sqrt(((a["P"][:, None]-b["P"])**2).sum(2)).min(1), 80) < .06: r.update(on=False, why=f"In the same place as \"{o['name']}\"", doubt=True); o["doubt"] = True
    seen = {}
    for r in rows: seen.setdefault(r["name"], []).append(r)
    for L in seen.values():
        for i, r in enumerate(L) if len(L) > 1 else (): r["name"] += f" ({i+1})"
    return rows

# ---------- the car file's own words ----------
def file_says(download, model):
    """{"required": [...]}: the ones that vehicles.meta always switches on. Only read, in memory, with the reader of gta5color.py"""
    import importlib.util
    s = importlib.util.spec_from_file_location("gta5color", next(p for p in HERE.parents if (p/"tools/scripts/gta5color.py").is_file())/"tools/scripts/gta5color.py"); G = importlib.util.module_from_spec(s); s.loader.exec_module(G); G.WANTED = re.compile(r"(vehicles|carvariations)[^/]*\.meta$", re.I); d = Path(download)
    def texts():
        files = [p for p in (sorted(d.rglob("*")) if d.is_dir() else [d]) if p.is_file()]
        for p in files:
            if re.search(r"vehicles[^/]*\.meta$", p.name, re.I) and p.stat().st_size < G.SMALL: yield p.read_bytes()
        for p in files:
            if p.suffix.lower() in (".rpf", ".zip", ".rar"):
                for found in G.containers(p, [], []): yield from (b for f, b in found.items() if "vehicles" in f.lower().rsplit("/", 1)[-1])
    for b in texts():
        for part in re.split(r"<modelName>", G.xml(b), flags=re.I)[1:]:
            if part.split("<", 1)[0].strip().lower() != model.lower(): continue
            k = re.search(r"<requiredExtras\b[^>/]*>(.*?)</requiredExtras>", part, re.S | re.I); return dict(required=[w.lower() for w in re.findall(r"\bEXTRA_(?:\d{1,2}|TEN|ELEVEN|TWELVE)\b", k[1] if k else "", re.I)])
    return {}

if __name__ == "__main__":
    sys.path.insert(0, str(HERE))
    try: print(json.dumps(file_says(sys.argv[1], sys.argv[2])))
    except Exception as e: print(json.dumps(dict(error=str(e)[:200])))      # a file that can't be read says nothing
