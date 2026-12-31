#!/bin/bash
# lotlook.sh <name=x,y>...: takes a car to each place and photographs the ground from above (noon): tools/logs/check/lots.png
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; export PLUG="$PWD/build/main/rehearsal/bin/plugins"; S=tools/scripts/say.sh; N=""
WAIT=2 bash $S "probe probe.dll leave" >/dev/null; WAIT=1 bash $S "probe probe.dll clear all" >/dev/null; WAIT=5 bash $S "spawn 150343e09db33934" >/dev/null; WAIT=2 bash $S enter >/dev/null
for a in "$@"; do n=${a%%=*}; p=${a#*=}; N="$N $n"; MAXHOPS=45 bash tools/scripts/travel.sh ${p%,*} ${p#*,} | tail -1; sleep 8; WAIT=3 bash $S "probe probe.dll drop" | tail -1; WAIT=1 bash $S "probe probe.dll where" | grep "^at" | tail -1
 WAIT=2 bash $S "probe probe.dll noon 36a83d84" "probe probe.dll cam 0 -2 ${HIGH:-55} 0 0 0 60" >/dev/null; powershell -NoProfile -ExecutionPolicy Bypass -File tools/scripts/shot.ps1 "$(pwd -W)/pictures/test/lot-$n.png" >/dev/null; WAIT=1 bash $S "probe probe.dll cam" >/dev/null; done
echo "lots done"
