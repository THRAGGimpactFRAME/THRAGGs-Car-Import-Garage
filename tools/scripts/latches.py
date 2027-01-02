"""latches.py <file.zft | reference name>...: every breakable part (group) of a car file: joint, flags, latch record, its latches (name number, strength). Reads only."""
import sys,struct; from pathlib import Path
sys.path[:0]=["src/vehicle-forge-rims/compiler","src/vehicle-forge-rims/research","src/vehicle-forge-rims","tools/scripts"]
from reference_fragment import ReferenceFragment
from reference_data import reference
import jointcount as J
def view(a): return ReferenceFragment(Path(a).resolve() if Path(a).exists() else reference(a)[0])
def groups(f):
    v=bytes(f.v); P=lambda o:struct.unpack_from("<Q",v,o)[0]-0x50000000; sk,j=J.joints(v); n=len(j); out=[]
    # the part table: +0x20 joints (48 bytes, part at +6), +0x28 number of joints, +0x30 parts (22 bytes), +0x38 number, +0xf0 latch records (0x168), +0xf8 number
    for o in range(0,len(v)-0x100,8):
        if struct.unpack_from("<H",v,o+0x28)[0]!=n: continue
        a,b,c=P(o+0x20),P(o+0x30),P(o+0xf0); m,k=struct.unpack_from("<H",v,o+0x38)[0],struct.unpack_from("<H",v,o+0xf8)[0]
        if all(0<x<len(v) for x in (a,b,c)) and 0<m<n and 0<k<=m: break
    else: raise SystemExit("no part table")
    for g in range(m):
        r=struct.unpack_from("<11H",v,b+22*g); mine=[j[i][0] for i in range(n) if struct.unpack_from("<H",v,a+48*i+6)[0]==g]; li=r[8]; L=[]
        if li<k:
            e=c+0x168*li; q=P(e+0x150)
            L=[(hex(struct.unpack_from("<I",v,q+0x150*x+0x148)[0])[2:6],tuple(round(t,2) for t in struct.unpack_from("<3f",v,q+0x150*x+0x130))) for x in range(struct.unpack_from("<H",v,e+0x158)[0])]
        out.append((g,mine,r,li,L))
    return o,out
if __name__=="__main__":
    for a in sys.argv[1:]:
        o,G=groups(view(a)); print("==",a,hex(o),len(G),"parts")
        for g,m,r,li,L in G:
            if L or any(w in x for x in m for w in("door","boot","bonnet")): print(f"{g:3} latch rec {li:5} {m[:3]} {[hex(x) for x in r]} {L}")
