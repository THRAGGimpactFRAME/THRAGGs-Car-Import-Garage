#!/bin/bash
# unloadtest.sh <hash>...: spawns each car once, takes them all away, then waits until the game throws their files out (60 s after the last use) and says whether it is still running.
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; export PLUG="$PWD/build/main/rehearsal/bin/plugins"; S=tools/scripts/say.sh
up(){ powershell -NoProfile -Command "if (Get-Process larp -ErrorAction SilentlyContinue | ? { \$_.Path -like '*RealCarBodies*' }) { 'yes' }" | grep -q yes; }
for h in "$@"; do bash tools/scripts/fresh.sh $h >/dev/null 2>&1; done; WAIT=1 bash $S "probe probe.dll leave" "probe probe.dll clear all" >/dev/null; t=$(date +%s)
while [ $(($(date +%s)-t)) -lt ${SEC:-85} ]; do sleep 3; up || { echo "GONE $(($(date +%s)-t)) s after the last car was removed ($*)"; exit 1; }; done; echo "still running ${SEC:-85} s after: $*"
