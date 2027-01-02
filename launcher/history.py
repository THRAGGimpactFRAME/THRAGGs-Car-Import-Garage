"""history.py: one undo and redo for everything that can be changed on a car: settings, parts, colors, wheels, pictures and their color areas.
A step is the whole state as text; the parts of launcher.json that a build writes are no steps.
The steps of each car are kept until the window closes: looking at another car and coming back loses nothing."""
import hashlib, json, time
BUILD = {"version", "package", "built", "built_from", "built_of", "built_user", "built_by", "state", "measured", "look_put", "download", "model", "wheels", "exclude", "exclude_before", "notes", "color", "hand", "seen"}     # not made by the user


def settings(doc): return {k: v for k, v in doc.items() if k not in BUILD}
TYPED = ("put-maker", "put-name", "put-year")      # text fields: they have an undo of their own too
WHAT = dict(maker="the brand", name="the name", year="the year", host="the GTA 6 car", edits="colors and removed parts", fit="the wheels", rims="the first rims", own_rims="the rims", engine="the engine", look="lamps and colors", body="the body type", extras="optional parts", paint="the body color", ok="\"This is right\"",
            rig="model parts and pivots", collisions="the collisions", destruction="the destruction", handling="the handling", upgrades="the upgrades", audio="the sound", lights="the lights", stance="the stance", cockpit="cockpit and cameras", materials="the materials", curated="the curated liveries", finishes="the materials", partcolors="the part colors", size="the size", doors="the rear doors")
def plain(step):
    """a step without what a saved ready-made car leaves out: parts and body choices on Auto, empty values. Reopened, the car is the same one"""
    d, *rest = json.loads(step)
    if "body" in d: d["body"] = {k: v for k, v in (d["body"] or {}).items() if v != "auto"}
    if "select" in d: d["select"] = {k: v for k, v in (d["select"] or {}).items() if not v.get("auto", True)}
    if (d.get("engine") or {}).get("mode") == "file": d.pop("engine")
    if d.get("exclude"): d["exclude"] = sorted(d["exclude"])
    return [{k: v for k, v in d.items() if v not in (None, {}, [])}, *rest]
def described(old, new, names={}):
    """what differs between two steps, in the words of the window: for the tooltips and for the line at the bottom"""
    a, b = json.loads(old), json.loads(new); out = []
    for k in sorted({*a[0], *b[0]}):
        x, y = a[0].get(k), b[0].get(k)
        if x == y: continue
        if k == "select":
            parts = [names.get(r, r) for r in {*(x or {}), *(y or {})} if (x or {}).get(r) != (y or {}).get(r)]
            out.append(f"the part \"{parts[0]}\"" if len(parts) == 1 else "the chosen parts")
        else: out.append(WHAT.get(k, "a setting"))
    drawn = lambda x: [l for l in x if not l.get("cur")]
    if a[1] != b[1] and drawn(a[1]) == drawn(b[1]): out.append("a curated livery")        # only its own layers differ
    elif a[1] != b[1]:
        n, m = len(a[1]), len(b[1]); out.append("a new picture" if m > n else "a removed picture" if m < n else "a picture")
    elif a[2] != b[2]: out.append("the color areas of a picture")
    return " and ".join(out) if len(out) < 3 else "several settings"
def print_of(doc, liveries, car):
    """a short mark that changes when the user changes anything of a car: "changed since" in the list"""
    d = settings(doc); e = d.pop("extras", None)
    if e and set(doc["exclude"]) != set(doc.get("exclude_before", [None])): d["left out"] = sorted(n for n in doc["exclude"] if n in e)      # optional parts: only what is off counts, not who said so
    if d.get("look"):       # a laser that is in the game already ("Put the laser into the game now") is no reason to build again
        puts = doc.get("look_put", {}).values(); d["look"] = {k: v for k, v in d["look"].items() if k not in ("laser", "laser_color", "laser_clear") or v and not any(p.get(k, 0) == v for p in puts)}
    if not d.get("own_rims"): d.pop("own_rims", None)       # not chosen and "from the game" are the same car
    d["engine"] = {k: v for k, v in (d.get("engine") or {}).items() if k not in ("away", "home")}; d = {k: v for k, v in d.items() if v not in (None, {}, [], "")}
    if d.get("engine") == {"mode": "file"}: d.pop("engine")
    h = hashlib.sha256(json.dumps([d, liveries], sort_keys=True).encode())
    for l in liveries:
        f = car/l["areas"] if l.get("areas") else None
        if f and f.is_file(): h.update(f.read_bytes())
    return h.hexdigest()[:24]


class History:
    LIMIT = 200
    def __init__(self, window): self.w = window; self.files, self.kept, self.car, self.steps = {}, {}, None, []; self.clear()
    def clear(self):
        """another car is shown, or none: the steps of this one are put aside"""
        if self.car and self.steps: self.kept[self.car] = (self.steps, self.at)
        self.car, self.steps, self.at, self.key, self.when = None, [], -1, None, 0.
    def start(self):
        self.clear(); self.car = str(self.w.car); now = self.now(); old = self.kept.get(self.car)
        if old and plain(old[0][old[1]]) == plain(now): self.steps, self.at = old; self.steps[self.at] = now
        else: self.steps, self.at = [now], 0      # changed from outside since then: the old steps would not fit
    def now(self):
        w, areas = self.w, []
        for l in w.liveries:
            f = w.car/l["areas"] if l.get("areas") else None
            if f and f.is_file():
                s = f.stat(); k = (l["areas"], s.st_mtime_ns, s.st_size)
                if k not in self.files: b = f.read_bytes(); self.files[k] = hashlib.sha256(b).hexdigest(); self.files[self.files[k]] = b
                areas.append((l["areas"], self.files[k]))
        d, ok = settings(w.doc), w.doc.get("seen", {}).get("ok")
        if ok: d["ok"] = ok                  # "This is right" is a choice of the user too
        return json.dumps([d, w.liveries, areas], sort_keys=True)
    def touched(self, key=None):
        """something was changed. The same key within a moment is one step: a slider that is still moving"""
        if self.at < 0: return
        now, t = self.now(), time.monotonic()
        if now == self.steps[self.at]: return
        if key in TYPED and self.at > 0 and now == self.steps[self.at-1]: self.at -= 1; self.key = None; return      # the field's own undo: a step back, not one more step
        if key and key == self.key and t-self.when < 1.2 and self.at > 0 and self.at == len(self.steps)-1:
            if now == self.steps[self.at-1]: self.steps.pop(); self.at -= 1; self.key = None
            else: self.steps[self.at] = now
        else: self.steps = self.steps[max(0, self.at+1-self.LIMIT):self.at+1]+[now]; self.at = len(self.steps)-1; self.key = key
        self.when = t
    def absorb(self):
        """a change the program made by itself (boxes that make room for an engine): belongs to the last step"""
        if self.at >= 0: self.steps[self.at] = self.now()
    def past(self): return self.steps[:max(self.at, 0)]
    def coming(self): return self.steps[self.at+1:]
    def next_change(self, by, names={}):
        """what undo (-1) or redo (1) would change, "" when there is nothing"""
        to = self.at+by
        if self.at < 0 or not 0 <= to < len(self.steps): return ""
        return described(self.steps[min(to, self.at)], self.steps[max(to, self.at)], names) or "a setting"
    def go(self, by):
        """by -1 = undo, 1 = redo. -> {names of what changed}, empty when there is nothing"""
        to = self.at+by
        if self.at < 0 or not 0 <= to < len(self.steps): return set()
        old, new = json.loads(self.steps[self.at]), json.loads(self.steps[to]); w = self.w; self.at, self.key = to, None
        for k in {*old[0], *new[0]}:
            if k == "ok": w.doc.setdefault("seen", {})["ok"] = new[0].get(k, [])
            elif k in new[0]: w.doc[k] = new[0][k]
            else: w.doc.pop(k, None)
        w.liveries[:] = new[1]
        for name, k in new[2]:
            f = w.car/name
            if not f.is_file() or f.read_bytes() != self.files[k]: f.write_bytes(self.files[k])
        return {k for k in {*old[0], *new[0]} if old[0].get(k) != new[0].get(k)} | ({"liveries"} if old[1:] != new[1:] else set())
