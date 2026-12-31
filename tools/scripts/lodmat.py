"""lodmat.py <car> : triangles per material in each detail level.  LODDEV=<folder> takes the compiler files from there"""
import sys; sys.path[0].endswith("scripts") and sys.path.append(sys.path.pop(0))   # own folder last: a script here may be named like one of Python's own
import numpy as np, lodtry, lodcar as K, time
rows = {}; t = time.time()
for i, l in enumerate(("orig", "hi", "mid", "mid2", "far")):
    P, N, F, M, names = K.load(sys.argv[1], l); print(l, len(F), len(P), f"{time.time()-t:.0f} s", flush=True); t = time.time()
    for m, c in zip(*np.unique(M, return_counts=True)): rows.setdefault(names[m], [0]*5)[i] += int(c)
for n, c in sorted(rows.items(), key=lambda x: -x[1][1])[:16]: print(f"{n[-40:]:42}", *[f"{x:7}" for x in c])
