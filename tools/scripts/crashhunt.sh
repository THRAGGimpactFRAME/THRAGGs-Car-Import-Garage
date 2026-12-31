#!/bin/bash
# crashhunt.sh <rounds> <hash>...: spawns each car, sits in, engine, steering, short roll, leaves, removes it, again and again; stops when the game is gone. Prints how far it came.
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; export PLUG="${RPLUG:-$PWD/build/main/rehearsal/bin/plugins}"; S=tools/scripts/say.sh; n=$1; shift
up(){ powershell -NoProfile -Command "if (Get-Process larp -ErrorAction SilentlyContinue | ? { \$_.Path -like '*RealCarBodies*' }) { 'yes' }" | grep -q yes; }
for i in $(seq 1 $n); do for h in "$@"; do bash tools/scripts/fresh.sh $h >/dev/null 2>&1; WAIT=1 bash $S enter >/dev/null; [ -z "$PLAIN" ] && { WAIT=0 bash $S engine >/dev/null; sleep .3; for v in 1 -1; do WAIT=0 bash $S "probe probe.dll steer $v" >/dev/null; sleep .25; WAIT=0 bash $S "probe probe.dll roll $((v*4))" >/dev/null; sleep .6; done; }; up || { echo "$(date +%H:%M:%S) GONE in round $i at $h"; exit 1; }; done; done; echo "$(date +%H:%M:%S) $n rounds, still running"
