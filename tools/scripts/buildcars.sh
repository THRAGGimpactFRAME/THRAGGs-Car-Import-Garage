#!/bin/bash
# buildcars.sh <at a time> <car>...|all : builds finished cars again (forge.py picks the builder with or without rims). Like the launcher from build/laser/<car> (laserbeam.py), NEVER straight from cars/<car>: that body has no laser tube and the list then names wrong materials (29 Dec). Starts the next one only with START GB memory, COMMIT GB commit and DISK GB free. Installs nothing. Logs tools/logs/c-<car>.log, results tools/logs/buildcars.txt
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; source tools/env.sh; export PYTHONIOENCODING=utf-8; Y=tools/venv/Scripts/python.exe; N=$1; shift; R=tools/logs/buildcars.txt; : > $R
[ "$1" = all ] && set -- m2-g87 durango-170 m3-g80 trackhawk challenger m4-g82 m4-2021 m4-wide m240i m5-cs trackhawk-plain trackhawk-hawk trackhawk-plain-hawk cherokee-srt8 charger-redeye urus-2018 urus-coupe urus-performante urus-full-mansory urus-venatus-2020 urus-venatus-wide
free(){ $Y -c "
import ctypes as c,shutil
class M(c.Structure): _fields_=[('n',c.c_ulong),('l',c.c_ulong)]+[(k,c.c_ulonglong) for k in 'abdefgh']
m=M(); m.n=c.sizeof(m); c.windll.kernel32.GlobalMemoryStatusEx(c.byref(m)); print(m.b>>30,m.e>>30,shutil.disk_usage('.').free>>30)" | tr -d '\r'; }
one(){ local t=$SECONDS p; local b; b=$($Y -B -c "import sys; sys.path.insert(0,'launcher'); import steps; from pathlib import Path; print(steps.beamed(Path('cars/$1').resolve()))" | tail -1 | tr -d '\r'); grep -q laser_left "$b" || { echo "$1 FAILED: no laser tube in $b" >> $R; return; }
  $Y -B tools/scripts/forge.py compile "$b" > tools/logs/c-$1.log 2>&1; local c=$?; p=$(grep ^PACKAGE tools/logs/c-$1.log | tail -1 | cut -c9- | tr -d '\r'); echo "$1 exit $c $((SECONDS-t)) s | ${p:-FAILED: $(tail -1 tools/logs/c-$1.log | cut -c1-200)}" >> $R; }
for car; do while :; do read m e d < <(free); [ $(jobs -rp | wc -l) -lt $N ] && [ $m -ge ${START:-6} ] && [ $e -ge ${COMMIT:-5} ] && [ $d -ge ${DISK:-25} ] && break; sleep 4; done; one $car & sleep 10; done; wait; echo done >> $R
