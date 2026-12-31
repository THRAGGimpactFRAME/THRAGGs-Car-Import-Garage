"""livefind.py <pid> <seconds>: where the chart car's finish table sits in the running test copy (reading only)"""
import ctypes as C, struct, sys, time
from ctypes import wintypes as W
k=C.WinDLL("kernel32",use_last_error=True); k.OpenProcess.restype=W.HANDLE
class M(C.Structure): _fields_=[("base",C.c_ulonglong),("ab",C.c_ulonglong),("ap",W.DWORD),("pid",W.WORD),("size",C.c_ulonglong),("state",W.DWORD),("prot",W.DWORD),("type",W.DWORD)]
h=k.OpenProcess(0x410,False,int(sys.argv[1])); assert h
buf=C.create_unicode_buffer(600); n=W.DWORD(600); k.QueryFullProcessImageNameW(h,0,buf,C.byref(n)); assert "RealCarBodies" in buf.value,buf.value
z=open("appdata/Local/VehicleForge/Builds/rcb_trackhawk-xbo0jxai/native/rcb_trackhawk_vehicleinfostr.zmt","rb").read(); o=115600-36*12
full=[struct.unpack_from("<I",z,o+i*12)[0] for i in range(256)]
sig=z[o+20*12:o+22*12]; pair=struct.pack("<8I",*full[20:28])      # as in the file (12 bytes each) / packed 4-byte list
t0=time.time(); a=0; done=0; m=M(); S=32<<20; hits=[]; b=(C.c_char*(S+64))(); got=C.c_size_t()
while k.VirtualQueryEx(h,C.c_void_p(a),C.byref(m),C.sizeof(m)):
    if time.time()-t0>float(sys.argv[2]): print("time up at",hex(a)); break
    if m.state==0x1000 and m.prot&0xff in (2,4,8,0x20,0x40) and not m.prot&0x700:
        for x in range(m.base,m.base+m.size,S):
            l=min(S+64,m.base+m.size-x)
            if not k.ReadProcessMemory(h,C.c_void_p(x),b,C.c_size_t(l),C.byref(got)): continue
            d=memoryview(b)[:got.value].tobytes(); done+=got.value
            for tag,s,back in (("12-byte",sig,240),("4-byte",pair,80)):
                i=-1
                while (i:=d.find(s,i+1))>=0: hits.append((tag,x+i-back))
    a=m.base+m.size
print("read %.1f GB in %.0f s"%(done/2**30,time.time()-t0))

import collections
q=(C.c_char*3072)(); kinds=collections.Counter()
for tag,p in hits:
    if tag!="12-byte" or not k.ReadProcessMemory(h,C.c_void_p(p),q,C.c_size_t(3072),C.byref(got)): continue
    T=[struct.unpack_from("<3I",q.raw,i*12) for i in range(256)]; F=[struct.unpack_from("<3I",z,o+i*12) for i in range(256)]
    kinds.update({t[0] for t in T}); df=[i for i in range(256) if T[i]!=F[i]]
    if len(df)<30: print(hex(p),len(df),'differ',[(i,'%08x'%T[i][0]) for i in df[:12]],[hex(T[i][0]) for i in range(207,216)])
print("different kinds in all tables",len(kinds))
