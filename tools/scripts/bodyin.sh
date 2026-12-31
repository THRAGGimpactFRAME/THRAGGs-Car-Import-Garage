#!/bin/bash
# bodyin.sh <name> <hash>: puts Jason into that car and writes where his body and the seat joints are: tools/logs/bd-<name>.txt and .skel (read with tools/scratch-interact/pose.py)
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; export PLUG="$PWD/build/main/rehearsal/bin/plugins"; S=tools/scripts/say.sh; D=${DLL:-probe11.dll}
bash tools/scripts/fresh.sh $2; WAIT=2 bash $S "probe $D skel dump bd-$1" >/dev/null; WAIT=2 bash $S "probe $D body" | tail -1 > tools/logs/bd-$1.txt
