"""materialspage.py: the page Materials. Color and finish of every color area of a car, shown on the car as it was last built;
saved in launcher.json as "materials" (ready-made cars: handcar.json) and built in by materialsdata.py."""
import json
from pathlib import Path

from PySide6.QtWidgets import QComboBox, QHBoxLayout, QMenu, QPushButton, QVBoxLayout, QWidget

import areas
import colors
import materialsdata
import partcolordata
import view3d
import zones
from toolpages import ToolPage
from ui import button, label

AS_IS = "As it is"
# (zone, group, name)
AREAS = ([("logo_f", "Front logo", "Main"), ("edge_f", "Front logo", "Outline"), ("white_f", "Front logo", "Color 3"), ("alt2_f", "Front logo", "Color 4"),
          ("logo_r", "Rear logo", "Main"), ("edge_r", "Rear logo", "Outline"), ("white_r", "Rear logo", "Color 3"), ("alt2_r", "Rear logo", "Color 4"),
          ("hawk", "Trackhawk logo", "Main"), ("edge_hawk", "Trackhawk logo", "Outline"),
          ("livery_main", "Liveries", "Color 1"), ("livery_edge", "Liveries", "Outline"), ("livery_alt1", "Liveries", "Color 2"), ("livery_alt2", "Liveries", "Color 3"), ("livery_alt3", "Liveries", "Color 4")]
         + [(f"grille{n}", "Grille", f"Part {n}") for n in range(1, 8)] + [(f"fill{n}", "Behind the grille", f"Part {n}") for n in range(1, 8)]
         + [("mesh", "Bumper and exhaust", "Bumper mesh"), ("pipe", "Bumper and exhaust", "Exhaust tips"), ("rim", "Wheels", "Rims")])
# how the preview shows a finish: (metal, roughness, clear coat)
LOOK = dict(Solid=(0., .3, 1.), Metallic=(.45, .3, 1.), Matte=(0., .85, 0.), Chrome=(1., .05, 0.), **{materialsdata.BRUSHED: (.85, .5, 0.)})


def finish_words(name, finish):
    """a finish as a person reads it: the color's usual paint by what it is; the game's only Matte paint is black"""
    return materialsdata.color(name)["standard"] if finish == "Standard" else {"Matte": "Matte Black", materialsdata.BRUSHED: "Brushed"}.get(finish, finish)


class Preview(view3d.CarView):
    """the car as it was built, with the chosen colors and finishes on its color areas"""

    def __init__(self):
        super().__init__()
        self.finish = {}                        # zone -> (metal, rough, coat)
        self.want = None
        self.loaded.connect(lambda *_: self.dress())

    def _role_row(self, p, role, scene=None):
        out = super()._role_row(p, role, scene)
        look = self.finish.get(role[5:]) if role.startswith("area:") else None
        if look:
            out[4:7] = look
        return out

    def dress(self):
        """want = (colors {zone: (r, g, b)}, finishes, hidden zones, hidden material names)"""
        if not self.scene or not self.want:
            return
        rgb, self.finish, off, names = self.want
        for i, m in enumerate(self.scene.materials):
            if "inner side" in m.name or m.name in names:
                self.set_role(i, "hidden")
            elif m.name.startswith("carpaint zone "):
                z = m.name.split()[2]
                self.set_role(i, "hidden" if z in off else "area:"+z)
        for z, c in rgb.items():
            self.set_area_color(z, c)
        self._touch("state", "shadow", "sides")


class Materials(ToolPage):
    ID = "materials"; TITLE = "Materials"; ORDER = 35
    HINT = "Color and finish of every part that has a color of its own."
    WORDS = ("finish", "gloss", "matte", "metallic", "chrome", "brushed", "paint", "material", "outline", "logo")

    def __init__(self, win):
        super().__init__(win)
        self.big = None                         # the preview, made when it is first needed
        self.shown = None                       # the file it shows
        self.quiet = False
        self.rows = {}
        v = QVBoxLayout(self); v.setContentsMargins(0, 0, 0, 0); v.setSpacing(6)
        self.why = label("", "dim"); v.addWidget(self.why)
        self.paint = button("Body paint to look at…", self.body_paint, tip_="Only for looking: the body color is bought in the mod shop."); v.addWidget(self.paint)
        self.list = QWidget(); self.list.setObjectName("inner"); v.addWidget(self.list)
        self.box = QVBoxLayout(self.list); self.box.setContentsMargins(0, 0, 0, 0); self.box.setSpacing(5)
        self.all_b = button("Everything as it is", self.clear_all); v.addWidget(self.all_b)
        v.addWidget(label("Each color is where the car starts; in the mod shop it can still be changed. Brushed metal is part of the car itself: it stays with whatever color is bought.", "small"))
        v.addWidget(label("The game gives no finish for seats, dashboard and trim (their colors are in the mod shop), it has no carbon paint for these areas, and brake calipers are the game's own.", "small"))
        v.addStretch()

    # ---------- the car ----------
    def usable(self):
        return bool(getattr(self.win, "car", None) and self.win.doc)

    def built(self):
        """the body of the car as it was last built, or None"""
        car = self.win.car
        for f in ([car/"handbuild/body.glb"] if self.win.doc.get("hand") else [])+[car/"body.glb"]:
            if f.is_file():
                return f
        return None

    def areas_of_car(self):
        have = set()
        f = self.built()
        if f:
            have |= zones.names(f)
        layers = getattr(self.win, "liveries", []) or []
        for l in layers:
            have |= {areas.LIVERY[n] for n in (l.get("curated") or {}).get("used", [])}
        try:
            have |= set(areas.own_colors(self.win.car, layers))
        except (OSError, ValueError):
            pass
        for folder in ([f.parent] if f else [])+[self.win.car]:          # own rims are not part of the body file
            try:
                if self.win.doc.get("own_rims", True) and json.loads((folder/"settings.json").read_text(encoding="utf-8")).get("rim_item"):
                    have.add("rim")
                    break
            except (OSError, ValueError):
                pass
        return have | set(((self.win.doc.get("materials") or {}).get("areas")) or {})

    def built_colors(self):
        """{zone: rrggbb} of the paints the car was built with"""
        f = self.built()
        try:
            s = json.loads((f.parent/"settings.json").read_text(encoding="utf-8")) if f else {}
            rgb = dict(l.split()[:2] for l in (Path(__file__).parent/"gamepaints.txt").read_text(encoding="utf-8").splitlines() if len(l.split()) > 1)
        except (OSError, ValueError):
            return {}
        return {z: rgb[k] for z, k in s.get("area_kinds", {}).items() if k in rgb}

    def choice(self, z):
        v = ((self.win.doc.get("materials") or {}).get("areas") or {}).get(z)
        return v if isinstance(v, dict) else None

    # ---------- the page ----------
    def show_car(self):
        ok = self.usable()
        self.list.setVisible(ok); self.paint.setVisible(ok); self.all_b.setVisible(ok)
        while self.box.count():
            w = self.box.takeAt(0).widget()
            if w:
                w.hide(); w.deleteLater()
        self.rows = {}
        if not ok:
            self.why.setText("Choose a car first." if not getattr(self.win, "car", None) else "The materials of this car cannot be changed yet."); self.why.show()
            return
        have = self.areas_of_car()
        self.why.setVisible(not self.built())
        self.why.setText("Build the car once: then it is shown here, with all its color areas (logos, grille, bumper mesh, exhaust).")
        grilles = [z for z, _, _ in AREAS if z.startswith("grille") and z in have]
        group = None
        for z, g, n in AREAS:
            if z not in have:
                continue
            if g != group:
                group = g
                self.box.addWidget(label(g, "h2"))
            if z.startswith("grille") and len(grilles) == 1:
                n = "Main"
            line = QWidget(); line.setObjectName("inner"); h = QHBoxLayout(line); h.setContentsMargins(0, 0, 0, 0); h.setSpacing(6)
            name = label(n, "", False); name.setFixedWidth(84); h.addWidget(name)
            b = QPushButton(); b.setMenu(self.menu(z)); h.addWidget(b, 1)
            f = QComboBox(); f.setFixedWidth(128); f.activated.connect(lambda _, z=z: self.set_finish(z)); h.addWidget(f)
            self.box.addWidget(line); self.rows[z] = b, f
        if not self.rows:
            self.box.addWidget(label("This car has no color areas yet.", "dim"))
        self.fill()
        self.dress()

    def menu(self, z):
        m = QMenu(self)
        m.addAction(AS_IS, lambda: self.set_color(z, None))
        if z in materialsdata.OUTLINES:
            m.addAction(materialsdata.NO_COLOR, lambda: self.set_color(z, materialsdata.NO_COLOR))
        for c in materialsdata.table()["colors"]:
            m.addAction(colors.dot("#"+c["rgb"], 14), c["name"], lambda n=c["name"]: self.set_color(z, n))
        return m

    def fill(self):
        self.quiet = True
        built = self.built_colors()
        for z, (b, f) in self.rows.items():
            v = self.choice(z)
            name = v.get("color") if v else None
            f.clear()
            if name == materialsdata.NO_COLOR:
                b.setText(name); b.setIcon(colors.dot("#00000000", 14))
            elif name and materialsdata.color(name):
                b.setText(name); b.setIcon(colors.dot("#"+materialsdata.shade(name, v.get("finish")), 14))
                for x in materialsdata.finishes_of(name, z):
                    f.addItem(finish_words(name, x), x)
                f.setCurrentIndex(max(0, f.findData(v.get("finish") or "Standard")))
            else:
                b.setText(AS_IS); b.setIcon(colors.dot("#"+built[z], 14) if z in built else colors.dot("#00000000", 14))
            f.setEnabled(f.count() > 1)
            f.setToolTip("" if f.count() > 1 else "Choose a color first." if not name else "This color has no other finish.")
        self.all_b.setEnabled(bool(((self.win.doc.get("materials") or {}).get("areas"))))
        self.quiet = False

    # ---------- changes ----------
    def store(self, z, value, key):
        all_ = dict(((self.win.doc.get("materials") or {}).get("areas")) or {})
        if value:
            all_[z] = value
        else:
            all_.pop(z, None)
        if all_:
            self.win.doc["materials"] = dict(areas=all_)
        else:
            self.win.doc.pop("materials", None)
        self.win.touched(key)
        self.fill()
        self.dress()

    def set_color(self, z, name):
        if not name:
            return self.store(z, None, "materials-"+z)
        old = self.choice(z) or {}
        finish = old.get("finish") if old.get("finish") in materialsdata.finishes_of(name, z) else "Standard"
        if name == materialsdata.NO_COLOR:
            self.win.hint("No color: the outline is off when the car is new. It can be bought back in the mod shop.")
        self.store(z, dict(color=name, finish=finish), "materials-"+z)

    def set_finish(self, z):
        v = self.choice(z)
        if v and not self.quiet:
            self.store(z, dict(v, finish=self.rows[z][1].currentData()), "materials-"+z)

    def clear_all(self):
        if self.win.doc.pop("materials", None) is not None:
            self.win.touched("materials-all")
            self.fill(); self.dress()

    def body_paint(self):
        c = colors.ask(self, "Body paint to look at")
        if c:
            if self.big:
                self.big.set_paint_color(c.redF(), c.greenF(), c.blueF())
            if hasattr(self.win, "paint_view"):
                self.win.paint_view(c.name())

    # ---------- the preview ----------
    def stage(self):
        if not self.usable() or not self.built():
            return None
        if self.big is None:
            self.big = Preview()
            self.big.loaded.connect(lambda *_: self.win.wheels(self.big))
        self.load()
        return self.big

    def load(self):
        f = self.built()
        key = (str(f), f.stat().st_mtime_ns)
        if self.shown != key:
            self.shown = key
            self.big.load_async(f, False)
        self.dress()

    def dress(self):
        if not self.big or not self.usable() or not self.built():
            return
        built = self.built_colors()
        rgb, finish, off = {}, {}, set()
        for z, *_ in AREAS:
            v = self.choice(z) or {}
            name = v.get("color")
            if name == materialsdata.NO_COLOR:
                off.add(z)
            elif name and materialsdata.color(name):
                rgb[z] = colors.unit(materialsdata.shade(name, v.get("finish")))
                kind = v.get("finish") or "Standard"
                finish[z] = LOOK.get(materialsdata.color(name)["standard"] if kind == "Standard" else kind)
            elif z in built:
                rgb[z] = colors.unit(built[z])
        hidden = set()
        try:                                    # one livery and one logo are on at a time, as in the game
            seen = set()
            for p in json.loads((self.built().parent/"pieces.json").read_text(encoding="utf-8")):
                if p["kind"] in seen:
                    hidden |= set(p["materials"])
                seen.add(p["kind"])
        except (OSError, ValueError, KeyError):
            pass
        for z in partcolordata.zones_of(self.win.doc):      # part colors: their start color, and of their surfaces only the start one (the others lie in the same place)
            zone = partcolordata.name_of(z)
            rgb[zone] = colors.unit(materialsdata.shade(z["color"], z["finish"]))
            hidden |= {partcolordata.material_name(z, s) for s in partcolordata.surfaces_of(z) if s not in partcolordata.shown(z["surface"])}
        self.big.want = rgb, finish, off, hidden
        self.big.dress()
        self.win.wheels(self.big)

    def enter(self):
        self.show_car()
