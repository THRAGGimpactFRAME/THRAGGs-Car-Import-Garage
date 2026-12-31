#!/bin/bash
# lbuild.sh <at a time> <car>...: like tbuild.sh, but with the tubes of the "Laser Eye": laserbeam.py writes build/laser/<car> (cars/<car> stays without them) and that copy is compiled. Then putcars.sh or myturn.sh and carlines.py as usual.
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; source tools/env.sh
n=$1; shift; printf '%s\n' "$@" | xargs -P "$n" -I{} sh -c 's=$(date +%s); { tools/venv/Scripts/python.exe -B tools/scripts/laserbeam.py cars/{} build/laser/{} && tools/venv/Scripts/python.exe tools/scripts/forge.py compile build/laser/{}/body.vehicle; } > tools/logs/t-{}.log 2>&1; echo "{} $(($(date +%s)-s)) s: $(grep ^PACKAGE tools/logs/t-{}.log || tail -1 tools/logs/t-{}.log)"'
