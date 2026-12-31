"""undamaged.py [car folder or .zft ..]: how far a car's collision shapes are from their undamaged copy, in cm (must be 0.0), also the shrunk points; without a name: the Phoenix itself"""
import struct, sys; from pathlib import Path
R = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(R/"src/vehicle-forge/compiler"))
import numpy as np
from reference_fragment import ReferenceFragment
import moving_parts as M
def gaps(p):
    f = ReferenceFragment(Path(p)); v = f.v; c, count, pointers, _ = M.composite(f); out = []; inside = []
    for i in range(count):
        a = f.ptr(pointers+8*i)
        if v[a+0x10] != 4 or not struct.unpack_from("<Q", v, a+0xF8)[0]: continue
        s, m = (np.array(struct.unpack_from("<3f", v, a+o)) for o in (0x90, 0xA0)); n = struct.unpack_from("<I", v, a+0xD0)[0]; read = lambda at, k: np.frombuffer(bytes(v[at:at+6*k]), "<i2").reshape(-1, 3)*s+m
        P, small, _, _, boxes = M.undamaged(f, a, s, m); own = read(f.ptr(a+0xB0), n); g = np.linalg.norm(P[:n]-own, axis=1).max()
        g2 = np.linalg.norm(small[:n]-read(f.ptr(a+0x78), n), axis=1).max() if small is not None and struct.unpack_from("<Q", v, a+0x78)[0] else 0
        lo, hi = own.min(0)-.003, own.max(0)+.003; stray = int(((P[n:] < lo)|(P[n:] > hi)).any(1).sum()); wide = max((np.abs(np.r_[np.array(struct.unpack_from("<3f", v, b))-P[k].min(0), np.array(struct.unpack_from("<3f", v, b+0x10))-P[k].max(0)]).max() for b, k in boxes), default=0)
        out.append((round(g*100, 2), round(g2*100, 2), stray, len(P)-n, len(boxes), round(wide*1000, 1)))
    return out
if __name__ == "__main__":
    for a in sys.argv[1:] or [str(next((R/"appdata/Local/VehicleForge/References").glob("*/phoenix.zft")))]:
        r = gaps(a); print(Path(a).name, len(r), "shapes | worst gap", max(x[0] for x in r), "cm | shrunk", max(x[1] for x in r), "cm | inside points outside:", sum(x[2] for x in r), "of", sum(x[3] for x in r), "| boxes", sum(x[4] for x in r), "off by at most", max(x[5] for x in r), "mm")
