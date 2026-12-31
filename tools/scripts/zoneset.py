"""zoneset.py <pid> <car address> [part=kindhex ...]: shows or changes the paint numbers 200-255 of this car model in the test copy"""
import ctypes as C, struct, sys
from ctypes import wintypes as W
k=C.WinDLL("kernel32",use_last_error=True); k.OpenProcess.restype=W.HANDLE
h=k.OpenProcess(0x1438,False,int(sys.argv[1])); assert h
buf=C.create_unicode_buffer(600); n=W.DWORD(600); k.QueryFullProcessImageNameW(h,0,buf,C.byref(n)); assert "RealCarBodies" in buf.value
got=C.c_size_t()
def rd(a,n):
    b=(C.c_char*n)(); assert k.ReadProcessMemory(h,C.c_void_p(a),b,C.c_size_t(n),C.byref(got)),hex(a); return b.raw
q=lambda a:struct.unpack("<Q",rd(a,8))[0]
d=q(q(q(int(sys.argv[2],16)+0x20)+0x140)+0x10); at,row=q(d+0x188),q(d+0x198); T=rd(at,3072); w=struct.unpack("<768I",T); assert w[1]==0xbbe2b9fd,hex(w[1])
print("table",hex(at)," ".join("%d=%08x"%(i,w[i*3]) for i in range(205,218)))
print("other words that differ:",[(i,"%08x %08x"%w[i*3+1:i*3+3]) for i in range(256) if w[i*3+1:i*3+3]!=(0xbbe2b9fd,0xe4df46d5)][:8])
r=struct.unpack("<256H",rd(row,512)); print("rows",hex(row),r[205:218])
for a in sys.argv[3:]:
    p,v=a.split("=")
    if v[0]=="r":   # 63-255=r824: paint rows, used by the next car that spawns
        lo,hi=(p.split("-")+[p])[:2]; n=int(hi)-int(lo)+1; print(a,bool(k.WriteProcessMemory(h,C.c_void_p(row+2*int(lo)),struct.pack("<%dH"%n,*[int(v[1:])]*n),C.c_size_t(2*n),C.byref(got)))); continue
    if 1: pass
    print(a,bool(k.WriteProcessMemory(h,C.c_void_p(at+12*int(p)),struct.pack("<I",int(v,16)),C.c_size_t(4),C.byref(got))))
