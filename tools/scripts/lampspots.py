"""lampspots.py <car> <car with the same body>: takes over the lamp markers (where beams and glows start) from the second car's body.glb. Needed for the M240i: its own markers sit at bumper height. Can be run again."""
import sys,json,struct,re
def load(c):
    b=open(f"cars/{c}/body.glb","rb").read(); n=struct.unpack_from("<I",b,12)[0]; return json.loads(b[20:20+n]),b[20+n:]
L=re.compile(r"(head|tail|brake|reversing)light_[lr]$|indicator_[lr][fr]$",re.I); (j,rest),(k,_)=load(sys.argv[1]),load(sys.argv[2])
good={x["name"].lower():x["extras"]["pivot"] for x in k["nodes"] if L.match(x.get("name","")) and "pivot" in (x.get("extras") or {})}
for x in j["nodes"]:
    a=x.get("name","").lower()
    if a in good and "pivot" in (x.get("extras") or {}): print(a,[round(v,2) for v in x["extras"]["pivot"]],"->",[round(v,2) for v in good[a]]); x["extras"]["pivot"]=good[a]
s=json.dumps(j,separators=(",",":")).encode(); s+=b" "*(-len(s)%4); open(f"cars/{sys.argv[1]}/body.glb","wb").write(struct.pack("<4sII",b"glTF",2,20+len(s)+len(rest))+struct.pack("<I4s",len(s),b"JSON")+s+rest)
