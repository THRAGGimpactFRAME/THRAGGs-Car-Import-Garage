"""patch_package.py <package folder> <new package folder>: the dent cage of a finished package (bound_cells.py), without a build. RCB_BOUND_CELLS=snap takes the other way, see there.
The folder is the one with package.json (Builds/<car>/native, or an installed car). Only <model>.zft and its sum in package.json change; the new folder must not
exist yet. Everything is read back. RCB=<project> names the project, RCB_FORGE=vehicle-forge-rims the other builder"""
import hashlib, os, shutil, sys, tempfile; from pathlib import Path
HERE = Path(__file__).resolve().parent; ROOT = Path(os.environ.get("RCB") or Path(__file__).resolve().parents[2]); F = ROOT/"src"/os.environ.get("RCB_FORGE", "vehicle-forge")
sys.dont_write_bytecode = True; sys.path[:0] = [str(HERE), *(str(F/x) for x in ("compiler", "studio", "research", ""))]
import json, numpy as np
import bound_cells
from reference_fragment import ReferenceFragment


def patch(source, target):
    source, target = Path(source), Path(target); text = (source/"package.json").read_bytes(); files = json.loads(text.decode("utf-8-sig"))["files"]
    if target.exists(): raise ValueError(f"{target} is there already")
    sums = {n: hashlib.sha256((source/n).read_bytes()).hexdigest() for n in files}; bad = [n for n in files if sums[n] != files[n]]
    if bad: raise ValueError("The package is damaged already, wrong sum: "+", ".join(bad))
    main = [n for n in files if n.endswith(".zft") and not n.endswith(("_hi.zft", "_mid.zft"))]
    if len(main) != 1: raise ValueError(f"Expected one base file, found {main}")
    name = main[0]; f = ReferenceFragment(source/name); start = bytes(f.v); graphics = bytes(f.p); raw = (source/name).read_bytes(); line = bound_cells.last_step(f)
    if bound_cells.Shapes(f).r is None: raise ValueError("No dent cage in this file")
    data = raw[:16]+bytes(f.v)+raw[16+len(f.v):]; new = hashlib.sha256(data).hexdigest(); target.parent.mkdir(parents=True, exist_ok=True); work = Path(tempfile.mkdtemp(prefix=".new-", dir=target.parent))
    try:
        for x in source.iterdir():
            if x.name in (name, "package.json"): continue
            (shutil.copytree if x.is_dir() else shutil.copy2)(x, work/x.name)
        (work/name).write_bytes(data)
        if text.count(sums[name].encode()) != 1: raise ValueError("The sum of the base file is not in package.json exactly once")
        (work/"package.json").write_bytes(text.replace(sums[name].encode(), new.encode()))
        for n, want in json.loads((work/"package.json").read_text(encoding="utf-8-sig"))["files"].items():      # read back
            if hashlib.sha256((work/n).read_bytes()).hexdigest() != want: raise ValueError(f"{n}: wrong sum after writing")
        g = ReferenceFragment(work/name); left = bound_cells.faults(g, .01 if bound_cells.way() == "snap" else .005)
        if left and bound_cells.way(): raise ValueError("; ".join(left))
        if len(data) != len(raw) or bytes(g.p) != graphics or data[:16] != raw[:16]: raise ValueError("The drawn part or the size changed")
        s = bound_cells.Shapes(g); r = s.r; ok = np.zeros(len(start), bool); ok[r+2] = True; ok[r+0x138:r+0x140] = True          # what may differ: the records, the points of door and window shapes
        for q in (g.ptr(r+0xA0), g.ptr(r+0xB0)): ok[q:q+8*s.total] = True
        for n, _, k, a, _, _ in s.rows:
            if not n.startswith(bound_cells.MEASURED): continue
            c = g.ptr(a+0xF8) if any(g.v[a+0xF8:a+0x100]) else None
            for field in (a+0xB0, a+0x78, *((c+8, c+0x18) if c else ())):
                if any(g.v[field:field+8]): q = g.ptr(field); ok[q:q+6*k] = True
        other = np.flatnonzero((np.frombuffer(start, "u1") != np.frombuffer(bytes(g.v), "u1")) & ~ok)
        if len(other): raise ValueError(f"{len(other)} other bytes changed, first at {other[0]:#x}")
        work.rename(target)
    except BaseException: shutil.rmtree(work, ignore_errors=True); raise
    return f"{name}: {line}; sum {new[:12]}"


if __name__ == "__main__":
    if len(sys.argv) != 3: sys.exit(__doc__)
    print(patch(*sys.argv[1:]))
