#!/bin/bash
# gamelock.sh take <name> [seconds to wait] | free <name> | who : only one of us uses the test copy of the game at a time (cars, commands, restarts, installing cars or plugins)
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; L=tools/logs/GAME_LOCK
case $1 in
 take) for i in $(seq 1 ${3:-540}); do ( set -C; echo "$2 $(date +%H:%M:%S)" > $L ) 2>/dev/null && { echo "you have the game"; exit 0; }; [ "$(cut -d' ' -f1 $L 2>/dev/null)" = "$2" ] && { echo "already yours"; exit 0; }; sleep 1; done; echo "still taken by $(cat $L)"; exit 1;;
 free) [ "$(cut -d' ' -f1 $L 2>/dev/null)" = "$2" ] && rm -f $L; echo free;;
 *) cat $L 2>/dev/null || echo free;;
esac
