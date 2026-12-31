"""Which colour entries ("parts") does a stock game car use? usage: stockpaint.py <name.zft>"""
import sys,struct
from collections import Counter
F=r"src\vehicle-forge"
sys.path[:0]=[F,F+r"\compiler",F+r"\research",F+r"\studio"]
def dump(sec,gfx):
    q=lambda o:struct.unpack_from("<Q",sec,o)[0]
    def ptr(o):
        v=q(o)-0x50000000
        if not 0<=v<len(sec): raise ValueError(hex(o))
        return v
    draw=ptr(24); group=ptr(draw+16); table=ptr(group+16)
    fam=lambda i:struct.unpack_from("<I",sec,ptr(table+8*i))[0]
    for lod in range(4):
        f=draw+80+8*lod
        if not q(f): continue
        hold=ptr(f); n0=struct.unpack_from("<H",sec,hold+8)[0]
        tot=Counter(); 
        for m in range(max(1,n0)):
            try: model=ptr(ptr(hold)+8*m)
            except Exception: break
            n=struct.unpack_from("<H",sec,model+16)[0]
            slots=struct.unpack_from(f"<{n}H",sec,ptr(model+32))
            for i,s in enumerate(slots):
                vb=ptr(ptr(ptr(model+8)+8*i)+8); start=q(vb+24)-0x60000000
                cnt=q(ptr(vb+64)+312)>>10
                if not 0<=start<len(gfx): tot[(s,hex(fam(s)),"no data")]+=1; continue
                w=struct.unpack_from("<I",gfx,start+4)[0]; at=start+2*(w>>8)
                if w&255!=0x26 or at+4*cnt>len(gfx): tot[(s,hex(fam(s)),"fmt",hex(w&255))]+=cnt; continue
                d=gfx[at:at+4*cnt]
                for a,b in Counter(zip(d[0::4],d[1::4],d[2::4],d[3::4])).items(): tot[(s,hex(fam(s)),a)]+=b
        print("LOD",lod,"models",n0)
        for k,v in tot.most_common(45): print("  ",k,v)
if __name__=="__main__":
    from reference_data import reference
    r=reference(sys.argv[1]); d=open(r[0],"rb").read(); print(r[0],len(d)); vs,gs=struct.unpack_from("<II",d,8); e=16+(vs&~15); dump(d[16:e],d[e:])
