#!/bin/bash
# inshop.sh: takes the car I sit in (test clone, near Rideout Customs) into the shop's garage in small steps, takes the tracker off, continues past the "unregistered" page
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; export PLUG="${RPLUG:-$PWD/build/main/rehearsal/bin/plugins}"; S=tools/scripts/say.sh
b=$(WAIT=1 bash $S "probe probe.dll where" | grep "^at " | tail -1); h=$(python -c "
import sys; p=[float(v) for v in sys.argv[1].split()[1:4]]; print('%.2f %.2f 0.4'%(-874.2-p[0],953.6-p[1]))" "$b"); echo "$b -> $h"
WAIT=1 bash $S "probe probe.dll takeoff 8c570222 item" "probe probe.dll hop $h" "probe probe.dll turn 0.243" | grep -E "slot|now|far"; WAIT=${DOOR:-5} bash $S "probe probe.dll drop" >/dev/null
for d in "-0.6 2.9" "-0.6 2.9" "-0.3 2.5" "-0.5 2.6"; do WAIT=1 bash $S "probe probe.dll hop $d 0" >/dev/null; done; WAIT=1 bash $S "probe probe.dll drop" | tail -1
