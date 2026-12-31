"""rpflook.py <file.rpf>: headers of all archives inside an RPF (raw search) and the entry names of the outer one"""
import sys, struct, re
d=open(sys.argv[1],"rb").read(); print("size",len(d))
for m in re.finditer(b"7FPR",d):
    o=m.start()
    if o%512: continue
    n,s,mode=struct.unpack_from("<II4s",d,o+4); print(hex(o),"entries",n,"names",s,"mode",mode)
    if mode in (b"OPEN",bytes(4)) and n<5000: print("   ",d[o+16+16*n:o+16+16*n+s].replace(b"\0",b" ")[:600].decode("latin1"))
