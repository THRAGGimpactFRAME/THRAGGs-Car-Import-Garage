#!/bin/bash
# startcopy.sh: start the test copy (run in the background; ends when the game closes). Then run ready.ps1, also in the background.
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; source tools/env.sh; cd "$P"; exec tools/venv/Scripts/python.exe tools/scripts/forge.py play
