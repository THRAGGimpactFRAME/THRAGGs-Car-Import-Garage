"""gta5gloss.py: how glossy a part is in its GTA 5 file. The file keeps that in the green channel of the part's shine picture (specsampler): rubber and leather 10 to 45, satin plastic 50 to 110,
gloss black, chrome and piano plastic 200 to 255. Without it every plain part was equally matte (.65) and gloss black looked grey in the sun.
New cars: gta5_convert.py calls roughness(). Cars converted before 28 Dec 2026: gta5gloss.py <car folder> <download folder> reads the car file again and writes gloss.json, bodyonly.py applies it."""
import io, json, re, struct, sys; from pathlib import Path
MATTE, GLOSS = .65, .28
KIND = re.compile(r"^vehicle_(mesh|detail|badges|shuts|track)")      # the seats and fabrics of the interior shaders, tires, glass, lamps and paint have their own rules
SOFT = re.compile(r"leather|alcan|suede|carpet|fabric|cloth|rubber|seat|stitch|belt|mat(t|te)?\b|gummi|headliner", re.I)      # stays matte, whatever shine picture a hurried author gave it
MARK = "gloss"      # in asset.extras of a vehicle.glb that already has it
OF_THE_GAME = {"vehicle_generic_smallspecmap": 251}      # pictures of the old game itself are not in the car file; this one is known from cars that carry a copy
def roughness(material, name="", image=None):
    """material: name as gta5_convert.py gives it; name, image: its shine picture (None: not in the file) -> roughness, or None = as before"""
    import numpy as np
    if not KIND.match(material) or SOFT.search(material): return None
    g = OF_THE_GAME.get(name.lower()) if image is None else float(np.asarray(image.convert("RGB"))[..., 1].mean())
    if g is None or g <= 60: return None
    return round(MATTE-(MATTE-GLOSS)*(g-60)/195, 3)

def main(car, download):
    R = Path(__file__).resolve().parents[2]; F = R/"src/vehicle-forge"; sys.path[:0] = [str(p) for p in (F, F/"studio", F/"compiler", F/"research", R/"tools/scripts")]
    import tempfile, gta5_convert; from gta5_archive import discover
    def names(p): b = Path(p).read_bytes(); n, = struct.unpack_from("<I", b, 12); return json.loads(b[20:20+n])["materials"]
    model = json.loads((car/"import.vehicle").read_text("utf-8-sig"))["model"].lower(); files = discover(next((x for x in (download/"unpacked", download/"x") if x.is_dir() and any(x.rglob("*.rpf"))), download))
    key = next(k for k, _ in gta5_convert.models(files) if Path(k).stem.removesuffix("_hi").lower() == model.removesuffix("_hi"))
    with tempfile.TemporaryDirectory(dir=car) as tmp: gta5_convert.convert(files, key, Path(tmp)/"vehicle.glb", None); new = names(Path(tmp)/"vehicle.glb")
    old = names(car/"vehicle.glb"); same = len(new) <= len(old) and all(a.get("name") == b.get("name") for a, b in zip(new, old))
    out = {str(i): m["pbrMetallicRoughness"]["roughnessFactor"] for i, m in enumerate(new) if KIND.match(m.get("name", "")) and m["pbrMetallicRoughness"].get("roughnessFactor", MATTE) != MATTE} if same else {}
    (car/"gloss.json").write_text(json.dumps(dict(names=[m.get("name", "") for m in new] if same else [], roughness=out)), "utf-8"); print(car.name, "same list" if same else "ANOTHER LIST: nothing changed", len(out), "glossy materials of", len(new))
if __name__ == "__main__": main(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
