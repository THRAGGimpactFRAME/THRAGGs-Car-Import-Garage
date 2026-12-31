#!/bin/bash
# exitdoor.sh <times> <car=hash>...: Jason gets out through the door again and again: does the door stay on? then in again: where does he sit?
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; export PLUG="$PWD/build/main/rehearsal/bin/plugins"; S=tools/scripts/say.sh; n=$1; shift
for a in "$@"; do c=${a%%=*}; l=""; for k in $(seq $n); do bash tools/scripts/fresh.sh ${a#*=} >/dev/null 2>&1; WAIT=4 bash $S "probe probe.dll leave" >/dev/null; x=$(WAIT=1 bash $S "probe probe.dll glass" | tail -1 | tr -d '\r'); w=$(grep rcb_lucia: build/main/rehearsal/bin/vise.log | tail -1 | tr -d "\r" | sed "s/.*rcb_lucia: //"); l="$l
   broken [${x#*damaged lids:}]  Lucia $w"; done
  if [ -n "$INTO" ]; then WAIT=9 bash $S "probe probe.dll walkin -1" >/dev/null; l="$l | in through the door: $(WAIT=1 bash $S "probe probe.dll body" | tail -1 | tr '|' '\n' | grep -E "pelvis|head" | tr -s ' ' | tr '\n' ' ')"; fi
  echo -e "$c$l"; done; echo "exit done"
