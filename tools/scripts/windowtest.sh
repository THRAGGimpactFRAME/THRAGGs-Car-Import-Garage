#!/bin/bash
# windowtest.sh <name=hash>...: front windows shut, half way, down, down from ahead along the door, down with the door open, shut again. tools/logs/check/windows-<n>.png (4 cars a sheet). The plugin lets the pane sink into the door (lids.hpp, pane lines)
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; export PLUG="$PWD/build/main/rehearsal/bin/plugins" SPOT="${SPOT:--1393.4 1082.1 22.1 0}"; S=tools/scripts/say.sh; N=""
sh(){ powershell -NoProfile -ExecutionPolicy Bypass -File tools/scripts/shot.ps1 "$(pwd -W)/pictures/test/wt-$1.png" >/dev/null; }
p(){ WAIT=${W:-1} bash $S "$@" >/dev/null; }
A="probe probe.dll cam -3.2 .5 1.3 0 -.1 .6 36"; B="probe probe.dll cam -1.7 2.6 1.35 0 -.8 .6 36"
for a in "$@"; do n=${a%%=*}; N="$N $n"; bash tools/scripts/fresh.sh ${a#*=} >/dev/null 2>&1; W=2 p "probe probe.dll noon 36a83d84" "$TINT"
  p "$A"; sh $n-0; WAIT=0 bash $S "probe probe.dll window down 0" "probe probe.dll window down 1" >/dev/null; sh $n-1; sleep 2; sh $n-2; WAIT=1 bash $S lid | grep -o "windows down.*" ; p "$B"; sh $n-3
  W=2 p "door 0"; p "$A"; sh $n-4; W=2 p "door 0"; W=4 p "probe probe.dll window up 0" "probe probe.dll window up 1"; sh $n-5; echo "$n done"; done; p "probe probe.dll cam"
tools/venv/Scripts/python.exe -B tools/scripts/windowsheet.py $N; echo "windows done"
