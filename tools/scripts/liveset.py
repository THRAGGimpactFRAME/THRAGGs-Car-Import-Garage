"""liveset.py <pid> <table address> part=kindhex ...: changes paint kinds in the finish table of our own chart car in the test copy; checks it is that table first"""
import ctypes as C, struct, sys
from ctypes import wintypes as W
k=C.WinDLL("kernel32",use_last_error=True); k.OpenProcess.restype=W.HANDLE
h=k.OpenProcess(0x1000|0x438,False,int(sys.argv[1])); assert h
buf=C.create_unicode_buffer(600); n=W.DWORD(600); k.QueryFullProcessImageNameW(h,0,buf,C.byref(n)); assert "RealCarBodies" in buf.value
at=int(sys.argv[2],16); q=(C.c_char*3072)(); got=C.c_size_t()
assert k.ReadProcessMemory(h,C.c_void_p(at),q,C.c_size_t(3072),C.byref(got)) and got.value==3072
z=open("appdata/Local/VehicleForge/Builds/rcb_trackhawk-r9hbv145/native/rcb_trackhawk_vehicleinfostr.zmt","rb").read(); o=115600-36*12
same=sum(q.raw[i*12:i*12+4]==z[o+i*12:o+i*12+4] for i in range(256)); assert same>190,same
for a in sys.argv[3:]:
    p,v=a.split("="); d=struct.pack("<I",int(v,16)); r=k.WriteProcessMemory(h,C.c_void_p(at+int(p)*12),d,C.c_size_t(4),C.byref(got)); print(p,v,"ok" if r else C.get_last_error())
