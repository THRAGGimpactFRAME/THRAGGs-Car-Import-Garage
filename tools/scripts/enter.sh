#!/bin/bash
# enter.sh [hash]: (fresh car, then) into Vice Auto Customs in the practice copy: puts the car in front of the door, drives in, waits for the menu; the plugin has to go past the register page by itself. Says MENU or what is missing. Picture: tools/scratch-view/enter.png
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; export PLUG="$PWD/build/main/rehearsal/bin/plugins" RPLUG="$PWD/build/main/rehearsal/bin/plugins"; S=tools/scripts/say.sh; L="$PLUG/modded_bodies.log"
K(){ powershell -NoProfile -ExecutionPolicy Bypass -File tools/scripts/keys.ps1 "$@" | tail -1; }
if [ -n "$1" ]; then SPOT="-1621.6 380.0 3.7 -1.10" bash tools/scripts/fresh.sh $1 2>/dev/null | tail -1 | cut -c1-90; else TAPS=0 bash tools/scripts/driveshop.sh >/dev/null 2>&1; fi
WAIT=1 bash $S "watch 1" >/dev/null; n=$(( $(wc -l < "$L") + 1 )); for i in 1 2 3; do K w:450 +2 w:450 +2 w:450 +2.2 >/dev/null; tail -n +$n "$L" | grep -q "car inside" && break; done
K +7 snap:enter >/dev/null; tail -n +$n "$L" | grep "register\|car inside\|tracker" | cut -c1-120; tail -n +$n "$L" | grep -q "continued by itself" && echo MENU || echo "NO MENU"
