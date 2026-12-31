"""sizes.py <min GB> <folder>...: size of each folder directly inside, links not followed; L = number of links to other folders, H = GB in files that also exist elsewhere (hard links, free nothing)"""
import os,sys,stat
from concurrent.futures import ThreadPoolExecutor
def walk(p):
    n=h=l=0; new=0; st=[p]
    while st:
        d=st.pop()
        try: it=list(os.scandir(d))
        except OSError: continue
        for e in it:
            try: s=e.stat(follow_symlinks=False)
            except OSError: continue
            if s.st_file_attributes&0x400: l+=1; continue
            if stat.S_ISDIR(s.st_mode): st.append(e.path)
            else:
                n+=s.st_size; new=max(new,s.st_mtime)
                if s.st_size>5e7 and os.stat(e.path).st_nlink>1: h+=s.st_size
    return n,h,l,new
import time
lim=float(sys.argv[1]); T=[os.path.join(r,x) for r in sys.argv[2:] for x in sorted(os.listdir(r)) if os.path.isdir(os.path.join(r,x))]
with ThreadPoolExecutor(12) as ex: R=list(zip(T,ex.map(walk,T)))
print("total %.1f GB"%(sum(r[1][0] for r in R)/1e9))
for p,(n,h,l,new) in sorted(R,key=lambda r:-r[1][0]):
    if n>=lim*1e9: print("%6.1f GB  H %5.1f  L %d  %s  %s"%(n/1e9,h/1e9,l,time.strftime("%d.%m %H:%M",time.localtime(new)),p))
