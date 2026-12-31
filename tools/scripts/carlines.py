"""carlines.py [<car>...]: renews the "look", "inside", "pane", "piece" and "rim" lines (and in the "body" line the bits for "Rim Color", "Front Bumper Grille Color", "Exhaust Color") of the hand-made cars in plugin/modded_bodies.txt (all cars that have a settings.json and a "body" line).
They come from the newest package (tools/logs/c-<car>.log)."""
import json,sys
from pathlib import Path
P=Path(__file__).resolve().parents[2]; sys.path[1:1]=[str(P/"tools/scripts"),str(P/__import__("os").environ.get("RCB_LAUNCHER","launcher"))]
import steps,matroles,pieces,zones
RIM=sum(1<<zones.NAMES.index(x) for x in ("rim","mesh","pipe"))
F=P/"plugin/modded_bodies.txt"; rows=F.read_text(encoding="utf-8").splitlines(); there={r.split("|")[1] for r in rows if r.startswith("body|")}; there|={b for a,b in steps.WINGS.items() if a in there}; n=0
for s in sorted((P/"cars").glob("*/settings.json")):
    car=s.parent; doc=json.loads(s.read_text(encoding="utf-8"))
    if not doc.get("model") or sys.argv[1:] and car.name not in sys.argv[1:]: continue
    h=steps.model_hash(doc["model"])
    if h not in there or car.name.startswith("zz-"): continue             # zz-: test copies of another car, same model number
    new=[]; log=P/f"tools/logs/c-{car.name}.log"
    pack=steps.package_of(car) if (car/"launcher.json").exists() else next((l[8:].strip() for l in reversed(log.read_text(encoding="utf-8",errors="replace").splitlines()) if l.startswith("PACKAGE")),None) if log.is_file() else None
    if pack and Path(pack).is_dir():
        new+=matroles.lines(pack,car/"body.glb"); ps=steps.load(car/"pieces.json",[])
        if ps: new+=pieces.plugin_lines(h,pieces.numbers(Path(pack).parent,ps))
        new+=steps.rim_lines(car,doc["model"],pack); rows=[r for r in rows if not r.startswith(f"rim|{h}|")]      # a car that has the game's rims again loses its line
        try:
            import curated                                  # curated liveries and outlines that can be switched off (launcher with that page)
            more=[x for x in curated.lines(car,{},h,pack) if x.split("|")[0] in ("curated","area")]
            rows=[r for r in rows if r.split("|")[:2] not in (["curated",h],["area",h])]; new+=more
        except ImportError: pass
        for i,r in enumerate(rows):
            if r.startswith(f"body|{h}|"): c=r.split("|"); c[4]=f"{int(c[4],16)&~RIM|(zones.bits(car/'body.glb')&RIM):x}"; rows[i]="|".join(c)
    kinds={x.split("|")[0] for x in new if x}; rows=[r for r in rows if not (r.split("|")[0] in kinds and r.split("|")[1]==h)]+[x for x in new if x]; n+=1; print(car.name,h,sorted(kinds))
F.write_text("\n".join(rows)+"\n",encoding="utf-8",newline="\n"); print(n,"cars")
