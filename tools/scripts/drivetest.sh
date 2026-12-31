#!/bin/bash
# drivetest.sh <name=hash>...: each car on the closest road: the game's own top speed for it, 8 s of driving by itself (wants 30 m/s), then 20 m/s and full brake; speeds about once a second (m/s)
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; export PLUG="$PWD/build/main/rehearsal/bin/plugins"; S=tools/scripts/say.sh; f(){ WAIT=1 bash $S "probe probe.dll fast" | tail -1; }; v(){ f | awk '{printf "%.1f", $5}'; }
for x in "$@"; do n=${x%%=*}; bash tools/scripts/fresh.sh ${x##*=} >/dev/null 2>&1; WAIT=3 bash $S "probe probe.dll road" >/dev/null; WAIT=1 bash $S "probe probe.dll drop" engine >/dev/null; t=$(f | awk '{printf "%.1f", $3}'); o=""; b=""
 WAIT=1 bash $S "probe probe_drive.dll go 30" >/dev/null; for i in 1 2 3 4 5 6 7 8; do o="$o $(v)"; done; WAIT=1 bash $S "probe probe_drive.dll stop" >/dev/null
 WAIT=0 bash $S "probe probe.dll push 20" >/dev/null; sleep .3; WAIT=0 bash $S "probe probe.dll act 1 4000" >/dev/null; for i in 1 2 3; do b="$b $(v)"; done; echo "$n: top $t | drives$o | brakes$b"; done
