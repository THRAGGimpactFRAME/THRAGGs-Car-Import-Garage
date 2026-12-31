#!/bin/bash
# fresh.sh <hash>: removes the cars around, puts a new one on the free test spot (SPOT="x y z [heading]") and sits the player in it, engine running. From further away it travels there first
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; export PLUG="${RPLUG:-$PWD/build/main/rehearsal/bin/plugins}"; S=tools/scripts/say.sh; T="${SPOT:--1393.4 1082.1 22.1 0}"
grep -qi "^body|$1" plugin/modded_bodies.txt || grep -qx "$1" tools/logs/test-cars.txt || echo "$1" >> tools/logs/test-cars.txt   # an original car: goes away with the next one too
WAIT=2 bash $S "probe probe.dll leave" >/dev/null; WAIT=1 bash $S "probe probe.dll clear all" >/dev/null; WAIT=5 bash $S "spawn $1" >/dev/null; WAIT=2 bash $S enter >/dev/null; WAIT=1 bash $S "probe probe.dll clear" >/dev/null
way(){ python -c "import sys; p=[float(v) for v in sys.argv[1].split()[1:4]]; t=[float(v) for v in sys.argv[2].split()]; d=[t[i]-p[i] for i in range(3)]; print('far' if max(map(abs,d))>148 else '%.2f %.2f %.2f'%tuple(d))" "$(WAIT=1 bash $S "probe probe.dll where" | grep "^at" | tail -1)" "$T"; }
g=$(way); [ "$g" = far ] && { set -- $T; MAXHOPS=40 bash tools/scripts/travel.sh $1 $2 | tail -1; sleep 6; WAIT=1 bash $S "probe probe.dll clear" >/dev/null; g=$(way); }
a=$(echo $T | awk '{print $4+0}'); WAIT=1 bash $S "probe probe.dll hop $g" "probe probe.dll turn $a" >/dev/null; WAIT=2 bash $S "probe probe.dll drop" >/dev/null; WAIT=1 bash $S engine >/dev/null
