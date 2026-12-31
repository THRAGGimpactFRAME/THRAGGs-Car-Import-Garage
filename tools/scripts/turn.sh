#!/bin/bash
# turn.sh <command...>: waiting line for heavy jobs (renders, builds). At most 4 run at once (2 while the game runs), none starts while tools/logs/HOLD exists (game test) or with less than 4 GB of memory free. Gives up after 9 minutes (exit 75): then call it again.
L="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)/tools/logs"; t=$(date +%s)
n(){ tasklist 2>/dev/null | grep -qi "^larp.exe" && echo 2 || echo 3; }
free(){ awk '/MemFree/{print int($2/1048576)}' /proc/meminfo; }
while :; do
  if [ ! -e "$L/HOLD" ] && [ "$(free)" -ge 4 ]; then for i in $(seq 1 $(n)); do s="$L/slot$i"; p=$(cat "$s/pid" 2>/dev/null)
      if [ -d "$s" ] && { [ -n "$p" ] && ! kill -0 "$p" 2>/dev/null; }; then rm -f "$s/pid"; rmdir "$s" 2>/dev/null; fi
      if mkdir "$s" 2>/dev/null; then echo $$ > "$s/pid"; trap 'rm -f "'"$s"'/pid"; rmdir "'"$s"'" 2>/dev/null' EXIT; "$@"; exit $?; fi; done; fi
  [ $(($(date +%s)-t)) -gt 540 ] && { echo "still waiting for a free place: call again"; exit 75; }; sleep $((2+RANDOM%3)); done
