#!/bin/bash
# travel.sh <x> <y>: takes the car I sit in to this place in frozen moves of 140 m, 60 m above the ground, then onto the closest road. PLUG = plugin folder.
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; S=tools/scripts/say.sh
for i in $(seq 1 ${MAXHOPS:-9}); do b=$(WAIT=1 bash $S "probe probe.dll where" | grep "^at " | tail -1); g=$(python - "$b" "$1" "$2" <<'P'
import sys; p=[float(v) for v in sys.argv[1].split()[1:4]]; t=[float(sys.argv[2]),float(sys.argv[3]),60]; d=[t[i]-p[i] for i in range(3)]; n=(d[0]**2+d[1]**2)**.5; k=min(1,140/n) if n else 1
print("done" if n<15 else "%.1f %.1f %.1f"%(d[0]*k,d[1]*k,d[2]))
P
); [ "$g" = done ] && { echo "there: $b"; exit 0; }; WAIT=2 bash $S "probe probe.dll hop $g" | tail -1; done; echo "on the way: call again"
