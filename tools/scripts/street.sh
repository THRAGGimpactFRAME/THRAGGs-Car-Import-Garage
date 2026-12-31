#!/bin/bash
# street.sh <model hash>: wait until I stand still, walk-free move to the test road (-62.9 -932.8), spawn this car there and get in. Works from any start place within about 400 m (the save moves).
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; S=tools/scripts/say.sh; q(){ WAIT=${2:-1} bash $S "probe probe.dll $1" | tail -1; }
a=x; for i in $(seq 1 25); do b=$(q where 2); [ "$a" = "$b" ] && break; a=$b; done; echo "start: $b"
case "$b" in *"in a car") for i in 1 2 3; do g=$(python tools/scripts/tospot.py "$b"); WAIT=2 bash $S "probe probe.dll hop ${g% *}" >/dev/null; [ "${g##* }" = 1 ] && break; b=$(q where); done; WAIT=2 bash $S "probe probe.dll land" >/dev/null;;   # always the same spot: tests must not wander off the road 
*) for i in 1 2 3; do g=$(python - "$b" <<'P'
import sys; p=[float(v) for v in sys.argv[1].split()[1:4]]; t=[-62.9,-938.0,9.7]; d=[t[i]-p[i] for i in range(3)]; n=sum(v*v for v in d)**.5; k=min(1,150/n) if n else 1; print("done" if n<3 else " ".join("%.1f"%(p[i]+d[i]*k) for i in range(3)))
P
); [ "$g" = done ] && break; q "go $g" 4; b=$(q where); done; q free 2;; esac
q clear 2 >/dev/null; WAIT=5 bash $S "spawn $1" | tail -1; WAIT=2 bash $S enter | tail -1; WAIT=3 bash $S "probe probe.dll drop" "probe probe.dll height" "$(cat tools/logs/noon.txt)" | tail -2
