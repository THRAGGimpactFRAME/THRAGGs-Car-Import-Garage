"""kitparts.py <download folder> <car folder> <model name> : some GTA 5 cars keep their painted outer body as a tuning part, so that the main model shows bare inner metal.
This finds such parts in the download's carcols.meta and puts them into vehicle.glb (addpart.py). Only when the car lacks painted skin, and only parts that close such a gap: no wings, no second hoods.
Prints "@note ..." lines for the player. Run by newcar.py right after gta5-convert."""
import os, re, subprocess, sys, tempfile
from pathlib import Path
import numpy as np
R = Path(__file__).resolve().parents[2]; F = R/"src/vehicle-forge"; sys.path[:0] = [str(R/"launcher"), str(R/"tools/scripts")]; sys.path += [str(F), str(F/"studio"), str(F/"compiler"), str(F/"research")]
from glb import Glb
CELL, LOW, GAP, MOST = .04, .32, .025, 12            # size of a cell (m); a car with less paint than this seen from above is looked at; a part must lie this far outside what is there; parts that are tried
NOT = ("SPOILER", "ENGINE", "BRAKES", "GEARBOX", "HORN", "SUSPENSION", "ARMOUR", "NITROUS", "TURBO", "SUBWOOFER", "XENON", "WHEELS", "KNOB", "STEERING", "SEATS", "ICE", "INTERIOR", "PLT", "PLAQUE", "LIVERY", "HYDRO", "TRUNK", "DOOR_L", "DOOR_R", "EXHAUST")

def points(f, move=(0, 0, 0)):
    """points all over the surface, and which of them are car paint"""
    rng = np.random.default_rng(1); P, K = [], []; M = f.g["materials"]
    for x, m, w in f.walk():
        if "mesh" not in x or w or re.match(r"extra_|hub_|wheel", x.get("name", ""), re.I): continue
        for p in f.g["meshes"][x["mesh"]]["primitives"]:
            t = f.points(p, m)[f.acc(p["indices"]).reshape(-1, 3)]; n = np.maximum(1, (np.linalg.norm(np.cross(t[:, 1]-t[:, 0], t[:, 2]-t[:, 0]), axis=1)*1500).astype(int)); i = np.repeat(np.arange(len(t)), n); r = np.sort(rng.random((len(i), 2)), 1)
            c = M[p["material"]]; P.append((t[i]*np.stack([r[:, 0], r[:, 1]-r[:, 0], 1-r[:, 1]], 1)[:, :, None]).sum(1)+move); K.append(np.full(len(i), c["name"].startswith("vehicle_paint") and "baseColorTexture" not in c.get("pbrMetallicRoughness", {})))
    return (np.concatenate(P), np.concatenate(K)) if P else (np.zeros((0, 3)), np.zeros(0, bool))
VIEWS = ((1, 1), (0, -1), (0, 1))                    # from above, from the left, from the right
def seen(P, K, lo, size):
    """per view: height of the outermost point of each cell (-inf: nothing) and whether it is paint"""
    out = []
    for ax, s in VIEWS:
        o = [a for a in range(3) if a != ax]; g = ((P[:, o]-lo[o])/CELL).astype(int); ok = ((g >= 0) & (g < size[o])).all(1); k = g[ok, 0]*size[o[1]]+g[ok, 1]; d = P[ok, ax]*s; r = np.lexsort((-d, k)); u, i = np.unique(k[r], return_index=True)
        h = np.full(size[o[0]]*size[o[1]], -np.inf); c = np.zeros(len(h), bool); h[u] = d[r][i]; c[u] = K[ok][r][i]; out.append((h, c))
    return out

def sits(P, q):
    """how much of a part lies on or near the car's own surface: one made in place does at once, one that hangs on a bone only after the move"""
    c = lambda p: ((np.floor(p/.06).astype(np.int64)+500)*[1, 1000, 1000000]).sum(1); return float(np.isin(c(q), np.unique(c(P))).mean())
def twice(g, name, lo, size, new):
    """does this part lie on top of the car's own hood or trunk lid (same bone, nearly all of it)?"""
    a = [p for x, m, w in g.walk() if "mesh" in x and x.get("name", "").lower() == name for p in [np.concatenate([g.points(p, m)[g.acc(p["indices"]).ravel()].reshape(-1, 3, 3).mean(1) for p in g.g["meshes"][x["mesh"]]["primitives"]])]]
    if name not in ("bonnet", "boot") or not a: return False
    h = seen(np.concatenate(a), np.zeros(sum(map(len, a)), bool), lo, size)[0][0]; on = h > -np.inf; return bool((np.abs(h[on]-new[0][0][on]) < .08).mean() > .6)

def kit(files, model):
    """[(type, [(part, bone), ...])]: the first choice of every place of the car's tuning kit"""
    from gta5_convert import xml
    names, kits = set(), []
    for k, d in files.items():
        if not k.endswith(".meta"): continue
        try: root = xml(d)
        except Exception: continue
        for x in root.iter("Item"):
            if (x.findtext("modelName") or "").lower() == model and x.find("kits") is not None: names |= {(y.text or "").lower() for y in x.find("kits")}
            if x.find("visibleMods") is not None: kits.append(x)
    out = {}
    for x in kits:
        if (x.findtext("kitName") or "").lower() not in names: continue
        link = {(y.findtext("modelName") or "").lower(): y.findtext("bone") for y in x.findall("linkMods/Item")}
        for y in x.findall("visibleMods/Item"):
            t = (y.findtext("type") or "").removeprefix("VMT_"); n = (y.findtext("modelName") or "").lower(); more = [(z.text or "").lower() for z in y.findall("linkedModels/Item")]
            if t in NOT or t in out or not n and not more: continue
            out[t] = [(m, b or "chassis") for m, b in [(n, y.findtext("bone")), *((m, link.get(m)) for m in more)] if m and m != "none"]
    return list(out.items())

def main(download, car, model):
    from gta5_archive import discover
    from gta5_convert import convert
    base = car/"vehicle.glb"; g = Glb(base); P, K = points(g); lo, hi = np.percentile(P, .2, 0)-.1, np.percentile(P, 99.8, 0)+.1; size = np.ceil((hi-lo)/CELL).astype(int); now = seen(P, K, lo, size); h, c = now[0]; share = c.sum()/max((h > -np.inf).sum(), 1)
    if share >= LOW: return
    files = discover(download); rows = kit(files, model); of = {Path(k).stem: k for k in sorted(files, reverse=True) if k.endswith(".yft") and not k.endswith("_hi.yft")}; import gta5paint
    pivot = {x.get("name", "").lower(): (x["name"], x["extras"]["pivot"]) for x in reversed(g.g["nodes"]) if (x.get("extras") or {}).get("pivot")}; take, tried, old = [], 0, set()
    print(f"paint seen from above {share:.2f}; kit places {[t for t, _ in rows]}")
    with tempfile.TemporaryDirectory(dir=car) as tmp:
        for t, parts in rows:
            for n, bone in parts:
                if n not in of or tried >= MOST: continue
                size_ = max(len(files[of[n]]), len(files.get(of[n][:-4]+"_hi.yft", b"")))
                if size_ < 60000: continue
                tried += 1; d = Path(tmp)/n; d.mkdir(); bone, at = pivot.get(bone.lower(), ("chassis", [0, 0, 0]))
                try: convert(files, of[n], d/"vehicle.glb", gta5paint.painter(str(download), of[n]))
                except Exception as e: print(f"part {n}: {type(e).__name__}: {str(e)[:120]}"); continue
                q, k = points(Glb(d/"vehicle.glb")); still = any(at) and sits(P, q) > sits(P, q+at); bone += "~0"*still; q = q if still else q+at; new = seen(q, k, lo, size); gain = []
                for (a, was), (b, p) in zip(now, new): better = p & (b > np.where(a > -np.inf, a, -np.inf)+GAP) & ~was; gain.append(better.sum()/max((a > -np.inf).sum(), 1))
                print(f"part {n} [{t}] on {bone}: closes {[round(float(x), 3) for x in gain]}")
                if max(gain) < .03 and not (take and take[-1][2] == t): continue
                if twice(g, bone.split("~")[0].lower(), lo, size, new): old.add(bone.split("~")[0].lower())
                take.append((d, bone, t)); now = [(np.maximum(a, b), np.where(b > a, p, was)) for (a, was), (b, p) in zip(now, new)]
        if take:
            r = subprocess.run([sys.executable, "-B", str(R/"tools/scripts/addpart.py"), str(car), *(f"{d}@{b}" for d, b, _ in take)], capture_output=True, text=True, encoding="utf-8", errors="replace", env=dict(os.environ, PYTHONUTF8="1")); print((r.stdout+r.stderr)[-1500:])
            b = car/"vehicle-base.glb"; n0 = len(g.g["nodes"])
            if r.returncode: base.write_bytes(b.read_bytes()) if b.is_file() else None
            else:                                           # a part on the hood or on a door hangs below it, so that it opens with it; one that takes the place of the car's own hood replaces it
                g = Glb(base); N = g.g["nodes"]; on = dict(re.findall(r"^part (.+) on (\S+) moved by", r.stdout, re.M)); at = {x.get("name"): x for x, m, w in reversed(list(g.walk())) if np.allclose(m, np.eye(4))}
                for i in range(n0, len(N)):
                    b_ = at.get(on.get(N[i].get("name")))
                    if b_ is None or on[N[i]["name"]] == "chassis" or b_ is N[i]: continue
                    for x in N: x["children"] = [k for k in x["children"] if k != i] if i in x.get("children", ()) else x.get("children", [])
                    b_["children"].append(i)
                for x in N:
                    if not x.get("children", 1): del x["children"]
                for x in N[:n0]: x.pop("mesh", None) if x.get("name", "").lower() in old else None
                g.save(base); print("replaced:", sorted(old))
            if not r.returncode: print("@note This car keeps parts of its body as tuning parts. The launcher added them. Please look at the car from all sides.")
            b.unlink(missing_ok=True)
        done = now[0][1].sum()/max((now[0][0] > -np.inf).sum(), 1)
        if not take and rows and share < .2: print("@note Large parts of this car have no car paint. If something is missing, the maker kept it as a tuning part.")
        print(f"paint seen from above now {done:.2f}")
if __name__ == "__main__": main(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), sys.argv[3].lower().removesuffix(".yft"))
