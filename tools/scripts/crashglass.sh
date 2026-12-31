#!/bin/bash
# crashglass.sh <speed m/s> <name=hash>...: crashpair.sh for each car, then which windows are whole (0 1 front doors, 2 3 rear doors, 6 windscreen, 7 rear); lines also into tools/logs/crashglass.txt
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; export PLUG="$PWD/build/main/rehearsal/bin/plugins"; V=$1; shift
for c in "$@"; do n=${c%%=*}; b=$(bash tools/scripts/crashpair.sh g-$n-$V $V ${c#*=} | grep "^body" | cut -d' ' -f1-4); w=$(WAIT=1 bash tools/scripts/say.sh "probe probe.dll glass" | grep "^whole"); echo "$(date +%T) $n $V m/s | $b | $w" | tee -a tools/logs/crashglass.txt; done
