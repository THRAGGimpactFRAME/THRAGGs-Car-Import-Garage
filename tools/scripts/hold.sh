#!/bin/bash
# hold.sh <bone> "<ax ay az>" <deg> "<dx dy dz>" [extra command]: keeps one part of the car turned for 5 s and takes one picture: pictures/test/hold-<bone>.png (camera stays where it is)
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; export PLUG="$PWD/build/main/rehearsal/bin/plugins"; S=tools/scripts/say.sh
WAIT=1 bash $S "probe probe.dll skel hold $1 $2 $3 $4 5" ${5:+"$5"} | grep "^part" | cut -c1-200; powershell -NoProfile -ExecutionPolicy Bypass -File tools/scripts/shot.ps1 "$(pwd -W)/pictures/test/hold-$1.png" >/dev/null; sleep 3; cat tools/logs/skelhold.txt
