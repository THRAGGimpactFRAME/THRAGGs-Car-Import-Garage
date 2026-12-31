#!/bin/bash
# roof.sh [x y]: brings Jason (from within 150 m) to the middle of the empty parking roof and lets him get out there; the car he came with is taken away
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; export PLUG="$PWD/build/main/rehearsal/bin/plugins"; S=tools/scripts/say.sh; q(){ WAIT=$1 bash $S "${@:2}" | grep -vE "^>|^slow tick" | tail -1; }
q 1 "probe probe.dll cam" >/dev/null; case "$(q 1 "probe probe.dll where")" in *"in a car") ;; *) WAIT=5 bash $S "spawn 321b763d05866bad" >/dev/null; WAIT=3 bash $S enter >/dev/null;; esac
b=$(q 1 "probe probe.dll where"); q 2 "probe probe.dll hop $(python -c "import sys; p=[float(v) for v in sys.argv[1].split()[1:4]]; print('%.2f %.2f %.2f'%(${1:--1393.4}-p[0],${2:-1082.1}-p[1],22.6-p[2]))" "$b")"; q 1 "probe probe.dll turn 0" >/dev/null; q 3 "probe probe.dll drop" >/dev/null; q 6 "probe probe.dll leave" >/dev/null; q 6 "probe probe.dll clear all"; q 1 "probe probe.dll where"
