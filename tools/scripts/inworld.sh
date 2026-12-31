#!/bin/bash
# inworld.sh: waits (up to 105 s) until the test copy is in the world
for i in $(seq 1 26); do t=$(powershell -NoProfile -c "(Get-Process larp -EA SilentlyContinue | ? {\$_.Path -like '*RealCarBodies*'} | Select -First 1).MainWindowTitle"); d=$(echo "$t" | grep -oE "[0-9]+ draws" | cut -d' ' -f1); [ "${d:-0}" -gt 500 ] && { sleep 5; echo "in the world"; exit 0; }; sleep 3; done; echo "not yet: $t"
