#!/bin/bash
# sends test commands to the Modded Bodies plugin (one per argument) and shows its answers
D="${PLUG:?set PLUG to the plugins folder of your LMB}"; n=$(wc -l < "$D/modded_bodies.log")
printf '%s\n' "$@" > "$D/x.tmp" && mv "$D/x.tmp" "$D/modded_bodies.cmd"; for i in $(seq 1 ${WAIT:-6}); do sleep 1; done; tail -n +$((n+1)) "$D/modded_bodies.log"
