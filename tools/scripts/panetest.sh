#!/bin/bash
# panetest.sh <tag> <name=hash>...: whole / driver window smashed / all smashed, one row per state: tools/logs/check/panes-<tag>-<name>.png (the game must run)
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; export PLUG="$PWD/build/main/rehearsal/bin/plugins"; t=$1; shift; say(){ WAIT=$1 bash tools/scripts/say.sh "$2"; }
for x in "$@"; do n=${x%%=*}; h=${x##*=}; bash tools/scripts/fresh.sh $h >/dev/null 2>&1; say 1 "probe probe.dll noon 36a83d84" >/dev/null; echo "$n: $(say 1 "probe probe.dll glass" | grep whole)"; bash tools/scripts/screens.sh p0
 say 3 "probe probe.dll glass 0" >/dev/null; bash tools/scripts/screens.sh p1; for k in 6 7; do say 3 "probe probe.dll glass $k" >/dev/null; done; echo "$n: $(say 1 "probe probe.dll glass" | grep whole)"; bash tools/scripts/screens.sh p2
 tools/venv/Scripts/python.exe -c "
from PIL import Image
I=[Image.open(f'tools/logs/check/screens-p{k}.png') for k in range(3)]; W=Image.new('RGB',(I[0].width,3*474)); [W.paste(i,(0,474*k)) for k,i in enumerate(I)]; W.save('tools/logs/check/panes-$t-$n.png')"
done
