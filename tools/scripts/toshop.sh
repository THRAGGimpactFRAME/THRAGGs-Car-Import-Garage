#!/bin/bash
# toshop.sh <model hash>: from wherever I am, bring this car onto the ground next to Rideout Customs and sit in it (then inshop.sh)
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; export PLUG="${RPLUG:-$PWD/build/main/rehearsal/bin/plugins}"; S=tools/scripts/say.sh
w=$(WAIT=1 bash $S "probe probe.dll where" | grep "^at" | tail -1); near=$(python -c "import sys; p=[float(v) for v in sys.argv[1].split()[1:4]]; print(int(abs(p[0]+875)<25 and abs(p[1]-950)<35 and p[2]<4))" "$w")
if [ $near = 0 ]; then case "$w" in *"in a car") ;; *) WAIT=5 bash $S "spawn $1" >/dev/null; WAIT=2 bash $S enter >/dev/null;; esac
 bash tools/scripts/travel.sh -874 954 | tail -1; h=$(python -c "import sys; p=[float(v) for v in sys.argv[1].split()[1:4]]; print('%.2f %.2f %.2f'%(-874.2-p[0],953.6-p[1],2.8-p[2]))" "$(WAIT=1 bash $S "probe probe.dll where" | grep "^at" | tail -1)"); WAIT=3 bash $S "probe probe.dll hop $h" >/dev/null; WAIT=2 bash $S "probe probe.dll drop" >/dev/null; fi
WAIT=5 bash $S "spawn $1" >/dev/null; WAIT=2 bash $S enter >/dev/null; WAIT=2 bash $S "probe probe.dll drop" >/dev/null; WAIT=1 bash $S "probe probe.dll where" | grep "^at"
