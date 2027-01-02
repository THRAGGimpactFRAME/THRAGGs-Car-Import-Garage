"""3D view of a converted car: look, turn, click parts, try colors, wheels and liveries.

    scene = Scene.from_glb(path)      # numpy/Pillow only, may run in a thread
    view = CarView(); view.set_scene(scene)

Car space (metres): y up, front at -z, left at -x.  Colors are 0..1 as seen on screen.
A "piece" is all triangles of one (node name, material index).  Demo and test:

    python launcher/view3d.py <car folder>
    python launcher/view3d.py --shot <car folder> <out.png> [side]

For the selection pages: set_tool / tris_picked, set_marks, set_lids / open_lid, set_engine / set_engine_edit, see_through.

SELECTION, one for all pages (Model parts, Structure, and whoever else likes: Parts, Colors). The view keeps the chosen triangles itself:
    view.set_select(mode)        mode "click" (one triangle), "piece" (all that is connected), "material", "box", "lasso", "brush"; None = the
                                 tool is off again (tool "click" as always). Mouse: click / drag replaces, Shift adds, Alt takes off (the brush
                                 always adds; Alt takes off). Right or middle button turns the car. Escape is the page's business.
    view.set_through(on)         box, lasso, brush: also what is covered (else only what is seen)
    view.set_brush(px)           size of the brush; the mouse wheel changes it (signal brush_changed)
    view.selection_changed       signal after every change, by mouse or by one of the calls below
    view.selection_parts()       [(node, material, [triangle numbers inside the piece]), ...]   (scene.numbers(parts) = numbers in scene.tri)
    view.selection_mask()        bool per triangle of scene.tri;    view.selection_count() -> (triangles, pieces)
    view.set_selection(x, how)   x = parts, numbers or bool mask; how "replace" | "add" | "remove"
    view.select_none / select_all / select_invert / select_grow / select_shrink / select_connected / select_material / select_mirror
    view.show_selection(on)      hide or show the light on it (the choice is kept)
The choice is lit on top of set_marks() and lamps; a new car starts with none.

DRAWN OVER THE CAR (skeleton, hinges, collision shape; only on the screen, never in grab_picture):
    view.set_overlay(key, lines=[(points (n,3), (r,g,b), width, dashed)], dots=[(point, (r,g,b), radius_px)], texts=[(point, text, (r,g,b))],
                     wire=[(segments (n,2,3), (r,g,b), width)])            key alone = that overlay away
    view.set_handles([{"id", "at", "kind": "move" (3 arrows) | "dot", "color", "label", "locked"}])     [] = away
    view.handle_moved(id, point)  while dragging;  view.handle_released(id);  view.handle_clicked(id)
    view.project(point) -> (x, y) in the widget, or None
For the rest of the window: set_night / set_lights, set_before, set_tries (colors of the mod shop), focus_on, set_snaps, hovered_at.
"""
from __future__ import annotations

import ctypes
import io
import json
import math
import os
import struct
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path

import numpy as np
from PIL import Image

import OpenGL
OpenGL.ERROR_CHECKING = False
OpenGL.ERROR_LOGGING = False
from OpenGL import GL as g  # noqa: E402

from PySide6.QtCore import QEvent, QObject, QPointF, QRunnable, QSize, Qt, QThreadPool, QTimer, Signal  # noqa: E402
from PySide6.QtGui import QBrush, QColor, QImage, QPainter, QPainterPath, QPen, QPolygonF, QSurfaceFormat  # noqa: E402
from PySide6.QtOpenGL import QOpenGLFramebufferObject, QOpenGLFramebufferObjectFormat  # noqa: E402
from PySide6.QtOpenGLWidgets import QOpenGLWidget  # noqa: E402

# The page "Drive" hangs on the view through this mixin (viewplay.py, helper "play"). Without the file the view works as before.
from viewextra import GONE_DARK, VEIL, ViewExtra  # noqa: E402
try:
    from viewplay import ViewPlay  # noqa: E402
except Exception as _e:                                 # missing or broken: no drive page, the view stays
    if not isinstance(_e, ModuleNotFoundError):
        print("viewplay:", repr(_e), file=sys.stderr)

    class ViewPlay:
        pass

# ---------------------------------------------------------------- sides

SIDE_NAMES = ("left", "right", "top", "front", "rear")
# picture right (u), picture up (v), towards the viewer (n): launcher/DESIGN.md
SIDES = {
    "left":  (np.array([0., 0, 1]), np.array([0., 1, 0]), np.array([-1., 0, 0])),
    "right": (np.array([0., 0, -1]), np.array([0., 1, 0]), np.array([1., 0, 0])),
    "top":   (np.array([1., 0, 0]), np.array([0., 0, -1]), np.array([0., 1, 0])),
    "front": (np.array([-1., 0, 0]), np.array([0., 1, 0]), np.array([0., 0, -1])),
    "rear":  (np.array([1., 0, 0]), np.array([0., 1, 0]), np.array([0., 0, 1])),
}
VIEWS = {"left": (-90, 0), "right": (90, 0), "top": (0, 90), "front": (180, 0), "rear": (0, 0), "three": (-146, 13), "below": (180, -90)}
INSIDE = "inside"    # the view from the driver's seat: its own camera, see _inside_view
# A livery covers surfaces that face the viewer more than FACING and lie at most OUTER metres behind the outermost surface.
# As in liveries.py a panel that is seen for the most part is covered whole: no hole behind a mirror or a wing.
FACING, OUTER = .2, .012
MAX_SLOTS = 32       # picture placements at once ("both" uses two)
CLASS_PAINT, CLASS_GLASS, CLASS_OTHER = 1, 2, 4
def on_mask(x):
    """Which classes of surface a livery covers on its side: as liveries.WANTED."""
    if x.get("kind") == "logo" and x["side"] in ("front", "rear", "top"):
        return 5
    if x.get("on") == "paint" or x["side"] in ("front", "rear"):
        return 1
    return 5 if x["side"] == "top" else 7                                   # the shader takes glass only where it looks to the side


class CarFileError(Exception):
    """The car file can not be shown; str(e) is a short plain sentence."""


def _lin(c):
    c = np.clip(np.asarray(c, float), 0, 1)
    return np.where(c <= .04045, c/12.92, ((c+.055)/1.055)**2.4)


def _srgb(c):
    c = np.clip(np.asarray(c, float), 0, 1)
    return np.where(c <= .0031308, c*12.92, 1.055*c**(1/2.4)-.055)


# ---------------------------------------------------------------- the car file (no Qt, no OpenGL)

_CT = {5120: "i1", 5121: "u1", 5122: "<i2", 5123: "<u2", 5125: "<u4", 5126: "<f4"}
_NC = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}
SOLID, CUTOUT, DECAL, GLASS = 0, 1, 2, 3


class Piece:
    __slots__ = ("node", "material", "start", "count", "chunks", "center", "lo", "hi", "wheel")

    @property
    def key(self):
        return self.node, self.material


class Material:
    __slots__ = ("name", "color", "alpha", "metal", "rough", "coat", "glow", "tex", "normal", "layer", "uv")


def _guess_look(m, name):
    """Look of a GTA V material from its name; the file itself only knows a color picture."""
    n = name.lower()
    m.coat = 0.
    if "carpaint" in n or n.startswith("vehicle_paint"):
        m.metal, m.rough, m.coat = .3, .38, 1.
    elif "chrome" in n or "mirror" in n:
        m.metal, m.rough = .95, .1
    elif "carbon" in n:
        m.metal, m.rough, m.coat = 0., .45, .8
    elif "tire" in n or "tyre" in n or "rubber" in n:
        m.metal, m.rough = 0., .85
    elif "lightsemissive" in n:
        m.metal, m.rough, m.coat = 0., .3, .6
    elif "interior" in n:
        m.metal, m.rough = 0., .7
    elif n.startswith("vehicle_"):
        m.metal, m.rough = min(m.metal, .2), .42


class Scene:
    """Everything of one GLB in plain arrays, sorted so that it draws with few calls."""

    @classmethod
    def from_glb(cls, path, max_picture=2048):
        path = Path(path)
        try:
            data = path.read_bytes()
        except OSError:
            raise CarFileError(f"The file {path.name} could not be opened.") from None
        try:
            return cls(data, path, max_picture)
        except CarFileError:
            raise
        except MemoryError:
            raise CarFileError("This car is too big for the free memory.") from None
        except Exception as e:
            raise CarFileError(f"The file {path.name} is damaged or not a car model.") from e

    def __init__(self, data, path, max_picture):
        t0 = time.perf_counter()
        if len(data) < 20 or data[:4] != b"glTF" or struct.unpack_from("<I", data, 4)[0] != 2:
            raise CarFileError(f"The file {path.name} is not a GLB model.")
        n = struct.unpack_from("<I", data, 12)[0]
        doc = json.loads(data[20:20+n])
        blob = memoryview(data)[28+n:]
        self.path, self.doc, self._blob = path, doc, blob
        if "KHR_draco_mesh_compression" in doc.get("extensionsRequired", ()):
            raise CarFileError("This model is packed in a way that can not be read (Draco).")
        self._read_materials(doc)
        used = sorted({m for x in doc.get("meshes", ()) for m in (p.get("material", -1) for p in x["primitives"]) if m >= 0})
        self.max_picture = max_picture
        self.pictures = {}
        with ThreadPoolExecutor(min(6, os.cpu_count() or 2)) as pool:
            jobs = pool.submit(self._read_pictures, used, pool)
            self._read_geometry(doc)
            self.pictures = jobs.result()
        self._sort()
        self.load_seconds = time.perf_counter()-t0
        self._labels, self._faces = {}, None
        self._near, self._skins, self._block = None, None, None
        self._seen = {}                         # seen_panels: the last answer per side

    def warm(self):
        """What the first clicks need, worked out ahead (fine in a thread)."""
        for i in range(len(self.pieces)):
            self._island_labels(i)
        self._panel_faces()
        self.surfaces()

    # -- parts of the file
    def _accessor(self, i):
        a = self.doc["accessors"][i]
        t, w, count = np.dtype(_CT[a["componentType"]]), _NC[a["type"]], a["count"]
        if "bufferView" not in a:
            return np.zeros((count, w), "f4")
        v = self.doc["bufferViews"][a["bufferView"]]
        step = v.get("byteStride") or t.itemsize*w
        r = np.ndarray((count, w), t, self._blob, v.get("byteOffset", 0)+a.get("byteOffset", 0), (step, t.itemsize))
        if a.get("normalized") and t.kind in "ui":
            r = np.maximum(r.astype("f4")/np.iinfo(t).max, -1)
        return r

    def _read_materials(self, doc):
        self.materials = []
        for i, x in enumerate(doc.get("materials", ())):
            m = Material()
            m.name = x.get("name") or f"material {i}"
            p = x.get("pbrMetallicRoughness", {})
            c = list(p.get("baseColorFactor", (1, 1, 1, 1)))
            m.color, m.alpha = np.array(c[:3], float), float(c[3])          # linear, as glTF says
            m.metal, m.rough = float(p.get("metallicFactor", 1)), float(p.get("roughnessFactor", 1))
            m.glow = 1. if any(x.get("emissiveFactor", (0, 0, 0))) else 0.
            t = p.get("baseColorTexture", {})
            m.tex, m.uv = self._picture_index(t), int(t.get("texCoord", 0))
            m.normal = self._picture_index(x.get("normalTexture", {}))
            glass = x.get("alphaMode") == "BLEND" or "KHR_materials_transmission" in x.get("extensions", {})
            m.layer = GLASS if glass else SOLID
            _guess_look(m, m.name)
            if "script_rt" in m.name.lower() and m.tex is None:             # a screen that the old game draws on while one drives: dark without it
                m.color, m.glow, m.rough = np.full(3, .012), 0., .3
            if glass:
                m.rough, m.metal, m.coat = .05, 0., 0.
                if m.alpha >= .99 and m.tex is None:
                    m.alpha = .35
            self.materials.append(m)
        m = Material()                                                      # for triangles without a material
        m.name, m.color, m.alpha, m.metal, m.rough, m.coat, m.glow = "none", np.full(3, .4), 1., 0., .6, 0., 0.
        m.tex = m.normal = None
        m.layer, m.uv = SOLID, 0
        self._nomat = m

    def material(self, i):
        return self.materials[i] if 0 <= i < len(self.materials) else self._nomat

    def _picture_index(self, ref):
        if "index" not in ref:
            return None
        try:
            return int(self.doc["textures"][ref["index"]]["source"])
        except (KeyError, IndexError, TypeError):
            return -1                                                       # lost picture: grey

    def _read_pictures(self, used, pool):
        want = {}
        for i in used:
            m = self.material(i)
            if m.tex is not None:
                want[m.tex, "color"] = None
            if m.normal is not None:
                want[m.normal, "normal"] = None
        jobs = {k: pool.submit(self._decode, *k) for k in want}
        return {k: j.result() for k, j in jobs.items()}

    def _decode(self, i, kind):
        """(RGBA array or None when lost, share of see-through dots, kind of alpha)"""
        try:
            x = self.doc["images"][i]
            v = self.doc["bufferViews"][x["bufferView"]]
            o = v.get("byteOffset", 0)
            with Image.open(io.BytesIO(self._blob[o:o+v["byteLength"]])) as im:
                limit = self.max_picture if kind == "color" else min(1024, self.max_picture)
                if max(im.size) > limit:
                    im.thumbnail((limit, limit), Image.Resampling.BILINEAR, reducing_gap=2)
                has = im.mode in ("RGBA", "LA", "PA") or "transparency" in im.info
                a = np.asarray(im.convert("RGBA"))
        except Exception:
            return None
        if kind == "normal":
            s = a[::max(1, a.shape[0]//64), ::max(1, a.shape[1]//64), :2].reshape(-1, 2).astype(float)
            return (a, 0., False) if s.std(0).max() > 1.5 else None         # flat: not worth drawing
        clear = float((a[..., 3] < 60).mean()) if has else 0.
        full = float((a[..., 3] > 200).mean()) if has else 1.
        return a, clear, clear > .02 and full > .02

    def _read_geometry(self, doc):
        def local(x):
            if "matrix" in x:
                return np.array(x["matrix"], float).reshape(4, 4).T
            X, Y, Z, w = x.get("rotation", (0, 0, 0, 1))
            m = np.eye(4)
            m[:3, :3] = [[1-2*(Y*Y+Z*Z), 2*(X*Y-Z*w), 2*(X*Z+Y*w)], [2*(X*Y+Z*w), 1-2*(X*X+Z*Z), 2*(Y*Z-X*w)],
                         [2*(X*Z-Y*w), 2*(Y*Z+X*w), 1-2*(X*X+Y*Y)]]
            m[:3, :3] *= np.array(x.get("scale", (1, 1, 1)), float)
            m[:3, 3] = x.get("translation", (0, 0, 0))
            return m

        nodes, todo, seen = doc.get("nodes", []), [], set()
        scenes = doc.get("scenes")
        roots = scenes[doc.get("scene", 0)].get("nodes", ()) if scenes else range(len(nodes))
        stack = [(r, np.eye(4)) for r in reversed(list(roots))]
        self.node_names = []
        while stack:
            i, up = stack.pop()
            if i in seen:
                continue
            seen.add(i)
            x = nodes[i]
            m = up@local(x)
            name = x.get("name") or f"node {i}"
            self.node_names.append(name)
            if "mesh" in x:
                todo.append((i, name, m, x["mesh"]))
            stack += [(k, m) for k in reversed(x.get("children", ()))]

        P, N, T, F, at = [], [], [], [], 0
        self._chunks = []                       # (key, first triangle, count, node index, primitive index)
        ntri = 0
        for i, name, M, mesh in todo:
            A = M[:3, :3]
            det = np.linalg.det(A)
            B = np.linalg.inv(A).T if abs(det) > 1e-12 else np.eye(3)
            for k, p in enumerate(doc["meshes"][mesh]["primitives"]):
                if p.get("mode", 4) != 4 or "POSITION" not in p["attributes"]:
                    continue
                at_ = p["attributes"]
                mat = p.get("material", -1)
                v = self._accessor(at_["POSITION"])
                f = self._accessor(p["indices"]).reshape(-1) if "indices" in p else np.arange(len(v))
                f = f[:len(f)//3*3].astype(np.int64)
                if not len(f):
                    continue
                if f.max() >= len(v):
                    raise CarFileError(f"The file {self.path.name} is damaged (points are missing).")
                mark = np.zeros(len(v), bool)
                mark[f] = True
                keep = None
                if not mark.all():              # many primitives may share one big list of points
                    keep = np.flatnonzero(mark)
                    new = np.zeros(len(v), np.int64)
                    new[keep] = np.arange(len(keep))
                    f = new[f]

                def take(key, width):
                    if key not in at_:
                        return None
                    r = self._accessor(at_[key])
                    if len(r) < len(v):
                        return None
                    r = r[:len(v)] if keep is None else r[keep]
                    return np.nan_to_num(np.asarray(r[:, :width], "f4"), posinf=0, neginf=0)

                pos = (take("POSITION", 3).astype(float)@A.T+M[:3, 3]).astype("f4")
                f = f.reshape(-1, 3)
                if det < 0:
                    f = f[:, ::-1]
                nor = take("NORMAL", 3)
                if nor is None:
                    fn = np.cross(pos[f[:, 1]]-pos[f[:, 0]], pos[f[:, 2]]-pos[f[:, 0]])
                    nor = np.zeros_like(pos)
                    for c in range(3):
                        np.add.at(nor, f[:, c], fn)
                else:
                    nor = nor@B.T.astype("f4")
                nor /= np.maximum(np.linalg.norm(nor, axis=1, keepdims=True), 1e-12)
                uv = take(f"TEXCOORD_{self.material(mat).uv}", 2)
                if uv is None:
                    uv = np.zeros((len(pos), 2), "f4")
                P.append(pos)
                N.append(nor)
                T.append(uv)
                F.append((f+at).astype("u4"))
                at += len(pos)
                self._chunks.append(((name, mat), ntri, len(f), i, k))
                ntri += len(f)
        if not ntri:
            raise CarFileError(f"The file {self.path.name} has no visible shape.")
        self.pos, self._nor, self._uv = np.concatenate(P), np.concatenate(N), np.concatenate(T)
        self.tri = np.concatenate(F)

    def _sort(self):
        """Order triangles by layer, picture, material, piece; make the list of pieces."""
        for (i, kind), pic in self.pictures.items():
            if kind == "color" and pic and pic[2]:
                for m in self.materials:
                    if m.tex == i and m.layer == SOLID:
                        n = m.name.lower()
                        m.layer = DECAL if "badge" in n or "decal" in n else CUTOUT
        order, groups = [], {}
        for c in self._chunks:
            groups.setdefault(c[0], []).append(c)
        for key in groups:
            m = self.material(key[1])
            order.append((m.layer, -2 if m.tex is None else m.tex, -2 if m.normal is None else m.normal, key[1], len(order), key))
        order.sort()
        place = {}
        self.pieces, self.index, self.batches = [], {}, []
        parts, at, pid = [], 0, np.zeros(len(self.pos), "u4")
        for layer, tex, normal, mat, _, key in order:
            p = Piece()
            p.node, p.material = key
            p.start, p.chunks, p.wheel = at, [], False
            for _, first, count, node, prim in groups[key]:
                p.chunks.append((at-p.start, count, node, prim))
                place[first] = np.arange(at, at+count)
                parts.append(self.tri[first:first+count])
                at += count
            p.count = at-p.start
            f = np.concatenate(parts[-len(p.chunks):])
            pid[f.reshape(-1)] = len(self.pieces)
            v = self.pos[f.reshape(-1)]
            p.lo, p.hi = v.min(0), v.max(0)
            p.center = (p.lo+p.hi)/2
            self.index[key] = len(self.pieces)
            self.pieces.append(p)
            if self.batches and layer != GLASS and self.batches[-1][:3] == [layer, tex, normal]:
                self.batches[-1][4] = at
            else:
                self.batches.append([layer, tex, normal, p.start, at, len(self.pieces)-1])
        self.tri, self.pid = np.concatenate(parts), pid
        self.from_file = np.concatenate([place[k] for k in sorted(place)])  # number in the file (nodes depth first, primitives in order) -> number here
        self.starts = np.array([p.start for p in self.pieces])
        self.layer_end = [max([0]+[b[4] for b in self.batches if b[0] <= k]) for k in range(4)]
        body = [p for p in self.pieces if not p.node.startswith("wheel_")] or self.pieces
        self.lo, self.hi = np.min([p.lo for p in body], 0), np.max([p.hi for p in body], 0)
        body = np.concatenate([self.pos[self.tri[p.start:p.start+p.count:max(1, p.count//40)].reshape(-1)] for p in body])
        self.outline = np.concatenate([body[::5]]+[body[[f(body[:, k])]] for k in range(3) for f in (np.argmin, np.argmax)]).astype(float)
        self.bottom = float(min(p.lo[1] for p in self.pieces))
        del self._chunks

    def vertices(self, which=slice(None)):
        """Interleaved block for the graphics card: position, picture position, normal."""
        if self._block is not None and isinstance(which, slice):
            return self._block
        pos = self.pos[which]
        out = np.zeros(len(pos), np.dtype([("p", "f4", 3), ("t", "f4", 2), ("n", "i2", 4)]))
        out["p"], out["t"] = pos, self._uv[which]
        out["n"][:, :3] = np.round(self._nor[which]*32767)
        return out

    def numbers(self, parts):
        """Numbers in 'tri' of [(node, material, [triangle numbers inside the piece] or None = all), ...]; unknown ones are left out."""
        out = [np.zeros(0, np.int64)]
        for node, mat, which in parts:
            p = self.piece(node, mat)
            if p is None:
                continue
            if which is None:
                out.append(np.arange(p.start, p.start+p.count))
            else:
                w = np.asarray(which, np.int64).reshape(-1)
                out.append(p.start+w[(w >= 0) & (w < p.count)])
        return np.concatenate(out)

    def parts(self, numbers):
        """The other way round: [(node, material, [triangle numbers inside the piece]), ...]."""
        n = np.sort(np.asarray(numbers, np.int64))
        i = np.searchsorted(self.starts, n, "right")-1
        cut = np.flatnonzero(np.diff(i))+1
        return [(*self.pieces[k[0]].key, (t-self.pieces[k[0]].start).tolist()) for k, t in zip(np.split(i, cut), np.split(n, cut)) if len(t)]

    def reload_pictures(self):
        """Decoded pictures are dropped after the upload; read them again for a new window."""
        with ThreadPoolExecutor(min(6, os.cpu_count() or 2)) as pool:
            jobs = {k: pool.submit(self._decode, *k) for k in self.pictures}
            self.pictures = {k: j.result() for k, j in jobs.items()}

    # -- questions
    def piece(self, node, material):
        i = self.index.get((node, material))
        return None if i is None else self.pieces[i]

    def pieces_of_material(self, i):
        return [p.key for p in self.pieces if p.material == i]

    def pieces_of_node(self, name):
        return [p.key for p in self.pieces if p.node == name]

    def triangles(self, node, material, which=None):
        """Corner points (n, 3, 3) of a piece, or of some of its triangles."""
        p = self.piece(node, material)
        if p is None:
            return np.zeros((0, 3, 3), "f4")
        f = self.tri[p.start:p.start+p.count]
        return self.pos[f if which is None else f[np.asarray(which, int)]]

    def _island_labels(self, i):
        if i not in self._labels:
            p = self.pieces[i]
            f = self.tri[p.start:p.start+p.count].reshape(-1)
            q = np.round((self.pos[f]-p.lo)*10000).astype(np.int64)         # same place = within 0.1 mm
            _, f = np.unique(q[:, 0] | q[:, 1] << 21 | q[:, 2] << 42, return_inverse=True)
            f = f.reshape(-1, 3)
            up = np.arange(f.max()+1)
            while True:
                low = up[f].min(1)
                new = up.copy()
                for c in range(3):
                    np.minimum.at(new, up[f[:, c]], low)
                    np.minimum.at(new, f[:, c], low)
                while True:
                    jump = new[new]
                    if (jump == new).all():
                        break
                    new = jump
                if (new == up).all():
                    break
                up = new
            self._labels[i] = up[f[:, 0]]
        return self._labels[i]

    def _panel_faces(self):
        """Per triangle: middle, normal, area, connected panel; and how many panels there are."""
        if self._faces is None:
            t = self.pos[self.tri]
            n = np.cross(t[:, 1]-t[:, 0], t[:, 2]-t[:, 0])
            area = np.linalg.norm(n, axis=1)
            shade = self._nor[self.tri].sum(1)
            n *= np.where((n*shade).sum(1) < 0, -1, 1)[:, None]/np.maximum(area, 1e-20)[:, None]
            first, at = np.zeros(len(self.tri), np.int64), 0
            for i, p in enumerate(self.pieces):
                lab = self._island_labels(i)
                first[p.start:p.start+p.count] = lab+at
                at += int(lab.max())+1
            self._faces = t.mean(1), n, area, first, at
        return self._faces

    def seen_panels(self, side, matrix, depth, metre):
        """Which triangles belong to connected panels that are mostly seen from a side (depth = map of that side)."""
        last = self._seen.get(side)
        if last and last[2] == metre and np.array_equal(last[0], matrix) and np.array_equal(last[1], depth):
            return last[3]                                                  # nothing moved since the last time
        mid, n, area, island, count = self._panel_faces()
        q = (mid@matrix[:3, :3].T.astype("f4")+matrix[:3, 3].astype("f4"))*.5+.5
        s = np.clip((q[:, :2]*len(depth)).astype(int), 0, len(depth)-1)
        face = n@SIDES[side][2].astype("f4") > .08
        seen = q[:, 2] < depth[s[:, 1], s[:, 0]]+.008*metre
        a = np.bincount(island, area*face, count)
        b = np.bincount(island, area*(face & seen), count)
        on = (b >= .5*np.maximum(a, 1e-20))[island]
        self._seen[side] = np.array(matrix), depth, metre, on
        return on

    def neighbors(self):
        """(k, 2) pairs of triangles that share an edge (corners at the same place count as one), and per pair: no sharp edge between them."""
        if self._near is None:
            q = np.round((self.pos-self.pos.min(0))*5000).astype(np.int64)  # .2 mm
            _, same = np.unique(q[:, 0] | q[:, 1] << 21 | q[:, 2] << 42, return_inverse=True)
            f = same.reshape(-1)[self.tri]
            a, b = f[:, [0, 1, 2]].reshape(-1), f[:, [1, 2, 0]].reshape(-1)
            key = np.minimum(a, b) << 32 | np.maximum(a, b)
            order = np.argsort(key, kind="stable")
            on = np.flatnonzero((key[order][1:] == key[order][:-1]) & (a != b)[order][1:])
            pairs = np.c_[order[on], order[on+1]]//3
            pairs = pairs[pairs[:, 0] != pairs[:, 1]]
            _, n, area, _, _ = self._panel_faces()
            flat = (n[pairs[:, 0]]*n[pairs[:, 1]]).sum(1) > .84             # about 33 degrees
            tiny = area[pairs].min(1) < 1e-9                                # slivers have no direction of their own
            self._near = pairs, flat | tiny
        return self._near

    def surfaces(self):
        """Number of the smooth surface of each triangle: it ends at sharp edges, gaps and other pieces."""
        if self._skins is None:
            pairs, flat = self.neighbors()
            row = self.pid[self.tri[:, 0]]
            e = pairs[flat & (row[pairs[:, 0]] == row[pairs[:, 1]])]
            up = np.arange(len(self.tri))
            while len(e):
                a, b = up[e[:, 0]], up[e[:, 1]]
                low, new = np.minimum(a, b), up.copy()
                np.minimum.at(new, a, low)
                np.minimum.at(new, b, low)
                while True:
                    jump = new[new]
                    if (jump == new).all():
                        break
                    new = jump
                if (new == up).all():
                    break
                up = new
                e = e[up[e[:, 0]] != up[e[:, 1]]]
            self._skins = up
        return self._skins

    def surface(self, node, material, point):
        """The smooth surface around a point, as island()."""
        p = self.piece(node, material)
        if p is None:
            return None
        lab = self.surfaces()[p.start:p.start+p.count]
        return self.describe(node, material, np.flatnonzero(lab == lab[self.nearest_triangle(node, material, point)]))

    def reshape(self, on, how):
        """A choice (bool per triangle) one ring of triangles larger ("grow"), smaller ("shrink") or with an even edge ("smooth")."""
        pairs, _ = self.neighbors()
        a, b = pairs[:, 0], pairs[:, 1]
        out = on.copy()
        if how == "grow":
            out[a[on[b]]] = True
            out[b[on[a]]] = True
        elif how == "shrink":
            out[a[~on[b]]] = False
            out[b[~on[a]]] = False
        else:
            for _ in range(3):
                n = len(on)
                yes = np.bincount(a, out[b], n)+np.bincount(b, out[a], n)
                all_ = np.bincount(a, minlength=n)+np.bincount(b, minlength=n)
                new = np.where(yes*2 > all_, True, np.where(yes*2 < all_, False, out))
                if (new == out).all():
                    break
                out = new
        return out

    def mirrored(self, numbers):
        """The triangles at the same place on the other side of the car (numbers in 'tri')."""
        numbers = np.asarray(numbers, np.int64)
        if not len(numbers):
            return numbers
        mid, n, area, _, _ = self._panel_faces()
        flip = np.array([-1, 1, 1], "f4")
        want, wn = mid[numbers]*flip, n[numbers]*flip
        x0, x1 = float(want[:, 0].min())-.03, float(want[:, 0].max())+.03
        there = np.flatnonzero((mid[:, 0] >= x0) & (mid[:, 0] <= x1) & (mid[:, 1] >= want[:, 1].min()-.03) & (mid[:, 1] <= want[:, 1].max()+.03)
                               & (mid[:, 2] >= want[:, 2].min()-.03) & (mid[:, 2] <= want[:, 2].max()+.03))
        if not len(there):
            return there
        base = np.minimum(want.min(0), mid[there].min(0))-.05

        def cells(p, size):
            q = np.floor((p-base)/size).astype(np.int64)
            return q[:, 0] | q[:, 1] << 20 | q[:, 2] << 40
        row = self.pid[self.tri[:, 0]]
        name = np.array([p.material for p in self.pieces])[row]
        found = np.zeros(len(there), bool)
        # the same triangle mirrored: middle within 4 mm, same size, same material
        order = np.argsort(cells(mid[there], .004), kind="stable")
        key = cells(mid[there], .004)[order]
        lone = np.ones(len(numbers), bool)
        for d in np.ndindex(3, 3, 3):
            k = cells(want+(np.array(d)-1)*np.float32(.004), .004)
            i = np.searchsorted(key, k)
            for step in range(6):                                           # some share a cell
                j = np.minimum(i+step, len(key)-1)
                t = there[order[j]]
                ok = (key[j] == k) & (np.abs(mid[t]-want).max(1) < .004) & (np.abs(area[t]-area[numbers]) < .25*area[numbers]+1e-8)
                ok &= (name[t] == name[numbers]) & ((n[t]*wn).sum(1) > .8)
                found[order[j[ok]]] = True
                lone[ok] = False
        if lone.any():                                                      # another mesh there: what lies in the same skin
            some = numbers[lone]
            corners = self.pos[self.tri[some]].astype("f4")*flip
            side = np.linalg.norm(corners-np.roll(corners, 1, 1), axis=2).max(1)
            pts, dirs, mats = [], [], []
            for m in (1, 2, 4, 8, 16, 32):
                on = (side > .012*m/2 if m > 1 else True) & (side <= .012*m if m < 32 else True)
                if not np.any(on):
                    continue
                w = np.array([(i+1/3, j+1/3) for i in range(m) for j in range(m-i)], "f4")/m
                w = np.c_[w, 1-w.sum(1)]
                pts.append(np.einsum("kc,ncd->nkd", w, corners[on]).reshape(-1, 3))
                dirs.append(np.repeat(n[some][on]*flip, len(w), 0))
                mats.append(np.repeat(name[some][on], len(w)))
            pts, dirs, mats = np.concatenate(pts), np.concatenate(dirs), np.concatenate(mats)
            size = .012
            order = np.argsort(cells(pts, size), kind="stable")
            key = cells(pts, size)[order]
            left = np.flatnonzero(~found)
            for d in np.ndindex(3, 3, 3):
                k = cells(mid[there[left]]+(np.array(d)-1)*np.float32(size), size)
                j = np.minimum(np.searchsorted(key, k), len(key)-1)
                o = order[j]
                ok = (key[j] == k) & (mats[o] == name[there[left]]) & ((dirs[o]*n[there[left]]).sum(1) > .75)
                ok &= np.abs(((pts[o]-mid[there[left]])*dirs[o]).sum(1)) < .006
                found[left[ok]] = True
                left = left[~ok]
        return there[found]

    def nearest_triangle(self, node, material, point):
        """Index (inside the piece) of the triangle closest to a point."""
        t = self.triangles(node, material).astype(float)
        p = np.asarray(point, float)
        a, b, c = t[:, 0], t[:, 1], t[:, 2]

        def edge(a, b):
            d = b-a
            k = np.clip(((p-a)*d).sum(1)/np.maximum((d*d).sum(1), 1e-18), 0, 1)
            return ((a+d*k[:, None]-p)**2).sum(1)
        best = np.minimum(np.minimum(edge(a, b), edge(b, c)), edge(c, a))
        n = np.cross(b-a, c-a)
        nn = np.maximum((n*n).sum(1), 1e-24)
        w = p-a
        g1 = (np.cross(b-a, w)*n).sum(1)/nn
        g2 = (np.cross(w, c-a)*n).sum(1)/nn
        inside = (g1 >= 0) & (g2 >= 0) & (g1+g2 <= 1)
        flat = (w*n).sum(1)**2/nn
        return int(np.argmin(np.where(inside, np.minimum(best, flat), best)))

    def island(self, node, material, point=None, triangle=None):
        """The connected triangles around a point: {'node','material','triangles','lo','hi','area','source'}.

        'triangles' count inside the piece; 'source' = [(glTF node index, primitive index, triangle numbers)]."""
        i = self.index.get((node, material))
        if i is None:
            return None
        if triangle is None:
            triangle = self.nearest_triangle(node, material, point)
        lab = self._island_labels(i)
        which = np.flatnonzero(lab == lab[triangle])
        return self.describe(node, material, which)

    def describe(self, node, material, which):
        p = self.piece(node, material)
        which = np.asarray(which, int)
        t = self.triangles(node, material, which).astype(float)
        source = []
        for first, count, n, prim in p.chunks:
            s = which[(which >= first) & (which < first+count)]-first
            if len(s):
                source.append((n, prim, s))
        area = float(np.linalg.norm(np.cross(t[:, 1]-t[:, 0], t[:, 2]-t[:, 0]), axis=1).sum()/2)
        return {"node": node, "material": material, "triangles": which, "area": area, "source": source,
                "lo": tuple(map(float, t.min((0, 1)))), "hi": tuple(map(float, t.max((0, 1))))}


# ---------------------------------------------------------------- shaders

_VS = """#version 330 core
layout(location=0) in vec3 a_p; layout(location=1) in vec2 a_t; layout(location=2) in vec3 a_n; layout(location=3) in uint a_i;
layout(location=4) in vec3 a_o; layout(location=5) in vec3 a_m; uniform float u_dent;       // a dented car: how far each point went, how its normal turned (viewextra.py)
uniform mat4 u_vp, u_model, u_lid[16]; uniform mat3 u_nm; uniform sampler2D u_state; uniform int u_show, u_need, u_base, u_see;
out vec3 P, P0; centroid out vec3 N, N0; out vec2 T; flat out int I; flat out int S;
void main(){                                                               // a_i: bits 0-15 row, 16-20 livery panels, 24-27 lid
  I = int(a_i & 0xFFFFu)+u_base; S = int(a_i >> 16);
  vec4 s = texelFetch(u_state, ivec2(2,I), 0);
  int lid = int(a_i >> 24);
  vec4 w = u_model*vec4(a_p,1); vec3 n = a_n, q = a_p+a_o*u_dent;
  P0 = w.xyz; N0 = u_nm*n;                                                 // where it is on the closed car: liveries are put on there
  n += a_m*u_dent; w = u_model*vec4(q,1);
  if(lid>0){ w = u_model*(u_lid[lid]*vec4(q,1)); n = mat3(u_lid[lid])*n; }
  P = w.xyz; N = u_nm*n; T = a_t;
  gl_Position = u_vp*w;
  if(((1<<int(s.x))&u_show)==0 || s.y < float(u_need)) gl_Position = vec4(3,3,3,1);
  if(u_see>0 && (texelFetch(u_state, ivec2(3,I), 0).y>.5 || lid>0) != (u_see==2)) gl_Position = vec4(3,3,3,1);   // 1 = all but body paint and lids, 2 = only those
}"""

_ENV = """
float box(vec3 d, vec3 n, vec3 u, vec3 v, vec3 c, vec2 h, float s){       // soft light panel
  float k = dot(d,n); if(k<=.02) return 0.;
  vec3 p = d*(dot(c,n)/k)-c; vec2 q = abs(vec2(dot(p,u),dot(p,v)));
  vec2 e = smoothstep(h+s, h-min(vec2(s),h*.9), q); return e.x*e.y;
}
vec3 env(vec3 d, float r){                                                 // studio seen in direction d, blurred by r
  float s = .06+r*2.6, k = 1./(1.+r*1.5);
  vec3 c = mix(vec3(.085,.09,.10), vec3(.20,.215,.24), smoothstep(-.1-r,.9,d.y));
  c = mix(vec3(.045,.045,.048), c, smoothstep(-.03-r*.8,.03+r*.8,d.y));
  c += vec3(1.,.985,.96)*2.7*k*box(d,vec3(0,1,0),vec3(1,0,0),vec3(0,0,1),vec3(0,3.2,-.3),vec2(1.0,3.1),s);
  c += vec3(.93,.97,1.)*1.35*k*box(d,vec3(1,0,0),vec3(0,0,1),vec3(0,1,0),vec3(4.4,2.1,0),vec2(4.2,.62),s);
  c += vec3(.93,.97,1.)*1.35*k*box(d,vec3(-1,0,0),vec3(0,0,1),vec3(0,1,0),vec3(-4.4,2.1,0),vec2(4.2,.62),s);
  c += vec3(1.)*1.1*k*box(d,vec3(0,0,-1),vec3(1,0,0),vec3(0,1,0),vec3(0,2.3,-6.),vec2(2.6,.7),s);
  c += vec3(1.)*1.0*k*box(d,vec3(0,0,1),vec3(1,0,0),vec3(0,1,0),vec3(0,2.3,6.),vec2(2.6,.7),s);
  return c;
}
vec3 soft(vec3 n){                                                         // same studio, for matt surfaces
  vec3 c = mix(vec3(.10,.10,.105), vec3(.62,.63,.66), n.y*.5+.5);
  return c+vec3(.16)*abs(n.x)*smoothstep(-.6,.3,n.y)+vec3(.13)*abs(n.z)*smoothstep(-.6,.3,n.y);
}
vec3 tone(vec3 c){ c = max(c,0.)*1.05; c = (c*(2.51*c+.03))/(c*(2.43*c+.59)+.14);
  return pow(clamp(c,0.,1.), vec3(1./2.2)); }
float grain(vec2 p){ return (fract(sin(dot(p,vec2(12.9898,78.233)))*43758.5453)-.5)/255.; }
"""

_FS = """#version 330 core
in vec3 P, P0; centroid in vec3 N, N0; in vec2 T; flat in int I; flat in int S;
out vec4 O;
uniform sampler2D u_state, u_tex, u_normal, u_marks; uniform sampler2DShadow u_sun; uniform sampler2DArray u_sides, u_pics;
uniform mat4 u_vp, u_sunM, u_sideM[5]; uniform vec3 u_eye, u_toEye, u_sunD, u_accent; uniform vec4 u_light;
uniform int u_pass, u_count, u_hasNormal, u_mark, u_first; uniform float u_flip, u_ortho, u_fade, u_night, u_fill, u_glow;
uniform vec4 L_a[32], L_b[32], L_n[32], L_p[32], L_c[32];
const float FACING = """ + f"{FACING:.4f}, OUTER = {OUTER:.4f};" + _ENV + """
float sun(vec3 p, vec3 n){                                                 // share of the ceiling light that arrives, soft edge
  vec3 q = (u_sunM*vec4(p+n*(.014+.05*(1.-abs(dot(n,u_sunD)))),1)).xyz*.5+.5; float s = 0.;
  float a = fract(52.9829189*fract(dot(gl_FragCoord.xy,vec2(.06711056,.00583715))))*6.2832;
  for(int i=0;i<24;i++){ float r = sqrt((float(i)+.5)/24.)*.021, t = float(i)*2.39996+a;
    s += texture(u_sun, vec3(q.xy+r*vec2(cos(t),sin(t)), q.z-.0024)); }
  return s/24.;
}
void main(){
  vec4 s0 = texelFetch(u_state, ivec2(0,I), 0), s1 = texelFetch(u_state, ivec2(1,I), 0),
       s2 = texelFetch(u_state, ivec2(2,I), 0), s3 = texelFetch(u_state, ivec2(3,I), 0);
  vec3 V = normalize(mix(u_eye-P, u_toEye, u_ortho));
  vec3 G = normalize(N); if((gl_FrontFacing?1.:-1.)*u_flip < 0.) G = -G;
  float facing = abs(dot(G,V));
  if(u_pass >= 4){                                                         // ghosts: hidden parts, the model's own wheels
    float e = pow(1.-facing,1.5);
    vec3 c = u_pass==4 ? vec3(1.,.42,.34) : vec3(.45,.78,1.);
    c = mix(c*.75, vec3(1), e*.5); float a = (u_pass==4 ? .13 : .30)+.5*e;
    if(s2.y>.5) a += .22; O = vec4(c*a,a); return; }
  vec3 dx = dFdx(P), dy = dFdy(P); vec2 tx = dFdx(T), ty = dFdy(T);
  vec4 t = texture(u_tex, T);
  vec3 base = s0.rgb; float alpha = s0.a;
  if(s2.w>.5){ const vec3 L = vec3(.2126,.7152,.0722);                     // s3.z: a color of the shop, the picture only gives light and dark
    base *= s3.z>.5 ? vec3(clamp(dot(t.rgb,L)/max(dot(textureLod(u_tex,T,20.).rgb,L),.02),.25,2.)) : t.rgb; }
  if(u_pass==2) alpha *= t.a; else if(u_pass==3 && s2.w>.5) alpha *= t.a;
  if(u_pass==1) alpha = clamp((t.a-.5)/max(fwidth(t.a),.0001)+.5,0.,1.);
  if(u_pass!=3 && alpha<.01) discard;
  vec3 n = G;
  if(u_hasNormal==1 && s3.x>.5){
    vec3 m = texture(u_normal,T).xyz*2.-1.; m.z = sqrt(max(0.,1.-dot(m.xy,m.xy)));
    vec3 px = cross(dy,G), py = cross(G,dx); vec3 tg = px*tx.x+py*ty.x, bt = px*tx.y+py*ty.y;
    float k = max(dot(tg,tg),dot(bt,bt));
    if(k>1e-20){ k = inversesqrt(k); n = normalize(tg*k*m.x-bt*k*m.y+G*max(m.z,.2)); }
  }
  float metal = s1.x, rough = s1.y, coat = s1.z, cover = 0., room = smoothstep(.55,.7,u_fill);   // room: sitting in the car, with a lamp of one's own
  base = mix(base, pow(base, vec3(.78)), room);
  int cls = int(s2.z);
  vec3 F0n = normalize(N0);                                                // liveries: the surface's own direction
  if(dot(N,G)<0.) F0n = -F0n;
  if(u_count>0){ dx = dFdx(P0); dy = dFdy(P0); }
  for(int i=0;i<u_count;i++){
    if((int(L_p[i].z)&cls)==0) continue;
    if(cls==2 && abs(F0n.x)<.75) continue;                                 // windshield, rear and roof glass stay clear
    vec2 st = vec2(dot(L_a[i],vec4(P0,1)), dot(L_b[i],vec4(P0,1)));
    if(any(lessThan(st,vec2(-.01)))||any(greaterThan(st,vec2(1.01)))) continue;
    if(dot(F0n,L_n[i].xyz) <= FACING) continue;
    int k = int(L_p[i].y); vec3 q = (u_sideM[k]*vec4(P0,1)).xyz*.5+.5;
    float gap = q.z-texture(u_sides, vec3(q.xy,k)).r, m = L_n[i].w;         // m = one metre in depth
    if(k!=2 && q.z > .5) continue;                                         // never the far half
    if(gap > OUTER*m && ((S>>k&1)==0 || gap < .03*m || gap > .6*m)) continue;
    vec2 z = vec2(abs(L_p[i].w),L_c[i].w);                                  // part of the square the picture fills
    vec4 c = textureGrad(u_pics, vec3(st*z,L_p[i].x), z*vec2(dot(L_a[i].xyz,dx),dot(L_b[i].xyz,dx)), z*vec2(dot(L_a[i].xyz,dy),dot(L_b[i].xyz,dy)));
    c *= step(st.x,1.)*step(st.y,1.);
    if(L_p[i].w<0.) c.rgb = L_c[i].rgb*c.a;
    base = base*(1.-c.a)+c.rgb; cover = cover*(1.-c.a)+c.a;
  }
  metal *= 1.-cover; rough = mix(rough,.4,cover); coat = max(coat, cover*.8);
  if(u_pass==3) alpha = mix(alpha,1.,cover);
  float nv = clamp(dot(n,V),.02,1.), f = pow(1.-nv,5.);
  float sh = sun(P,G), ao = mix(.30,1.,sh);
  float below = smoothstep(u_light.w-.05,u_light.w+.75,P.y); ao *= mix(.55,1.,below); ao = mix(ao, .95, .75*room);
  vec3 R = reflect(-V,n); float ro = mix(ao, 1., .35);
  vec3 F0 = mix(vec3(.04),base,metal), F = F0+(max(vec3(1.-rough),F0)-F0)*f;
  float nl = max(dot(n,u_sunD),0.);
  vec3 spec = env(R,rough)*F*ro;
  vec3 c;
  if(u_pass==3){
    float Fg = .05+.95*f; vec3 e = min(env(R,.03)*ro, vec3(.9));
    vec3 body = base*(soft(n)*ao+u_light.rgb*nl*sh);
    c = mix(body*.35, body, cover)*alpha+e*Fg; alpha = clamp(alpha+Fg*.9,0.,1.);
  } else {
    c = base*(1.-metal)*(soft(n)*ao+u_light.rgb*nl*sh)+spec+base*metal*soft(n)*ao*.55;
    float Fc = (.045+.955*pow(1.-clamp(dot(G,V),.02,1.),5.))*coat;
    c = c*(1.-Fc)+env(reflect(-V,G),.02)*Fc*ro;
    c += base*s1.w*.22+base*u_fill*(.35+.35*facing)+vec3(.012)*room*facing;
    c *= alpha;
  }
  vec4 lamp = vec4(0);
  if((u_mark==1 || u_night>0. || u_glow>0.) && u_first>=0){ int k = u_first+gl_PrimitiveID; lamp = texelFetch(u_marks, ivec2(k&4095,k>>12), 0); }
  if(u_night>0.) c *= mix(vec3(1.),vec3(.055,.065,.095),u_night);
  { float shine = max(u_night,u_glow);
    if(shine>0. && lamp.a>.2 && lamp.a<.5){ vec3 g = lamp.rgb*lamp.rgb; c += (g*2.6+vec3(.9)*max(g.r,max(g.g,g.b))*pow(facing,3.))*shine; alpha = max(alpha,.9); } }
  if(s2.y>.5){ float e = pow(1.-facing,2.); vec3 h = u_accent; float k = (s2.y>1.5?.34:.16)+.35*e; if(u_pass==3) alpha = max(alpha,k);
    O = vec4(mix(tone(c), h*max(alpha,.0), k), alpha); }
  else O = vec4(tone(c)+grain(gl_FragCoord.xy)*alpha, alpha);
  if(u_mark==1){ vec4 m = lamp;
    if(m.a>.5){                                                            // own color, light and shape of the car stay readable
      float l = clamp(dot(O.rgb,vec3(.3,.59,.11))/max(alpha,.25),0.,1.), a = u_pass==3 ? max(alpha,.66) : alpha;
      float line = smoothstep(.30,.42,abs(fract((gl_FragCoord.x+gl_FragCoord.y)/11.)-.5));   // fine stripes: seen on paint of the same color too
      vec3 v = m.rgb*(.40+.75*l)*(.70+.30*facing)+.10*l; v = mix(v, m.rgb*.5+.5, .22*line);
      O = vec4(mix(O.rgb/max(alpha,.25), v, .86)*a, a); } }
  if(u_fade<1.) O *= u_fade;
}"""

_FS_EMPTY = "#version 330 core\nvoid main(){}"
_FS_WIRE = "#version 330 core\nout vec4 O; void main(){ O = vec4(.55,.82,1.,.38); }"
_FS_PICK = "#version 330 core\nuniform uint u_first; uniform int u_wall; out uint O; void main(){ O = u_wall==1 ? 0xFFFFFFFFu : u_wall==2 ? 0xFFFFFFFEu : u_first+uint(gl_PrimitiveID)+1u; }"
_FS_ONE = "#version 330 core\nout vec4 O; void main(){ O = vec4(1); }"
_VS_FULL = """#version 330 core
out vec2 T; void main(){ T = vec2((gl_VertexID<<1)&2, gl_VertexID&2); gl_Position = vec4(T*2.-1.,0,1); }"""
_FS_BACK = """#version 330 core
in vec2 T; out vec4 O; uniform vec2 u_size; uniform float u_night;
float grain(vec2 p){ return (fract(sin(dot(p,vec2(12.9898,78.233)))*43758.5453)-.5)/255.; }
void main(){ vec2 q = (T-vec2(.5,.55))*vec2(u_size.x/max(u_size.y,1.),1.);
  vec3 c = mix(vec3(.43,.43,.425), vec3(.16,.16,.158), smoothstep(0.,1.05,length(q)))*(1.-.9*u_night); O = vec4(c+grain(gl_FragCoord.xy)*1.5,1); }"""
_FS_OUTLINE = """#version 330 core
in vec2 T; out vec4 O; uniform sampler2D u_mask; uniform vec2 u_px; uniform vec3 u_accent;
void main(){ float m = texture(u_mask,T).r, e = 0., w = 0.;
  for(int i=0;i<16;i++){ float a = float(i)*.3927; vec2 d = vec2(cos(a),sin(a)); e += texture(u_mask,T+d*u_px*2.2).r; w += texture(u_mask,T+d*u_px*1.1).r; }
  float edge = clamp(max(e/16.,w/16.)*3.,0.,1.)*(1.-m); float a = max(edge, m*.10); O = vec4(mix(vec3(1),u_accent,.75)*a,a); }"""
_FS_BLUR = """#version 330 core
in vec2 T; out vec4 O; uniform sampler2D u_src; uniform vec2 u_dir; uniform float u_first;
void main(){ float s=0., w=0.; for(int i=-12;i<=12;i++){ float k = exp(-float(i*i)/50.); float v = texture(u_src,T+u_dir*float(i)).r;
  if(u_first>.5) v = v>=1. ? 0. : exp(-v*2.4); s += v*k; w += k; } O = vec4(s/w); }"""
_VS_GROUND = """#version 330 core
uniform mat4 u_vp; uniform vec4 u_place; out vec3 P;
void main(){ vec2 q = vec2(gl_VertexID&1, gl_VertexID>>1)*2.-1.; P = vec3(u_place.x+q.x*14., u_place.y, u_place.z+q.y*14.); gl_Position = u_vp*vec4(P,1); }"""
_FS_GROUND = """#version 330 core
in vec3 P; out vec4 O; uniform sampler2D u_near, u_wide; uniform vec4 u_place, u_beam, u_ends; uniform vec2 u_half; uniform float u_night;
void main(){ vec2 d = P.xz-u_place.xz; vec2 q = d/u_half*.5+.5; float a = 0., b = 0.;
  if(all(greaterThan(q,vec2(0)))&&all(lessThan(q,vec2(1)))){ a = texture(u_near,q).r; b = texture(u_wide,q).r; }
  float r = length(d/vec2(3.6,5.0)); float glow = exp(-r*r*1.1)*.115;
  float dark = 1.-(1.-clamp(a*1.05,0.,.96))*(1.-clamp(b*.9,0.,.8));
  float fade = 1.-smoothstep(1.2,2.4,r);
  // light pool added, shadow taken away
  vec3 light = vec3(.95,.97,1.)*glow*(1.-dark)*(1.-.9*u_night);
  if(u_night>0. && u_ends.w>=0.){ float z = u_ends.x-P.z, w = .30+.20*max(z,0.);           // beams of the front lamps, red behind the car
    for(int i=0;i<2;i++){ float x = (P.x-(i==0?-1.:1.)*u_ends.z)/w; light += u_beam.rgb*(i==0?u_ends.w:u_beam.w)*exp(-x*x)*exp(-max(z,0.)*.42)*smoothstep(0.,.9,z)*.5*u_night; }
    float b = P.z-u_ends.y, x = P.x/1.1; light += vec3(.5,.01,.01)*exp(-x*x)*exp(-max(b,0.)*1.5)*smoothstep(-.1,.4,b)*.35*u_night; }
  O = vec4(light, dark*.92*fade); }"""


def _program(vs, fs):
    p = g.glCreateProgram()
    for kind, text in ((g.GL_VERTEX_SHADER, vs), (g.GL_FRAGMENT_SHADER, fs)):
        s = g.glCreateShader(kind)
        g.glShaderSource(s, text)
        g.glCompileShader(s)
        if not g.glGetShaderiv(s, g.GL_COMPILE_STATUS):
            raise RuntimeError("shader: "+str(g.glGetShaderInfoLog(s)))
        g.glAttachShader(p, s)
        g.glDeleteShader(s)
    g.glLinkProgram(p)
    if not g.glGetProgramiv(p, g.GL_LINK_STATUS):
        raise RuntimeError("shader link: "+str(g.glGetProgramInfoLog(p)))
    return p


class _Prog:
    def __init__(self, vs, fs):
        self.id, self._loc = _program(vs, fs), {}

    def loc(self, name):
        if name not in self._loc:
            self._loc[name] = g.glGetUniformLocation(self.id, name)
        return self._loc[name]

    def use(self, **values):
        g.glUseProgram(self.id)
        for k, v in values.items():
            self.set(k, v)
        return self

    def set(self, k, v):
        at = self.loc(k)
        if at < 0:
            return
        if isinstance(v, (bool, int, np.integer)):
            g.glUniform1i(at, int(v))
        elif isinstance(v, (float, np.floating)):
            g.glUniform1f(at, float(v))
        else:
            v = np.ascontiguousarray(v, "f4")
            if v.shape[-2:] == (4, 4):
                g.glUniformMatrix4fv(at, v.size//16, g.GL_TRUE, v)
            elif v.shape == (3, 3):
                g.glUniformMatrix3fv(at, 1, g.GL_TRUE, v)
            elif v.ndim == 2:
                g.glUniform4fv(at, len(v), v)
            else:
                {2: g.glUniform2fv, 3: g.glUniform3fv, 4: g.glUniform4fv}[len(v)](at, 1, v)


# ---------------------------------------------------------------- simple game wheel

WHEEL_ROWS = 4       # tyre, rim, disc, caliper: first rows of the state table


def _wheel_mesh(opening=None):
    """Unit wheel: radius 1, half width 1, outside at +x. (vertices, piece numbers, triangles). opening: without a rim, for a car with its own;
    the tyre is open up to this share of its radius"""
    P, N, I, F, at = [], [], [], [], 0

    def add(p, n, f, row):
        nonlocal at
        P.append(np.asarray(p, float))
        N.append(np.asarray(n, float))
        I.append(np.full(len(P[-1]), row, "u4"))
        F.append(np.asarray(f, int)+at)
        at += len(P[-1])

    def lathe(profile, row, seg=72, smooth=True):
        q = np.asarray(profile, float)
        a = np.linspace(0, 2*np.pi, seg+1)
        c, s = np.cos(a), np.sin(a)
        d = np.diff(q, axis=0)
        en = np.c_[d[:, 1], -d[:, 0]]
        en /= np.maximum(np.linalg.norm(en, axis=1, keepdims=True), 1e-9)
        for i in range(len(q)-1):
            pn = [en[i], en[i]]
            if smooth:
                for k, j in ((0, i-1), (1, i+1)):
                    if 0 <= j < len(en) and en[j]@en[i] > .5:
                        pn[k] = en[i]+en[j]
            rows = []
            for k in (0, 1):
                nn = pn[k]/np.linalg.norm(pn[k])
                rows.append((np.c_[np.full(seg+1, q[i+k, 0]), q[i+k, 1]*s, q[i+k, 1]*c], np.c_[np.full(seg+1, nn[0]), nn[1]*s, nn[1]*c]))
            j = np.arange(seg)
            f = np.r_[np.c_[j, j+seg+1, j+1], np.c_[j+1, j+seg+1, j+seg+2]]
            add(np.r_[rows[0][0], rows[1][0]], np.r_[rows[0][1], rows[1][1]], f, row)

    def prism(poly, x0, x1, row, turn):
        """Outline in (radius direction, sideways), front height per corner x1, back x0."""
        q = np.asarray(poly, float)
        c, s = math.cos(turn), math.sin(turn)
        yz = np.c_[q[:, 0]*s+q[:, 1]*c, q[:, 0]*c-q[:, 1]*s]
        front, back = np.c_[x1, yz], np.c_[np.full(len(q), x0), yz]
        m = len(q)
        mid = front.mean(0)
        nf = np.cross(front[1]-front[0], front[2]-front[0])
        nf *= np.sign(nf[0])/np.linalg.norm(nf)
        add(front, np.tile(nf, (m, 1)), [[0, k, k+1] if nf[0] else [0, k+1, k] for k in range(1, m-1)], row)
        for k in range(m):
            a, b = front[k], front[(k+1) % m]
            quad = np.array([a, b, back[(k+1) % m], back[k]])
            n = np.cross(b-a, quad[3]-a)
            n /= max(np.linalg.norm(n), 1e-9)
            if n@(quad.mean(0)-mid) < 0:
                n = -n
            add(quad, np.tile(n, (4, 1)), [[0, 1, 2], [0, 2, 3]], row)

    tyre = [(-.78, .70), (-.92, .74), (-1., .82), (-.98, .90), (-.90, .965), (-.78, .992), (-.60, 1.), (-.585, .975), (-.53, .975),
            (-.515, 1.), (-.18, 1.), (-.165, .975), (-.10, .975), (-.085, 1.), (.085, 1.), (.10, .975), (.165, .975), (.18, 1.),
            (.515, 1.), (.53, .975), (.585, .975), (.60, 1.), (.78, .992), (.90, .965), (.98, .90), (1., .82), (.92, .74), (.78, .70)]
    if opening:
        tyre = [(x, 1-(1-q)*(1-opening)/.30) for x, q in tyre]
    lathe(tyre[::-1], 0)
    small = min(1., opening/.72) if opening else 1.                          # brakes stay inside a small rim
    if opening:
        lathe, prism = (lambda q, row, f=lathe: f([(x, y*small) for x, y in q], row) if row > 1 else None), (lambda q, x0, x1, row, turn, f=prism: f([(a*small, b*small) for a, b in q], x0, x1, row, turn) if row > 2 else None)
    lathe([(.90, .735), (.93, .72), (.90, .695), (.70, .675), (.25, .655), (-.85, .655), (-.88, .72)], 1)     # rim barrel
    lathe([(.70, .0), (.70, .035), (.66, .07), (.60, .085)], 1)                                               # cap
    lathe([(.56, .0), (.60, .15), (.52, .185), (.1, .185)], 1)                                                # hub
    for k in range(5):
        for side in (-1, 1):
            w0, w1 = .030, .036
            c0, c1 = side*.055, side*.155
            poly = [(.12, c0-w0), (.68, c1-w1), (.68, c1+w1), (.12, c0+w0)]
            prism(poly, .28, np.array([.58, .84, .84, .58]), 1, k*2*np.pi/5)
    for k in range(5):
        t = (k+.5)*2*np.pi/5
        prism([(.125, -.014), (.153, -.014), (.153, .014), (.125, .014)], .5, np.full(4, .64), 2, t)          # nuts
    lathe([(.02, .24), (.03, .56), (-.06, .56), (-.05, .24)], 2)                                              # disc
    arc = np.linspace(-.42, .42, 9)
    for a, b in zip(arc[:-1], arc[1:]):
        poly = [(.40*math.cos(a), .40*math.sin(a)), (.60*math.cos(a), .60*math.sin(a)), (.60*math.cos(b), .60*math.sin(b)), (.40*math.cos(b), .40*math.sin(b))]
        prism(poly, -.2, np.full(4, .17), 3, math.pi/2)
    p, n, f = np.concatenate(P), np.concatenate(N), np.concatenate(F)
    fn = np.cross(p[f[:, 1]]-p[f[:, 0]], p[f[:, 2]]-p[f[:, 0]])                # one turning direction everywhere
    bad = (fn*n[f].sum(1)).sum(1) < 0
    f[bad] = f[bad][:, ::-1]
    v = np.zeros(len(p), np.dtype([("p", "f4", 3), ("t", "f4", 2), ("n", "i2", 4)]))
    v["p"] = p
    v["n"][:, :3] = np.round(n/np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)*32767)
    return v, np.concatenate(I), f.astype("u4")


# ---------------------------------------------------------------- OpenGL side

class _Mesh:
    def __init__(self, verts, pid, tri):
        self.vao = int(g.glGenVertexArrays(1))
        self.bufs = [int(b) for b in g.glGenBuffers(3)]
        g.glBindVertexArray(self.vao)
        g.glBindBuffer(g.GL_ARRAY_BUFFER, self.bufs[0])
        g.glBufferData(g.GL_ARRAY_BUFFER, verts.nbytes, verts.view("u1").reshape(-1), g.GL_STATIC_DRAW)
        for k, (n, kind, norm, off) in enumerate(((3, g.GL_FLOAT, False, 0), (2, g.GL_FLOAT, False, 12), (3, g.GL_SHORT, True, 20))):
            g.glEnableVertexAttribArray(k)
            g.glVertexAttribPointer(k, n, kind, norm, 28, ctypes.c_void_p(off))
        g.glBindBuffer(g.GL_ARRAY_BUFFER, self.bufs[1])
        g.glBufferData(g.GL_ARRAY_BUFFER, pid.nbytes, pid, g.GL_DYNAMIC_DRAW)
        g.glEnableVertexAttribArray(3)
        g.glVertexAttribIPointer(3, 1, g.GL_UNSIGNED_INT, 4, ctypes.c_void_p(0))
        g.glBindBuffer(g.GL_ELEMENT_ARRAY_BUFFER, self.bufs[2])
        g.glBufferData(g.GL_ELEMENT_ARRAY_BUFFER, tri.nbytes, tri, g.GL_STATIC_DRAW)
        g.glBindVertexArray(0)
        self.count, self.points, self.tri = len(tri), len(verts), tri
        self.more = 0

    def set_pid(self, pid):
        g.glBindBuffer(g.GL_ARRAY_BUFFER, self.bufs[1])
        g.glBufferData(g.GL_ARRAY_BUFFER, pid.nbytes, pid, g.GL_DYNAMIC_DRAW)

    def set_layout(self, verts, tri):
        """More points behind the first ones, and the triangles that use them (same number, same order)."""
        if len(verts) or self.more:
            size, new = self.points*28, int(g.glGenBuffers(1))
            g.glBindBuffer(g.GL_COPY_READ_BUFFER, self.bufs[0])
            g.glBindBuffer(g.GL_COPY_WRITE_BUFFER, new)
            g.glBufferData(g.GL_COPY_WRITE_BUFFER, size+verts.nbytes, None, g.GL_STATIC_DRAW)
            g.glCopyBufferSubData(g.GL_COPY_READ_BUFFER, g.GL_COPY_WRITE_BUFFER, 0, 0, size)
            if len(verts):
                g.glBufferSubData(g.GL_COPY_WRITE_BUFFER, size, verts.nbytes, verts.view("u1").reshape(-1))
            g.glBindVertexArray(self.vao)
            g.glBindBuffer(g.GL_ARRAY_BUFFER, new)
            for k, (n, kind, norm, off) in enumerate(((3, g.GL_FLOAT, False, 0), (2, g.GL_FLOAT, False, 12), (3, g.GL_SHORT, True, 20))):
                g.glVertexAttribPointer(k, n, kind, norm, 28, ctypes.c_void_p(off))
            g.glDeleteBuffers(1, [self.bufs[0]])
            self.bufs[0], self.more = new, len(verts)
        if tri is not self.tri:
            g.glBindVertexArray(self.vao)
            g.glBufferSubData(g.GL_ELEMENT_ARRAY_BUFFER, 0, tri.nbytes, tri)
            self.tri = tri
        g.glBindVertexArray(0)

    def set_dents(self, way=None, turn=None):
        """How far each point of a dented car went and how its normal changed; None = a whole car (without these lists the shader reads zeros)."""
        g.glBindVertexArray(self.vao)
        for k, a in ((4, way), (5, turn)):
            if a is None:
                g.glDisableVertexAttribArray(k)
                continue
            if len(self.bufs) < 5:
                self.bufs += [int(b) for b in g.glGenBuffers(2)]
            g.glBindBuffer(g.GL_ARRAY_BUFFER, self.bufs[k-1])
            g.glBufferData(g.GL_ARRAY_BUFFER, a.nbytes, a, g.GL_STATIC_DRAW)
            g.glEnableVertexAttribArray(k)
            g.glVertexAttribPointer(k, 3, g.GL_FLOAT, False, 12, ctypes.c_void_p(0))
        g.glBindVertexArray(0)

    def draw(self, a=0, b=None):
        b = self.count if b is None else b
        if b > a:
            g.glDrawElements(g.GL_TRIANGLES, (b-a)*3, g.GL_UNSIGNED_INT, ctypes.c_void_p(a*12))

    def free(self):
        g.glDeleteVertexArrays(1, [self.vao])
        g.glDeleteBuffers(len(self.bufs), self.bufs)


def _texture(target=g.GL_TEXTURE_2D, fmin=g.GL_LINEAR, fmag=g.GL_LINEAR, wrap=g.GL_CLAMP_TO_EDGE):
    t = int(g.glGenTextures(1))
    g.glBindTexture(target, t)
    for k, v in ((g.GL_TEXTURE_MIN_FILTER, fmin), (g.GL_TEXTURE_MAG_FILTER, fmag), (g.GL_TEXTURE_WRAP_S, wrap), (g.GL_TEXTURE_WRAP_T, wrap)):
        g.glTexParameteri(target, k, v)
    return t


U_STATE, U_TEX, U_NORMAL, U_SUN, U_SIDES, U_PICS, U_MARKS = range(7)
WALL, WALL_ENGINE = 0xFFFFFFFF, 0xFFFFFFFE      # in the picture of triangle numbers: something in front that is no part of the car


class _Tint:
    """A color per triangle (4096 in a row) on the graphics card; only rows that changed are sent."""
    def __init__(self):
        self.tex, self.now = 0, None

    def set(self, col):
        if col is None or col is self.now:
            return
        n = -(-len(col)//4096)
        full = np.zeros(n*4096, "u4")
        full[:len(col)] = col
        g.glActiveTexture(g.GL_TEXTURE0+U_MARKS)
        if self.now is None or len(self.now) != len(full):
            self.free()
            self.tex = _texture(fmin=g.GL_NEAREST, fmag=g.GL_NEAREST)
            g.glTexImage2D(g.GL_TEXTURE_2D, 0, g.GL_RGBA8, 4096, n, 0, g.GL_RGBA, g.GL_UNSIGNED_BYTE, full.view("u1"))
        else:
            rows = np.flatnonzero((full != self.now).reshape(n, 4096).any(1))
            if len(rows):
                a, b = int(rows[0]), int(rows[-1])+1
                g.glBindTexture(g.GL_TEXTURE_2D, self.tex)
                g.glTexSubImage2D(g.GL_TEXTURE_2D, 0, 0, a, 4096, b-a, g.GL_RGBA, g.GL_UNSIGNED_BYTE, full[a*4096:b*4096].view("u1"))
        self.now = full

    def free(self):
        if self.tex:
            g.glDeleteTextures(1, [self.tex])
        self.tex, self.now = 0, None
SUN_SIZE, SIDE_SIZE, CONTACT_SIZE = 1536, 2048, 384


class _Renderer:
    """All graphics card objects of one window. Every call needs the window's context to be current."""

    def __init__(self):
        g.glPixelStorei(g.GL_UNPACK_ALIGNMENT, 1)
        self.main = _Prog(_VS, _FS)
        self.depth = _Prog(_VS, _FS_EMPTY)
        self.pick_p = _Prog(_VS, _FS_PICK)
        self.one = _Prog(_VS, _FS_ONE)
        self.back = _Prog(_VS_FULL, _FS_BACK)
        self.outline = _Prog(_VS_FULL, _FS_OUTLINE)
        self.blur = _Prog(_VS_FULL, _FS_BLUR)
        self.ground = _Prog(_VS_GROUND, _FS_GROUND)
        self.main.use(u_state=U_STATE, u_tex=U_TEX, u_normal=U_NORMAL, u_sun=U_SUN, u_sides=U_SIDES, u_pics=U_PICS, u_marks=U_MARKS)
        for p in (self.depth, self.pick_p, self.one):
            p.use(u_state=U_STATE)
        self.empty = int(g.glGenVertexArrays(1))
        self.wheel = _Mesh(*_wheel_mesh())
        self.tyres = {}                         # share that is open: wheel without a rim
        self.rims, self.rims_key, self.rim_base = {}, None, 0               # the model's own: {corner: (mesh, [(picture, normal picture, first, last)])}; their first row in the state table
        self.state = _texture(fmin=g.GL_NEAREST, fmag=g.GL_NEAREST)
        self.state_rows = 0
        self.white, self.grey = _texture(), None
        g.glTexImage2D(g.GL_TEXTURE_2D, 0, g.GL_RGBA8, 1, 1, 0, g.GL_RGBA, g.GL_UNSIGNED_BYTE, np.full(4, 255, "u1"))
        self.grey = _texture()
        g.glTexImage2D(g.GL_TEXTURE_2D, 0, g.GL_SRGB8_ALPHA8, 1, 1, 0, g.GL_RGBA, g.GL_UNSIGNED_BYTE, np.array([110, 110, 110, 255], "u1"))
        self.fbo, self.fbo_pick, self.fbo_mask = (int(x) for x in g.glGenFramebuffers(3))
        self.sun = self._depth_texture(SUN_SIZE)
        for k, v in ((g.GL_TEXTURE_COMPARE_MODE, g.GL_COMPARE_REF_TO_TEXTURE), (g.GL_TEXTURE_COMPARE_FUNC, g.GL_LEQUAL),
                     (g.GL_TEXTURE_MIN_FILTER, g.GL_LINEAR), (g.GL_TEXTURE_MAG_FILTER, g.GL_LINEAR)):
            g.glTexParameteri(g.GL_TEXTURE_2D, k, v)
        self.contact_z = self._depth_texture(CONTACT_SIZE)
        self.contact = []
        for _ in range(4):
            self.contact.append(_texture())
            g.glTexImage2D(g.GL_TEXTURE_2D, 0, g.GL_R16F, CONTACT_SIZE, CONTACT_SIZE, 0, g.GL_RED, g.GL_FLOAT, None)
        self.sides = 0
        self.pics, self.pics_key = 0, None
        self.pick_c = int(g.glGenRenderbuffers(1))
        g.glBindRenderbuffer(g.GL_RENDERBUFFER, self.pick_c)
        g.glRenderbufferStorage(g.GL_RENDERBUFFER, g.GL_R32UI, 1, 1)
        self.pick_z = int(g.glGenRenderbuffers(1))
        g.glBindRenderbuffer(g.GL_RENDERBUFFER, self.pick_z)
        g.glRenderbufferStorage(g.GL_RENDERBUFFER, g.GL_DEPTH_COMPONENT24, 1, 1)
        g.glBindFramebuffer(g.GL_FRAMEBUFFER, self.fbo_pick)
        g.glFramebufferRenderbuffer(g.GL_FRAMEBUFFER, g.GL_COLOR_ATTACHMENT0, g.GL_RENDERBUFFER, self.pick_c)
        g.glFramebufferRenderbuffer(g.GL_FRAMEBUFFER, g.GL_DEPTH_ATTACHMENT, g.GL_RENDERBUFFER, self.pick_z)
        self.mask, self.mask_size = 0, None
        self.mesh, self.textures, self.scene = None, {}, None
        self.wire = None                        # program of set_wire(), made on first use
        self.todo, self.kept = [], []           # pictures still to send; earlier cars: [scene, mesh, textures, todo]
        self.extra = None                       # picked out triangles: own index list
        self.tint, self.eng = _Tint(), None     # eng: mesh, textures, scene, state, tint of the added engine
        self.lids = None                        # places of the opened lids now
        self.dent = 0.                          # how far a dented car is bent just now
        self.ids, self.ids_size = None, None    # picture of triangle numbers, as big as the view

    @staticmethod
    def _depth_texture(size):
        t = _texture(fmin=g.GL_NEAREST, fmag=g.GL_NEAREST, wrap=g.GL_CLAMP_TO_BORDER)
        g.glTexParameterfv(g.GL_TEXTURE_2D, g.GL_TEXTURE_BORDER_COLOR, np.ones(4, "f4"))
        g.glTexImage2D(g.GL_TEXTURE_2D, 0, g.GL_DEPTH_COMPONENT32F, size, size, 0, g.GL_DEPTH_COMPONENT, g.GL_FLOAT, None)
        return t

    # -- car
    def drop_car(self):
        """Takes the car away; it stays on the card while its scene is one of the last ones (keep_only)."""
        if self.mesh:
            self.kept.append([self.scene, self.mesh, self.textures, self.todo])
        if self.extra:
            g.glDeleteVertexArrays(1, [self.extra[0]])
            g.glDeleteBuffers(1, [self.extra[1]])
        self.mesh, self.textures, self.scene, self.extra, self.todo = None, {}, None, None, []
        self.tint.free()

    def keep_only(self, scenes):
        """Frees the cars that are not among these."""
        for x in [x for x in self.kept if not any(x[0] is s for s in scenes)]:
            x[1].free()
            if x[2]:
                g.glDeleteTextures(len(x[2]), list(x[2].values()))
            self.kept.remove(x)

    def set_car(self, scene, pid):
        self.drop_car()
        old = next((x for x in self.kept if x[0] is scene), None)
        if old:
            self.kept.remove(old)
            _, self.mesh, self.textures, self.todo = old
            self.mesh.set_layout(np.zeros(0, "u1"), scene.tri)
        else:
            self.mesh, self.textures, self.todo = self._send(scene, pid, True)
        self.scene = scene

    def send_some(self, seconds):
        """Sends waiting pictures for about this long. True = something was sent."""
        t = time.perf_counter()
        n = len(self.todo)
        while self.todo and time.perf_counter()-t < seconds:
            k, a = self.todo.pop(0)
            self.textures[k] = self._picture_out(k[1], a)
        return len(self.todo) != n

    def set_engine(self, scene, state=None):
        """The added engine (None = away)."""
        if self.eng:
            mesh, textures, _, tex, tint = self.eng
            mesh.free()
            tint.free()
            g.glDeleteTextures(len(textures)+1, [*textures.values(), tex])
            self.eng = None
        if scene:
            mesh, textures, _ = self._send(scene, scene.pid)
            tex = _texture(fmin=g.GL_NEAREST, fmag=g.GL_NEAREST)
            g.glTexImage2D(g.GL_TEXTURE_2D, 0, g.GL_RGBA32F, 4, len(state), 0, g.GL_RGBA, g.GL_FLOAT, state)
            self.eng = mesh, textures, scene, tex, _Tint()

    @contextmanager
    def _as_engine(self):
        """Inside this the engine is 'the car' for the drawing functions."""
        car = self.mesh, self.textures, self.scene, self.state, self.tint
        self.mesh, self.textures, self.scene, self.state, self.tint = self.eng
        try:
            self._bind_state()
            yield
        finally:
            self.mesh, self.textures, self.scene, self.state, self.tint = car
            self._bind_state()

    def _engine(self, p, f, *layers, **more):
        """Draws the added engine; afterwards 'p' needs _body() again."""
        if not self.eng or f.get("engine") is None:
            return
        m, n = f["engine"]
        with self._as_engine():
            p.use(u_model=m, u_nm=n, u_base=WHEEL_ROWS, u_need=0, u_flip=1., u_show=2, **{"u_see": 0, "u_fade": 1., "u_mark": 0, "u_dent": 0., **more})
            g.glBindVertexArray(self.mesh.vao)
            if p is self.main:
                for k in layers:
                    p.set("u_pass", k)
                    self._batches(k)
            else:
                self.mesh.draw()

    @staticmethod
    def _picture_out(kind, a):
        g.glActiveTexture(g.GL_TEXTURE0)
        t = _texture(fmin=g.GL_LINEAR_MIPMAP_LINEAR, wrap=g.GL_REPEAT)
        g.glTexParameterf(g.GL_TEXTURE_2D, 0x84FE, 8.)                       # sharper at flat angles
        inner = g.GL_SRGB8_ALPHA8 if kind == "color" else g.GL_RGBA8
        g.glTexImage2D(g.GL_TEXTURE_2D, 0, inner, a.shape[1], a.shape[0], 0, g.GL_RGBA, g.GL_UNSIGNED_BYTE, a)
        g.glGenerateMipmap(g.GL_TEXTURE_2D)
        return t

    @classmethod
    def _send(cls, scene, pid, later=False):
        """Shape and pictures to the card: (mesh, {picture: texture}, pictures that wait for send_some)."""
        if any(isinstance(p, str) for p in scene.pictures.values()):        # sent before, for another window
            scene.reload_pictures()
        mesh, textures = _Mesh(scene.vertices(), pid, scene.tri), {}
        todo = sorted(((k, pic[0]) for k, pic in scene.pictures.items() if pic is not None), key=lambda x: (x[0][1] != "color", x[1].size))
        scene.pictures = {k: "dropped" for k in scene.pictures}             # the card has them soon
        if not later:
            textures = {k: cls._picture_out(k[1], a) for k, a in todo}
            todo = []
        return mesh, textures, todo

    def set_rims(self, rims, scene):
        """The model's own rims: {"key", "materials": [number in the file], "parts": {corner: (points, normals, picture places, triangles, row in materials)}} or None."""
        key = rims["key"] if rims else None
        if key == self.rims_key:
            return
        for mesh, _ in self.rims.values():
            mesh.free()
        self.rims, self.rims_key = {}, key
        for k, (P, N, U, T, M) in rims["parts"].items() if rims else ():
            o = np.argsort(M, kind="stable")
            T, M = np.ascontiguousarray(T[o], "u4"), M[o]
            v = np.zeros(len(P), np.dtype([("p", "f4", 3), ("t", "f4", 2), ("n", "i2", 4)]))
            v["p"], v["t"], v["n"][:, :3] = P, U, np.round(np.clip(N, -1, 1)*32767)
            pid = np.zeros(len(P), "u4")
            pid[T.reshape(-1)] = np.repeat(M, 3)
            batches = []
            for i in np.unique(M):
                m, at = scene.material(rims["materials"][i]), np.flatnonzero(M == i)
                batches.append((-2 if m.tex is None else m.tex, -2 if m.normal is None else m.normal, int(at[0]), int(at[-1])+1))
            self.rims[k] = _Mesh(v, pid, T), batches

    def _rim(self, p, k):
        mesh, batches = self.rims[k]
        g.glBindVertexArray(mesh.vao)
        if p is not self.main:
            return mesh.draw()
        for tex, normal, a, b in batches:
            g.glActiveTexture(g.GL_TEXTURE0+U_TEX)
            g.glBindTexture(g.GL_TEXTURE_2D, self.white if tex == -2 else self.textures.get((tex, "color"), self.grey))
            t = self.textures.get((normal, "normal"))
            p.set("u_hasNormal", 1 if t else 0)
            if t:
                g.glActiveTexture(g.GL_TEXTURE0+U_NORMAL)
                g.glBindTexture(g.GL_TEXTURE_2D, t)
            mesh.draw(a, b)
        p.set("u_hasNormal", 0)
        g.glActiveTexture(g.GL_TEXTURE0+U_TEX)
        g.glBindTexture(g.GL_TEXTURE_2D, self.white)

    def set_extra(self, tri):
        if self.extra:
            g.glDeleteVertexArrays(1, [self.extra[0]])
            g.glDeleteBuffers(1, [self.extra[1]])
            self.extra = None
        if tri is None or not len(tri) or not self.mesh:
            return
        vao, buf = int(g.glGenVertexArrays(1)), int(g.glGenBuffers(1))
        g.glBindVertexArray(vao)
        g.glBindBuffer(g.GL_ARRAY_BUFFER, self.mesh.bufs[0])
        g.glEnableVertexAttribArray(0)
        g.glVertexAttribPointer(0, 3, g.GL_FLOAT, False, 28, ctypes.c_void_p(0))
        g.glBindBuffer(g.GL_ARRAY_BUFFER, self.mesh.bufs[1])
        g.glEnableVertexAttribArray(3)
        g.glVertexAttribIPointer(3, 1, g.GL_UNSIGNED_INT, 4, ctypes.c_void_p(0))
        g.glBindBuffer(g.GL_ELEMENT_ARRAY_BUFFER, buf)
        g.glBufferData(g.GL_ELEMENT_ARRAY_BUFFER, tri.nbytes, tri, g.GL_STATIC_DRAW)
        g.glBindVertexArray(0)
        self.extra = (vao, buf, len(tri))

    def set_state(self, a):
        g.glActiveTexture(g.GL_TEXTURE0+U_STATE)
        g.glBindTexture(g.GL_TEXTURE_2D, self.state)
        if len(a) != self.state_rows:
            g.glTexImage2D(g.GL_TEXTURE_2D, 0, g.GL_RGBA32F, 4, len(a), 0, g.GL_RGBA, g.GL_FLOAT, a)
            self.state_rows = len(a)
        else:
            g.glTexSubImage2D(g.GL_TEXTURE_2D, 0, 0, 0, 4, len(a), g.GL_RGBA, g.GL_FLOAT, a)

    def set_pictures(self, key, pics):
        """All livery pictures as one stack; pics = list of premultiplied RGBA arrays, each in the corner of a square."""
        if key == self.pics_key:
            return
        self.pics_key = key
        if self.pics:
            g.glDeleteTextures(1, [self.pics])
            self.pics = 0
        if not pics:
            return
        n = max(max(a.shape[:2]) for a in pics)
        g.glActiveTexture(g.GL_TEXTURE0+U_PICS)
        self.pics = _texture(g.GL_TEXTURE_2D_ARRAY, g.GL_LINEAR_MIPMAP_LINEAR, g.GL_LINEAR, g.GL_CLAMP_TO_BORDER)
        g.glTexParameterfv(g.GL_TEXTURE_2D_ARRAY, g.GL_TEXTURE_BORDER_COLOR, np.zeros(4, "f4"))
        g.glTexParameterf(g.GL_TEXTURE_2D_ARRAY, 0x84FE, 8.)
        g.glTexImage3D(g.GL_TEXTURE_2D_ARRAY, 0, g.GL_SRGB8_ALPHA8, n, n, len(pics), 0, g.GL_RGBA, g.GL_UNSIGNED_BYTE, None)
        for i, a in enumerate(pics):
            if a.shape[:2] != (n, n):
                a = np.pad(a, ((0, n-a.shape[0]), (0, n-a.shape[1]), (0, 0)))
            g.glTexSubImage3D(g.GL_TEXTURE_2D_ARRAY, 0, 0, 0, i, n, n, 1, g.GL_RGBA, g.GL_UNSIGNED_BYTE, a)
        g.glGenerateMipmap(g.GL_TEXTURE_2D_ARRAY)

    # -- helpers
    def _bind_state(self):
        g.glActiveTexture(g.GL_TEXTURE0+U_MARKS)
        g.glBindTexture(g.GL_TEXTURE_2D, self.tint.tex)
        g.glActiveTexture(g.GL_TEXTURE0+U_STATE)
        g.glBindTexture(g.GL_TEXTURE_2D, self.state)

    def _body(self, p, **more):
        p.use(u_model=np.eye(4), u_nm=np.eye(3), u_base=WHEEL_ROWS, u_need=0, u_flip=1., **{"u_see": 0, "u_fade": 1., "u_dent": self.dent, **more})
        if self.lids is not None:
            p.set("u_lid", self.lids)

    def _wheels(self, p, wheels):
        """wheels: list of (matrix, normal matrix, mirrored, None or (corner, matrix, normal matrix, open share) of the model's own rim)"""
        p.set("u_need", 0)
        p.set("u_show", 2)
        p.set("u_dent", 0.)                     # only the body bends; the other lists have no dents, and what the shader reads then is not always zero
        for m, n, mirror, rim in wheels:
            mesh = self.wheel
            if rim and rim[0] in self.rims:
                if rim[3] not in self.tyres:
                    if len(self.tyres) > 12:
                        self.tyres.pop(next(iter(self.tyres))).free()
                    self.tyres[rim[3]] = _Mesh(*_wheel_mesh(rim[3]))
                mesh = self.tyres[rim[3]]
            g.glBindVertexArray(mesh.vao)
            p.set("u_base", 0)
            p.set("u_model", m)
            p.set("u_nm", n)
            p.set("u_flip", -1. if mirror else 1.)
            mesh.draw()
            if mesh is not self.wheel:
                p.set("u_base", self.rim_base)
                p.set("u_model", rim[1])
                p.set("u_nm", rim[2])
                p.set("u_flip", 1.)
                self._rim(p, rim[0])

    def _shadow(self, tex, size, vp, show, wheels, layer=None, solid_only=True, see=0, f=None):
        g.glBindFramebuffer(g.GL_FRAMEBUFFER, self.fbo)
        if layer is None:
            g.glFramebufferTexture2D(g.GL_FRAMEBUFFER, g.GL_DEPTH_ATTACHMENT, g.GL_TEXTURE_2D, tex, 0)
        else:
            g.glFramebufferTextureLayer(g.GL_FRAMEBUFFER, g.GL_DEPTH_ATTACHMENT, tex, 0, layer)
        g.glFramebufferTexture2D(g.GL_FRAMEBUFFER, g.GL_COLOR_ATTACHMENT0, g.GL_TEXTURE_2D, 0, 0)
        g.glDrawBuffer(g.GL_NONE)
        g.glReadBuffer(g.GL_NONE)
        g.glViewport(0, 0, size, size)
        g.glClear(g.GL_DEPTH_BUFFER_BIT)
        self._body(self.depth, u_vp=vp, u_show=show, u_see=see)
        if layer is not None and self.lids is not None:
            self.depth.set("u_lid", np.tile(np.eye(4), (16, 1, 1)))         # liveries are put on the closed car
        g.glBindVertexArray(self.mesh.vao)
        end = self.scene.layer_end
        self.mesh.draw(0, end[CUTOUT])
        if not solid_only:
            self.mesh.draw(end[DECAL], end[GLASS])
        if wheels:
            self._wheels(self.depth, wheels)
        if f:
            self._engine(self.depth, f)

    def _plain(self):
        g.glDisable(g.GL_SCISSOR_TEST)
        g.glDisable(g.GL_STENCIL_TEST)
        g.glDisable(g.GL_CULL_FACE)
        g.glDisable(g.GL_BLEND)
        g.glDisable(g.GL_POLYGON_OFFSET_FILL)
        g.glEnable(g.GL_DEPTH_TEST)
        g.glDepthFunc(g.GL_LEQUAL)
        g.glDepthMask(True)
        g.glColorMask(True, True, True, True)
        g.glClearDepth(1.)

    def shadows(self, f):
        """Light from above, dark spot under the car."""
        self._plain()
        self._bind_state()
        self._shadow(self.sun, SUN_SIZE, f["sunM"], f["show"], f["wheels"], None, False, 1 if f["see"] else 0, f)
        self._shadow(self.contact_z, CONTACT_SIZE, f["contactM"], f["show"], f["wheels"], f=f)
        g.glDisable(g.GL_DEPTH_TEST)
        g.glBindVertexArray(self.empty)
        g.glActiveTexture(g.GL_TEXTURE0)
        g.glFramebufferTexture2D(g.GL_FRAMEBUFFER, g.GL_DEPTH_ATTACHMENT, g.GL_TEXTURE_2D, 0, 0)
        g.glDrawBuffer(g.GL_COLOR_ATTACHMENT0)
        g.glReadBuffer(g.GL_COLOR_ATTACHMENT0)
        a, b, c, d = self.contact
        s = 1./CONTACT_SIZE
        for src, dst, step, first in ((self.contact_z, a, (s*.7, 0), 1.), (a, b, (0, s*.7), 0.), (b, c, (s*2.6, 0), 0.), (c, d, (0, s*2.6), 0.)):
            g.glFramebufferTexture2D(g.GL_FRAMEBUFFER, g.GL_COLOR_ATTACHMENT0, g.GL_TEXTURE_2D, dst, 0)
            g.glBindTexture(g.GL_TEXTURE_2D, src)
            self.blur.use(u_src=0, u_dir=step, u_first=first)
            g.glDrawArrays(g.GL_TRIANGLES, 0, 3)

    def side_maps(self, f, which, read=None):
        """How far the outermost surface is, seen from the side of each livery."""
        self._plain()
        self._bind_state()
        g.glActiveTexture(g.GL_TEXTURE0+U_SIDES)
        if not self.sides:
            self.sides = _texture(g.GL_TEXTURE_2D_ARRAY, g.GL_NEAREST, g.GL_NEAREST)
            g.glTexImage3D(g.GL_TEXTURE_2D_ARRAY, 0, g.GL_DEPTH_COMPONENT32F, SIDE_SIZE, SIDE_SIZE, 5, 0, g.GL_DEPTH_COMPONENT, g.GL_FLOAT, None)
        for k in which:
            self._shadow(self.sides, SIDE_SIZE, f["sideM"][k], 2, f["wheels"], k, False)
            if read is not None:
                z = np.zeros((SIDE_SIZE, SIDE_SIZE), "f4")
                g.glReadPixels(0, 0, SIDE_SIZE, SIDE_SIZE, g.GL_DEPTH_COMPONENT, g.GL_FLOAT, z)
                read[k] = z

    def _numbers(self, f, vp, show, wall=0):
        """Triangle numbers +1 into the bound picture; 'wall' = kinds that only cover what is behind them."""
        p, end = self.pick_p, self.scene.layer_end
        self._body(p, u_vp=vp, u_show=show, u_wall=0)
        g.glBindVertexArray(self.mesh.vao)
        for a, b, near in ((0, end[CUTOUT], 0), (end[CUTOUT], end[DECAL], 1), (end[DECAL], end[GLASS], 0)):
            if b > a:
                if near:
                    g.glEnable(g.GL_POLYGON_OFFSET_FILL)
                    g.glPolygonOffset(-2., -8.)
                g.glUniform1ui(p.loc("u_first"), a)
                self.mesh.draw(a, b)
                g.glDisable(g.GL_POLYGON_OFFSET_FILL)
        if wall:
            p.set("u_wall", 1)
            p.set("u_show", wall)
            self.mesh.draw()
        if f["wheels"]:
            p.set("u_wall", 1)
            self._wheels(p, f["wheels"])
        self._engine(p, f, u_wall=2)

    def numbers(self, f):
        """The whole picture as triangle numbers +1 (0 = nothing), first row = bottom. Only parts of the car that can be chosen."""
        w, h = f["size"]
        self._plain()
        self._bind_state()
        if self.ids is None:
            self.ids = int(g.glGenFramebuffers(1)), *(int(x) for x in g.glGenRenderbuffers(2))
        fbo, c, z = self.ids
        g.glBindFramebuffer(g.GL_FRAMEBUFFER, fbo)
        if self.ids_size != (w, h):
            for b, kind, at in ((c, g.GL_R32UI, g.GL_COLOR_ATTACHMENT0), (z, g.GL_DEPTH_COMPONENT24, g.GL_DEPTH_ATTACHMENT)):
                g.glBindRenderbuffer(g.GL_RENDERBUFFER, b)
                g.glRenderbufferStorage(g.GL_RENDERBUFFER, kind, w, h)
                g.glFramebufferRenderbuffer(g.GL_FRAMEBUFFER, at, g.GL_RENDERBUFFER, b)
            self.ids_size = (w, h)
        g.glViewport(0, 0, w, h)
        g.glClearBufferuiv(g.GL_COLOR, 0, np.zeros(4, "u4"))
        g.glClear(g.GL_DEPTH_BUFFER_BIT)
        self._numbers(f, f["vp"], 2, f["show"] & 8)
        out = np.zeros((h, w), "u4")
        g.glReadPixels(0, 0, w, h, g.GL_RED_INTEGER, g.GL_UNSIGNED_INT, out)
        return out

    def pick(self, f, x, y):
        """Triangle number under the middle of dot (x, y), y from the bottom; None = nothing, -1 = the added engine."""
        self._plain()
        self._bind_state()
        g.glBindFramebuffer(g.GL_FRAMEBUFFER, self.fbo_pick)
        g.glViewport(0, 0, 1, 1)
        g.glClearBufferuiv(g.GL_COLOR, 0, np.zeros(4, "u4"))
        g.glClear(g.GL_DEPTH_BUFFER_BIT)
        w, h = f["size"]
        z = np.eye(4)
        z[0, 0], z[1, 1] = w, h
        z[0, 3], z[1, 3] = w-2*(x+.5), h-2*(y+.5)
        self._numbers(f, z@f["vp"], f["show_pick"])
        out = np.zeros(1, "u4")
        g.glReadPixels(0, 0, 1, 1, g.GL_RED_INTEGER, g.GL_UNSIGNED_INT, out)
        n = int(out[0])
        return -1 if n == WALL_ENGINE else None if n in (0, WALL) else n-1

    def _batches(self, layer):
        p = self.main
        for b in self.scene.batches:
            if b[0] == layer:
                self._batch(p, b)

    def _batch(self, p, b):
        _, tex, normal, first, last, _ = b
        g.glActiveTexture(g.GL_TEXTURE0+U_TEX)
        g.glBindTexture(g.GL_TEXTURE_2D, self.white if tex == -2 else self.textures.get((tex, "color"), self.grey))
        t = self.textures.get((normal, "normal"))
        g.glUniform1i(p.loc("u_hasNormal"), 1 if t else 0)
        if t:
            g.glActiveTexture(g.GL_TEXTURE0+U_NORMAL)
            g.glBindTexture(g.GL_TEXTURE_2D, t)
        g.glUniform1i(p.loc("u_first"), first)
        self.mesh.draw(first, last)

    def selection_mask(self, f):
        w, h = f["size"]
        if self.mask_size != (w, h):
            if self.mask:
                g.glDeleteTextures(1, [self.mask])
            g.glActiveTexture(g.GL_TEXTURE0)
            self.mask = _texture()
            g.glTexImage2D(g.GL_TEXTURE_2D, 0, g.GL_R8, w, h, 0, g.GL_RED, g.GL_UNSIGNED_BYTE, None)
            self.mask_size = (w, h)
        self._plain()
        self._bind_state()
        g.glBindFramebuffer(g.GL_FRAMEBUFFER, self.fbo_mask)
        g.glFramebufferTexture2D(g.GL_FRAMEBUFFER, g.GL_COLOR_ATTACHMENT0, g.GL_TEXTURE_2D, self.mask, 0)
        g.glViewport(0, 0, w, h)
        g.glClearColor(0, 0, 0, 0)
        g.glClear(g.GL_COLOR_BUFFER_BIT)
        g.glDisable(g.GL_DEPTH_TEST)
        self._body(self.one, u_vp=f["vp"], u_show=15)
        if f["selected"]:
            self.one.set("u_need", 2)
            g.glBindVertexArray(self.mesh.vao)
            for a, b in f["selected"]:
                self.mesh.draw(a, b)
        if self.extra:
            self.one.set("u_need", 0)
            g.glBindVertexArray(self.extra[0])
            g.glDrawElements(g.GL_TRIANGLES, self.extra[2]*3, g.GL_UNSIGNED_INT, ctypes.c_void_p(0))

    def draw(self, f, target):
        """One picture into the framebuffer 'target'."""
        w, h = f["size"]
        outline = self.mesh and (f["selected"] or self.extra)
        if outline:
            self.selection_mask(f)
        g.glBindFramebuffer(g.GL_FRAMEBUFFER, target)
        self._plain()
        g.glEnable(g.GL_MULTISAMPLE)
        g.glViewport(0, 0, w, h)
        g.glClearColor(0, 0, 0, 1)
        g.glClear(g.GL_COLOR_BUFFER_BIT | g.GL_DEPTH_BUFFER_BIT)
        g.glColorMask(True, True, True, False)
        g.glDisable(g.GL_DEPTH_TEST)
        g.glBindVertexArray(self.empty)
        night = float(f["night"])
        self.back.use(u_size=(w, h), u_night=night)
        g.glDrawArrays(g.GL_TRIANGLES, 0, 3)
        g.glEnable(g.GL_DEPTH_TEST)
        if not self.mesh:
            return self._done()
        if f.get("before"):
            self._outside(f["before"], f, target)
        p = self.main
        self._bind_state()
        g.glActiveTexture(g.GL_TEXTURE0+U_SUN)
        g.glBindTexture(g.GL_TEXTURE_2D, self.sun)
        for unit, tex in ((U_SIDES, self.sides), (U_PICS, self.pics)):
            g.glActiveTexture(g.GL_TEXTURE0+unit)
            g.glBindTexture(g.GL_TEXTURE_2D_ARRAY, tex)
        see, clip, mark = 1 if f["see"] else 0, int(f["clip"]), int(f["marks"])
        self._body(p, u_see=see, u_mark=mark, u_vp=f["vp"], u_show=f["show"], u_eye=f["eye"], u_toEye=f["toEye"], u_ortho=f["ortho"], u_sunM=f["sunM"],
                   u_sunD=f["sunD"], u_light=(.95, .93, .90, f["ground"]), u_accent=f["accent"], u_pass=SOLID, u_count=0, u_night=night, u_fill=f["fill"], u_glow=f.get("glow", 0.))
        s = f["slots"]
        if s and self.pics and self.sides:
            for k in "abnpc":
                p.set("L_"+k, s[k])
            p.set("u_sideM", f["sideM"])
            p.set("u_count", len(s["a"]))
        g.glBindVertexArray(self.mesh.vao)
        self._batches(SOLID)
        p.set("u_pass", CUTOUT)
        g.glEnable(g.GL_SAMPLE_ALPHA_TO_COVERAGE)
        self._batches(CUTOUT)
        g.glDisable(g.GL_SAMPLE_ALPHA_TO_COVERAGE)
        if f["wheels"]:
            p.set("u_pass", SOLID)
            p.set("u_hasNormal", 0)
            g.glActiveTexture(g.GL_TEXTURE0+U_TEX)
            g.glBindTexture(g.GL_TEXTURE_2D, self.white)
            p.set("u_mark", 0)
            p.set("u_first", -1)                                            # no lamp of the car
            self._wheels(p, f["wheels"])
        if self.eng:
            self._engine(p, f, SOLID, u_mark=clip)
            g.glEnable(g.GL_SAMPLE_ALPHA_TO_COVERAGE)
            self._engine(p, f, CUTOUT, u_mark=clip)
            g.glDisable(g.GL_SAMPLE_ALPHA_TO_COVERAGE)
        self._body(p, u_show=f["show"], u_mark=mark)
        g.glEnable(g.GL_BLEND)
        g.glBlendFunc(g.GL_ONE, g.GL_ONE_MINUS_SRC_ALPHA)
        g.glDepthMask(False)
        if f["above"]:
            self.ground.use(u_vp=f["vp"], u_place=f["place"], u_half=f["half"], u_near=0, u_wide=1,
                            u_night=night, u_beam=f["beam"], u_ends=f["ends"])
            for k, t in ((0, self.contact[1]), (1, self.contact[3])):
                g.glActiveTexture(g.GL_TEXTURE0+k)
                g.glBindTexture(g.GL_TEXTURE_2D, t)
            g.glBindVertexArray(self.empty)
            g.glDrawArrays(g.GL_TRIANGLE_STRIP, 0, 4)
            self._bind_state()
        g.glBindVertexArray(self.mesh.vao)
        if see:                                                             # body paint and lids half see-through: only the nearest layer
            self._body(p, u_pass=SOLID, u_see=2, u_fade=.42)
            g.glDepthMask(True)
            g.glColorMask(False, False, False, False)
            self.mesh.draw(0, self.scene.layer_end[SOLID])
            g.glColorMask(True, True, True, False)
            g.glDepthMask(False)
            for k in (SOLID, CUTOUT, DECAL, GLASS):
                p.set("u_pass", k)
                self._batches(k)
        self._engine(p, f, DECAL, u_mark=clip)
        g.glBindVertexArray(self.mesh.vao)
        self._body(p, u_pass=DECAL, u_see=see, u_mark=mark)
        g.glEnable(g.GL_POLYGON_OFFSET_FILL)
        g.glPolygonOffset(-1., -4.)
        self._batches(DECAL)
        g.glDisable(g.GL_POLYGON_OFFSET_FILL)
        self._engine(p, f, GLASS, u_mark=clip)
        g.glBindVertexArray(self.mesh.vao)
        self._body(p, u_pass=GLASS, u_see=see, u_mark=mark, u_fade=.5 if see else 1.)
        glass = [b for b in self.scene.batches if b[0] == GLASS]
        glass.sort(key=lambda b: float(self.scene.pieces[b[5]].center@f["toEye"]))
        for b in glass:
            self._batch(p, b)
        if see:
            self._body(p)
        for mode, kind in ((f["ghost_hidden"], 4), (f["ghost_wheels"], 5)):
            if mode:
                p.set("u_show", mode)
                p.set("u_pass", kind)
                p.set("u_hasNormal", 0)
                g.glDepthMask(True)
                g.glColorMask(False, False, False, False)
                self.mesh.draw()
                g.glColorMask(True, True, True, False)
                g.glDepthMask(False)
                self.mesh.draw()
        if see and self.eng:                                                # the engine shines through everything
            g.glDepthMask(True)
            g.glDepthRange(0., .1)
            self._engine(p, f, SOLID, CUTOUT, u_mark=clip, u_fade=.5)
            g.glDepthRange(0., 1.)
            g.glDepthMask(False)
        if outline:
            g.glDisable(g.GL_DEPTH_TEST)
            g.glActiveTexture(g.GL_TEXTURE0)
            g.glBindTexture(g.GL_TEXTURE_2D, self.mask)
            k = f["ratio"]
            self.outline.use(u_mask=0, u_px=(k/w, k/h), u_accent=f["accent"])
            g.glBindVertexArray(self.empty)
            g.glDrawArrays(g.GL_TRIANGLES, 0, 3)
        if f.get("wire"):
            self._wire(f)
        if f.get("after"):
            self._outside(f["after"], f, target)
        self._done()

    def _outside(self, draw, f, target):
        """Somebody else's drawing (the road of the Drive page) inside this picture; the state is put back after it."""
        draw(self, f)
        g.glBindFramebuffer(g.GL_FRAMEBUFFER, target)
        self._plain()
        g.glEnable(g.GL_MULTISAMPLE)
        g.glViewport(0, 0, *f["size"])
        g.glColorMask(True, True, True, False)
        g.glBindVertexArray(0)
        g.glUseProgram(0)

    def _wire(self, f):
        """The edges of the triangles over the car."""
        if not self.wire:
            self.wire = _Prog(_VS, _FS_WIRE)
        g.glEnable(g.GL_DEPTH_TEST)
        g.glDepthMask(False)
        g.glEnable(g.GL_BLEND)
        g.glBlendFunc(g.GL_SRC_ALPHA, g.GL_ONE_MINUS_SRC_ALPHA)
        g.glPolygonMode(g.GL_FRONT_AND_BACK, g.GL_LINE)
        g.glEnable(g.GL_POLYGON_OFFSET_LINE)
        g.glPolygonOffset(-1., -2.)
        self._bind_state()
        self._body(self.wire, u_vp=f["vp"], u_show=f["show"])
        g.glBindVertexArray(self.mesh.vao)
        self.mesh.draw()
        g.glDisable(g.GL_POLYGON_OFFSET_LINE)
        g.glPolygonMode(g.GL_FRONT_AND_BACK, g.GL_FILL)

    def _done(self):
        g.glColorMask(True, True, True, True)
        g.glDepthMask(True)
        g.glDisable(g.GL_BLEND)
        g.glDisable(g.GL_DEPTH_TEST)
        g.glBindVertexArray(0)
        g.glUseProgram(0)
        g.glActiveTexture(g.GL_TEXTURE0)


# ---------------------------------------------------------------- camera

class _Camera:
    FOV = 28.

    def __init__(self):
        self.target = np.zeros(3)
        self.yaw, self.pitch, self.dist, self.flat = -146., 13., 8., 0.
        self.inside = False                     # sits in the car: turns around its own place, the wheel changes the opening angle
        self.shift = np.zeros(2)                # where the target lies in the picture (-1..1, y up): the middle unless framing or panning moved it
        self.whole, self.made = 0., None        # set by _framed: distance that shows the whole car, and the view size it was made for

    def copy(self):
        c = _Camera()
        c.target, c.yaw, c.pitch, c.dist, c.flat = self.target.copy(), self.yaw, self.pitch, self.dist, self.flat
        c.FOV, c.inside = self.FOV, self.inside
        c.shift, c.whole, c.made = self.shift.copy(), self.whole, self.made
        return c

    def basis(self):
        a, e = math.radians(self.yaw), math.radians(self.pitch)
        to = np.array([math.sin(a)*math.cos(e), math.sin(e), math.cos(a)*math.cos(e)])
        right = np.array([math.cos(a), 0, -math.sin(a)])
        return right, np.cross(to, right), to

    def half(self):
        """Half the height of the picture in metres at the target."""
        return self.dist*math.tan(math.radians(self.FOV/2))

    def matrices(self, aspect):
        r, u, to = self.basis()
        half = self.half()
        if self.flat >= 1:
            back, d = 20., 40.
        else:
            t = math.tan(math.radians(self.FOV*(1-self.flat)+1.*self.flat)/2)
            d = back = half/t
        eye = self.target+to*back
        V = np.eye(4)
        V[:3, :3] = r, u, to
        V[:3, 3] = -V[:3, :3]@eye
        M = np.zeros((4, 4))
        if self.flat >= 1:
            M[0, 0], M[1, 1], M[2, 2], M[2, 3], M[3, 3] = 1/(half*aspect), 1/half, -2/d, -1, 1
        else:
            near, far = .03 if self.inside else max(.05, d-9, d*.02), d+30
            M[0, 0], M[1, 1], M[2, 2], M[2, 3], M[3, 2] = 1/(t*aspect), 1/t, -(far+near)/(far-near), -2*far*near/(far-near), -1
        M[:2] += np.outer(self.shift, M[3])
        return M@V, eye, to

    def ray(self, x, y, aspect):
        """Start and direction for a place in the picture (-1..1, y up)."""
        r, u, to = self.basis()
        half = self.half()
        p = self.target+r*(x-self.shift[0])*half*aspect+u*(y-self.shift[1])*half
        if self.flat >= 1:
            return p+to*20, -to
        back = half/math.tan(math.radians(self.FOV*(1-self.flat)+1.*self.flat)/2)
        eye = self.target+to*back
        d = p-eye
        return eye, d/np.linalg.norm(d)


class _LoadSignals(QObject):
    done = Signal(object, object)


class _LoadJob(QRunnable):
    def __init__(self, path, scene=None, liveries=True):
        super().__init__()
        self.path, self.signals, self.scene, self.liveries = path, _LoadSignals(), scene, liveries

    def run(self):
        try:
            s = self.scene or Scene.from_glb(self.path)
            s._block = s.vertices()
            if self.liveries:
                s._panel_faces()                                            # the first picture needs it
            r = (s, None)
        except CarFileError as e:
            r = (None, str(e))
        except Exception:
            r = (None, "This car could not be shown.")
        try:
            self.signals.done.emit(*r)
        except RuntimeError:
            return                                                          # window already closed
        if r[0]:
            try:
                time.sleep(.5)                                              # the first picture goes first
                r[0].warm()                                                 # so that the first click answers at once
            except Exception as e:
                print("view3d:", repr(e), file=sys.stderr)


# ---------------------------------------------------------------- the widget

class CarView(ViewPlay, ViewExtra, QOpenGLWidget):
    # hooks for viewplay.ViewPlay, used only while playing is True:
    #   play_frame(f)          end of _frame(): may change f["vp","eye","toEye","ortho","wheels","night","fill","above","ground"]; f["before"] / f["after"] =
    #                          function(renderer, f) drawn before the car (after the background) / after it, depth test on
    #   play_input(kind, e)    kind "press" "move" "release" "double" "wheel"; True = handled
    #   play_scene()           another car was set
    # Keys: the mixin's own keyPressEvent / keyReleaseEvent / focusOutEvent are reached directly (CarView has none).
    playing = False

    piece_clicked = Signal(str, int, object, object)     # node, material index, (x, y, z), keyboard modifiers
    empty_clicked = Signal()                             # click beside the car
    piece_hovered = Signal(str, int)                     # ("", -1) = nothing
    hovered_at = Signal(object)                          # what is under the resting mouse: as pick(), with "tri" (number in scene.tri) and "at" (widget place); None = nothing
    brush_changed = Signal(int)                          # its size was changed with the mouse wheel
    view_changed = Signal(str)                           # name of the view that look() chose, "" = turned by hand
    livery_changed = Signal(str, object, float, float)   # id, (u, v), width, rotate: while dragging
    livery_released = Signal(str)                        # end of a drag: good moment to save
    livery_clicked = Signal(str)                         # another livery was clicked in the flat view
    tris_picked = Signal(object, bool)                   # [(node, material, [triangle numbers]), ...], True = add / False = take away: during a stroke
    tris_released = Signal()                             # end of a brush stroke or box: good moment to save
    engine_changed = Signal(object, float, float)        # [x, y, z], scale, turn: while dragging
    engine_released = Signal()                           # end of that drag
    engine_clicked = Signal()                            # click on the added engine (not on the car)
    selection_changed = Signal()                         # see "SELECTION" at the top
    handle_moved = Signal(str, object)                   # id, (x, y, z): while a handle is dragged
    handle_released = Signal(str)
    handle_clicked = Signal(str)
    loaded = Signal(object)                              # Scene, after load_async
    failed = Signal(str)                                 # short plain message

    def __init__(self, parent=None, samples=4):
        super().__init__(parent)
        f = QSurfaceFormat()
        f.setVersion(3, 3)
        f.setProfile(QSurfaceFormat.OpenGLContextProfile.CoreProfile)
        f.setDepthBufferSize(24)
        f.setSamples(samples)
        self.setFormat(f)
        self.setMouseTracking(True)
        self.setMinimumSize(200, 150)
        self.samples = samples
        self.scene = None
        self._r, self._broken = None, None
        self._uploaded = False
        self._cam, self._fit_view, self._anim, self._flat_side = _Camera(), "three", None, None
        self._free, self._std, self._points, self._panels_over = (0, 0, 0, 0), "three", None, ()
        self._fresh, self._stale = True, False                              # fresh = not touched since a view was chosen
        self._paint = np.array([.62, .05, .06])
        self._areas, self._accent = {}, (.16, .72, 1.)
        self._reset_car()
        self._wheels, self._wheel_args, self._rims = [], None, None
        self._model_wheels, self._model_solid, self._show_hidden = False, False, False
        self._wheel_nodes = set()
        self._layers, self._folder, self._active, self._pic_cache = [], Path("."), None, {}
        self._drag = None
        self._tool, self._brush, self._through = "click", 24., False
        self._hover_at, self._hover_on, self._hover_names = None, True, False
        self._night, self._lamps, self._beam, self._before, self._keep_roles = 0., [], (1., .97, .9, 1., 1.), False, {}
        self._tries, self._snaps, self._snap_on, self._guides, self._edges = {}, {}, True, [], False
        self._wire, self._steer = False, 0.
        self._scenes = {}                                                   # the last cars: {(path, time, size): Scene}
        self._select, self._over, self._handle_list = None, {}, []
        self._hover_timer = QTimer(self, singleShot=True, interval=25)
        self._hover_timer.timeout.connect(self._do_hover)
        self._anim_timer = QTimer(self, interval=8)
        self._anim_timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._anim_timer.timeout.connect(self._step)
        self._lid_timer = QTimer(self, interval=12)
        self._lid_timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._lid_timer.timeout.connect(self._lid_step)
        self.upload_seconds = 0.

    def _reset_car(self):
        self._mat_roles, self._piece_roles, self._tri_roles = {}, {}, {}
        self._selected, self._extra_tri, self._hovered = [], None, None
        self._state, self._panels_known = None, set()
        self._tint, self._mids = None, None
        self._lids, self._lid_now, self._lid_goal, self._lid_way = {}, {}, {}, {}
        self._tri_lid, self._gtri, self._more = None, None, None            # lid of each triangle; triangles on the card; doubled points
        self._sel, self._sel_on, self._linked = None, True, None
        self._engine, self._engine_edit, self._see = None, False, False
        self._seen = None                                                   # which triangles are visible now, for brush and box
        self._tries, self._lamps, self._keep_roles, self._mark_col, self._over_rows, self._alone = {}, [], {}, None, [], None
        self._dirty = {"state", "shadow", "sides", "pid", "extra"}
        self.reset_extra()

    # -- car -------------------------------------------------------------
    def load(self, path_glb, wheels=None):
        """Read and show a car now (about a second). CarFileError with a plain message when it fails."""
        scene = Scene.from_glb(path_glb)
        self.set_scene(scene)
        if wheels:
            self.set_wheels(**wheels)
        return scene

    def load_async(self, path_glb, liveries=True):
        """Same in the background; then 'loaded' or 'failed'. liveries = the car has some."""
        try:
            st = os.stat(path_glb)
            key = (str(path_glb), st.st_mtime_ns, st.st_size)
        except OSError:
            key = None
        job = _LoadJob(path_glb, self._scenes.get(key), liveries)
        self._job = job                                                     # keeps the signals alive

        def done(scene, problem):
            if self._job is not job:
                return                                                      # a newer car was asked for
            if scene is None:
                self.failed.emit(problem)
            else:
                self._scenes.pop(key, None)
                self._scenes[key] = scene
                while len(self._scenes) > self.KEEP:
                    self._scenes.pop(next(iter(self._scenes)))
                self.set_scene(scene)
                self.loaded.emit(scene)
        job.signals.done.connect(done, Qt.ConnectionType.QueuedConnection)
        job.setAutoDelete(False)
        QThreadPool.globalInstance().start(job)

    KEEP = 3            # that many cars stay ready

    def reset_roles(self):
        """Roles as set_scene() leaves them, without sending the car anew. Marks, lids and the added engine stay."""
        self._mat_roles, self._piece_roles, self._tri_roles = {}, {}, {}
        self._own_roles()
        self._touch("state", "shadow", "sides", "pid")
        self._panels_known = set()

    def _own_roles(self):
        for i, m in enumerate(self.scene.materials if self.scene else ()):  # names the build itself gives
            if m.name.startswith("carpaint body"):
                self._mat_roles[i] = "paint"
            elif m.name.startswith("carpaint zone "):
                name = m.name[14:].strip()
                self._mat_roles[i] = "area:"+name
                self._areas.setdefault(name, _srgb(m.color))

    def set_scene(self, scene):
        """Show a car (None = empty). Roles, selection, marks, lids, added engine and wheels start fresh; liveries and tool stay."""
        self.scene = scene
        self._reset_car()
        self._wheels, self._wheel_args, self._rims = [], None, None
        self._uploaded = False
        self._areas = {}
        if self._r:
            self._broken = None                                             # a new car, a new try
        if scene:
            self._pid = scene.pid.copy()
            self._panels, self._panels_known = np.zeros(len(self._pid), "u4"), set()
            self._own_roles()
            self._mark_wheels()
            self.look("three", animate=False)
        if self.playing:
            self.play_scene()
        self.update()

    def _mark_wheels(self):
        for p in self.scene.pieces if self.scene else ():
            p.wheel = p.node.startswith("wheel_") or p.node in self._wheel_nodes
        self._touch()

    def busy(self):
        """True while pictures of the car are still on their way to the card."""
        return bool(self._r and self._r.todo)

    def _touch(self, *what):
        self._dirty |= set(what or ("state", "shadow", "sides"))
        if set(what) - {"marks", "extra"} or not what:
            self._seen = None
        if self._fresh and (not what or "state" in what):
            self._stale = True                                              # other parts may be visible: frame again (_refit)
        if not what:
            self._panels_known = set()                                      # other parts are visible now
        self.update()

    # -- roles and colors ------------------------------------------------
    def set_role(self, target, role):
        """target: material index, or (node, material). role: paint, area:<name>, dark, hidden, normal; None = no own role."""
        store = self._mat_roles if isinstance(target, (int, np.integer)) else self._piece_roles
        key = int(target) if store is self._mat_roles else (target[0], int(target[1]))
        if role is None:
            store.pop(key, None)
        else:
            if role not in ("paint", "dark", "hidden", "normal") and not role.startswith("area:"):
                raise ValueError(f"unknown role {role}")
            store[key] = role
        self._touch()

    def set_roles(self, roles):
        """Several at once: {target: role}."""
        for k, v in roles.items():
            self.set_role(k, v)

    def role_of(self, node, material):
        return self._piece_roles.get((node, material)) or self._mat_roles.get(material) or "normal"

    def set_triangles_role(self, node, material, triangles, role):
        """Own role for one island (triangles as given by island()); None takes it away."""
        if not self.scene or (node, material) not in self.scene.index:
            return
        tri = np.unique(np.asarray(triangles, int))
        key = (node, material, tri.tobytes())
        if role is None:
            self._tri_roles.pop(key, None)
        else:
            self._tri_roles[key] = (tri, role)
        self._touch("state", "shadow", "sides", "pid")

    def set_paint_color(self, r, g_, b):
        self._paint = np.array([r, g_, b], float)
        self._touch("state")

    def set_area_color(self, name, rgb):
        self._areas[name] = np.array(rgb, float)
        self._touch("state")

    def set_before(self, on, roles=None):
        """The car as its file is: no roles but these {material number: role}, no liveries, no added engine. Only a look, nothing is lost."""
        self._before, self._keep_roles = bool(on), dict(roles or {})
        self._touch("state", "shadow", "sides")

    def set_tries(self, tries):
        """Colors of the mod shop to try: {name: ((r, g, b), [(node, material, [triangle numbers] or None), ...], look)}.
        look: "paint" = plain paint, "tint" = the picture keeps its light and dark, a number = a window that lets so much less light through (0..1)."""
        flat = lambda x: [(k, n, m, None if t is None else np.asarray(t, int).tobytes()) for k, v in x.items() for n, m, t in v[1]]
        same = flat(tries) == flat(self._tries)
        self._tries = dict(tries)
        self._touch(*(("state",) if same else ("state", "pid", "sides")))

    def set_alone(self, parts=None):
        """Only these parts [(node, material, [triangle numbers] or None), ...] are shown; None = the whole car again."""
        if parts is None and self._alone is None:
            return
        self._alone = None if parts is None else list(parts)
        self._touch("state", "pid", "sides", "shadow")

    def _overs(self):
        """[(node, material, triangles or None, role)]: what lies over the roles of whole pieces, a later one wins."""
        out = [(n, m, tri, role) for (n, m, _), (tri, role) in self._tri_roles.items()]
        out += [(n, m, None if t is None else np.asarray(t, int), "try:"+k) for k, (_, parts, _) in self._tries.items() for n, m, t in parts if (n, m) in self.scene.index]
        return out+[(n, m, None if t is None else np.asarray(t, int), "alone:"+self.role_of(n, m)) for n, m, t in self._alone or () if (n, m) in self.scene.index]+self._veil_overs()

    # -- night -----------------------------------------------------------
    def set_night(self, on):
        """Dark around the car; what set_lights() names shines."""
        self._night = 1. if on else 0.
        self.update()

    def night(self):
        return self._night > 0

    def set_lights(self, lights, beam=(1., .97, .9, 1., 1.)):
        """[((r, g, b), [(node, material, [triangle numbers] or None), ...]), ...]; beam: color on the ground, strength left and right."""
        self._lamps, self._beam = list(lights), tuple(beam)
        self._mix_marks()

    def _mix_marks(self):
        """Marks (alpha 255) over lights (alpha 100): one color per triangle for the card."""
        col = self._mark_col
        if self._lamps and self.scene:
            low = np.zeros(len(self.scene.tri), "u4")
            for color, parts in self._lamps:
                r, g_, b = (int(round(min(max(float(v), 0.), 1.)*255)) for v in color)
                low[self.scene.numbers(parts)] = r | g_ << 8 | b << 16 | 100 << 24
            col = low if col is None else np.where(col > 0, col, low)
        if self._sel is not None and self._sel_on:
            col = np.zeros(len(self.scene.tri), "u4") if col is None else col.copy()
            col[self._sel] = 255 | 190 << 8 | 30 << 16 | 255 << 24            # the chosen triangles: warm yellow
        self._tint = col
        self.update()

    def show_hidden(self, on):
        self._show_hidden = bool(on)
        self.update()

    def set_accent(self, r, g_, b):
        self._accent = (r, g_, b)
        self.update()

    def _role_row(self, p, role, scene=None):
        m = (scene or self.scene).material(p.material)
        color, alpha, metal, rough, coat, glow, tex = m.color, m.alpha, m.metal, m.rough, m.coat, m.glow, m.tex is not None
        mode, cls, bump = 1, CLASS_GLASS if m.layer == GLASS else CLASS_OTHER, 1
        if any(w in m.name.lower() for w in ("light", "lamp", "plate", "badge")):
            cls = 0                                                         # lamps and plates stay free
        if role == "paint":
            color, alpha, metal, rough, coat, glow, tex, cls, bump = _lin(self._paint), 1, .3, .38, 1, 0, False, CLASS_PAINT, 0
        elif role.startswith("area:"):
            c = self._areas.get(role[5:], (.75, .75, .78))
            color, alpha, metal, rough, coat, glow, tex, bump = _lin(c), 1, .15, .4, .8, 0, False, 0
            cls = 0                                                         # the build puts no livery on color areas
        elif role.startswith("try:"):
            c, _, look = self._tries[role[4:]]
            if look == "tint":
                color, rough, metal = _lin(c), max(rough, .45), min(metal, .2)
            elif look == "paint":
                color, alpha, metal, rough, coat, glow, tex, bump = _lin(c), 1, .3, .38, 1, 0, False, 0
            else:
                color, alpha = _lin(c), min(1., alpha+(1-alpha)*float(look))
        elif role == "dark":
            color, alpha, metal, rough, coat, glow, tex, bump = np.full(3, .012), max(alpha, .85), 0, .4, .35, 0, False, 0
        elif role == "hidden":
            mode = 0
        elif role == GONE_DARK:
            color, alpha, metal, rough, coat, glow, tex, bump = np.full(3, .012), max(alpha, .85), 0, .5, .2, 0, False, 0
        elif role == VEIL:
            return [*color, alpha, metal, rough, coat, glow, 4, 0, cls, float(tex), bump, 0, 0, 0]      # a kind that no pass draws
        if p.wheel:
            mode = 3
        body = role == "paint" or role.startswith("area:") or role == "normal" and "carpaint" in m.name.lower()   # what see_through() thins out
        return [*color, alpha, metal, rough, coat, glow, mode, 0, cls, float(tex), bump, float(body),
                float(role.startswith("try:") and self._tries[role[4:]][2] == "tint"), 0]

    def _build_state(self):
        s, overs = self.scene, self._overs()
        own = self._rims["materials"] if self._rims else []
        rows = np.zeros((WHEEL_ROWS+len(s.pieces)+len(overs)+len(own), 16), "f4")
        for i, m in enumerate(own):                                         # last, so that no other number changes
            rows[len(rows)-len(own)+i] = self._rim_row(s.material(m))
        self._rim_base = len(rows)-len(own)
        for i, (c, metal, rough, coat) in enumerate((((.018, .018, .019), 0, .8, 0), ((.42, .43, .45), .85, .28, .5),
                                                     ((.45, .45, .46), .9, .4, 0), ((.55, .03, .03), .1, .4, .6))):
            rows[i] = [*c, 1, metal, rough, coat, 0, 1, 0, 0, 0, 0, 0, 0, 0]
        role = (lambda p: self._keep_roles.get(p.material, "normal")) if self._before else (lambda p: self.role_of(*p.key))
        for i, p in enumerate(s.pieces):
            rows[WHEEL_ROWS+i] = self._role_row(p, "hidden" if self._alone is not None and not self._before else role(p))
        for i, (node, mat, _, over) in enumerate(overs):
            p = s.piece(node, mat)
            own = over if over in (VEIL, GONE_DARK) else over[6:] if over.startswith("alone:") else "hidden" if self._alone is not None else over
            rows[WHEEL_ROWS+len(s.pieces)+i] = self._role_row(p, role(p) if self._before and own not in (VEIL, GONE_DARK) else own)
        self._state, self._over_rows = rows, [(n, m) for n, m, _, _ in overs]
        self._marks()

    @staticmethod
    def _rim_row(m):
        """Look of a rim's material: the old game calls every one of them "tire", in the game they are painted metal."""
        metal, rough, coat = (.95, .12, 0.) if "chrome" in m.name.lower() else (0., .45, .8) if "carbon" in m.name.lower() else (.45, .34, .35)
        return [*m.color, 1, metal, rough, coat, 0, 1, 0, 0, float(m.tex is not None), 1, 0, 0, 0]

    def _rows_of(self, key):
        if key not in self.scene.index:
            return []
        n = WHEEL_ROWS+len(self.scene.pieces)
        return [WHEEL_ROWS+self.scene.index[key]]+[n+i for i, k in enumerate(self._over_rows) if k == key]

    def _marks(self):
        self._state[:, 9] = 0
        if self._hovered:
            self._state[self._rows_of(self._hovered), 9] = 1
        for k in self._selected:
            self._state[self._rows_of(k), 9] = 2

    # -- selection -------------------------------------------------------
    def set_selected(self, pieces=(), island=None):
        """Mark pieces [(node, material), ...]; island = result of island(), or a list of them, to mark only those triangles."""
        self._selected = [(a, int(b)) for a, b in pieces if self.scene and (a, int(b)) in self.scene.index]
        tri = []
        for x in ([island] if isinstance(island, dict) else island or ()):
            p = self.scene.piece(x["node"], x["material"]) if self.scene else None
            if p:
                tri.append(p.start+np.asarray(x["triangles"], int))
        self._extra_tri = np.concatenate(tri) if tri else None              # numbers in scene.tri
        self._touch("marks", "extra")

    def selected(self):
        return list(self._selected)

    def set_hover(self, on):
        """Switch the highlight under the mouse on or off."""
        self._hover_on = bool(on)
        if not on:
            self._set_hovered(None)

    def pieces_of_material(self, i):
        return self.scene.pieces_of_material(i) if self.scene else []

    def pieces_of_node(self, name):
        return self.scene.pieces_of_node(name) if self.scene else []

    def island(self, node, material, point):
        return self.scene.island(node, material, point) if self.scene else None

    # -- marks -----------------------------------------------------------
    def set_marks(self, marks):
        """Tint triangles: {name: ((r, g, b) 0..1, [(node, material, [triangle numbers] or None = all), ...])}; {} = none.

        On top of every role, only on the screen. A later name wins. Fine to call at every step of the brush (number arrays are the fastest)."""
        col = None
        if self.scene and marks:
            col = np.zeros(len(self.scene.tri), "u4")
            for color, parts in marks.values():
                r, g_, b = (int(round(min(max(float(v), 0.), 1.)*255)) for v in color)
                col[self.scene.numbers(parts)] = r | g_ << 8 | b << 16 | 255 << 24
        self._mark_col = col
        self._mix_marks()

    # -- lids ------------------------------------------------------------
    def set_lids(self, lids):
        """What can open: {role: dict(parts=[(node, material, [triangle numbers] or None), ...], hinge=[x, y, z], axis=[x, y, z],
        angle=degrees, slide=[x, y, z] or None, shrink=True for a roof that folds away)}. Right hand rule: thumb along the axis, the fingers show the way of a positive angle.
        A lid that is open stays open when it comes again with other numbers. Cheap to call when only hinge, axis, angle, slide changed."""
        old, self._lids = self._lids, {}
        if len(lids) > 15:
            raise ValueError("too many lids")
        s = self.scene
        for i, (role, x) in enumerate(lids.items() if s else ()):
            axis = np.array(x.get("axis") or (0, 1, 0), float)
            axis /= max(np.linalg.norm(axis), 1e-9)
            tri = s.numbers(x["parts"])
            self._lids[role] = {"n": i+1, "tri": tri, "hinge": np.array(x.get("hinge") or (0, 0, 0), float), "axis": axis,
                                "angle": float(x.get("angle") or 0), "shrink": bool(x.get("shrink")), "slide": np.array(x.get("slide") or (0, 0, 0), float)}
            some = s.pos[s.tri[tri[::max(1, len(tri)//400)]].reshape(-1)].astype(float)
            ways = [some@m[:3, :3].T+m[:3, 3] for m in (self._lid_place(role, a) for a in (.5, 1.))] if len(tri) else [some]
            self._lids[role]["reach"] = np.concatenate(ways)
        self._lid_now = {k: self._lid_now.get(k, 0.) for k in self._lids}
        self._lid_goal = {k: self._lid_goal.get(k, 0.) for k in self._lids}
        self._lid_way = {k: v for k, v in self._lid_way.items() if k in self._lids}
        same = [(k, len(v["tri"])) for k, v in old.items()] == [(k, len(v["tri"])) for k, v in self._lids.items()]
        same = same and all(np.array_equal(old[k]["tri"], v["tri"]) for k, v in self._lids.items())
        if not same:
            self._touch("pid", "extra")
        self._touch("shadow")

    def _lid_place(self, role, amount):
        """4x4 place of a lid that is open by 0..1."""
        x = self._lids[role]
        t = math.radians(x["angle"]*amount)
        a, b, c = x["axis"]
        K = np.array([[0, -c, b], [c, 0, -a], [-b, a, 0]])
        m = np.eye(4)
        m[:3, :3] += math.sin(t)*K+(1-math.cos(t))*K@K
        if x["shrink"] and amount > 2/3:                                    # the last third: folds up to nothing
            m[:3, :3] *= max(1-(amount-2/3)*3, 1e-3)
        m[:3, 3] = x["hinge"]-m[:3, :3]@x["hinge"]+x["slide"]*amount
        return m

    def open_lid(self, role, amount=1., animate=True):
        """Open a lid by 0 (closed) .. 1 (as far as it goes). Unknown roles do nothing."""
        if role not in self._lids:
            return
        self._lid_goal[role] = min(max(float(amount), 0.), 1.)
        if animate and self.isVisible():
            self._lid_way[role] = self._lid_now[role], time.perf_counter()  # where it started, and when
            self._lid_timer.start()
        else:
            self._lid_way.pop(role, None)
            self._lid_now[role] = self._lid_goal[role]
            self._touch("shadow")

    def lids_closed(self, animate=True):
        """Close all."""
        for k in list(self._lids):
            self.open_lid(k, 0., animate)

    def lid_open(self, role):
        """How far a lid is open or on its way to (0..1)."""
        return self._lid_goal.get(role, 0.)

    def _lid_step(self):
        for k, (a, t0) in list(self._lid_way.items()):
            b = self._lid_goal[k]
            t = min(1., (time.perf_counter()-t0)/(.15+.45*abs(b-a)))
            self._lid_now[k] = a+(b-a)*t*t*(3-2*t) if t < 1 else b
            if t >= 1:
                del self._lid_way[k]
        if not self._lid_way:
            self._lid_timer.stop()
        self._touch("shadow")

    def _lid_places(self):
        """The 16 places for the shader (0 = the body), or None without lids."""
        if not self._lids:
            return None
        m = np.tile(np.eye(4), (16, 1, 1))
        for k, x in self._lids.items():
            if self._lid_now[k] > 0:
                m[x["n"]] = self._lid_place(k, self._lid_now[k])
        return m

    def _layout(self):
        """Row of each point (role islands, lids). A point that triangles of two kinds share is doubled, so that nothing stretches."""
        s = self.scene
        self._pid, self._gtri, self._more, self._tri_lid = s.pid.copy(), s.tri, np.zeros(0, np.int64), None
        if not self._tri_roles and not self._lids and not self._tries and self._alone is None and self._veil is None and self._crash is None:
            return
        kind = s.pid[s.tri[:, 0]]
        gone = np.array([self.role_of(*p.key) == "hidden" for p in s.pieces]+[role == "hidden" for _, _, _, role in self._overs()])
        for i, (node, mat, tri, role) in enumerate(self._overs()):
            p = s.piece(node, mat)
            at = np.arange(p.start, p.start+p.count) if tri is None else p.start+tri
            if role.startswith("try:"):
                at = at[~gone[kind[at]]]                                    # what is removed stays removed
            kind[at] = len(s.pieces)+i
        if self._lids:
            lid = np.zeros(len(s.tri), "u4")
            for x in self._lids.values():
                lid[x["tri"]] = x["n"]
            self._tri_lid = lid
            kind |= lid << 24
        self._pid[s.tri] = kind[:, None]
        bad = self._pid[s.tri] != kind[:, None]
        if bad.any():
            t, k = np.nonzero(bad)
            new, at = np.unique(s.tri[t, k].astype(np.int64) << 32 | kind[t], return_inverse=True)
            self._more = new >> 32
            self._gtri = s.tri.copy()
            self._gtri[t, k] = len(s.pos)+at.reshape(-1)
            self._pid = np.concatenate([self._pid, (new & 0xFFFFFFFF).astype("u4")])

    def _rows(self):
        """What the card gets per point: row, livery panels, lid."""
        p = self._panels
        return self._pid | (np.concatenate([p, p[self._more]]) if self._more is not None and len(self._more) else p) << 16

    # -- the added engine ------------------------------------------------
    def set_engine(self, path_glb, at=(0, 0, 0), scale=1., turn=0.):
        """Another .glb in the car (None = away): sized around its own middle, turned around the up axis (right hand rule, degrees),
        its middle at 'at'. CarFileError when it can not be read. Cheap when only the numbers change."""
        e = self._engine
        if path_glb is None:
            self._engine = None
        else:
            key = (str(path_glb), os.stat(path_glb).st_mtime_ns if os.path.exists(path_glb) else 0)
            if not e or e["key"] != key:
                s = Scene.from_glb(path_glb)
                lo, hi = np.min([p.lo for p in s.pieces], 0).astype(float), np.max([p.hi for p in s.pieces], 0).astype(float)
                rows = np.zeros((WHEEL_ROWS+len(s.pieces), 16), "f4")
                for i, p in enumerate(s.pieces):
                    rows[WHEEL_ROWS+i] = self._role_row(p, "normal", s)
                rows[:, 10] = 0                                             # no livery on it
                e = {"key": key, "scene": s, "rows": rows, "mid": (lo+hi)/2, "half": (hi-lo)/2, "clip": None}
            self._engine = {**e, "at": [float(v) for v in at], "scale": float(scale), "turn": float(turn)}
        self._touch("shadow")

    def set_engine_edit(self, on):
        """Frame with handles: drag inside = move on the ground plane (Shift = up / down), drag a corner = size."""
        self._engine_edit = bool(on)
        self.update()

    def mark_engine_clip(self, triangles):
        """These triangles of the engine turn red (None = none). Plain numbers count through the whole file: nodes depth first, their
        primitives in order (as glb.py walks); or [(node, material, [triangle numbers] or None), ...] as for the car."""
        e = self._engine
        if not e:
            return
        s, col = e["scene"], None
        if triangles is not None and len(triangles):
            col = np.zeros(len(s.tri), "u4")
            if isinstance(triangles[0], (tuple, list)):
                n = s.numbers(triangles)
            else:
                n = np.asarray(triangles, np.int64)
                n = s.from_file[n[(n >= 0) & (n < len(s.from_file))]]
            col[n] = 0xFF1414FF
        e["clip"] = col
        self.update()

    def see_through(self, on):
        """Body paint, glass and everything that belongs to a lid (set_lids) half see-through; the added engine shines through all."""
        self._see = bool(on)
        self._touch("shadow")

    def _engine_place(self):
        """(4x4 place, turn as 3x3) of the engine."""
        e = self._engine
        t = math.radians(e["turn"])
        R = np.array([[math.cos(t), 0, math.sin(t)], [0, 1, 0], [-math.sin(t), 0, math.cos(t)]])
        m = np.eye(4)
        m[:3, :3] = R*e["scale"]
        m[:3, 3] = np.array(e["at"])-m[:3, :3]@e["mid"]
        return m, R

    def _engine_corners(self):
        """Its 8 frame corners in the widget: bit 0 = x, bit 1 = y, bit 2 = z."""
        e = self._engine
        m, _ = self._engine_place()
        q = e["mid"]+e["half"]*np.array([[(i >> k & 1)*2-1 for k in range(3)] for i in range(8)], float)
        return self._project(q@m[:3, :3].T+m[:3, 3])

    def _project(self, p):
        """Widget places (n, 2) of points in the car's space."""
        vp, _, _ = self._cam.matrices(self._aspect())
        q = np.c_[np.atleast_2d(p), np.ones(len(np.atleast_2d(p)))]@vp.T
        q = q[:, :2]/np.maximum(q[:, 3:], 1e-6)
        return np.c_[(q[:, 0]+1)*self.width()/2, (1-q[:, 1])*self.height()/2]

    FACES = ((0, 1, 3, 2), (4, 5, 7, 6), (0, 1, 5, 4), (2, 3, 7, 6), (0, 2, 6, 4), (1, 3, 7, 5))

    def _engine_grip(self, mx, my):
        """('size', corner), ('move', 0) or None."""
        if not self._engine or not self._engine_edit:
            return None
        q = self._engine_corners()
        d = np.hypot(q[:, 0]-mx, q[:, 1]-my)
        if d.min() < 11:
            return "size", int(d.argmin())
        at = QPointF(mx, my)
        return ("move", 0) if any(QPolygonF([QPointF(*q[i]) for i in f]).containsPoint(at, Qt.FillRule.OddEvenFill) for f in self.FACES) else None

    def _floor(self, x, y, height):
        """Place on the level plane at this height under a widget place, or None."""
        o, d = self._cam.ray(x/self.width()*2-1, 1-y/self.height()*2, self._aspect())
        t = (height-o[1])/d[1] if abs(d[1]) > 1e-6 else -1
        return o+d*t if 0 < t < 80 else None

    def _engine_drag(self, p, last, keys):
        e, d = self._engine, self._drag
        at = np.array(e["at"])
        if d["engine"][0] == "size":
            c = self._project(at)[0]
            a, b = d["at"], p
            k = np.hypot(b.x()-c[0], b.y()-c[1])/max(np.hypot(a.x()-c[0], a.y()-c[1]), 6.)
            e["scale"] = float(min(max(d["scale"]*k, .02), 50.))
        else:
            right, _, to = self._cam.basis()
            move = np.array([p.x()-last.x(), p.y()-last.y()])
            if keys & Qt.KeyboardModifier.ShiftModifier:
                up = (self._project(at+[0, .02, 0])[0]-self._project(at)[0])/.02
                at = at+[0, float(move@up/(up@up)) if np.hypot(*up) > .25*self._scale() else -move[1]/self._scale(), 0]
            else:
                a, b = (self._floor(q.x(), q.y(), at[1]) for q in (last, p)) if abs(to[1]) > .12 else (None, None)
                if a is None or b is None:                                  # seen level: only along the picture
                    side = (self._project(at+right*.02)[0]-self._project(at)[0])/.02
                    at = at+right*float(move[0]/max(abs(side[0]), 1e-6))
                else:
                    at = at+b-a
            lo, hi = self._box()
            e["at"] = [float(v) for v in np.clip(at, lo-1., hi+1.)]
        self._touch("shadow")
        self.engine_changed.emit(list(e["at"]), e["scale"], e["turn"])

    def _draw_engine_frame(self, q):
        c = [QPointF(*p) for p in self._engine_corners()]
        accent = QColor.fromRgbF(*self._accent)
        for color, wide in ((QColor(0, 0, 0, 130), 3.5), (accent, 1.6)):
            q.setPen(QPen(color, wide))
            for i in range(8):
                for k in (1, 2, 4):
                    if not i & k:
                        q.drawLine(c[i], c[i | k])
        q.setPen(QPen(accent, 2.))
        q.setBrush(QBrush(QColor(255, 255, 255)))
        for p in c:
            q.drawRoundedRect(p.x()-5, p.y()-5, 10, 10, 2, 2)

    # -- the shared selection --------------------------------------------
    SELECT_MODES = ("click", "piece", "material", "box", "lasso", "brush")

    def set_select(self, mode):
        if mode is None:
            if self._tool == "select":
                self.set_tool("click")
            return
        if mode not in self.SELECT_MODES:
            raise ValueError(f"unknown selection mode {mode}")
        if self._tool != "select":
            self.set_tool("select")
        self._select = mode
        self._set_hovered(None)
        self.update()

    def select_mode(self):
        return self._select if self._tool == "select" else None

    def selection_mask(self):
        n = len(self.scene.tri) if self.scene else 0
        return np.zeros(n, bool) if self._sel is None else self._sel.copy()

    def selection_parts(self):
        return self.scene.parts(np.flatnonzero(self._sel)) if self.scene and self._sel is not None else []

    def selection_count(self):
        """(triangles, pieces)"""
        if not self.scene or self._sel is None:
            return 0, 0
        t = np.flatnonzero(self._sel)
        return len(t), len(np.unique(np.searchsorted(self.scene.starts, t, "right")))

    def _as_mask(self, x):
        n = len(self.scene.tri)
        if isinstance(x, np.ndarray) and x.dtype == bool:
            return x.copy()
        out = np.zeros(n, bool)
        if len(x):
            out[self.scene.numbers(x) if isinstance(x[0], (tuple, list)) else np.asarray(x, np.int64)] = True
        return out

    def set_selection(self, what, how="replace"):
        if not self.scene:
            return
        new = self._as_mask(what)
        old = self.selection_mask()
        if how == "add":
            new |= old
        elif how == "remove":
            new = old & ~new
        if (new == old).all():
            return
        self._sel = new if new.any() else None
        self._mix_marks()
        self.selection_changed.emit()

    def show_selection(self, on):
        if self._sel_on != bool(on):
            self._sel_on = bool(on)
            self._mix_marks()

    def _rows_mask(self, keep):
        """bool per triangle from a question to each piece."""
        s = self.scene
        return np.array([bool(keep(p)) for p in s.pieces])[s.pid[s.tri[:, 0]]]

    def _selectable(self):
        """All triangles that can be chosen: no wheels, nothing hidden."""
        ok = self._rows_mask(lambda p: not p.wheel and self.role_of(*p.key) != "hidden")
        if self._alone is not None:
            ok &= self._as_mask(self.scene.numbers(self._alone))
        return ok if self._veil is None else ok & ~self._veil

    def select_none(self):
        self.set_selection([])

    def select_all(self):
        if self.scene:
            self.set_selection(self._selectable())

    def select_invert(self):
        if self.scene:
            self.set_selection(self._selectable() & ~self.selection_mask())

    def select_grow(self):
        if self.scene and self._sel is not None:
            self.set_selection(self.scene.reshape(self._sel, "grow") & (self._selectable() | self._sel))

    def select_shrink(self):
        if self.scene and self._sel is not None:
            self.set_selection(self.scene.reshape(self._sel, "shrink"))

    def linked(self, numbers):
        """bool per triangle: all that hangs together with these (shared edges inside one part, over its materials)."""
        s = self.scene
        if self._linked is None:
            pairs, _ = s.neighbors()
            names = {n: i for i, n in enumerate(dict.fromkeys(p.node for p in s.pieces))}
            node = np.array([names[p.node] for p in s.pieces])[s.pid[s.tri[:, 0]]]
            e = pairs[node[pairs[:, 0]] == node[pairs[:, 1]]]
            up = np.arange(len(s.tri))
            while len(e):
                a, b = up[e[:, 0]], up[e[:, 1]]
                low, new = np.minimum(a, b), up.copy()
                np.minimum.at(new, a, low)
                np.minimum.at(new, b, low)
                while True:
                    jump = new[new]
                    if (jump == new).all():
                        break
                    new = jump
                if (new == up).all():
                    break
                up = new
                e = e[up[e[:, 0]] != up[e[:, 1]]]
            self._linked = up
        return np.isin(self._linked, self._linked[numbers])

    def select_connected(self):
        if self.scene and self._sel is not None:
            self.set_selection(self.linked(np.flatnonzero(self._sel)) & (self._selectable() | self._sel))

    def _material_of(self):
        s = self.scene
        return np.array([p.material for p in s.pieces])[s.pid[s.tri[:, 0]]]

    def select_material(self, material=None):
        """All triangles of the material(s) of the choice (or of one material number)."""
        if not self.scene or material is None and self._sel is None:
            return
        of = self._material_of()
        want = [material] if material is not None else np.unique(of[self._sel])
        self.set_selection(np.isin(of, want) & (self._selectable() | self.selection_mask()))

    def select_mirror(self):
        """Adds the same on the other side of the car."""
        if self.scene and self._sel is not None:
            self.set_selection(self.scene.mirrored(np.flatnonzero(self._sel)), "add")

    def _choose(self, hit, how):
        """A click of the tool "select" on the car (hit of pick()) or beside it (None)."""
        if hit is None:
            if how == "replace":
                self._by_hand([], "replace")
            return
        p = self.scene.piece(hit["node"], hit["material"])
        t = p.start+hit["triangle"]
        if self._select == "piece":
            what = self.linked([t]) & self._selectable()
        elif self._select == "material":
            what = (self._material_of() == hit["material"]) & self._selectable()
        else:
            what = self._as_mask([t])
        self._by_hand(what, how)

    def _in_lasso(self, points):
        """Triangles with their middle inside the drawn line (widget places)."""
        v = self._look_at()
        if not v or len(points) < 3:
            return np.zeros(0, np.int64)
        k = v["k"]
        h, w = v["ids"].shape
        img = QImage(w, h, QImage.Format.Format_Grayscale8)
        img.fill(0)
        q = QPainter(img)
        q.setPen(Qt.PenStyle.NoPen)
        q.setBrush(QColor(255, 255, 255))
        q.drawPolygon(QPolygonF([QPointF(x*k, y*k) for x, y in points]))
        q.end()
        a = np.frombuffer(img.constBits(), "u1").reshape(h, img.bytesPerLine())[:, :w]
        m = v["mid"]
        x, y = np.floor(m[:, 0]).astype(np.int64), h-1-np.floor(m[:, 1]).astype(np.int64)
        t = np.flatnonzero((x >= 0) & (x < w) & (y >= 0) & (y < h) & (v["ok"] if self._through else v["seen"]))
        return t[a[y[t], x[t]] > 127]

    def _under_brush(self, a, b):
        """As _disc, but with set_through also what is covered."""
        if not self._through:
            return self._disc(a, b)
        v = self._look_at()
        if not v:
            return None
        k, h = v["k"], v["ids"].shape[0]
        a, b = (np.array([q[0]*k, h-q[1]*k]) for q in (a, b))
        m, r, d = v["mid"], self._brush*k, b-a
        u = np.clip(((m[:, 0]-a[0])*d[0]+(m[:, 1]-a[1])*d[1])/max(d@d, 1e-9), 0, 1)
        t = np.flatnonzero(((m[:, 0]-a[0]-u*d[0])**2+(m[:, 1]-a[1]-u*d[1])**2 <= r*r) & v["ok"])
        return t if len(t) else None

    def _select_press(self, e, p):
        """A press with the tool "select": left starts a stroke of the tool, another button turns the car."""
        mods, left = e.modifiers(), e.button() == Qt.MouseButton.LeftButton
        how = "remove" if mods & Qt.KeyboardModifier.AltModifier else "add" if mods & Qt.KeyboardModifier.ShiftModifier else "replace"
        if not left:
            self._drag["turn"] = not mods & Qt.KeyboardModifier.ShiftModifier
            return
        at = (p.x(), p.y())
        if self._select in ("box", "lasso"):
            self._drag |= {"area": self._select, "how": how, "line": [at]}
        elif self._select == "brush":
            t = self._under_brush(at, at)
            if t is not None:                                               # a stroke that starts beside the car turns it
                how = "add" if how == "replace" else how
                self._drag |= {"area": "brush", "how": how}
                self._by_hand(t, how)
        else:
            self._drag |= {"how": how, "choose": True}

    def _select_move(self, p):
        d = self._drag
        a, d["last"], self._hover_at = d["last"], p, (p.x(), p.y())
        d["moved"] = d["moved"] or (p-d["at"]).manhattanLength() >= 3
        if d["area"] == "brush":
            t = self._under_brush((a.x(), a.y()), (p.x(), p.y()))
            if t is not None and len(t):
                self._by_hand(t, d["how"])
        elif d["area"] == "lasso":
            last = d["line"][-1]
            if abs(p.x()-last[0])+abs(p.y()-last[1]) > 3:
                d["line"].append((p.x(), p.y()))
        self.update()

    def _select_release(self, p, d):
        if d["area"] in ("box", "lasso"):
            if d["moved"] and (d["area"] == "box" or len(d["line"]) > 2):
                t = self._in_box((d["at"].x(), d["at"].y()), (p.x(), p.y())) if d["area"] == "box" else self._in_lasso(d["line"])
                self._by_hand(t, d["how"])
            else:                                                           # only a click: the triangle there
                hit = self.pick(p.x(), p.y())
                if hit:
                    self._by_hand(self._as_mask([self.scene.piece(hit["node"], hit["material"]).start+hit["triangle"]]), d["how"])
                elif d["how"] == "replace":
                    self._by_hand([], "replace")
        self.update()

    # -- drawn over the car ----------------------------------------------
    def set_overlay(self, key, lines=(), dots=(), texts=(), wire=()):
        if lines or dots or texts or wire:
            self._over[key] = dict(lines=list(lines), dots=list(dots), texts=list(texts), wire=list(wire))
        elif self._over.pop(key, None) is None:
            return
        self.update()

    def set_handles(self, handles=()):
        self._handle_list = [dict(h, at=np.array(h["at"], float)) for h in handles]
        self.update()

    def _projector(self):
        w, h = max(1, self.width()), max(1, self.height())
        self._refit()
        m = self._cam.matrices(w/h)[0]

        def to(points):
            q = np.asarray(points, float).reshape(-1, 3)
            q = q@m[:, :3].T+m[:, 3]
            z = q[:, 3]
            out = np.full((len(q), 2), np.nan)
            ok = z > .02
            out[ok, 0] = (q[ok, 0]/z[ok]*.5+.5)*w
            out[ok, 1] = (.5-q[ok, 1]/z[ok]*.5)*h
            return out
        return to

    def project(self, point):
        q = self._projector()([point])[0]
        return None if np.isnan(q[0]) else (float(q[0]), float(q[1]))

    def _arrows(self, h, to):
        """Screen places of a handle: its middle and the ends of its three arrows (each about 56 px long)."""
        at = h["at"]
        r = self._cam.basis()[0]
        a, b = to([at, at+r*.1])
        size = .15 if np.isnan(a[0]+b[0]) else min(max(.1*56/max(float(np.hypot(*(b-a))), 1e-3), .02), 1.)
        return a, to([at+np.eye(3)[i]*size for i in range(3)])

    def _handle_at(self, x, y):
        """(handle, axis 0..2 or None = the middle) under the mouse."""
        if not self._handle_list or not self.scene:
            return None
        to = self._projector()
        m, best = np.array([x, y], float), None
        for h in reversed(self._handle_list):
            o, ends = self._arrows(h, to)
            if np.isnan(o[0]):
                continue
            d = float(np.hypot(*(m-o)))
            if d < 10 and (best is None or d < best[0]):
                best = d, h, None
            if h.get("kind") == "move" and not h.get("locked"):
                for i, e in enumerate(ends):
                    if np.isnan(e[0]):
                        continue
                    v = e-o
                    u = min(max(float((m-o)@v/max(v@v, 1e-9)), 0.), 1.15)
                    d = float(np.hypot(*(m-o-v*u)))
                    if u > .25 and d < 7 and (best is None or d < best[0]):
                        best = d, h, i
        return None if best is None else (best[1], best[2])

    def _handle_drag(self, p, last):
        h, axis = self._drag["handle"]
        if h.get("locked"):
            return
        to = self._projector()
        step = np.array([p.x()-last.x(), p.y()-last.y()], float)
        if axis is None:
            r, u, _ = self._cam.basis()
            o, a, b = to([h["at"], h["at"]+r*.1, h["at"]+u*.1])
            m = np.array([a-o, b-o]).T/.1                                    # pixels per metre along right and up
            if np.isnan(m).any() or abs(np.linalg.det(m)) < 1e-6:
                return
            x, y = np.linalg.solve(m, step)
            h["at"] = h["at"]+r*x+u*y
        else:
            d = np.eye(3)[axis]
            o, a = to([h["at"], h["at"]+d*.1])
            v = (a-o)/.1
            if np.isnan(v).any():
                return
            if v@v < 1600:                                                  # the arrow points at the eye: up and down moves it
                v = np.array([0., -400.])
            h["at"] = h["at"]+d*float(step@v/(v@v))
        self.handle_moved.emit(str(h["id"]), tuple(float(v) for v in h["at"]))
        self.update()

    def _draw_over(self, q):
        to = self._projector()
        ink = lambda c, a=255: QColor(int(c[0]*255), int(c[1]*255), int(c[2]*255), a)
        for o in self._over.values():
            for seg, color, wide in o["wire"]:
                pts = to(seg).reshape(-1, 2, 2)
                pts = pts[~np.isnan(pts).any((1, 2))]
                q.setPen(QPen(ink(color, 200), wide))
                q.drawLines([QPointF(x, y) for x, y in pts.reshape(-1, 2).tolist()])
            for points, color, wide, dashed in o["lines"]:
                pts = to(points)
                pts = pts[~np.isnan(pts[:, 0])]
                line = QPolygonF([QPointF(x, y) for x, y in pts.tolist()])
                q.setBrush(Qt.BrushStyle.NoBrush)
                for c, w in ((QColor(0, 0, 0, 130), wide+2), (ink(color), wide)):
                    pen = QPen(c, w)
                    if dashed:
                        pen.setStyle(Qt.PenStyle.DashLine)
                    q.setPen(pen)
                    q.drawPolyline(line)
            for point, color, r in o["dots"]:
                p = to([point])[0]
                if not np.isnan(p[0]):
                    q.setPen(QPen(QColor(0, 0, 0, 170), 1.5))
                    q.setBrush(QBrush(ink(color)))
                    q.drawEllipse(QPointF(*p), r, r)
        for h in self._handle_list:
            o, ends = self._arrows(h, to)
            if np.isnan(o[0]):
                continue
            color = h.get("color") or (1., .75, .15)
            if h.get("kind") == "move" and not h.get("locked"):
                for e, c in zip(ends, ((.95, .32, .28), (.4, .85, .35), (.3, .6, 1.))):
                    if np.isnan(e[0]):
                        continue
                    v = e-o
                    n = v/max(np.hypot(*v), 1e-6)
                    side = np.array([-n[1], n[0]])
                    for cc, w in ((QColor(0, 0, 0, 140), 4.5), (ink(c), 2.4)):
                        q.setPen(QPen(cc, w))
                        q.drawLine(QPointF(*o), QPointF(*e))
                    q.setPen(Qt.PenStyle.NoPen)
                    q.setBrush(QBrush(ink(c)))
                    q.drawPolygon(QPolygonF([QPointF(*(e+n*9)), QPointF(*(e+side*5)), QPointF(*(e-side*5))]))
            q.setPen(QPen(QColor(0, 0, 0, 190), 2))
            q.setBrush(QBrush(ink(color)))
            q.drawEllipse(QPointF(*o), 6, 6)
        font = q.font()
        font.setPixelSize(12)
        q.setFont(font)
        labels = [(t, p, c) for o in self._over.values() for p, t, c in o["texts"]]+[(h["label"], h["at"], (1, 1, 1)) for h in self._handle_list if h.get("label")]
        taken = []
        for text, point, color in labels:
            p = to([point])[0]
            if np.isnan(p[0]):
                continue
            r = q.fontMetrics().boundingRect(text).adjusted(-4, -2, 4, 2)
            r.moveTo(int(p[0])+9, int(p[1])-r.height()//2)
            for _ in range(8):                                              # names that would lie on each other step down
                if not any(r.intersects(t) for t in taken):
                    break
                r.translate(0, r.height()+1)
            taken.append(r)
            q.setPen(Qt.PenStyle.NoPen)
            q.setBrush(QBrush(QColor(14, 15, 18, 205)))
            q.drawRoundedRect(r, 3, 3)
            path = QPainterPath()                                           # as a shape: text of the GL painter comes out torn here
            path.addText(r.x()+4, r.y()+2+q.fontMetrics().ascent(), font, text)
            q.fillPath(path, ink(color))

    # -- selection tools -------------------------------------------------
    def set_tool(self, name):
        """What the mouse does on the car: "click" (as always), "brush", "box", None = only turn and zoom."""
        if name not in ("click", "brush", "box", "select", None):
            raise ValueError(f"unknown tool {name}")
        self._tool = name
        if name != "select":
            self._select = None
        if self._drag and "pick" in self._drag:
            self._drag = None
        self._set_hovered(None)
        self.unsetCursor()
        self.update()

    def tool(self):
        return self._tool

    def set_brush(self, radius_px):
        self._brush = min(max(float(radius_px), 1.), 600.)
        self.update()

    def brush(self):
        return self._brush

    def set_edges(self, on):
        """The brush stays on the smooth surface where the stroke began."""
        self._edges = bool(on)

    def set_through(self, on):
        """The box takes covered triangles too."""
        self._through = bool(on)

    def _pickable(self):
        """Triangles that brush and box may take: no wheels, nothing hidden."""
        s = self.scene
        row = self._pid[self._gtri[:, 2]] & 0xFFFF
        return self._state[WHEEL_ROWS+row, 8] == 1

    def _middles(self, w, h, vp):
        """Place of the middle of every triangle in a picture of w x h dots, y from the bottom; behind the camera = far outside."""
        s = self.scene
        if self._mids is None:
            self._mids = s.pos[s.tri].mean(1)
        q = self._mids@vp[:3, :3].T.astype("f4")+vp[:3, 3].astype("f4")
        z = self._mids@vp[3, :3].astype("f4")+np.float32(vp[3, 3])
        q = q[:, :2]
        for i, m in enumerate(self._lid_places() if self._lids else ()):
            if i and (m != np.eye(4)).any():
                on = np.flatnonzero(self._tri_lid == i)
                x = self._mids[on].astype(float)@m[:3, :3].T+m[:3, 3]
                x = np.c_[x, np.ones(len(x))]@vp.T
                q[on], z[on] = x[:, :2], x[:, 3]
        q = (q/np.where(z > .01, z, 1)[:, None]*.5+.5)*np.array([w, h], "f4")
        q[z <= .01] = -1e6
        return q

    def _corners_at(self, t, w, h, vp):
        """Picture places (n, 3, 2) of the corners of some triangles."""
        p = self.scene.pos[self.scene.tri[t]].astype(float)
        if self._tri_lid is not None:
            m = self._lid_places()[self._tri_lid[t]]
            p = np.einsum("nij,nkj->nki", m[:, :3, :3], p)+m[:, None, :3, 3]
        q = p@vp[:3, :3].T+vp[:3, 3]
        z = np.maximum(p@vp[3, :3]+vp[3, 3], .01)
        return (q[..., :2]/z[..., None]*.5+.5)*(w, h)

    def _look_at(self):
        """What can be seen now: dict(ids = picture of triangle numbers +1, mid = middles, seen = visible yes / no, small = visible ones
        that are smaller than a dot, so the picture may miss them). Kept until the camera or the car changes."""
        k = self.devicePixelRatio()
        w, h = max(1, round(self.width()*k)), max(1, round(self.height()*k))
        self._refit()
        key = (w, h, self._cam.matrices(w/h)[0].tobytes())
        if self._seen and self._seen["key"] == key:
            return self._seen
        if not self.scene or not self._ready():
            return None
        try:
            f = self._frame(w, h, k)
            self._sync(live=True)
            ids = self._r.numbers(f)
        except Exception as e:
            print("view3d:", repr(e), file=sys.stderr)
            return None
        finally:
            self.doneCurrent()
        s = self.scene
        n = len(s.tri)
        seen = np.zeros(n+1, bool)
        seen[np.minimum(ids, n).reshape(-1)] = True                         # 'something in front' lands on n: taken away below
        if not (ids == n).any():
            seen[n] = False
        seen = seen[1:]
        mid = self._middles(w, h, f["vp"])
        # big ones that only show through a gap between panels (less than a twentieth) do not count
        t = np.flatnonzero(seen)
        q = self._corners_at(t, w, h, f["vp"])
        a, b = q[:, 1]-q[:, 0], q[:, 2]-q[:, 0]
        area = np.abs(a[:, 0]*b[:, 1]-a[:, 1]*b[:, 0])/2
        dots = np.bincount(np.minimum(ids, n+1).reshape(-1).astype(np.int64), minlength=n+2)[1:n+1][t]
        whole = ((q > 0) & (q < (w, h))).all((1, 2))
        seen[t[whole & (dots < .05*area)]] = False
        # not in the picture, but lying in the surface that is: same piece, same plane, same way round
        at = np.floor(np.clip(mid, -1, max(w, h)+1)).astype(np.int64)
        c = np.flatnonzero(~seen & (at[:, 0] >= 0) & (at[:, 0] < w) & (at[:, 1] >= 0) & (at[:, 1] < h))
        o = ids[at[c, 1], at[c, 0]].astype(np.int64)-1
        on = (o >= 0) & (o < n)
        c, o = c[on], o[on]
        row = s.pid[s.tri[:, 0]]
        on = row[c] == row[o]
        c, o = c[on], o[on]
        a, b = s.pos[s.tri[c]], s.pos[s.tri[o]]
        na, nb = (np.cross(t[:, 1]-t[:, 0], t[:, 2]-t[:, 0]) for t in (a, b))
        la, lb = np.linalg.norm(na, axis=1), np.maximum(np.linalg.norm(nb, axis=1), 1e-20)
        dot = 2*self._cam.half()/self.height()/k                            # size of a dot in metres
        near = np.abs(((self._mids[c]-b[:, 0])*nb).sum(1))/lb < min(.3*dot, .0015)
        small = c[near & ((na*nb).sum(1) >= .3*la*lb)]
        if self._tri_lid is not None:
            small = small[self._tri_lid[small] == self._tri_lid[o[np.searchsorted(c, small)]]]
        ok = self._pickable()
        small = small[ok[small]]
        seen &= ok
        seen[small] = True
        self._seen = {"key": key, "ids": ids, "mid": mid, "seen": seen, "small": small, "k": k, "ok": ok}
        return self._seen

    def _disc(self, a, b):
        """Visible triangles under the brush on its way from a to b (widget places); None = only background there."""
        v = self._look_at()
        if not v:
            return None
        h, w = v["ids"].shape
        k, n, r = v["k"], len(v["seen"]), self._brush*v["k"]
        a, b = (np.array([q[0]*k, h-q[1]*k]) for q in (a, b))
        x0, y0 = np.maximum(np.floor(np.minimum(a, b)-r), 0).astype(int)
        x1, y1 = np.minimum(np.ceil(np.maximum(a, b)+r)+1, (w, h)).astype(int)
        if x1 <= x0 or y1 <= y0:
            return None

        def inside(x, y):
            d = b-a
            t = np.clip(((x-a[0])*d[0]+(y-a[1])*d[1])/max(d@d, 1e-9), 0, 1)
            return (x-a[0]-t*d[0])**2+(y-a[1]-t*d[1])**2 <= r*r
        y, x = np.ogrid[y0:y1, x0:x1]
        t = v["ids"][y0:y1, x0:x1][inside(x+.5, y+.5)]
        if not t.any():
            return None
        t = np.unique(t[(t > 0) & (t <= n)]).astype(np.int64)-1
        m = v["mid"][v["small"]]
        return np.union1d(t[v["seen"][t]], v["small"][inside(m[:, 0], m[:, 1])])

    def _in_box(self, a, b):
        """Triangles with their middle in the rectangle a..b (widget places)."""
        v = self._look_at()
        if not v:
            return np.zeros(0, np.int64)
        k, h = v["k"], v["ids"].shape[0]
        x0, x1 = sorted((a[0]*k, b[0]*k))
        y0, y1 = sorted((h-a[1]*k, h-b[1]*k))
        m = v["mid"]
        return np.flatnonzero((m[:, 0] >= x0) & (m[:, 0] <= x1) & (m[:, 1] >= y0) & (m[:, 1] <= y1) & (v["ok"] if self._through else v["seen"]))

    def _stroke(self, a, b):
        d, t = self._drag, self._disc(a, b)
        if t is not None and len(t):
            t = t[~d["done"][t]]
            if self._edges and len(t):
                lab = self.scene.surfaces()
                if "skin" not in d:
                    v = self._look_at()
                    k, at = v["k"], v["ids"][min(max(int(v["ids"].shape[0]-b[1]*v["k"]), 0), v["ids"].shape[0]-1), min(max(int(b[0]*v["k"]), 0), v["ids"].shape[1]-1)]
                    if 0 < at <= len(lab):
                        d["skin"] = lab[int(at)-1]
                t = t[lab[t] == d.get("skin", -1)]
            d["done"][t] = True
            if len(t):
                self.tris_picked.emit(self.scene.parts(t), d["add"])
        self.update()

    def _draw_tool(self, q):
        accent = QColor.fromRgbF(*self._accent)
        d = self._drag if self._drag and "pick" in self._drag else None
        away = d and not d["add"] or self._drag and self._drag.get("how") == "remove"
        for color, wide in ((QColor(0, 0, 0, 120), 3.5), (QColor(255, 96, 80) if away else accent, 1.7)):
            q.setPen(QPen(color, wide))
            q.setBrush(Qt.BrushStyle.NoBrush)
            area = self._drag and self._drag.get("area")
            if (self._tool == "brush" or self._tool == "select" and self._select == "brush") and self._hover_at:
                q.drawEllipse(QPointF(*self._hover_at), self._brush, self._brush)
            elif area in ("box", "lasso") and self._drag["moved"]:
                a, b = self._drag["at"], self._drag["last"]
                if wide < 2:
                    fill = QColor(color)
                    fill.setAlpha(34)
                    q.setBrush(QBrush(fill))
                if area == "box":
                    q.drawRect(min(a.x(), b.x()), min(a.y(), b.y()), abs(a.x()-b.x()), abs(a.y()-b.y()))
                else:
                    q.drawPolygon(QPolygonF([QPointF(*p) for p in self._drag["line"]]))
            elif d and d["pick"] == "box" and d["moved"]:
                a, b = d["at"], d["last"]
                if wide < 2:
                    fill = QColor(color)
                    fill.setAlpha(34)
                    q.setBrush(QBrush(fill))
                q.drawRect(min(a.x(), b.x()), min(a.y(), b.y()), abs(a.x()-b.x()), abs(a.y()-b.y()))

    # -- wheels ----------------------------------------------------------
    def set_rims(self, rims=None):
        """The model's own rims for set_wheels(rims=...): {"key": anything that changes with them, "materials": [material numbers of the file],
        "parts": {corner: (points, normals, picture places, triangles, row in materials per triangle)}}, points around the middle of the wheel; None = away."""
        if (rims or {}).get("key") != (self._rims or {}).get("key"):
            self._rims = rims
            self._touch("state", "shadow")

    def set_wheels(self, positions=None, radius_front=.36, radius_rear=None, width=.27, out_front=0., out_rear=0., scale=1., rims=None):
        """Game wheels at {"lf": (x,y,z), "rf":, "lr":, "rr":} (middle of the wheel); None = take them away.

        out_*: metres further out (minus = in). scale: whole wheel, radius and width. width: number or (front, rear).
        rims: the ones of set_rims() on the game's tyres: {"front": (factor along the axle, factor for the radius, metres outward after that, open share of the tyre), "rear": ...}."""
        first = not self._wheels
        self._wheels, self._wheel_args = [], None
        if positions:
            rr = radius_front if radius_rear is None else radius_rear
            wf, wr = width if isinstance(width, (tuple, list)) else (width, width)
            self._wheel_args = []
            for k, p in positions.items():
                front = k.endswith("f")
                side = -1. if k.startswith("l") else 1.
                c = np.array(p, float)
                c[0] += side*(out_front if front else out_rear)
                R, H = (radius_front if front else rr)*scale, (wf if front else wr)*scale/2
                m, n = np.eye(4), np.eye(3)
                m[0, 0], m[1, 1], m[2, 2], m[:3, 3] = side*H, R, R, c
                n[0, 0], n[1, 1], n[2, 2] = side/H, 1/R, 1/R
                own = None
                if rims and self._rims and k in self._rims["parts"]:
                    x, q, out, share = rims["front" if front else "rear"]
                    a, b = np.eye(4), np.eye(3)
                    a[0, 0], a[1, 1], a[2, 2], a[:3, 3] = x*scale, q*scale, q*scale, c+(side*out*scale, 0, 0)
                    b[0, 0], b[1, 1], b[2, 2] = 1/x, 1/q, 1/q
                    own = k, a, b, round(float(share), 3)
                self._wheels.append((m, n, side < 0, own))
                self._wheel_args.append((k, c, R, H*2, side))
            if first and self._fit_view and not self._anim:                 # frame the car with its wheels
                self._stale = True
                self._refit()
        self._touch("shadow", "sides")

    def set_wheel_nodes(self, names):
        """More nodes that belong to the model's own wheels (hub_lf, brake discs ...)."""
        self._wheel_nodes = set(names)
        self._mark_wheels()

    def own_rims_shown(self):
        """The corners whose wheel shows the model's own rim."""
        return [w[3][0] for w in self._wheels if w[3]]

    def show_model_wheels(self, on, ghost=True):
        """The model's own wheels: see-through to compare, or solid with ghost=False. Never part of the build."""
        self._model_wheels, self._model_solid = bool(on), bool(on) and not ghost
        self._touch("shadow")

    def gap_report(self):
        """Per wheel, metres: 'above' = tyre top to the arch (minus = tyre goes into it), 'inside' = arch edge to the tyre's
        outer face (minus = wheel sticks out). None where no arch was found."""
        if not self.scene or not self._wheel_args:
            return {}
        s, out = self.scene, {}
        rows = np.array([self.role_of(*p.key) != "hidden" and not p.wheel for p in s.pieces])
        v = s.pos[rows[s.pid]]
        for k, c, R, W, side in self._wheel_args:
            q = v[(np.abs(v[:, 2]-c[2]) < R*.35) & (v[:, 1] > c[1]+R*.55) & (v[:, 1] < c[1]+R*1.9) & (v[:, 0]*side > 0)]
            face = c[0]*side+W/2
            out[k] = {"above": None, "inside": None}
            if len(q):
                edge = float(np.percentile(q[:, 0]*side, 99.5))
                lip = q[q[:, 0]*side > edge-.05]
                out[k] = {"above": round(float(lip[:, 1].min())-float(c[1])-R, 3), "inside": round(edge-float(face), 3)}
        return out

    # -- switches of the view -------------------------------------------
    def set_wireframe(self, on):
        """Edges of the triangles over the car."""
        self._wire = bool(on)
        self.update()

    set_wire = set_wireframe

    def lid_roles(self):
        """What set_lids() was given: the parts that can open."""
        return list(self._lids)

    def set_steer(self, degrees):
        """Front wheels turned; positive = to the right as seen from the seat."""
        self._steer = float(degrees)
        self._touch("shadow")

    def open_all(self, amount):
        """Every part that was given to set_lids() opened by 0..1, at once."""
        for k in list(self._lids):
            self.open_lid(k, amount, animate=False)

    def _steered(self, wheels):
        out = []
        for (m, n, mirror, rim), (k, c, _, _, _) in zip(wheels, self._wheel_args):
            if k.endswith("f"):
                t = math.radians(-self._steer)
                r = np.eye(4)
                r[0, 0], r[0, 2], r[2, 0], r[2, 2] = math.cos(t), math.sin(t), -math.sin(t), math.cos(t)
                r[:3, 3] = c-r[:3, :3]@c
                m, n = r@m, r[:3, :3]@n
                if rim:
                    rim = rim[0], r@rim[1], r[:3, :3]@rim[2], rim[3]
            out.append((m, n, mirror, rim))
        return out

    # -- camera ----------------------------------------------------------
    def _box(self):
        lo, hi = self.scene.lo.astype(float), self.scene.hi.astype(float)
        return np.array([lo[0], self._ground(), lo[2]]), hi

    def _ground(self):
        if self._wheel_args:
            return float(min(c[1]-R for _, c, R, _, _ in self._wheel_args))
        return self.scene.bottom if self.scene else 0.

    def _aspect(self):
        return max(self.width(), 1)/max(self.height(), 1)

    FILL = .84          # share of the tighter direction of the free part of the view that the car takes

    def set_free(self, left=0, top=0, right=0, bottom=0):
        """Dots at the edges of the view that panels cover: the car is framed in what is left."""
        self._free = (left, top, right, bottom)
        self.update()

    def keep_clear(self, *panels):
        """Child widgets that lie over the view (a card, a text at the edge): while one is shown, the car is framed above or below it."""
        self._panels_over = panels
        for x in panels:
            x.installEventFilter(self)
        self._clear_of_panels()

    def _clear_of_panels(self):
        top, bottom = 0, 0
        for x in self._panels_over:
            if not x.isHidden():
                r = x.geometry()
                if r.center().y() > self.height()/2:
                    bottom = max(bottom, self.height()-r.top())
                else:
                    top = max(top, r.bottom()+1)
        if self._free != (0, top, 0, bottom):
            self.set_free(0, top, 0, bottom)

    def eventFilter(self, w, e):
        if w in self._panels_over and e.type() in (QEvent.Type.Show, QEvent.Type.Hide, QEvent.Type.Move, QEvent.Type.Resize):
            self._clear_of_panels()
        return False

    def _free_part(self, w, h):
        """Middle (-1..1, y up) and share of width and height of the free part of a view of this size."""
        l, t, r, b = self._free
        fw, fh = max(1-(l+r)/w, .3), max(1-(t+b)/h, .3)
        return np.array([(l-r)/w, (b-t)/h]), fw, fh

    def _shown_points(self):
        """A few hundred points around everything of the car that is drawn (parts that are not hidden, the game's wheels, open lids).
        Kept until other parts are shown."""
        s = self.scene
        role = (lambda p: self._keep_roles.get(p.material, "normal")) if self._before else (lambda p: self.role_of(*p.key))
        on = np.zeros(len(s.tri), bool)
        for p in s.pieces:
            if (not p.wheel or self._model_solid) and role(p) != "hidden":
                on[p.start:p.start+p.count] = True
        for (node, mat, _), (tri, over) in () if self._before else self._tri_roles.items():
            p = s.piece(node, mat)
            if p and (not p.wheel or self._model_solid):
                on[p.start+tri] = over != "hidden"
        lids = [(k, g_) for k, g_ in self._lid_goal.items() if g_ > 0 and len(self._lids[k]["tri"])]
        key = (s, on.tobytes(), tuple((k, *c, R, W) for k, c, R, W, _ in self._wheel_args or ()),
               tuple((k, g_, self._lid_place(k, g_).tobytes(), len(self._lids[k]["tri"])) for k, g_ in lids))
        if self._points and self._points[0] == key:
            return self._points[1]
        sets = []
        for k, g_ in lids:
            t = self._lids[k]["tri"]
            t = t[on[t]]
            on[t] = False
            m = self._lid_place(k, g_)
            sets.append(s.pos[np.unique(s.tri[t])]@m[:3, :3].T+m[:3, 3])
        used = np.zeros(len(s.pos), bool)
        used[s.tri[on]] = True
        sets.append(s.pos[used])
        a = np.arange(32)*math.pi/16
        for _, c, R, W, _ in self._wheel_args or ():
            ring = np.stack([0*a, np.sin(a), np.cos(a)], 1)*R/math.cos(math.pi/32)
            sets += [c+ring+(x, 0, 0) for x in (-W/2, W/2)]
        p = np.concatenate(sets).astype("f4")
        if len(p):
            v = np.round(p*50).astype(np.int64)+(1 << 19)                   # one point per 2 cm is enough
            p = p[np.unique(v[:, 0] << 40 | v[:, 1] << 20 | v[:, 2], return_index=True)[1]]
            i = np.arange(400)+.5                                           # the outermost ones in 400 directions
            y, turn = 1-i/200, i*math.pi*(3-math.sqrt(5))
            ways = np.stack([np.sqrt(1-y*y)*np.cos(turn), y, np.sqrt(1-y*y)*np.sin(turn)], 1)
            ways = np.concatenate([ways, np.eye(3), -np.eye(3)]).astype("f4")
            best, at = np.full(len(ways), -np.inf), np.zeros(len(ways), np.int64)
            for n in range(0, len(p), 20000):
                d = p[n:n+20000]@ways.T
                j = d.argmax(0)
                v = d[j, np.arange(len(ways))]
                better = v > best
                best[better], at[better] = v[better], n+j[better]
            p = p[np.unique(at)].astype(float)
        else:
            lo, hi = self._box()
            p = np.array([[(lo, hi)[n >> k & 1][k] for k in range(3)] for n in range(8)], float)
        self._points = key, p
        return p

    def _framed(self, side, flat, aspect=None):
        """Camera of a standard view: turns around the middle of the car, the drawn car in the middle of the free part of the view.
        aspect: for a picture of another shape than the view (no panels lie over that one)."""
        c = _Camera()
        c.yaw, c.pitch = VIEWS[side]
        c.flat = 1. if flat else 0.
        if self.scene:
            w, h = max(self.width(), 1), max(self.height(), 1)
            mid, fw, fh = (np.zeros(2), 1., 1.) if aspect else self._free_part(w, h)
            c.made = None if aspect else (w, h, self._free)
            p = self._shown_points()
            c.target = (p.min(0)+p.max(0))/2
            q = p-c.target
            r, u, to = c.basis()
            th = math.tan(math.radians(c.FOV/2))
            x, y, z = q@r/(th*(aspect or w/h)), q@u/th, np.zeros(len(q)) if flat else q@to

            def seen(d):
                a, b = x/(d-z), y/(d-z)
                return a.min(), a.max(), b.min(), b.max()

            def fits(d):
                x0, x1, y0, y1 = seen(d)
                return max((x1-x0)/fw, (y1-y0)/fh) <= 2*self.FILL
            near, far = max(float(z.max()), 0.)+.05, max(float(z.max()), 0.)+10
            while not fits(far):
                far *= 2
            for _ in range(30):
                d = (near+far)/2
                near, far = (near, d) if fits(d) else (d, far)
            x0, x1, y0, y1 = seen(far)
            c.dist = c.whole = float(far)
            c.shift = mid-np.array([x0+x1, y0+y1])/2
        return c

    def _refit(self):
        """A chosen view that nobody moved by hand is framed again when the view's size or the shown parts changed."""
        if self.scene and self._fit_view and not self._anim and not self._drag:
            if self._stale or self._cam.made != (max(self.width(), 1), max(self.height(), 1), self._free):
                self._cam, self._stale = self._framed(self._fit_view, self._flat_side is not None), False

    def look(self, side="three", animate=True):
        """front, rear, left, right, top, below, inside or three (three-quarter view)."""
        self._flat_side = None
        self._fit_view = None if side == INSIDE else side
        self._std, self._fresh, self._stale = (self._std if side == INSIDE else side), True, False
        self._go(self._inside_view() if side == INSIDE else self._framed(side, False), animate)
        self.view_changed.emit(side)

    def _inside_view(self):
        """From between the front seats, a little to the front and down."""
        c = _Camera()
        if self.scene:
            lo, hi = self._box()
            z = float(np.mean([p[1][2] for p in self._wheel_args or ()] or [(lo[2]+hi[2])/2]))
            v = self.scene.pos[::7]
            roof = v[(np.abs(v[:, 0]) < .4) & (np.abs(v[:, 2]-z-.2) < .45), 1]
            top = float(np.percentile(roof, 99)) if len(roof) > 20 else hi[1]-.05
            c.yaw, c.pitch, c.dist, c.FOV, c.inside = 0., 14., .5, 78., True
            c.target = np.array([0., top-.24, z+.62])-c.basis()[2]*c.dist
            c.shift = self._free_part(max(self.width(), 1), max(self.height(), 1))[0]
        return c

    def focus_on(self, parts, side=None, animate=True):
        """Flies to some parts [(node, material, [triangle numbers] or None), ...] and looks at them from their own side."""
        s = self.scene
        t = s.numbers(parts) if s else ()
        if not len(t):
            return
        p = s.pos[s.tri[t[::max(1, len(t)//4000)]].reshape(-1)].astype(float)
        lo, hi = np.percentile(p, 1, 0), np.percentile(p, 99, 0)
        c = _Camera()
        mid, body = (lo+hi)/2, (s.lo+s.hi).astype(float)/2
        if side:
            c.yaw, c.pitch = VIEWS[side]
            c.pitch += 12 if abs(c.pitch) < 5 else 0
        else:
            d = (mid-body)/np.maximum((s.hi-s.lo).astype(float)/2, .1)
            if abs(d[0]) < .3 and abs(d[2]) > .3:                           # on the middle line: from the front or the back
                c.yaw, c.pitch = (180. if d[2] < 0 else 0.), 16.
            else:
                c.yaw, c.pitch = math.degrees(math.atan2(d[0]*1.4, d[2]*.8)), 14.
            if hi[1]-lo[1] < .3*max(hi[0]-lo[0], hi[2]-lo[2]) and d[1] > .2:
                c.pitch = 34.
        c.target = mid
        c.shift, fw, fh = self._free_part(max(self.width(), 1), max(self.height(), 1))
        r, u, _ = c.basis()
        q = p-mid
        th = math.tan(math.radians(c.FOV/2))
        need = max(float(np.abs(q@u).max())/(th*fh), float(np.abs(q@r).max())/(th*self._aspect()*fw))
        c.dist = min(max(need*1.45+.25, 1.1), self._framed("three", False).dist*1.05)
        self._flat_side = self._fit_view = None
        self._fresh = False
        self._go(c, animate)
        self.view_changed.emit("")

    def look_flat(self, side, animate=True):
        """Exactly along the axis of a livery side, without perspective."""
        if side not in SIDES:
            raise ValueError(f"unknown side {side}")
        self._flat_side = side
        self._fit_view = side
        self._fresh, self._stale = True, False
        self._go(self._framed(side, True), animate)

    def flat_side(self):
        return self._flat_side

    def _go(self, to, animate):
        if animate and self.isVisible():
            a = self._cam
            to.yaw = a.yaw+(to.yaw-a.yaw+180) % 360-180
            self._anim = (a.copy(), to, time.perf_counter(), .45)
            self._anim_timer.start()
        else:
            self._anim = None
            self._cam = to
            self.update()

    def _step(self):
        if not self._anim:
            self._anim_timer.stop()
            return
        a, b, t0, dur = self._anim
        k = min(1., (time.perf_counter()-t0)/dur)
        if k >= 1:
            self._cam, self._anim = b, None
            self._anim_timer.stop()
        elif a.inside or b.inside:                                          # into the car or out of it: no flight through the metal
            self._cam, self._anim = b, None
            self._anim_timer.stop()
        else:
            e = k*k*(3-2*k)
            c = self._cam
            c.target = a.target+(b.target-a.target)*e
            c.yaw, c.pitch = a.yaw+(b.yaw-a.yaw)*e, a.pitch+(b.pitch-a.pitch)*e
            c.dist = math.exp(math.log(a.dist)*(1-e)+math.log(b.dist)*e)
            c.flat = min(.97, a.flat+(b.flat-a.flat)*e)
            c.shift, c.whole = a.shift+(b.shift-a.shift)*e, b.whole
        self.update()

    def focus(self, point):
        c = self._cam.copy()
        if c.inside:
            return
        c.target = np.array(point, float)
        c.shift = self._free_part(max(self.width(), 1), max(self.height(), 1))[0]
        c.dist = max(.6, min(c.dist*.55, 3.2))
        self._fit_view, self._fresh = None, False
        self._go(c, True)

    # -- liveries --------------------------------------------------------
    def set_liveries(self, layers, car_folder=None):
        """The list of liveries.json (see DESIGN.md); pictures are looked up in car_folder. Cheap to call often."""
        if car_folder is not None:
            self._folder = Path(car_folder)
        self._layers = [dict(x) for x in layers]
        if self._active is not None and self._layer(self._active) is None:
            self._active = None
        self.update()

    def set_active_livery(self, id_=None):
        """Which livery has the frame with handles (in the flat view of its side)."""
        self._active = id_
        self.update()

    def _layer(self, id_):
        return next((x for x in self._layers if str(x.get("id")) == str(id_)), None)

    def _picture(self, x):
        """(name, RGBA array premultiplied, height/width) of a layer's picture; grey when lost."""
        path = self._folder/str(x.get("image") or "")
        try:
            st = path.stat()
            key = (str(path), st.st_mtime_ns, st.st_size)
        except OSError:
            key = (str(path), 0, 0)
        if key not in self._pic_cache:
            try:
                with Image.open(path) as im:
                    ratio = im.height/im.width
                    im = im.convert("RGBa")
                    k = min(1., 2048/max(im.size))
                    if k < 1:
                        im = im.resize([max(1, round(v*k)) for v in im.size], Image.Resampling.LANCZOS)
                    a = np.array(im)
            except Exception:
                a, ratio = np.full((64, 64, 4), (110, 110, 110, 255), "u1"), 1.
            for k in [k for k in self._pic_cache if k[0] == key[0]]:
                del self._pic_cache[k]
            self._pic_cache[key] = (a, ratio)
        return key, *self._pic_cache[key]

    @staticmethod
    def _mirror(x):
        """The same livery as it lies on the other side ("both")."""
        u, v = x["center"]
        return {**x, "side": {"left": "right", "right": "left"}[x["side"]], "center": [-u, v], "rotate": -float(x.get("rotate", 0))}

    def _on_side(self, x, side):
        if x["side"] == side:
            return x
        if x.get("both") and x["side"] in ("left", "right") and side in ("left", "right"):
            return self._mirror(x)
        return None

    @staticmethod
    def _axes(x):
        """Right and up direction of the turned picture in (u, v)."""
        t = math.radians(float(x.get("rotate", 0)))
        return np.array([math.cos(t), -math.sin(t)]), np.array([math.sin(t), math.cos(t)])

    def _slots(self, side_range):
        """Numbers for the shader and the pictures: (slots or None, key, arrays, sides used)."""
        found, pics, index, sides = [], [], {}, set()
        for x in self._layers:
            if x.get("side") not in SIDES or x.get("visible") is False:
                continue
            key, a, ratio = self._picture(x)
            if key not in index:
                index[key] = len(pics)
                pics.append(a)
            for y in [x]+([self._mirror(x)] if x.get("both") and x["side"] in ("left", "right") else []):
                if len(found) == MAX_SLOTS:
                    break
                U, V, N = SIDES[y["side"]]
                k = SIDE_NAMES.index(y["side"])
                sides.add(k)
                right, up = self._axes(y)
                w = max(float(y["width"]), .005)
                c = np.array(y["center"], float)
                a3, b3 = (U*right[0]+V*right[1])/w, -(U*up[0]+V*up[1])/(w*ratio)
                sa, sb = np.r_[a3, .5-right@c/w], np.r_[b3, .5+up@c/(w*ratio)]
                if y.get("flip"):
                    sa = -sa
                    sa[3] += 1
                color = y.get("color")
                rgb = _lin(self._areas.get(color, (.75, .75, .78))) if color else np.zeros(3)
                found.append((sa, sb, np.r_[N, 1/side_range[k]],
                              [index[key], k, on_mask(y), -a.shape[1] if color else a.shape[1]], np.r_[rgb, a.shape[0]]))
        if not found:
            return None, (), [], sides
        n = max(max(a.shape[:2]) for a in pics)
        s = {k: np.array([x[i] for x in found], "f4") for i, k in enumerate("abnpc")}
        s["p"][:, 3] /= n
        s["c"][:, 3] /= n
        return s, tuple(index), pics, sides

    # -- drawing ---------------------------------------------------------
    @staticmethod
    def _ortho(right, up, to, lo, hi):
        """Matrix that looks from 'to' at the box lo..hi. Also the depth range in metres."""
        c = np.array([[(lo, hi)[i & 1][0], (lo, hi)[i >> 1 & 1][1], (lo, hi)[i >> 2][2]] for i in range(8)])
        m = np.eye(4)
        for k, axis in enumerate((right, up, -np.asarray(to))):
            d = c@axis
            a, b = d.min()-.03, d.max()+.03
            m[k, :3], m[k, 3] = axis*2/(b-a), -(a+b)/(b-a)
        return m, b-a

    def _frame(self, w, h, ratio=1., overlay=True, cam=None):
        if cam is None:
            self._refit()
        s, cam = self.scene, cam or self._cam
        vp, eye, to = cam.matrices(w/h)
        f = {"size": (w, h), "vp": vp, "eye": eye, "toEye": to, "ortho": 1. if cam.flat >= 1 else 0., "ratio": ratio,
             "accent": self._accent, "selected": [], "wheels": self._wheels, "slots": None,
             "night": self._night, "fill": .7 if cam.inside else .5 if to[1] < -.25 else 0., "marks": overlay and (self._mark_col is not None or self._sel is not None and self._sel_on), "see": overlay and self._see, "engine": None, "clip": False}
        if not s:
            return f
        lo, hi = self._box()
        ground = float(lo[1])
        lo = np.minimum(lo, s.lo)
        f["ground"] = ground
        sun = np.array([-.22, 1., -.16])
        sun /= np.linalg.norm(sun)
        r = np.cross([0, 0, 1.], sun)
        r /= np.linalg.norm(r)
        f["sunD"] = sun
        f["beam"], f["ends"] = self._beam[:4], (float(s.lo[2])+.12, float(s.hi[2])-.08, float(s.hi[0]-s.lo[0])*.34, self._beam[4])
        if self._engine and not self._before and not self._alone:      # alone and empty = only the engine
            f["engine"], f["clip"] = self._engine_place(), overlay and self._engine["clip"] is not None
        far = [x["reach"] for k, x in self._lids.items() if self._lid_now[k] > 0 and len(x["reach"])]
        slo, shi = (np.minimum(lo, np.min([q.min(0) for q in far], 0)), np.maximum(hi, np.max([q.max(0) for q in far], 0))) if far else (lo, hi)
        side = np.array([.15, 0, .1])
        f["sunM"], _ = self._ortho(r, np.cross(sun, r), sun, slo-side, shi+side)
        mid = (lo+hi)/2
        half = (hi-lo)[[0, 2]]/2+1.1
        # from below: near = ground, far = .9 m above it
        m = np.eye(4)
        m[0], m[1] = [1/half[0], 0, 0, -mid[0]/half[0]], [0, 0, 1/half[1], -mid[2]/half[1]]
        m[2] = [0, 2/.9, 0, -1-2*(ground-.004)/.9]
        f["contactM"], f["half"], f["place"] = m, half, (mid[0], ground, mid[2], 0)
        f["above"] = eye[1] > ground+.01
        side_m = [self._ortho(*SIDES[k], s.lo.astype(float), s.hi.astype(float)) for k in SIDE_NAMES]
        f["sideM"], f["ranges"] = np.array([x[0] for x in side_m]), [x[1] for x in side_m]
        f["show"] = 2 | (8 if self._model_solid else 0)
        f["ghost_hidden"] = 1 if self._show_hidden else 0
        f["ghost_wheels"] = 8 if self._model_wheels and not self._model_solid else 0
        f["show_pick"] = f["show"] | f["ghost_hidden"]
        if overlay:
            f["selected"] = [(p.start, p.start+p.count) for p in (s.piece(*k) for k in self._selected)]
        f["wire"] = overlay and self._wire
        if self._steer and self._wheel_args:
            f["wheels"] = self._steered(f["wheels"])
        if self.playing:
            self.play_frame(f)
        elif self._lamp_draw:
            f["after"], f["glow"], f["ends"] = self._lamp_draw, .8, (*f["ends"][:3], -1.)
        return f

    def _sync(self, f=None, live=False):
        """Bring the graphics card up to date (context must be current). live: pictures may still come with the next frames."""
        s, r, d = self.scene, self._r, self._dirty
        if not s:
            if r.mesh:
                r.drop_car()
            r.set_engine(None)
            return
        if r.scene is not s:
            r.keep_only(list(self._scenes.values()))
        if not self._uploaded:
            t = time.perf_counter()
            r.set_car(s, s.pid)
            self._uploaded = True
            d |= {"state", "shadow", "sides", "extra", "pid"}
            self.upload_seconds = time.perf_counter()-t
        if "pid" in d:
            self._layout()
            r.mesh.set_layout(s.vertices(self._more), self._gtri)
            r.mesh.set_pid(self._rows())
            self._send_dents(r.mesh)
        r.dent = self._dent if self._crash is not None else 0.
        if "extra" in d or "pid" in d:
            r.set_extra(None if self._extra_tri is None else self._gtri[self._extra_tri])
        r.lids = self._lid_places()
        r.tint.set(self._tint)
        e = self._engine
        if (r.eng[2] if r.eng else None) is not (e["scene"] if e else None):
            r.set_engine(*((e["scene"], e["rows"]) if e else (None,)))
        if e:
            r.eng[4].set(e["clip"])
        if not live:
            r.send_some(1e9)
        r.set_rims(self._rims, s)
        if "state" in d:
            self._build_state()
            r.set_state(self._state)
            r.rim_base = self._rim_base
        elif "marks" in d:
            self._marks()
            r.set_state(self._state)
        if f is None:
            return
        if "shadow" in d:
            r.shadows(f)
        f["slots"], key, pics, sides = self._slots(f["ranges"]) if not self._before else (None, self._r.pics_key, [], set())
        if not self._before:
            r.set_pictures(key, pics)
        if "sides" in d:
            self._side_ready = set()
        need = sides-self._side_ready
        if need:
            find = need-self._panels_known
            read = {} if find else None
            r.side_maps(f, need, read)
            self._side_ready |= need
            for k in find:
                on = s.seen_panels(SIDE_NAMES[k], f["sideM"][k], read[k], 1/f["ranges"][k])
                self._panels &= ~np.uint32(1 << k)
                self._panels[s.tri[on].reshape(-1)] |= np.uint32(1 << k)
            self._panels_known |= need
            if find:
                r.mesh.set_pid(self._rows())
        d.clear()

    def initializeGL(self):
        self._r, self._uploaded, self._broken = None, False, None
        self._dirty = {"state", "shadow", "sides", "extra", "pid"}
        self._side_ready = set()
        try:
            self._r = _Renderer()
        except Exception as e:
            self._broken = "The 3D view needs a newer graphics driver."
            print("view3d:", e, file=sys.stderr)

    def resizeGL(self, w, h):
        self._refit()

    def paintGL(self):
        k = self.devicePixelRatio()
        w, h = max(1, round(self.width()*k)), max(1, round(self.height()*k))
        if self._r and not self._broken:
            try:
                f = self._frame(w, h, k)
                self._sync(f, live=True)
                self._r.draw(f, self.defaultFramebufferObject())
                if self._r.todo:                                            # a few pictures per frame: the window stays alive
                    self._r.send_some(.008)
                    QTimer.singleShot(1, self.update)
            except Exception as e:
                self._broken = "The 3D view stopped working. Load the car again."
                print("view3d:", repr(e), file=sys.stderr)
        if self._broken:
            g.glBindFramebuffer(g.GL_FRAMEBUFFER, self.defaultFramebufferObject())
            g.glClearColor(.09, .09, .1, 1)
            g.glClear(g.GL_COLOR_BUFFER_BIT)
            q = QPainter(self)
            q.setPen(QColor(210, 210, 215))
            q.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self._broken)
            q.end()
            return
        tool, edit = self._tool in ("brush", "box", "select") and self.scene, self._engine_edit and self._engine and self.scene
        over = self.scene and not self.playing and (self._over or self._handle_list)
        if self._editing() or tool or edit or over:
            q = QPainter(self)
            q.setRenderHint(QPainter.RenderHint.Antialiasing)
            if self._editing():
                self._draw_frame(q)
            if edit:
                self._draw_engine_frame(q)
            if over:
                self._draw_over(q)
            if tool:
                self._draw_tool(q)
            q.end()

    def _ready(self):
        """Make the context current, also when the widget was never shown. False = no 3D."""
        if self._r is None and not self._broken:
            self.grabFramebuffer()                                          # makes Qt set up the context
        if not self._r or self._broken or not self.context():
            return False
        self.makeCurrent()
        return True

    def grab_picture(self, w, h, side=None, overlay=False):
        """QImage of the current view (or of 'side'); works while hidden.
        overlay = with selection, marks, see_through and the red of mark_engine_clip; opened lids and the added engine are always in it."""
        if not self._ready():
            return QImage()
        try:
            fmt = QOpenGLFramebufferObjectFormat()
            fmt.setSamples(8)
            fmt.setAttachment(QOpenGLFramebufferObject.Attachment.Depth)
            box = QOpenGLFramebufferObject(QSize(w, h), fmt)
            shape = None if (w, h) == (self.width(), self.height()) else w/h
            cam = self._framed(side, False, shape) if side else self._cam
            if not side and self._fit_view and not self._anim:
                cam = self._framed(self._fit_view, self._flat_side is not None, shape)
            f = self._frame(w, h, 1., overlay, cam)
            marks = self._selected, self._hovered, self._extra_tri
            veil = None if overlay else self._veil
            dents, self._crash = self._crash, self._crash if overlay else None
            if veil is not None:                                            # a picture of the car is never one with parts hidden, or after a crash
                self.set_veiled(None)
            if dents is not self._crash:
                self._touch("state", "pid", "shadow", "sides")
            if not overlay:
                self._selected, self._hovered, self._extra_tri = [], None, None
                self._dirty |= {"marks", "extra"} | ({"shadow"} if self._see else set())
            self._sync(f)
            self._r.draw(f, box.handle())
            if not overlay:
                self._selected, self._hovered, self._extra_tri = marks
                self._dirty |= {"marks", "extra"} | ({"shadow"} if self._see else set())
            if veil is not None:
                self.set_veiled(veil)
            if dents is not self._crash:
                self._crash = dents
                self._touch("state", "pid", "shadow", "sides")
            image = box.toImage().convertToFormat(QImage.Format.Format_RGB888)
            box.release()
            del box
            return image
        finally:
            self.doneCurrent()

    # -- picking ---------------------------------------------------------
    def pick(self, x, y):
        """What is at widget place (x, y): {'node','material','point','triangle','shown'} or None. 'point' is on the closed car
        (what island() wants), 'shown' where it is in the picture: not the same on an opened lid."""
        self._on_engine = False
        if not self.scene or not self._ready():
            return None
        try:
            k = self.devicePixelRatio()
            w, h = max(1, round(self.width()*k)), max(1, round(self.height()*k))
            f = self._frame(w, h, k)
            self._sync(live=True)
            t = self._r.pick(f, x*k, h-1-y*k)
        except Exception as e:
            print("view3d:", repr(e), file=sys.stderr)
            return None
        finally:
            self.doneCurrent()
        self._on_engine = t == -1
        if t is None or t < 0:
            return None
        s = self.scene
        i = int(np.searchsorted(s.starts, t, "right"))-1
        a, b, c = s.pos[s.tri[t]].astype(float)
        o, d = self._cam.ray((x*k+.5)/w*2-1, 1-(y*k+.5)/h*2, w/h)
        o0, d0, m = o, d, None
        if self._tri_lid is not None and self._tri_lid[t]:                  # look at the closed car instead: same place on the part
            m = np.linalg.inv(self._lid_places()[self._tri_lid[t]])
            o, d = m[:3, :3]@o+m[:3, 3], m[:3, :3]@d
        n = np.cross(b-a, c-a)
        down = float(n@d)
        p = o+d*float(n@(a-o))/down if abs(down) > 1e-14 else (a+b+c)/3
        shown = p if m is None else o0+d0*float((p-o)@d)
        return {"node": s.pieces[i].node, "material": s.pieces[i].material, "triangle": t-s.pieces[i].start, "point": tuple(map(float, p)),
                "shown": tuple(map(float, shown))}

    def _set_hovered(self, key):
        if key != self._hovered:
            self._hovered = key
            self.piece_hovered.emit(*(key or ("", -1)))
            self._touch("marks")

    def _do_hover(self):
        if self._hover_at is None or self._drag or self._anim:
            return
        if self._tool == "select":
            if self._select in ("box", "lasso", "brush"):
                self._look_at()
            elif self._hover_names:
                hit = self.pick(*self._hover_at)
                if hit:
                    hit.update(tri=self.scene.piece(hit["node"], hit["material"]).start+hit["triangle"], at=self._hover_at)
                self.hovered_at.emit(hit)
            return
        if self._tool != "click":
            if self._tool:
                self._look_at()                                             # ready before the first stroke
            return
        if not (self._hover_on or self._hover_names) or self._editing():
            return
        hit = self.pick(*self._hover_at)
        if self._hover_on:
            self._set_hovered((hit["node"], hit["material"]) if hit else None)
        if self._hover_names:
            if hit:
                hit.update(tri=self.scene.piece(hit["node"], hit["material"]).start+hit["triangle"], at=self._hover_at)
            self.hovered_at.emit(hit)

    def set_hover_names(self, on):
        """hovered_at says what is under the mouse, also where nothing is highlighted."""
        self._hover_names = bool(on)

    # -- livery frame ----------------------------------------------------
    def _editing(self):
        """The active livery as it lies on the side of the flat view, or None."""
        x = self._layer(self._active) if self._active is not None else None
        return self._on_side(x, self._flat_side) if x and self._flat_side and self._cam.flat >= 1 else None

    def _scale(self):
        return self.height()/(2*self._cam.half())                           # dots per metre

    def _middle(self):
        """Widget place of the camera's target."""
        return self.width()/2*(1+self._cam.shift[0]), self.height()/2*(1-self._cam.shift[1])

    def _to_screen(self, uv):
        U, V, _ = SIDES[self._flat_side]
        k = self._scale()
        x, y = self._middle()
        return np.array([x+(uv[0]-U@self._cam.target)*k, y-(uv[1]-V@self._cam.target)*k])

    def _to_plane(self, x, y):
        U, V, _ = SIDES[self._flat_side]
        k = self._scale()
        mx, my = self._middle()
        return np.array([U@self._cam.target+(x-mx)/k, V@self._cam.target-(y-my)/k])

    def _corners(self, x):
        right, up = self._axes(x)
        w = float(x["width"])/2
        h = w*self._picture(x)[2]
        c = np.array(x["center"], float)
        return [c-right*w+up*h, c+right*w+up*h, c+right*w-up*h, c-right*w-up*h]

    def _handles(self, x):
        """Screen places: four corners and the turn handle."""
        q = [self._to_screen(p) for p in self._corners(x)]
        _, up = self._axes(x)
        top = (q[0]+q[1])/2
        return q, top, top+np.array([up[0], -up[1]])*30

    def _grip(self, mx, my):
        """What the mouse would grab: ('corner', i), ('turn', 0), ('move', 0) or None."""
        x = self._editing()
        if not x:
            return None
        q, _, turn = self._handles(x)
        m = np.array([mx, my])
        if np.linalg.norm(m-turn) < 12:
            return "turn", 0
        for i, p in enumerate(q):
            if np.linalg.norm(m-p) < 11:
                return "corner", i
        return ("move", 0) if self._inside(x, mx, my) else None

    def _inside(self, x, mx, my):
        d = self._to_plane(mx, my)-np.array(x["center"], float)
        right, up = self._axes(x)
        w = float(x["width"])/2
        return abs(d@right) <= w and abs(d@up) <= w*self._picture(x)[2]

    def _draw_frame(self, q):
        x = self._editing()
        if self._drag and self._drag.get("grip"):
            q.setPen(QPen(QColor(255, 196, 92), 1.4, Qt.PenStyle.DashLine))
            for k, line in self._guides:
                p = self._to_screen((line, 0) if k == 0 else (0, line))
                q.drawLine(*((QPointF(p[0], 0), QPointF(p[0], self.height())) if k == 0 else (QPointF(0, p[1]), QPointF(self.width(), p[1]))))
        c, top, turn = self._handles(x)
        q.setRenderHint(QPainter.RenderHint.Antialiasing)
        poly = QPolygonF([QPointF(*p) for p in c])
        accent = QColor.fromRgbF(*self._accent)
        for color, wide in ((QColor(0, 0, 0, 130), 4.), (accent, 2.)):
            q.setPen(QPen(color, wide))
            q.setBrush(Qt.BrushStyle.NoBrush)
            q.drawPolygon(poly)
            q.drawLine(QPointF(*top), QPointF(*turn))
        q.setPen(QPen(accent, 2.))
        q.setBrush(QBrush(QColor(255, 255, 255)))
        for p in c:
            q.drawRoundedRect(p[0]-5, p[1]-5, 10, 10, 2, 2)
        q.drawEllipse(QPointF(*turn), 7, 7)

    def set_snaps(self, lines, on=True):
        """Places where a dragged livery holds: {side: ([u, ...], [v, ...])}, metres."""
        self._snaps, self._snap_on = dict(lines), bool(on)

    def _snapped(self, x, free):
        """(center, guide lines) of a livery that is near a snap line with its middle or an edge."""
        c = np.array(x["center"], float)
        if free or not self._snap_on or x["side"] not in self._snaps:
            return [float(v) for v in c], []
        q, reach, out = np.array(self._corners(x)), 8/self._scale(), []
        for k in (0, 1):
            own = (c[k], q[:, k].min(), q[:, k].max())
            d = [(abs(line-o), line-o, line) for line in self._snaps[x["side"]][k] for o in own]
            if d and min(d)[0] < reach:
                _, by, line = min(d)
                c[k] += by
                q[:, k] += by
                out.append((k, line))
        return [float(v) for v in c], out

    def _livery_drag(self, mx, my, keys):
        kind, i, start, x0 = self._drag["grip"][0], self._drag["grip"][1], self._drag["plane"], self._drag["layer"]
        m = self._to_plane(mx, my)
        x = dict(x0)
        if kind == "move":
            d = m-start
            if keys & Qt.KeyboardModifier.ShiftModifier:
                d[np.argmin(np.abs(d))] = 0
            x["center"] = [float(v) for v in np.array(x0["center"], float)+d]
            x["center"], self._guides = self._snapped(x, bool(keys & Qt.KeyboardModifier.ControlModifier))
        elif kind == "turn":
            d = m-np.array(x0["center"], float)
            t = math.degrees(math.atan2(d[0], d[1]))
            step = 15. if keys & Qt.KeyboardModifier.ShiftModifier else 90.
            near = round(t/step)*step
            self._guides = []
            x["rotate"] = near if step == 15. or abs(t-near) < 2 else t
        else:
            c = self._corners(x0)
            fixed, diag = c[(i+2) % 4], c[i]-c[(i+2) % 4]
            k = max(float((m-fixed)@diag/(diag@diag)), .03/float(x0["width"]))
            x["width"] = float(x0["width"])*k
            x["center"] = [float(v) for v in fixed+diag*k/2]
        own = self._layer(self._active)
        if own["side"] != self._flat_side:
            x = self._mirror(x)
        rot = (float(x.get("rotate", 0))+180) % 360-180
        own.update(center=list(x["center"]), width=float(x["width"]), rotate=rot)
        self.update()
        self.livery_changed.emit(str(own["id"]), tuple(own["center"]), own["width"], rot)

    # -- mouse -----------------------------------------------------------
    # With brush and box: left = add, right or Alt = take away. The middle button turns the car (Shift + middle moves the picture).
    # A brush stroke that starts on the empty background moves the camera as always; a box may start there, boxes often begin beside the car.
    def mousePressEvent(self, e):
        if self.playing and self.play_input("press", e):
            return
        p = e.position()
        grip = self._grip(p.x(), p.y()) if e.button() == Qt.MouseButton.LeftButton else None
        self._anim, self._guides, self._fresh, self._stale = None, [], False, False
        if self._cam.flat < 1:
            self._cam.flat = 0.
        self.hovered_at.emit(None)
        self._drag = {"button": e.button(), "at": p, "last": p, "moved": False, "grip": grip}
        held = e.button() == Qt.MouseButton.LeftButton and not grip and self._handle_at(p.x(), p.y())
        if held:
            self._drag["handle"] = held
            return e.accept()
        if self._tool == "select" and self.scene and not grip:
            self._hover_at = (p.x(), p.y())
            self._select_press(e, p)
            return e.accept()
        if grip:
            self._drag |= {"plane": self._to_plane(p.x(), p.y()), "layer": dict(self._editing())}
        left, tool = e.button() == Qt.MouseButton.LeftButton, self._tool if self._tool in ("brush", "box") and self.scene and not grip else None
        eng = self._engine_grip(p.x(), p.y()) if left and not grip else None
        if eng:
            self._drag |= {"engine": eng, "scale": self._engine["scale"]}
        elif tool and e.button() == Qt.MouseButton.MiddleButton:
            self._drag["turn"] = not e.modifiers() & Qt.KeyboardModifier.ShiftModifier
        elif tool and (left or e.button() == Qt.MouseButton.RightButton):
            at = (p.x(), p.y())
            self._hover_at = at
            if tool == "box" or self._disc(at, at) is not None:
                self._drag |= {"pick": tool, "add": left and not e.modifiers() & Qt.KeyboardModifier.AltModifier,
                               "done": np.zeros(len(self.scene.tri), bool)}
                if tool == "brush":
                    self._stroke(at, at)
        e.accept()

    def mouseMoveEvent(self, e):
        if self.playing and self.play_input("move", e):
            return
        p, d = e.position(), self._drag
        if not d:
            self._hover_at = (p.x(), p.y())
            if self._handle_at(p.x(), p.y()):
                self.setCursor(Qt.CursorShape.SizeAllCursor)
                self._set_hovered(None)
                return
            if self._tool == "select" and not self._editing():
                self.setCursor(Qt.CursorShape.CrossCursor if self._select in ("box", "lasso", "brush") else Qt.CursorShape.PointingHandCursor)
                self._hover_timer.start()
                self.update()
                return
            eng = self._engine_grip(p.x(), p.y())
            if eng and not (self._editing() and self._grip(p.x(), p.y())):
                self.setCursor(Qt.CursorShape.SizeAllCursor if eng[0] == "move" else Qt.CursorShape.PointingHandCursor)
                self._set_hovered(None)
                self.update()
            elif self._tool in ("brush", "box") and not self._editing():
                self.setCursor(Qt.CursorShape.CrossCursor)
                self._hover_timer.start()                                   # when the mouse rests
                self.update()
            elif self._editing():
                grip = self._grip(p.x(), p.y())
                shape = {None: Qt.CursorShape.ArrowCursor, "move": Qt.CursorShape.SizeAllCursor, "turn": Qt.CursorShape.PointingHandCursor}
                self.setCursor(shape.get(grip and grip[0], Qt.CursorShape.SizeFDiagCursor if grip and grip[1] % 2 == 0 else Qt.CursorShape.SizeBDiagCursor))
            else:
                self.unsetCursor()
                if not self._hover_timer.isActive():
                    self._hover_timer.start()
            return
        if d.get("handle"):
            if d["moved"] or (p-d["at"]).manhattanLength() >= 4:
                last, d["last"], d["moved"] = d["last"], p, True
                self._handle_drag(p, last)
            return
        if d.get("area"):
            self._select_move(p)
            return
        if d.get("pick"):
            a, d["last"], self._hover_at = d["last"], p, (p.x(), p.y())
            d["moved"] = d["moved"] or (p-d["at"]).manhattanLength() >= 3
            if d["pick"] == "brush":
                self._stroke((a.x(), a.y()), self._hover_at)
            self.update()
            return
        if not d["moved"] and (p-d["at"]).manhattanLength() < 5:
            return
        d["moved"] = True
        dx, dy = p.x()-d["last"].x(), p.y()-d["last"].y()
        last, d["last"] = d["last"], p
        if d.get("engine"):
            if self._engine:
                self._engine_drag(p, last, e.modifiers())
            return
        if d["grip"]:
            self._livery_drag(p.x(), p.y(), e.modifiers())
            return
        c = self._cam
        if self._fit_view:
            self.view_changed.emit("")
        self._fit_view = None
        if c.inside:                                                        # looks around from the seat
            eye = c.target+c.basis()[2]*c.dist
            c.yaw = (c.yaw+dx*.2+180) % 360-180
            c.pitch = min(80., max(-60., c.pitch-dy*.2))
            c.target = eye-c.basis()[2]*c.dist
        elif d.get("turn", d["button"] == Qt.MouseButton.LeftButton) and not (self._flat_side and self._active is not None):
            if c.flat:
                c.flat, self._flat_side = 0., None
            c.yaw = (c.yaw-dx*.35+180) % 360-180
            c.pitch = min(90., max(-90. if c.pitch < -12 else -12., c.pitch+dy*.3))
        elif c.whole and c.dist >= .75*c.whole:                             # the whole car: slide the picture, turning stays around its middle
            c.shift = c.shift+(2*dx/self.width(), -2*dy/self.height())
        else:                                                               # close up: move along, turning is around what is looked at
            r, u, _ = c.basis()
            c.target = c.target+(-r*dx+u*dy)/self._scale()
        self.update()

    def mouseReleaseEvent(self, e):
        if self.playing and self.play_input("release", e):
            return
        d, self._drag = self._drag, None
        if d and d.get("handle"):
            (self.handle_released if d["moved"] else self.handle_clicked).emit(str(d["handle"][0]["id"]))
            return
        if d and d.get("area"):
            self._select_release(e.position(), d)
            return
        if d and d.get("choose") and not d["moved"]:
            self._choose(self.pick(e.position().x(), e.position().y()), d["how"])
            return
        if d and d.get("pick"):
            p = e.position()
            if d["pick"] == "box" and d["moved"]:
                d["last"] = p
                t = self._in_box((d["at"].x(), d["at"].y()), (p.x(), p.y()))
                if len(t):
                    self.tris_picked.emit(self.scene.parts(t), d["add"])
            self.update()
            self.tris_released.emit()
            return
        if d and d.get("engine"):
            if d["moved"]:
                self.engine_released.emit()
            return
        if not d or e.button() != d["button"]:
            return
        if d["grip"] and d["moved"]:
            self.livery_released.emit(str(self._active))
            return
        if d["moved"] or e.button() != Qt.MouseButton.LeftButton:
            return
        p = e.position()
        if self._flat_side and self._cam.flat >= 1 and self._layers:
            for x in reversed(self._layers):
                y = self._on_side(x, self._flat_side)
                if y and x.get("visible") is not False and self._inside(y, p.x(), p.y()):
                    self.livery_clicked.emit(str(x.get("id")))
                    return
        if self._tool != "click":
            return
        hit = self.pick(p.x(), p.y())
        if hit:
            self.piece_clicked.emit(hit["node"], hit["material"], hit["point"], e.modifiers())
        elif self._on_engine:
            self.engine_clicked.emit()
        else:
            self.empty_clicked.emit()

    def mouseDoubleClickEvent(self, e):
        if self.playing and self.play_input("double", e):
            return
        if self._tool in ("brush", "box", "select") or self._handle_at(e.position().x(), e.position().y()) or self._engine_grip(e.position().x(), e.position().y()):
            return self.mousePressEvent(e)                                  # quick strokes, not a double click
        if e.button() == Qt.MouseButton.LeftButton and not self._grip(e.position().x(), e.position().y()):
            hit = self.pick(e.position().x(), e.position().y())
            if hit:
                self.focus(hit["shown"])
            elif self.scene and not self._on_engine and not self._cam.inside:   # beside the car: the chosen view again
                self.look_flat(self._flat_side) if self._flat_side else self.look(self._std)
        e.accept()

    def wheelEvent(self, e):
        if self.playing and self.play_input("wheel", e):
            return
        n = e.angleDelta().y()/120
        if n and (self._tool == "brush" or self._tool == "select" and self._select == "brush") and not e.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.set_brush(min(max(self._brush*1.15**n, 6.), 120.))
            self.brush_changed.emit(round(self._brush))
        elif n and self._cam.inside:
            self._cam.FOV = min(95., max(25., self._cam.FOV*.93**n))
            self.update()
        elif n:
            c, self._anim, self._fit_view, self._fresh, self._stale = self._cam, None, None, False, False
            if 0 < c.flat < 1:
                c.flat = 0.
            old, p = c.dist, e.position()
            c.dist = min(max(30., old), max(.35, c.dist*.88**n))
            if c.flat >= 1:                                                 # keep the place under the mouse
                r, u, _ = c.basis()
                k = (old-c.dist)*math.tan(math.radians(c.FOV/2))/(self.height()/2)
                x, y = self._middle()
                c.target = c.target+(r*(p.x()-x)-u*(p.y()-y))*k
            else:                                                           # zoom around the middle of the free part
                mid = self._free_part(self.width(), self.height())[0]
                c.shift = mid+(c.shift-mid)*old/c.dist
            self.update()
        e.accept()

    def leaveEvent(self, e):
        self._hover_at = None
        self._set_hovered(None)
        self.hovered_at.emit(None)
        if self._tool in ("brush", "select"):
            self.update()


# ---------------------------------------------------------------- demo

def _car(folder, view, glb="vehicle.glb"):
    """Show a car folder the way the settings of its first build say. Returns the settings."""
    folder = Path(folder)
    view.load(folder/glb)
    try:
        st = json.loads((folder/"settings.json").read_text(encoding="utf-8"))
        cfg = json.loads((folder/"body.vehicle").read_text(encoding="utf-8")).get("config", {})
    except (OSError, ValueError):
        return {}
    names = set(st.get("exclude", ()))
    wheel = {n for n in names if n.startswith(("hub_", "wheel_", "suspension_"))}
    view.set_wheel_nodes(wheel)
    if glb == "vehicle.glb":
        for m in st.get("paint", ()):
            view.set_role(m, "paint")
        for m in st.get("dark", ()):
            view.set_role(m, "dark")
    for n in names-wheel:
        for k in view.pieces_of_node(n):
            view.set_role(k, "hidden")
    m = cfg.get("wheel_measurements", {})
    if len(m) == 4:
        pos = {k: v.get("center") or v["point"] for k, v in m.items()}
        out = cfg.get("axle_out", (0, 0))
        if isinstance(out, (int, float)):
            out = (out, out)
        view.set_wheels(pos, m["lf"]["radius"], m["lr"]["radius"], .29, out[0], out[1], 1.)
    f = folder/"liveries.json"
    if f.exists():
        view.set_liveries(json.loads(f.read_text(encoding="utf-8")), folder)
    return st


def _main(args):
    from PySide6.QtWidgets import QApplication, QCheckBox, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget
    if args[:1] == ["--shot"] and len(args) >= 3:
        app = QApplication([])
        view = CarView()
        view.resize(1280, 720)
        try:
            _car(args[1], view)
        except CarFileError as e:
            print(e)
            return 1
        side = args[3] if len(args) > 3 else "three"
        ok = view.grab_picture(1280, 720, side).save(args[2])
        print(f"read {view.scene.load_seconds:.2f} s, to the card {view.upload_seconds:.2f} s, {len(view.scene.tri)} triangles,",
              "saved" if ok else "NOT saved", args[2])
        return 0 if ok else 1
    if len(args) != 1 or args[0].startswith("-"):
        print(__doc__)
        return 2
    app = QApplication([])
    win = QWidget()
    win.setWindowTitle("Car view")
    win.resize(1200, 760)
    view, info, row = CarView(), QLabel("Click a part"), QHBoxLayout()
    for side in ("three", "front", "rear", "left", "right", "top"):
        b = QPushButton(side.capitalize())
        b.clicked.connect(lambda _=0, s=side: view.look(s))
        row.addWidget(b)
    for text, fn in (("Hidden parts", view.show_hidden), ("Model wheels", view.show_model_wheels)):
        c = QCheckBox(text)
        c.toggled.connect(fn)
        row.addWidget(c)
    row.addStretch()
    row.addWidget(info)
    col = QVBoxLayout(win)
    col.addLayout(row)
    col.addWidget(view, 1)

    def clicked(node, mat, point, _keys):
        view.set_selected([(node, mat)])
        info.setText(f"{node} / {view.scene.material(mat).name}")
    view.piece_clicked.connect(clicked)
    view.empty_clicked.connect(lambda: view.set_selected())
    try:
        _car(args[0], view)
    except CarFileError as e:
        print(e)
        return 1
    win.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(_main(sys.argv[1:]))
