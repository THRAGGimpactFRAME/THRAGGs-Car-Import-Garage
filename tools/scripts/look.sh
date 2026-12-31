#!/bin/bash
# look.sh <keys...>: menu keys into the test clone, then one picture (tools/scratch-view/look.png, 1280 wide) and the new shop calls, counted. No keys = only look.
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; L="build/main/rehearsal/bin/plugins/modded_bodies.log"; n=$(( $(wc -l < "$L") + 1 ))
if [ $# -gt 0 ]; then powershell -NoProfile -ExecutionPolicy Bypass -File tools/scripts/keys.ps1 "$@" snap:look0 | tail -1; else powershell -NoProfile -ExecutionPolicy Bypass -File tools/scripts/shot.ps1 "$(pwd -W)/tools/scratch-view/look0.png" >/dev/null; fi
tail -n +$n "$L" | tr '|' '\n' | sed 's/^ *//' | cut -c1-70 | grep -v "^$" | uniq -c | head -${MAX:-24}
tools/venv/Scripts/python.exe -B -c "
from PIL import Image
Image.open('tools/scratch-view/look0.png').convert('RGB').resize((1280,720)).save('tools/scratch-view/look.png')"
