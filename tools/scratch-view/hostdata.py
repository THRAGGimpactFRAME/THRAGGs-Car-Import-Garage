"""hostdata.py: writes launcher/gamecars.json, the list of the game's cars for the launcher (rules: launcher/gamecars.py).
Class, kind of vehicle, model year, rating (0 to 5) and mod shops come from the game's own vehicle list (packs.rpf, read only, with the reader that builds our cars: metadata_control.py).
The names come from the VISE catalogue of the game's texts (src/vise/docs/re-deep/scarlett-1.0.2.1-assets.json); where it leaves the maker out, the game's list names it.
Run it again only after a game update: tools/venv/Scripts/python.exe -B tools/scratch-view/hostdata.py"""
import json, re, struct, sys, zlib
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]; sys.path[:0] = [str(ROOT/"src/vehicle-forge/research"), str(ROOT/"launcher"), str(ROOT/"tools/scripts")]
from metadata_control import ENTRY, MODEL, PLAIN, STORED, hash32, system, u
from steps import model_hash, places
GAME = places.game()/"packs.rpf"
CLASS = {hash32("VC_"+c): c for c in "COMPACT SEDAN SUV COUPE MUSCLE SPORT_CLASSIC SPORT SUPER MOTORCYCLE OFF_ROAD INDUSTRIAL UTILITY VAN CYCLE BOAT HELICOPTER PLANE SERVICE EMERGENCY MILITARY COMMERCIAL RAIL BUGGY CART PICKUP".split()}
KIND = {hash32("VEHICLE_TYPE_"+c): c for c in "CAR PLANE QUADBIKE HELI BIKE BICYCLE BOAT TRAIN".split()}
OLD = {0x139b2589, 0x6de9287d, 0x97d12f8f}      # the game's "manufacturerEra" of the '32, of the '50s to '70s, and of the '73 to '98 cars; the other two are cars of this century (07 Buffalo, 19 Buffalo)
MAKER = {"dominatorbuggy": ("vapid", "'67 Vapid Dominator Buggy"), "transgressor": ("sirius", "'67 Sirius Transgressor"), "bfinjection4": ("bf", "'73 BF Injection"), "willard": ("willard", "Willard Transient")}      # {model: (maker in the game's list, full name)}

with GAME.open("rb") as f: f.seek(ENTRY); b = zlib.decompress(f.read(STORED))
assert len(b) == PLAIN and b[16:21] == b"0DRPz", "another game version: the places in packs.rpf have to be found again"
schema, table = system(u("Q", b, 40)), system(u("Q", b, 56)); blocks = [struct.unpack_from("<IIQ", b, table+16*i) for i in range(u("H", b, 76))]
(rows, size), = [(system(p), s) for h, s, p in blocks if h == MODEL]; desc, = [schema+32*i for i in range(u("H", b, 72)) if u("I", b, schema+32*i) == MODEL]
stride, members = u("I", b, desc+24), system(u("Q", b, desc+16)); at = dict(struct.unpack_from("<II", b, members+16*i) for i in range(u("H", b, desc+30)))
place = lambda n: at[hash32(n)]
enums = {u("I", b, r): {u("I", b, system(u("Q", b, r+8))+16*i): u("I", b, system(u("Q", b, r+8))+16*i+8) for i in range(u("H", b, r+16))} for s in [system(u("Q", b, 48))] for r in range(s, s+24*u("H", b, 74), 24)}
def text(at_):
    ref = u("Q", b, at_); _, _, p = blocks[(ref & 4095)-1]; o = system(p)+(ref >> 20); return b[o:b.index(0, o)].decode("ascii")
names = {}
def walk(x):
    if isinstance(x, dict) and "model" in x: names[x["model"].lower()] = x
    elif isinstance(x, (dict, list)): [walk(y) for y in (x.values() if isinstance(x, dict) else x)]
walk(json.loads((ROOT/"src/vise/docs/re-deep/scarlett-1.0.2.1-assets.json").read_text(encoding="utf-8"))["vehicles"])

out = []
for i in range(size//stride):
    r = rows+i*stride; m = text(r+place("modelName")).lower(); kind = KIND.get(enums[0x4858d8d5].get(u("I", b, r+place("type"))), "")
    era = u("I", b, r+place("manufacturerEra"))
    if kind not in ("CAR", "BIKE", "QUADBIKE") or not era or not u("I", b, r+place("vehicleMakeName")): continue         # boats, aircraft, trains; and trailers, machines and wrecks, which have no model year or no maker in the game's list
    n = names[m]["display_name"]; h = model_hash(m); assert int(names[m]["mm3_lo64"], 16) == int(h, 16), m
    if m in MAKER: assert u("I", b, r+place("vehicleMakeName")) == hash32(MAKER[m][0]), m; n = MAKER[m][1]
    out.append(dict(model=m, name=n, hash=h, cls=CLASS.get(enums[0x320e22c4][u("I", b, r+place("vehicleClass"))], "?"), kind=kind, posh=u("I", b, r+place("swankness")), old=era in OLD, shop=bool(u("Q", b, r+place("modShopAvailability")))))
out.sort(key=lambda c: c["model"])
if __name__ == "__main__":
    (ROOT/"launcher/gamecars.json").write_text("[\n"+",\n".join(json.dumps(c, ensure_ascii=False) for c in out)+"\n]\n", encoding="utf-8"); print(len(out), "vehicles written")
