"""metaerr.py <download folder>: shows the broken lines in a mod's .meta files (reads only)"""
import sys, re
from pathlib import Path
sys.path.insert(0, r"src\vehicle-forge\studio")
import xml.etree.ElementTree as ET
from gta5_archive import discover
for k, d in discover(sys.argv[1]).items():
    if not k.endswith(".meta"): continue
    c = d.translate(None, bytes(i for i in range(32) if i not in (9, 10, 13)))
    try: ET.fromstring(c)
    except ET.ParseError as e:
        n = e.position[0]; print(k, "|", e); L = c.split(b"\n")
        for i in range(max(0, n-4), min(len(L), n+3)): print(i+1, L[i][:160])
