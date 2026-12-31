"""findpal.py <file>: tables in a `mem` copy that have the same repeats as the car's 256 part finishes"""
import struct,sys,numpy as np
R=r".\\"
z=open(R+r"appdata\Local\VehicleForge\Builds\rcb_trackhawk-r9hbv145\native\rcb_trackhawk_vehicleinfostr.zmt","rb").read(); o=115600-36*12
H=np.array([struct.unpack_from("<I",z,o+i*12)[0] for i in range(256)])
d=open(R+"tools\\logs\\"+sys.argv[1],"rb").read(); i=0; n=0
name=lambda k:"/".join(hex(((k>>s)&0xffff)-1) for s in (32,16,0) if (k>>s)&0xffff) or "car"
A=[np.flatnonzero(H==h) for h in (0x2a13d29a,0x5015ed7c,0x42725904,0x2ddf822e)]; A=[a[a<170] for a in A]     # black, black plastic1, chrome, leather black1: never repainted here
while i<len(d):
    k,p,l=struct.unpack_from("<QQQ",d,i); b=np.frombuffer(d,"u1",l,i+24); i+=24+l; n+=1
    for w,t in ((1,"u1"),(2,"<u2"),(4,"<u4")):
        for st in (1,2,4,8,12,16,24,32,48):
            if st<w or st%w: continue
            span=st*169+w; m=l-span
            if m<=0: continue
            base=np.arange(0,m,w); ok=np.ones(len(base),bool); vals=[]
            v=np.lib.stride_tricks.sliding_window_view(b,w)
            key=(v.astype("u8")*(256**np.arange(w,dtype="u8"))).sum(1) if w>1 else b.astype("u8")
            for a in A:
                f=key[base+a[0]*st]
                for q in a[1:]:
                    base,f=base[key[base+q*st]==f],f[key[base+q*st]==f]
                    if not len(base): break
                if not len(base): break
            for x in base[:3]:
                c=[int(key[x+a[0]*st]) for a in A]
                if len(set(c))==4: print(name(k),hex(p),"+"+hex(int(x)),"width",w,"stride",st,"classes",[hex(q) for q in c],"paint",hex(int(key[x])),"part46",hex(int(key[x+46*st])),"54",hex(int(key[x+54*st])))
print("blocks",n)
