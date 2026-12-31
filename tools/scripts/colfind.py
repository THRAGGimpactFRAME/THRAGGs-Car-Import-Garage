"""colfind.py <pid> <seconds>: finds where the finished colors of the chart's numbers 213-215 are kept (reading only)"""
import ctypes as C, struct, sys, time
from ctypes import wintypes as W
k=C.WinDLL("kernel32",use_last_error=True); k.OpenProcess.restype=W.HANDLE
class M(C.Structure): _fields_=[("base",C.c_ulonglong),("ab",C.c_ulonglong),("ap",W.DWORD),("pid",W.WORD),("size",C.c_ulonglong),("state",W.DWORD),("prot",W.DWORD),("type",W.DWORD)]
h=k.OpenProcess(0x410,False,int(sys.argv[1])); assert h
R,Pp,T=(255,0,0),(134,46,204),(75,175,198)
lin=lambda c:((c/255+.055)/1.055)**2.4 if c>10 else c/255/12.92
E={}
for order in ("rgb","bgr"):
    o=lambda c:c if order=="rgb" else c[::-1]
    E["u8 "+order]=lambda c,o=o:bytes(o(c))
    E["f32 srgb "+order]=lambda c,o=o:struct.pack("<3f",*(x/255 for x in o(c)))
    E["f32 linear "+order]=lambda c,o=o:struct.pack("<3f",*(lin(x) for x in o(c)))
    E["f16 srgb "+order]=lambda c,o=o:struct.pack("<3e",*(x/255 for x in o(c)))
    E["f16 linear "+order]=lambda c,o=o:struct.pack("<3e",*(lin(x) for x in o(c)))
def close(tag,b,c):   # allow rounding
    w=E[tag](c); 
    if tag[:2]=="u8": return b==w
    f="<3f" if tag[1:3]=="32" else "<3e"; 
    return len(b)==len(w) and all(abs(x-y)<.004 for x,y in zip(struct.unpack(f,b),struct.unpack(f,w)))
# for floats look for the first number only, cut to its high bytes
key={t:(e(Pp) if t[:2]=="u8" else e(Pp)[2:4] if t[1:3]=="32" else e(Pp)[1:2]) for t,e in E.items()}
import numpy as np
t0=time.time(); a=0; m=M(); S=16<<20; b=(C.c_char*(S+4096))(); got=C.c_size_t(); done=0; n=0
fv={t:np.array(struct.unpack("<3f" if t[1:3]=="32" else "<3e",E[t](Pp)),"f4") for t in E if t[0]=="f"}
while k.VirtualQueryEx(h,C.c_void_p(a),C.byref(m),C.sizeof(m)):
    if time.time()-t0>float(sys.argv[2]): print("time up at",hex(a)); break
    if m.state==0x1000 and m.prot&0xff in (2,4,0x20,0x40) and not m.prot&0x700 and m.type==0x20000|0 or m.state==0x1000 and m.prot&0xff in (4,) and m.type==0x40000:
        for x in range(m.base,m.base+m.size,S):
            l=min(S+4096,m.base+m.size-x)
            if not k.ReadProcessMemory(h,C.c_void_p(x),b,C.c_size_t(l),C.byref(got)): continue
            d=memoryview(b)[:got.value].tobytes(); done+=got.value; c=[]
            for t in ("u8 rgb","u8 bgr"):
                i=-1
                while (i:=d.find(key[t],i+1))>=0: c.append((t,i,3))
            f=np.frombuffer(d,"<f4",len(d)//4)
            for t in fv:
                if t[1:3]!="32": continue
                q=np.flatnonzero(np.abs(f-fv[t][0])<.002); q=q[q+2<len(f)]; q=q[(np.abs(f[q+1]-fv[t][1])<.002)&(np.abs(f[q+2]-fv[t][2])<.002)]; c+=[(t,int(z)*4,12) for z in q]
            for t,i,w in c:
                for st in (4,8,12,16,20,24,28,32,36,40,48,56,64,80,96,112,128,160,192,256):
                    if st>=w and i>=st and close(t,d[i+st:i+st+w],T): print(t,hex(x+i),"next at +%d"%st,"before",close(t,d[i-st:i-st+w],R),"type",hex(m.type),flush=True); n+=1
    a=m.base+m.size
print("read %.1f GB in %.0f s, %d found"%(done/2**30,time.time()-t0,n))
