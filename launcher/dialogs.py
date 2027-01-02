"""dialogs.py: the small windows of the launcher: which GTA 6 car, names for a new car, sharing a car and adding a shared one, and the last look before a build."""
import re
from pathlib import Path
from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPixmap
from PySide6.QtWidgets import QApplication, QComboBox, QDialog, QFormLayout, QFrame, QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QPlainTextEdit, QStyle, QStyledItemDelegate, QVBoxLayout
import gamecars, removecar
from ui import APP, Note, button, label, row, what_next


class _Two(QStyledItemDelegate):
    """the name on the left, the kind on the right"""
    def sizeHint(self, o, i): return QSize(100, 34)
    def paint(self, q, o, i):
        q.save(); q.setRenderHint(q.RenderHint.Antialiasing); r = QRectF(o.rect).adjusted(1, 1, -1, -1); on = bool(o.state & QStyle.State_Selected); q.setPen(Qt.NoPen); q.setBrush(QColor("#4a4c4b" if on else "#363838" if o.state & QStyle.State_MouseOver else "#00000000")); q.drawRect(r); c = i.data(Qt.UserRole); small = QFont(o.font); small.setPixelSize(12); side = i.data(Qt.UserRole+1); w = QFontMetrics(small).horizontalAdvance(side)
        q.setFont(small); q.setPen(QColor("#b6b8b4")); q.drawText(r.adjusted(0, 0, -10, 0), Qt.AlignRight | Qt.AlignVCenter, side); q.setFont(o.font); q.setPen(QColor("#f2f2ee")); q.drawText(r.adjusted(10, 0, -w-20, 0), Qt.AlignLeft | Qt.AlignVCenter, QFontMetrics(o.font).elidedText(c["name"], Qt.ElideRight, int(r.width()-w-30))); q.restore()


class PickCar(QDialog):
    """the game's cars that can take a model, in the lists of gamecars.py. count = {hash: models it has already}"""
    def __init__(self, parent, now=None, count=None, but=None):
        super().__init__(parent); self.setWindowTitle("Choose the GTA 6 car"); self.resize(520, 660); self.count = count or {}; self.but = but; self.value = None; v = QVBoxLayout(self); v.setContentsMargins(16, 14, 16, 14); v.setSpacing(9)
        v.addWidget(label("Your car becomes a variant of this one: you find it in the mod shop of that car, under \"Variants\". A car of the same kind and size looks best.", "dim")); self.find = QLineEdit(placeholderText="Search, for example Buffalo"); self.find.setClearButtonEnabled(True); self.kind = QComboBox(); self.kind.setMaxVisibleItems(20); [self.kind.addItem("All kinds" if k == "all" else n, k) for k, n in gamecars.lists() if k not in ("work", "bike")]; h = row(self.find, self.kind); h.setStretch(0, 1); v.addLayout(h)
        self.list = QListWidget(); self.list.setObjectName("box"); self.list.setItemDelegate(_Two(self.list)); v.addWidget(self.list, 1); self.none = label("No car has this name. Try fewer letters, or \"All kinds\".", "warn"); v.addWidget(self.none); self.yes = button("Choose this car", self.take, "main"); self.yes.setDefault(True); v.addLayout(row(None, button("Cancel", self.reject), self.yes))
        self.find.textChanged.connect(self.fill); self.kind.currentIndexChanged.connect(self.fill); self.list.itemDoubleClicked.connect(self.take); self.find.installEventFilter(self); self.fill()
        for i in range(self.list.count()):
            if now and self.list.item(i).data(Qt.UserRole)["hash"] == now["hash"]: self.list.setCurrentRow(i); self.list.scrollToItem(self.list.item(i), QListWidget.PositionAtCenter)
        self.find.setFocus()
    def eventFilter(self, w, e):
        if e.type() == e.Type.KeyPress and e.key() in (Qt.Key_Up, Qt.Key_Down): self.list.setCurrentRow(min(max(self.list.currentRow()+(1 if e.key() == Qt.Key_Down else -1), 0), self.list.count()-1)); return True     # arrows choose while one types
        return False
    def fill(self):
        self.list.clear(); t, k = self.find.text(), self.kind.currentData(); there = {c["hash"] for c in gamecars.within(k, self.count)}
        for c in gamecars.found(t):
            if c["hash"] in there and not c["no"] and c["hash"] != self.but: n = self.count.get(c["hash"]); i = QListWidgetItem(f"{c['name']}   ·   {c['kind_name']}"); i.setData(Qt.UserRole, c); i.setData(Qt.UserRole+1, c["kind_name"]+(f"  ·  {n} variant{'s' if n > 1 else ''}" if n else "")); self.list.addItem(i)
        n = self.list.count(); self.none.setVisible(not n); self.yes.setEnabled(bool(n)); self.list.setCurrentRow(0) if n else None
    def take(self, *_):
        i = self.list.currentItem()
        if i: self.value = gamecars.host(i.data(Qt.UserRole)); self.accept()


BRANDS = "Abarth Acura Alfa-Romeo Alpine Aston-Martin Audi Bentley BMW Bugatti Buick Cadillac Chevrolet Chrysler Citroen Cupra Dacia Dodge Ferrari Fiat Ford Genesis GMC Honda Hummer Hyundai Infiniti Jaguar Jeep Kia Koenigsegg Lamborghini Lancia Land-Rover Lexus Lincoln Lotus Lucid Maserati Mazda McLaren Mercedes-Benz Mini Mitsubishi Nissan Opel Pagani Peugeot Pontiac Porsche Ram Renault Rivian Rolls-Royce Saab Seat Skoda Smart Subaru Suzuki Tesla Toyota Volkswagen Volvo".split()
MODELS = {b: w.split() for b, w in {"Audi": "rs3 rs4 rs5 rs6 rs7 rsq8 r8", "BMW": "m2 m3 m4 m5 m8 m240i m340i", "Chevrolet": "corvette camaro", "Dodge": "challenger charger durango", "Ford": "mustang raptor", "Jeep": "trackhawk wrangler", "Lamborghini": "urus huracan aventador", "Mercedes-Benz": "amg c63 c63s e63 e63s g63 gt63 gt63s", "Nissan": "gtr skyline", "Porsche": "cayenne panamera taycan", "Rolls-Royce": "cullinan", "Toyota": "supra", "Volkswagen": "golf jetta"}.items()}      # names that only one brand has
JUNK = set("gta5 gta gtav fivem mod mods addon add on ons replace civ unlocked v final release car cars pack tuning tunable template free download lod lods hq vehicles vehicle dlc stream x64 x64e fix fixed update updated version".split())
def guess(file):
    """(brand, name, year) out of the name of a car file: only a start, one can change it"""
    s = re.sub(r"[\[(][^\])]*[\])]", " ", Path(file).stem); s = re.sub(r"(?i)[ _-]+v?\d+(\.\d+)+\w*", " ", s); s = re.sub(r"(?i)\b([a-z]{2,3}\d)-v\b", r"\1V", s); words = [w for w in re.split(r"[^A-Za-z0-9]+", s) if w]
    while len(words) > 1 and re.fullmatch(r"\d{5,}", words[0]): words.pop(0)          # the number of the page it was loaded from
    low = [w.lower() for w in words]; brand = ""; year = next((w for w in low if re.fullmatch(r"(19[5-9]\d|20[0-3]\d)", w)), ""); names = BRANDS+["VW", "Mercedes", "Chevy"]; right = lambda b: {"VW": "Volkswagen", "Mercedes": "Mercedes-Benz", "Chevy": "Chevrolet"}.get(b, b.replace("-", " ") if b not in ("Mercedes-Benz", "Rolls-Royce") else b)
    for b in names:
        k = b.lower().split("-")
        for i in range(len(low)-len(k)+1):
            if low[i:i+len(k)] == k: brand = right(b); words[i:i+len(k)] = []; low[i:i+len(k)] = []; break
        if brand: break
    if not brand and low:                                                          # written in one word: audirs6
        b = next((b for b in names if len(b) > 2 and low[0].startswith(b.lower()) and re.search(r"\d", low[0][len(b):])), None)
        if b: brand = right(b); words[0] = words[0][len(b):]; low[0] = words[0].lower()
    if not brand and low[:2] == ["range", "rover"]: brand = "Land Rover"
    brand = brand or next((b for b, m in MODELS.items() if any(l in m for l in low)), ""); keep = []
    for w, l in zip(words, low):
        if re.fullmatch(r"v\d+|\d{5,}", l) or l == "by": break
        if l in JUNK or l == year: continue
        keep.append(w.upper() if re.search(r"\d", w) or len(w) < 4 else w[:1].upper()+w[1:])
    return brand, " ".join(keep)[:40], year


class AddCar(QDialog):
    """names for a new car, after its file was read"""
    def __init__(self, parent, models, start="", file="", host="", have=(), count=None):
        """have = the cars that are there, "brand name" in small letters. count: given when no GTA 6 car is chosen yet, then it can be done here"""
        super().__init__(parent); self.host = None; self.have = set(have); self.count = count; self.setWindowTitle("New car"); self.setMinimumWidth(440); v = QVBoxLayout(self); v.setContentsMargins(18, 16, 18, 16); v.setSpacing(12); v.addWidget(label("The file can be used. What should the car be called in the game?"+(f" It goes into the Variants list of the {host}." if host else ""), "dim")); f = QFormLayout(); f.setSpacing(10); v.addLayout(f); self.model = QComboBox(); brand, name, year = guess(file) if file else ("", "", "")
        for n, size in models: self.model.addItem(f"{n}  ({size/1e6:.1f} MB)", n)
        self.model.setToolTip("This file has several cars. The biggest one is usually the right one."); self.maker, self.name, self.year = QLineEdit(brand, placeholderText="BMW"), QLineEdit(start or name, placeholderText="M4 Competition"), QLineEdit(year, placeholderText="2022"); self.year.setMaxLength(4)
        if len(models) > 1: f.addRow("Car in the file", self.model)
        f.addRow("Brand", self.maker); f.addRow("Name", self.name); f.addRow("Year", self.year); self.twice = label("You already have a car with this name. Change it to tell them apart.", "warn"); v.addWidget(self.twice)
        if count is not None: self.pick_button = button("Choose (or later)", self.pick, tip_="Your car shows up in the mod shop of this car, under \"Variants\"."); f.addRow("GTA 6 car", self.pick_button)
        [e.textChanged.connect(self.same) for e in (self.maker, self.name)]; self.same(); self.yes = button("Add the car", self.ok, "main"); self.yes.setDefault(True); v.addLayout(row(None, button("Cancel", self.reject), self.yes)); self.name.textChanged.connect(lambda t: self.yes.setEnabled(bool(t.strip()))); self.yes.setEnabled(bool(self.name.text().strip())); self.name.setFocus()
    def same(self, *_): self.twice.setVisible(f"{self.maker.text().strip()} {self.name.text().strip()}".strip().lower() in self.have)
    def pick(self):
        w = PickCar(self, self.host, self.count)
        if w.exec() and w.value: self.host = w.value; self.pick_button.setText(gamecars.name_of(w.value))
    def ok(self):
        if self.name.text().strip(): self.accept()
    def value(self):
        y = "".join(c for c in self.year.text() if c.isdigit())[:4]
        return self.model.currentData(), self.name.text().strip()[:40], self.maker.text().strip()[:24], y if len(y) == 4 else ""


def _plain(text, name=""):
    """words of a stranger: shown as they are, never as markup"""
    w = label("", name); w.setTextFormat(Qt.PlainText); w.setText(text); return w


class ShareCar(QDialog):
    """before a car goes into a file for others: who made the model, under which license, and whether to go on"""
    def __init__(self, parent, name, about):
        super().__init__(parent); self.setWindowTitle("Share this car"); self.setMinimumWidth(460); v = QVBoxLayout(self); v.setContentsMargins(18, 16, 18, 16); v.setSpacing(12)
        v.addWidget(_plain(f"The {name} goes into one file, with all your choices. Whoever gets it adds it with \"Add a car file\".")); v.addWidget(_plain(about["sentence"], "warn"))
        if about.get("extra"): v.addWidget(_plain(about["extra"], "dim"))
        f = QFormLayout(); f.setSpacing(10); v.addLayout(f); self.author, self.license = QLineEdit(about.get("author") or "", placeholderText="Unknown"), QLineEdit(about.get("license") or "", placeholderText="Unknown"); self.author.setMaxLength(120); self.license.setMaxLength(200); f.addRow("Made by", self.author); f.addRow("License", self.license)
        v.addWidget(label("Fill in what you know from the page you got the car from. Leave a field empty if you don't know it.", "dim")); self.yes = button("Save the file…", self.accept, "main"); self.yes.setDefault(True); v.addLayout(row(None, button("Cancel", self.reject), self.yes))
    def value(self): return self.author.text().strip(), self.license.text().strip()


class SharedCar(QDialog):
    """a car file that somebody shared: what it is, before it is added"""
    def __init__(self, parent, info, host="", have=()):
        super().__init__(parent); self.have = set(have); self.maker = info.get("maker") or ""; self.setWindowTitle("A shared car"); self.setMinimumWidth(440); v = QVBoxLayout(self); v.setContentsMargins(18, 16, 18, 16); v.setSpacing(10)
        v.addWidget(label("Add this car?", "h1")); p = QPixmap(); self.picture = label("")
        if info.get("picture") and p.loadFromData(info["picture"]): self.picture.setPixmap(p.scaled(404, 228, Qt.KeepAspectRatio, Qt.SmoothTransformation)); self.picture.setAlignment(Qt.AlignCenter); v.addWidget(self.picture)
        v.addWidget(_plain(" ".join(x for x in (self.maker, info.get("name"), info.get("year")) if x), "h2"))
        for t in (f"Made by {info['author']}." if info.get("author") else "Who made this model is unknown.", f"License: {info['license']}." if info.get("license") else "Its license is unknown.", f"Size: {info.get('size', 0)/1e6:.0f} MB."): v.addWidget(_plain(t, "dim"))
        if host: v.addWidget(_plain(f"It goes into the Variants list of the {host}."))
        f = QFormLayout(); f.setSpacing(10); v.addLayout(f); name = first = info.get("name") or ""; k = 2
        while name and f"{self.maker} {name}".strip().lower() in self.have: name = f"{first[:36]} {k}"; k += 1
        self.name = QLineEdit(name); self.name.setMaxLength(40); f.addRow("Name", self.name); self.number = label("You already have a car with this name, so this one gets a number. You can give it another name.", "dim"); self.number.setVisible(name != first); v.addWidget(self.number); self.twice = label("You already have a car with this name. Change it to tell them apart.", "warn"); v.addWidget(self.twice)
        self.yes = button("Add the car", self.ok, "main"); self.yes.setDefault(True); v.addLayout(row(None, button("Cancel", self.reject), self.yes)); self.name.textChanged.connect(self.same); self.same(self.name.text()); self.yes.setFocus()
    def same(self, t): self.twice.setVisible(f"{self.maker} {t.strip()}".strip().lower() in self.have); self.yes.setEnabled(bool(t.strip()))
    def ok(self):
        if self.name.text().strip(): self.accept()
    def value(self): return self.name.text().strip()[:40]


class Trouble(QDialog):
    """something did not work: what, what to do now, and the technical text only for those who want it"""
    def __init__(self, parent, text, more="", safe=""):
        super().__init__(parent); self.setWindowTitle("This did not work"); self.setMinimumWidth(460); self.setMaximumWidth(620); v = QVBoxLayout(self); v.setContentsMargins(18, 16, 18, 16); v.setSpacing(10); v.addWidget(label(text, "h2")); n = what_next(text)
        if n and n not in text: v.addWidget(label(n))
        if safe: v.addWidget(label(safe, "dim"))
        self.more = QPlainTextEdit(more); self.more.setReadOnly(True); self.more.setFixedHeight(180); self.more.hide(); v.addWidget(self.more); self.show_button = button("Show details", self.details, "flat"); self.copy = button("Copy details", lambda: QApplication.clipboard().setText(f"{text}\n\n{more}"), "flat"); self.tell = False; self.report = button("Report this…", self.tell_it, "flat", "Writes a bug report with these details. You see it before anything is sent."); [b.setVisible(bool(more)) for b in (self.show_button, self.copy, self.report)]; self.yes = button("Close", self.accept, "main"); self.yes.setDefault(True); v.addLayout(row(self.show_button, self.copy, self.report, None, self.yes)); self.yes.setFocus()
    def tell_it(self): self.tell = True; self.accept()
    def details(self): on = not self.more.isVisibleTo(self); self.more.setVisible(on); self.show_button.setText("Hide details" if on else "Show details"); self.adjustSize()


class BeforeBuild(QDialog):
    """what checks.py found; .page = where the user wants to go instead"""
    def __init__(self, parent, found):
        super().__init__(parent); self.setWindowTitle("Before building"); self.setMinimumWidth(460); self.page = None; stop = any(x[0] for x in found); v = QVBoxLayout(self); v.setContentsMargins(18, 16, 18, 16); v.setSpacing(10); v.addWidget(label("This has to be done first:" if stop else "Please have a look at this. You can also build the car as it is.", "h2"))
        for hard, text, name, page in sorted(found, key=lambda x: not x[0]): v.addWidget(Note(text, name, (lambda p=page: self.go(p)) if page is not None else None))
        self.yes = button("Build anyway", self.accept, "main"); self.yes.setVisible(not stop); v.addLayout(row(None, button("Close" if stop else "Cancel", self.reject), self.yes))
    def go(self, page): self.page = page; self.reject()


class _Found(QStyledItemDelegate):
    """one line of the search: what, and where it is"""
    def sizeHint(self, o, i): return QSize(100, 44)
    def paint(self, q, o, i):
        q.save(); q.setRenderHint(q.RenderHint.Antialiasing); r = QRectF(o.rect).adjusted(2, 1, -2, -1); on = bool(o.state & QStyle.State_Selected); q.setPen(Qt.NoPen); q.setBrush(QColor("#4a4c4b" if on else "#363838" if o.state & QStyle.State_MouseOver else "#00000000")); q.drawRect(r)
        title, under = i.data(Qt.UserRole); small = QFont(o.font); small.setPixelSize(12); q.setFont(o.font); q.setPen(QColor("#f2f2ee")); q.drawText(r.adjusted(11, 4, -11, -r.height()/2+1), Qt.AlignLeft | Qt.AlignVCenter, QFontMetrics(o.font).elidedText(title, Qt.ElideRight, int(r.width()-22))); q.setFont(small); q.setPen(QColor("#b6b8b4")); q.drawText(r.adjusted(11, r.height()/2-1, -11, -4), Qt.AlignLeft | Qt.AlignVCenter, QFontMetrics(small).elidedText(under, Qt.ElideRight, int(r.width()-22))); q.restore()


class Finder(QFrame):
    """Ctrl+K: finds pages, settings on pages and cars. A panel over the window, not a window of its own.
    entries: (title, small line, more words, kind, what to do); kind 0 page, 1 setting, 2 car, 3 command"""
    def __init__(self, parent):
        super().__init__(parent); self.setObjectName("finder"); v = QVBoxLayout(self); v.setContentsMargins(10, 10, 10, 10); v.setSpacing(8); self.find = QLineEdit(placeholderText="Find a page, a setting or a car"); self.find.setClearButtonEnabled(True); v.addWidget(self.find); self.list = QListWidget(); self.list.setItemDelegate(_Found(self.list)); self.list.setMouseTracking(True); self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff); self.list.setVerticalScrollMode(QListWidget.ScrollPerPixel); self.list.setFocusPolicy(Qt.NoFocus); v.addWidget(self.list, 1); self.none = label("Nothing has this name. Try fewer letters.", "dim"); v.addWidget(self.none); self.entries = []; self.hide()
        self.find.textChanged.connect(self.fill); self.find.installEventFilter(self); self.list.itemClicked.connect(lambda *_: self.go()); QApplication.instance().focusChanged.connect(self.focus_moved)
    def open(self, entries):
        self.entries = entries; self.find.clear(); self.fill(); self.show(); self.place(); self.raise_(); self.find.setFocus()
    def place(self):
        if not self.parentWidget(): return
        r = self.parentWidget().rect(); w = min(540, r.width()-40); h = min(520, r.height()-90); self.setGeometry((r.width()-w)//2, 56, w, h)
    def found(self, text):
        """the entries that have every word, the best first"""
        words = text.lower().split(); out = []
        for k, (title, under, more, kind, do) in enumerate(self.entries):
            t = title.lower(); all_ = f"{t} {under.lower()} {more.lower()}"
            if not words:
                if kind in (0, 3): out.append((kind, k, title, under, do))
                continue
            if all(w in all_ for w in words):
                rank = 0 if t.startswith(text.lower().strip()) else 1 if all(w in t for w in words) else 2 if t.startswith(words[0]) else 3
                out.append((rank*10+kind, k, title, under, do))
        seen, keep = set(), []
        for x in sorted(out, key=lambda x: x[:2]):
            if (x[2].lower(), x[3]) not in seen: seen.add((x[2].lower(), x[3])); keep.append(x)
        return keep[:60]
    def fill(self, *_):
        self.list.clear(); self.now = self.found(self.find.text())
        for _, _, title, under, _ in self.now: i = QListWidgetItem(title); i.setData(Qt.UserRole, (title, under)); self.list.addItem(i)
        self.list.setVisible(bool(self.now)); self.none.setVisible(not self.now); self.list.setCurrentRow(0) if self.now else None
    def go(self):
        k = self.list.currentRow()
        if 0 <= k < len(self.now): do = self.now[k][4]; self.hide(); do()
    def eventFilter(self, w, e):
        if e.type() == e.Type.ShortcutOverride and e.key() in (Qt.Key_Escape, Qt.Key_Return, Qt.Key_Enter): e.accept(); return True
        if e.type() == e.Type.KeyPress:
            if e.key() in (Qt.Key_Up, Qt.Key_Down): self.list.setCurrentRow(min(max(self.list.currentRow()+(1 if e.key() == Qt.Key_Down else -1), 0), self.list.count()-1)); return True
            if e.key() in (Qt.Key_Return, Qt.Key_Enter): self.go(); return True
            if e.key() == Qt.Key_Escape: self.hide(); return True
        return False
    def focus_moved(self, _, now):
        """a click somewhere else closes it"""
        try:
            if self.isVisible() and now is not None and now is not self and not self.isAncestorOf(now): self.hide()
        except RuntimeError: pass


class RemovedCars(QDialog):
    """the cars that were removed: bring one back, or clear it now. .value = the entry to bring back"""
    def __init__(self, parent):
        super().__init__(parent); self.setWindowTitle("Removed cars"); self.resize(520, 460); self.value = None; v = QVBoxLayout(self); v.setContentsMargins(16, 14, 16, 14); v.setSpacing(9)
        v.addWidget(label(f"A removed car stays here for {removecar.KEEP_DAYS} days. After that the launcher clears it.", "dim")); self.list = QListWidget(); self.list.setObjectName("box"); v.addWidget(self.list, 1); self.none = label("No removed car.", "dim"); v.addWidget(self.none)
        self.gone = button("Remove for good now", self.purge, "danger"); self.back = button("Bring it back", self.take, "main"); v.addLayout(row(self.gone, None, button("Close", self.reject), self.back)); self.list.itemDoubleClicked.connect(lambda *_: self.take()); self.fill()
    def fill(self):
        self.list.clear(); self.rows = removecar.removed()
        for x in self.rows:
            n = x["days_left"]; w = x["when"]; i = QListWidgetItem(f"{x['name']}\nRemoved on {w.day} {w:%B}, {w:%H:%M} · cleared in {n} day{'' if n == 1 else 's'}"); self.list.addItem(i)
        n = len(self.rows); self.list.setVisible(bool(n)); self.none.setVisible(not n); [b.setEnabled(bool(n)) for b in (self.gone, self.back)]; self.list.setCurrentRow(0) if n else None
    def chosen(self):
        k = self.list.currentRow(); return self.rows[k] if 0 <= k < len(self.rows) else None
    def take(self):
        x = self.chosen()
        if x: self.value = x["folder"]; self.accept()
    def ask(self, text):
        w = QMessageBox(QMessageBox.NoIcon, APP, text, QMessageBox.Yes | QMessageBox.No, self); w.button(QMessageBox.Yes).setText("Remove for good"); w.button(QMessageBox.No).setText("Keep it"); w.setDefaultButton(QMessageBox.No); w.setEscapeButton(QMessageBox.No); return w.exec() == QMessageBox.Yes
    def purge(self):
        x = self.chosen()
        if not x or not self.ask(f"Remove the {x['name']} for good? Its files are deleted now and can't be brought back."): return
        try: removecar.purge(x["folder"])
        except Exception: pass          # a file of it is open somewhere: it stays in the list
        self.fill()
