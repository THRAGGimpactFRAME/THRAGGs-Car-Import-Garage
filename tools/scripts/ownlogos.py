"""ownlogos.py <car>...: gives the own logos of a ready-made car (letters, rings, plates) materials of their own, so that the mod shop can take them off ("No Logo") or
trade them for one from the launcher. After finish.sh, before compileall.sh; doing it twice changes nothing. Not for the Trackhawks (twologos.py) and cherokee-srt8 (wingsmodel2.py)."""
import sys
from pathlib import Path
P=Path(__file__).resolve().parents[2]; sys.path.insert(1,str(P/"launcher")); import pieces,steps
for n in sys.argv[1:]:
    c=P/"cars"/n; assert "trackhawk" not in n and n!="cherokee-srt8" and not (c/"body-own.glb").exists(),n
    pieces.untag(c); pieces.split_up(c,[]); print(n,[(x["name"],x["materials"]) for x in steps.load(c/"pieces.json",[])])
