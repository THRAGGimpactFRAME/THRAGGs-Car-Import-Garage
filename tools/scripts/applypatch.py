"""applypatch.py <patch.md> [file in plugin/ for patches without "## plugin/" headings]: puts the Old/New blocks of a helper's patch into plugin/. Checks all of them first; writes nothing if one does not fit exactly once."""
import re,sys
from pathlib import Path
P=Path(__file__).resolve().parents[2]; s=Path(sys.argv[1]).read_text(encoding="utf-8").replace("\r\n","\n"); out={}; n=0
parts=re.split(r"^## plugin/",s,flags=re.M)[1:] or [(sys.argv[2] if len(sys.argv)>2 else "modded_bodies.cpp")+"\n"+s]
for part in parts:
    f=P/"plugin"/part.split("\n",1)[0].strip()
    if f not in out: out[f]=f.read_bytes().decode("utf-8")
    for old,new in re.findall(r"^Old:\n```cpp\n(.*?)\n```\nNew:\n```cpp\n(.*?)\n```$",part,flags=re.M|re.S):
        nl="\r\n" in out[f]; old,new=((x.replace("\n","\r\n") if nl else x) for x in (old,new))
        if out[f].count(old)!=1: raise SystemExit(f"{f.name}: {out[f].count(old)} times, nothing written: {old[:100]}")
        out[f]=out[f].replace(old,new); n+=1
for f,t in out.items(): f.write_bytes(t.encode("utf-8"))
print(n,"changes in",[f.name for f in out])
