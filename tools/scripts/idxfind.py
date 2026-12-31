"""idxfind.py <pid> <seconds>: finds a list that holds, per part number, the row of its paint in the game's color list (reading only)"""
import ctypes as C, struct, sys, time, numpy as np
from ctypes import wintypes as W
k=C.WinDLL("kernel32",use_last_error=True); k.OpenProcess.restype=W.HANDLE
class M(C.Structure): _fields_=[("base",C.c_ulonglong),("ab",C.c_ulonglong),("ap",W.DWORD),("pid",W.WORD),("size",C.c_ulonglong),("state",W.DWORD),("prot",W.DWORD),("type",W.DWORD)]
h=k.OpenProcess(0x410,False,int(sys.argv[1])); assert h
L=[l.split()[1] for l in open("tools/logs/colours.txt") if l.startswith("colour ")]; K="a97ae068 24bf31d cb5edf63 ec2d2d2d b3b652ea 68f5ca7e df5e48c3 4ec91249 f7106c32".split(); I=[L.index(x) for x in K]; print("rows",I)
pats=[]
for w,f in ((2,"<H"),(4,"<I")):
    for off in (-1,0,1):
        for st in (w,8,12,16,20,24,32) if w==2 else (4,8,12,16,20,24,32): pats.append((w,f,off,st))
t0=time.time(); a=0; m=M(); S=16<<20; b=(C.c_char*(S+512))(); got=C.c_size_t(); done=n=0
while k.VirtualQueryEx(h,C.c_void_p(a),C.byref(m),C.sizeof(m)):
    if time.time()-t0>float(sys.argv[2]): print("time up at",hex(a)); break
    if m.state==0x1000 and m.prot&0xff in (4,0x40) and not m.prot&0x700 and m.type==0x20000:
        for x in range(m.base,m.base+m.size,S):
            l=min(S+512,m.base+m.size-x)
            if not k.ReadProcessMemory(h,C.c_void_p(x),b,C.c_size_t(l),C.byref(got)): continue
            d=memoryview(b)[:got.value].tobytes(); done+=got.value; v=np.frombuffer(d,"<u2",len(d)//2); 
            for off in (-1,0,1):
                p=np.flatnonzero(v==I[7]+off)*2; p=p[(p>=256)&(p<len(d)-40)]
                if not len(p): continue
                for st in (2,4,8,12,16,20,24,32):
                    q=p[(v[(p+st)//2]==I[8]+off)&(v[(p-st)//2]==I[6]+off)]
                    for z in q[:4]:
                        z=int(z); print("row%+d"%off,"stride",st,hex(x+z),"parts 205-217",[struct.unpack_from("<H",d,z+(i-214)*st)[0] for i in range(205,218)],"part 0 at",hex(x+z-214*st),flush=True); n+=1
    a=m.base+m.size
print("read %.1f GB in %.0f s, %d found"%(done/2**30,time.time()-t0,n))
