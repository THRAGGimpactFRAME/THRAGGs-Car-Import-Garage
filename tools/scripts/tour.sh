#!/bin/bash
# tour.sh <kBodies number>:<name>...: in the running test copy, sitting in a car of the same family: swap to each body, read model and wheels, take 4 pictures -> pictures/test/<name>-<view>.png
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; S=tools/scripts/say.sh; mkdir -p pictures/test
shot(){ powershell -NoProfile -ExecutionPolicy Bypass -File tools/scripts/shot.ps1 "$(pwd -W)/pictures/test/$1.png" >/dev/null; }
for a in "$@"; do i=${a%%:*}; n=${a#*:}; echo "== $n"
  WAIT=9 bash $S "swap $i" | tail -3; WAIT=2 bash $S "probe probe.dll drop" "info" "probe probe.dll wheel $n" | cut -c1-260
  WAIT=2 bash $S "probe probe.dll cam 2.6 4.6 1.3 0 .3 .1 45" >/dev/null; shot $n-front
  WAIT=2 bash $S "probe probe.dll cam -2.6 -4.8 1.4 0 -.3 .1 45" >/dev/null; shot $n-rear
  WAIT=2 bash $S "probe probe.dll cam 6.4 0 .6 0 0 .1 45" >/dev/null; shot $n-side
done
WAIT=1 bash $S "probe probe.dll cam" >/dev/null
