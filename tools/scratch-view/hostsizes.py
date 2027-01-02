"""hostsizes.py: writes launcher/gamesizes.json, the measured size of every car of the game that the launcher knows (gamecars.json).
Everything comes out of the game's own car files in levels.rpf (read only, opened for reading, nothing is copied out):
  body     the triangles of the car's most detailed near model (the box and the three outlines)
  wheels   the four wheel shapes of the car's collision (middle, radius, width); the game rolls the car on these
Only numbers and outlines as pictures of a few kilobytes are kept, never a mesh. Layouts of the files: OpenRage (MIT licence), src/openrage/crates/io/or-io/src/gta6/headerless.

A car file has no name list (the table of levels.rpf is locked), so the file is scanned once for fragments and each one states its own name:
  tools/venv/Scripts/python.exe -B tools/scratch-view/hostsizes.py          (about 10 minutes the first time, the scan is kept in tools/logs/gamefrags.json)
Run it again only after a game update."""
import json, sys, zlib, struct, time
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[2]
CODE = ROOT/"launcher"
sys.path[:0] = [str(CODE), str(ROOT/"tools/scripts")]
from steps import model_hash
import sizedata

def game():
    import places
    g = places.game()
    if not g: sys.exit("Write the folder of your runner into setup.json first (see SETUP.md)")
    return Path(g)
FRAGS = ROOT/"tools/logs/gamefrags.json"


# ---------- finding the car files ----------
def whose(name, wanted):
    """the car a fragment's name belongs to, or None. A car has up to three files: <model> (far), <model>_mid and <model>_hi (near)"""
    stem = name[:-4] if name.endswith((".#ft", ".#dr")) else name
    for s in (stem, stem[:-3] if stem.endswith("_hi") else "", stem[:-4] if stem.endswith("_mid") else ""):
        m = wanted.get(model_hash(s)) if s else None
        if m: return m
def scan(path, say=print):
    """{model: [offset of each of its fragment files]}. Every zlib stream on a 16-byte boundary whose first bytes look like a fragment root is asked for its name"""
    wanted = {c["hash"]: c["model"] for c in json.loads((CODE/"gamecars.json").read_text(encoding="utf-8"))}
    found, CH, t = {}, 64 << 20, time.time()
    with path.open("rb", buffering=0) as f:
        size, pos = path.stat().st_size, 0
        while pos < size:
            f.seek(pos); buf = f.read(CH+4096)
            x = np.frombuffer(buf, np.uint8, min(len(buf), CH)//16*16).reshape(-1, 16)
            for i in np.flatnonzero((x[:, 0] == 0x78) & np.isin(x[:, 1], [0x01, 0x5e, 0x9c, 0xda])):
                at = int(i)*16
                try: h = zlib.decompressobj().decompress(buf[at:at+2048], 0xB8)
                except zlib.error: continue
                if len(h) < 0xB8: continue
                q = struct.unpack_from("<23Q", h)
                if q[0] != 0 or any((q[k] >> 28) != 5 or q[k] >> 32 for k in (1, 3, 21)): continue
                try: name = text(Reader(f, pos+at), q[21] & 0xfffffff)
                except (ValueError, zlib.error): continue
                model = whose(name, wanted)
                if model: found.setdefault(model, []).append(pos+at)
            pos += CH
            if pos % (CH*64) == 0: say(f"{pos/1e9:.0f} of {size/1e9:.0f} GB, {len(found)} cars, {time.time()-t:.0f} s")
    return found


# ---------- reading one car file ----------
class Reader:
    """a car file is a row of zlib streams on 16-byte boundaries: first the blocks of the system part, then those of the graphics part"""
    def __init__(self, f, off): self.f, self.next, self.blocks, self.data = f, off, [], bytearray()
    def more(self):
        self.f.seek(self.next)
        if self.f.read(1) == b"\0":                          # now and then the next stream starts after a few empty bytes
            gap = self.f.read(1 << 16); self.next += next((i for i in range(15, len(gap), 16) if gap[i] == 0x78), -1)+1
        self.f.seek(self.next); d = zlib.decompressobj(); out = bytearray(); used = 0
        while not d.eof:
            b = self.f.read(1 << 16)
            if not b or len(out) > 1 << 27: raise ValueError("a stream does not end")
            used += len(b); out += d.decompress(b)
        used -= len(d.unused_data); self.next = (self.next+used+15) & ~15; self.blocks.append(bytes(out)); self.data += out
    def upto(self, end):
        while len(self.data) < end:
            if len(self.blocks) > 24: raise ValueError("too far")
            self.more()
        return self.data

def text(r, at): d = r.upto(at+1); d = r.upto(at+64) if len(d) < at+64 else d; return bytes(d[at:at+64]).split(b"\0")[0].decode("ascii", "replace").lower()

class Fragment:
    def __init__(self, f, off):
        r = Reader(f, off); r.more(); head = r.blocks[0]
        # the system part says how many of its blocks and of the graphics blocks there are (the map at offset 8)
        at = struct.unpack_from("<Q", head, 8)[0] & 0xfffffff; v = r.upto(at+10); nv, np_ = v[at+8], v[at+9]
        try:
            while len(r.blocks) < nv+np_: r.more()
        except zlib.error: pass
        self.blocks, self.nv = r.blocks, nv; self.split(nv)
    def split(self, nv): self.v = b"".join(self.blocks[:nv]); self.p = b"".join(self.blocks[nv:])
    def u(self, fmt, at): return struct.unpack_from("<"+fmt, self.v, at)[0]
    def ptr(self, at):
        q = self.u("Q", at)
        if not q: return None
        a = q & 0xfffffff
        if q >> 28 != 5 or a >= len(self.v): raise ValueError("bad pointer")
        return a
    def to(self, at):
        a = self.ptr(at)
        if a is None: raise ValueError("missing pointer")
        return a
    def name(self, at): a = self.to(at); return self.v[a:self.v.index(b"\0", a)].decode("ascii", "replace")

def skeleton(F, draw):
    """[(name, 4x4 bind matrix in car space)]"""
    sk = F.ptr(draw+0x18)
    if sk is None: return []
    n = F.u("H", sk+0x6C); bones = F.to(sk+0x28); inv = F.to(sk+0x30); out = []
    for i in range(n):
        m = np.frombuffer(F.v, "<f4", 16, inv+64*i).reshape(4, 4).astype(float)[:, :3]      # four columns of the inverse bind
        M = np.eye(4); M[:3, :3] = m[:3].T; M[:3, 3] = m[3]
        out.append((F.name(bones+80*i+0x30), np.linalg.inv(M) if abs(np.linalg.det(M)) > 1e-9 else np.eye(4)))
    return out

def geometry(F, g):
    """(points, triangles) of one geometry, or None"""
    vb = F.to(g+0x08)
    if (F.u("H", vb+0x0C), F.u("H", vb+0x0E)) != (4, 9): return None
    n = F.u("I", vb+8); data = (F.u("Q", vb+0x18) & 0xfffffff); data = F.p[data:data+4*n]; dec = F.to(vb+0x40)
    count = F.u("Q", dec+0x138) >> 10; code, size, start = F.v[dec+0x104], F.v[dec+0xD0], F.u("I", dec)
    if (code, size) == (0x10, 8):
        origin = np.array(struct.unpack_from("<3f", data, 0x60)); axis = struct.unpack_from("<I", data, 0x6C)[0]; step = np.array(struct.unpack_from("<3f", data, 0x70))
        a, b = np.frombuffer(data, "<u4", count*2, start).reshape(-1, 2).T; q = np.c_[a >> 8, ((b & 0xFFFF) << 8) | (a & 0xFF), b >> 16]
        P = np.empty((count, 3)); order = ((2, 1, 0), (2, 0, 1), (0, 1, 2))[axis]
        for lane, ax in enumerate(order): P[:, ax] = origin[lane]+q[:, lane]*step[lane]
    elif (code, size) == (6, 12): P = np.frombuffer(data, "<f4", count*3, start).reshape(-1, 3).astype(float)
    else: return None
    rec = F.to(g+0x40); ib = F.to(rec)
    m_i = F.u("I", ib+8); idx = F.u("Q", ib+0x18) & 0xfffffff; I = F.p[idx:idx+4*m_i]
    w = np.frombuffer(I, "<u4"); m = int(w[0] & 0xFFFF); t, listed = int(w[1]), int(w[2])
    if not w[0] >> 31 or not t: return None
    recs = w[3:3+4*m].reshape(m, 4)[:, 1]                                  # per meshlet: where its vertex list and triangles start
    vstart, tstart = (recs & 0xFFFF).astype(np.int64), (recs >> 16).astype(np.int64)
    for s in (vstart, tstart):                                              # 16-bit offsets that carry on past 65,536
        s += 65536*np.cumsum(np.r_[0, np.diff(s) < 0])
    tri = w[3+4*m:3+4*m+t]; let = (tri >> 21).astype(np.int64)
    which = np.searchsorted(tstart, np.arange(t), "right")-1
    if np.any((which & 0x7FF) != let): return None
    lst = np.frombuffer(I, "<u2", listed, 4*(3+4*m+t))
    local = np.stack([(tri >> s) & 0x7F for s in (0, 7, 14)], 1).astype(np.int64)
    T = lst[vstart[which][:, None]+local].astype(np.int64)
    if T.max() >= count: return None
    return P, T

def levels(F, draw):
    for l in range(4):
        lv = F.ptr(draw+0x50+8*l)
        if lv is None: continue
        n = F.u("H", lv+8)
        if not n: continue
        models = F.to(lv); out = []
        for i in range(n):
            m = F.to(models+8*i); count = F.u("H", m+0x10)
            if not count or not F.v[m+0x34] & 1: continue                   # drawn in the main view
            geos = F.to(m+0x08); out.append((F.v[m+0x33], F.ptr(m+0x28) is not None, [F.to(geos+8*j) for j in range(count)]))
        if out: return out
    return []

def body(F):
    """all triangles of the near model in game axes (x right, y forward, z up)"""
    draw = F.to(0x18); bones = skeleton(F, draw); out = []
    for bone, palette, geos in levels(F, draw):
        for g in geos:
            got = geometry(F, g)
            if got is None: continue
            P, T = got
            dec = F.to(F.to(g+0x08)+0x40)
            # a part without blend weights stands in the space of its own bone
            skinned = any(F.v[dec+0x104+k] for k in (2,)) or palette
            if not skinned and bone < len(bones): M = bones[bone][1]; P = P@M[:3, :3].T+M[:3, 3]
            out.append(P[T])
    return np.concatenate(out) if out else np.zeros((0, 3, 3))

def wheels(F):
    """{"lf": (x, y, z, radius, width)}: the wheel shapes of the collision, named by the bones they hang on"""
    draw = F.to(0x18); bones = skeleton(F, draw); arch = F.to(0x10); comp = F.to(arch+0x20)
    n = F.u("H", comp+0x98); ptrs = F.to(comp+0x70); mats = F.to(comp+0x78); found = []
    for i in range(n):
        c = F.ptr(ptrs+8*i)
        if c is None: continue
        M = np.frombuffer(F.v, "<f4", 16, mats+64*i).reshape(4, 4).astype(float)
        hi, lo = np.array([F.u("f", c+0x20+4*k) for k in range(3)]), np.array([F.u("f", c+0x30+4*k) for k in range(3)])
        found.append((F.v[c+0x10], M[3, :3]+(M[:3, :3].T@((hi+lo)/2)), (hi-lo)/2))
    out = {}
    for name, M in bones:
        if name not in ("wheel_lf", "wheel_rf", "wheel_lr", "wheel_rr"): continue
        p = M[:3, 3]
        # a wheel's shape: round (the two radii alike), wider than a disc brake, on the bone. Some bones carry a small helper shape too: the largest one counts
        near = [(-h[1], np.linalg.norm(at-p), i, at, h) for i, (kind, at, h) in enumerate(found) if np.linalg.norm(at-p) < .25 and .15 < h[1] < 1.4 and abs(h[1]-h[2]) < .02 and .04 < h[0] < h[1]]
        if near:
            *_, at, h = min(near, key=lambda x: x[:3]); out[name[6:]] = [float(at[0]), float(at[1]), float(at[2]), float((h[1]+h[2])/2), float(2*h[0])]
    return out


def measure(f, off):
    """everything about one car file, or None when it is not a whole car. Proof that it was read right: the triangles reach exactly the box the file states"""
    F = Fragment(f, off)
    for nv in (F.nv, F.nv-1, F.nv+1):                     # one car (PMP 700) states one system block more than it has
        if not 0 < nv < len(F.blocks): continue
        F.split(nv)
        try: T = body(F); break
        except (ValueError, IndexError, struct.error): error = True
    else: raise ValueError("the triangles can not be read")
    w = wheels(F)
    if len(T) < 200 or len(w) < 4: return None
    lo, hi = T.reshape(-1, 3).min(0), T.reshape(-1, 3).max(0); draw = F.to(0x18)
    stated = np.array([[F.u("f", draw+o+4*k) for k in range(3)] for o in (0x30, 0x40)])
    off_by = float(max((stated[0]-lo).max(), (hi-stated[1]).max(), 0.))      # how far the triangles reach out of the stated box; some files state a much larger one
    return dict(off_by=round(off_by, 4), triangles=int(len(T)), box=[[round(float(x), 4) for x in lo], [round(float(x), 4) for x in hi]], wheels={k: [round(x, 4) for x in v] for k, v in w.items()}, clearance=sizedata.clearance(T, w),
                outline=sizedata.outlines(T, w))

def main():
    path = game()/"levels.rpf"; st = [path.stat().st_size, path.stat().st_mtime_ns]
    old = json.loads(FRAGS.read_text()) if FRAGS.exists() else {}
    if old.get("stamp") != st:
        old = dict(stamp=st, cars=scan(path)); FRAGS.parent.mkdir(parents=True, exist_ok=True); FRAGS.write_text(json.dumps(old))
    cars, bad = {}, {}
    with path.open("rb") as f:
        for c in json.loads((CODE/"gamecars.json").read_text(encoding="utf-8")):
            m = c["model"]; best = None
            for off in old["cars"].get(m, []):                 # near, middle and far model: the one with the most triangles
                try: got = measure(f, off)
                except (ValueError, IndexError, struct.error, zlib.error, np.linalg.LinAlgError) as e: bad[m] = str(e) or type(e).__name__; continue
                if got and (best is None or got["triangles"] > best["triangles"]): best = got
            if best: cars[c["hash"]] = dict(model=m, **best); bad.pop(m, None)
    out = dict(source="levels.rpf of the game: body triangles and wheel collision shapes of each car's own file (tools/scratch-view/hostsizes.py)", cell=sizedata.CELL, cars=cars)
    (CODE/"gamesizes.json").write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
    far = {c["model"]: c["off_by"] for c in cars.values() if c["off_by"] > .03}
    print("triangles outside the box the file states:", far)
    print(len(cars), "cars measured;", len(bad), "not read:", bad, "; no file found:", sorted({c["model"] for c in json.loads((CODE/'gamecars.json').read_text(encoding='utf-8'))}-set(old["cars"])))
if __name__ == "__main__": main()
