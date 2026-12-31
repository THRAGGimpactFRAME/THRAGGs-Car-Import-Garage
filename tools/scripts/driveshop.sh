#!/bin/bash
# driveshop.sh [<model hash>]: like a player into Vice Auto Customs (Rideout's roller door does not open in the copy). With a hash: a new car in front of the roller door (others removed). Without: the car I sit in, put there. Then short taps of W until the plugin says "car inside". RPLUG = plugin folder.
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; export PLUG="${RPLUG:-$PWD/build/main/rehearsal/bin/plugins}"; S=tools/scripts/say.sh; L="$PLUG/modded_bodies.log"; case "${SHOP:-vice}" in vice) Y="-1621.6 380.0 3.7"; H=-1.10;; low) Y="-2248.3 ${FROM:-307.5} ${Z:-4}"; H=3.14;; esac
at(){ WAIT=1 bash $S "probe probe.dll where" | grep "^at " | tail -1; }; K(){ powershell -NoProfile -ExecutionPolicy Bypass -File tools/scripts/keys.ps1 "$@" | tail -1; }
WAIT=1 bash $S "watch 0" >/dev/null
put(){ local g; g=$(python -c "
import sys; p=[float(v) for v in sys.argv[1].split()[1:4]]; t=[float(v) for v in sys.argv[2].split()]; print('%.2f %.2f %.2f'%tuple(t[i]-p[i] for i in range(3)))" "$(at)" "$Y"); WAIT=1 bash $S "probe probe.dll hop $g" "probe probe.dll turn $H" >/dev/null; WAIT=2 bash $S "probe probe.dll drop" engine >/dev/null; }
if [ -n "$1" ]; then SPOT="$Y $H" bash tools/scripts/fresh.sh $1 | tail -1; fi; [ -n "$FIRST" ] && WAIT=1 bash $S "$FIRST" | tail -1 | cut -c1-200
put; WAIT=1 bash $S "probe probe.dll camoff" "probe probe.dll render 0" >/dev/null; [ -n "$BEFORE" ] && WAIT=2 bash $S "$BEFORE" | tail -1 | cut -c1-200; [ "${WATCH:-1}" = 1 ] && WAIT=1 bash $S "watch 1" >/dev/null
n=$(( $(wc -l < "$L") + 1 )); in_(){ [ $(tail -n +$n "$L" | grep -o "V\*" | wc -l) -ge 1 ]; }   # V*: the shop asks about the car in the building
K w:450 >/dev/null; sleep 2; K w:450 >/dev/null; sleep 1; for i in $(seq 1 ${TAPS:-6}); do in_ && break; K w:500 >/dev/null; sleep 2; done
in_ && echo "inside" || { WAIT=1 bash $S "watch 0" >/dev/null; echo "NOT inside: $(at)"; }
