"""chain.py <pid> <model data address> <table address>: how the game gets from the model data to the finish table (reading only)"""
import ctypes as C, struct, sys, collections, time
from ctypes import wintypes as W
k=C.WinDLL("kernel32",use_last_error=True); k.OpenProcess.restype=W.HANDLE
h=k.OpenProcess(0x1010,False,int(sys.argv[1])); assert h
arch,tab=[int(x,16) for x in sys.argv[2:4]]; got=C.c_size_t(); t0=time.time()
def rd(a,n):
    b=(C.c_char*n)()
    return b.raw if k.ReadProcessMemory(h,C.c_void_p(a),b,C.c_size_t(n),C.byref(got)) else None
todo=collections.deque([(arch,())]); seen={arch}; found=0
while todo and time.time()-t0<50 and found<8:
    a,path=todo.popleft(); size=0x1000 if len(path)<2 else 0x400
    d=rd(a,size) or rd(a,0x200)
    if not d: continue
    for i in range(0,len(d)-7,8):
        p,=struct.unpack_from("<Q",d,i)
        if tab-0x40<=p<=tab: print("model data",*["-> +%x"%x for x in path+(i,)],"= table -%x"%(tab-p)); found+=1; continue
        if len(path)<3 and 0x100000<p<0x7ff000000000 and not p&7 and p not in seen: seen.add(p); todo.append((p,path+(i,)))
print("looked at",len(seen),"in %.0f s"%(time.time()-t0))
