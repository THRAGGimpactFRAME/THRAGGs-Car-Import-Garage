#!/bin/bash
# crashseq.sh <rounds>: exactly what ran before the crash of 2026-12-26 11:59 (M4 wide, Urus 2018, wheel left/right, short rolls, close camera), again and again.
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; export PLUG="$PWD/build/main/rehearsal/bin/plugins"; S=tools/scripts/say.sh
up(){ powershell -NoProfile -Command "if (Get-Process larp -ErrorAction SilentlyContinue | ? { \$_.Path -like '*RealCarBodies*' }) { 'yes' }" | grep -q yes; }
sh(){ powershell -NoProfile -ExecutionPolicy Bypass -File tools/scripts/shot.ps1 "$(pwd -W)/pictures/test/cs.png" >/dev/null 2>&1; }
for i in $(seq 1 $1); do for h in 98360fd086a13a10 17a782376734d6c8; do bash tools/scripts/fresh.sh $h >/dev/null 2>&1; up || { echo "$(date +%H:%M:%S) GONE in round $i when taking the car before $h away"; exit 1; }
  WAIT=2 bash $S enter engine "probe probe.dll drop" >/dev/null; WAIT=1 bash $S "probe probe.dll cam .45 -.05 .6 -.4 -.35 .4 75" >/dev/null; sh; WAIT=1 bash $S "probe probe.dll cam .3 .15 .7 -.4 .5 .55 62" >/dev/null; sh
  for v in 1 -1; do WAIT=0 bash $S "probe probe.dll steer $v" >/dev/null; sleep .3; WAIT=0 bash $S "probe probe.dll roll 4" >/dev/null; sleep .7; sh; WAIT=0 bash $S "probe probe.dll roll -4" >/dev/null; sleep 1.2; done; WAIT=1 bash $S "probe probe.dll steer 0" >/dev/null; done; WAIT=1 bash $S "probe probe.dll cam" >/dev/null; sleep ${REST:-20}; done; echo "$(date +%H:%M:%S) $1 rounds, still running"
