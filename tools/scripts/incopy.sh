#!/bin/bash
# incopy.sh <folder with rcb_x/rcb_x.zft>: closes the test copy, puts these base files, the test plugin and probe.dll into it (whole files, new inode)
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; R=build/main/rehearsal; T="$R/data/7952987A/storage/settings/vise_addons/sdk_addons"; powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/scripts/closecopy.ps1 | tail -1
put(){ cp "$1" "$2.new" && mv "$2.new" "$2" && cmp -s "$1" "$2" || echo "NOT RIGHT: $2"; }
for d in "$1"/rcb_*/; do m=$(basename "$d"); f=$(find "$d" -name "$m.zft" | head -1); [ -f "$f" ] && put "$f" "$T/$m.zft" && echo "$m $(sha256sum "$T/$m.zft" | cut -c1-12)"; done
put build/plugin/Release/modded_bodies.asi $R/bin/plugins/modded_bodies.asi; put build/plugin/Release/probe.dll $R/bin/plugins/probe.dll; rm -f $R/bin/plugins/modded_bodies.log
