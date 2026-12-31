"""strs.py <regex> <file>...: readable texts in a file (ASCII and UTF-16) that match"""
import re, sys
rx=re.compile(sys.argv[1],re.I)
for f in sys.argv[2:]:
    d=open(f,"rb").read(); out=set()
    for m in re.finditer(rb"[\x20-\x7e]{5,}",d): out.add(m.group().decode())
    for m in re.finditer(rb"(?:[\x20-\x7e]\x00){5,}",d): out.add("W:"+m.group().decode("utf-16le"))
    print("==",f)
    for s in sorted(out):
        if rx.search(s): print("  ",s[:300])
