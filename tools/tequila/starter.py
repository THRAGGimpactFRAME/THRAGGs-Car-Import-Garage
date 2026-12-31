"""starter.py <tequila.exe> <its own tequila_native.dll> <our tequila_native.dll> <new exe>: tequila.exe writes its own engine back at every start unless the file's BLAKE3 is the one it carries. Puts ours in that place (64 letters). Refuses when the exe does not belong to the given engine; never touches the originals.
starter.py hash <file>: BLAKE3 of a file."""
import sys,struct
from pathlib import Path
import numpy as np
IV=np.array([0x6A09E667,0xBB67AE85,0x3C6EF372,0xA54FF53A,0x510E527F,0x9B05688C,0x1F83D9AB,0x5BE0CD19],np.uint32)
P=[2,6,3,10,7,0,4,13,1,11,12,5,9,14,15,8]
def comp(cv,m,t,bl,fl):   # all lanes at once: cv (8,n), m (16,n)
    n=m.shape[1]; t=np.broadcast_to(np.asarray(t,np.uint64),(n,)); v=[cv[i].copy() for i in range(8)]+[np.full(n,IV[i],np.uint32) for i in range(4)]+[(t&0xffffffff).astype(np.uint32),(t>>np.uint64(32)).astype(np.uint32),np.broadcast_to(np.asarray(bl,np.uint32),(n,)).copy(),np.broadcast_to(np.asarray(fl,np.uint32),(n,)).copy()]
    rot=lambda x,r:(x>>np.uint32(r))|(x<<np.uint32(32-r))
    def g(a,b,c,d,x,y):
        v[a]=v[a]+v[b]+x; v[d]=rot(v[d]^v[a],16); v[c]=v[c]+v[d]; v[b]=rot(v[b]^v[c],12)
        v[a]=v[a]+v[b]+y; v[d]=rot(v[d]^v[a],8); v[c]=v[c]+v[d]; v[b]=rot(v[b]^v[c],7)
    w=[m[i] for i in range(16)]
    for r in range(7):
        for i,q in enumerate(((0,4,8,12),(1,5,9,13),(2,6,10,14),(3,7,11,15),(0,5,10,15),(1,6,11,12),(2,7,8,13),(3,4,9,14))): g(*q,w[2*i],w[2*i+1])
        w=[w[i] for i in P]
    return np.stack([v[i]^v[i+8] for i in range(8)])
def blake3(b):
    n=max(1,(len(b)+1023)//1024); assert n>1
    a=np.frombuffer(b+bytes(n*1024-len(b)),'<u4').reshape(n,16,16); last=len(b)-(n-1)*1024
    cv=np.repeat(IV[:,None],n,1); ids=np.arange(n,dtype=np.uint64); full=np.full(n,1024); full[-1]=last
    for k in range(16):
        left=full-k*64; on=(left>0)|(k==0); bl=np.clip(left,0,64); fl=np.where(k==0,1,0)|np.where(left<=64,2,0)
        cv=np.where(on,comp(cv,a[:,k,:].T,ids,bl,fl),cv)
    while cv.shape[1]>2:
        n=cv.shape[1]; e=n//2*2; up=comp(np.repeat(IV[:,None],e//2,1),np.concatenate([cv[:,0:e:2],cv[:,1:e:2]]),0,64,4); cv=np.concatenate([up,cv[:,e:]],1)
    return comp(IV[:,None].copy(),np.concatenate([cv[:,:1],cv[:,1:2]]),0,64,4|8)[:,0].astype('<u4').tobytes().hex()
if __name__=="__main__":
    if sys.argv[1]=="hash": print(blake3(Path(sys.argv[2]).read_bytes())); sys.exit()
    exe,own,ours,new=map(Path,sys.argv[1:5]); b=exe.read_bytes(); old=b"tequila_native.dll"+blake3(own.read_bytes()).encode(); at=b.find(old)
    if at<0 or b.find(old,at+1)>=0: sys.exit("this tequila.exe does not carry that engine: nothing done")
    if new.exists(): sys.exit("the new file exists already")
    b=b[:at]+b"tequila_native.dll"+blake3(ours.read_bytes()).encode()+b[at+len(old):]; new.write_bytes(b); print("written, place",hex(at))
