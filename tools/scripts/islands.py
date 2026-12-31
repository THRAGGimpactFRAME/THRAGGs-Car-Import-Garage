"""islands.py <glb> <node> <material>: separate pieces of one mesh, with position (metres) and triangle count"""
import json,struct,sys,pathlib,numpy as np
src=pathlib.Path(__file__).with_name("leftover.py").read_text(encoding="utf-8"); code=src[src.index("T={"):src.index("parts=[]")]
def pieces(v,f):
    _,w=np.unique(np.round(v,4),axis=0,return_inverse=True); w=w.ravel(); q=w[f]; lab=np.arange(w.max()+1)
    while True:
        m=lab[q].min(1); new=lab.copy(); np.minimum.at(new,q.ravel(),np.repeat(m,3)); new=new[new]
        if (new==lab).all(): return lab[q[:,0]]
        lab=new
def nodes(g,b):
    ns=dict(np=np,g=g,b=b); exec(code,ns); out=[]
    def walk(i,m):
        x=g["nodes"][i]; m=m@ns["local"](x)
        if "mesh" in x: out.append((i,x,m))
        for k in x.get("children",[]): walk(k,m)
    for r in g["scenes"][g.get("scene",0)]["nodes"]: walk(r,np.eye(4))
    return ns["acc"],out
if __name__=="__main__":
    d=open(sys.argv[1],"rb").read(); n=struct.unpack_from("<I",d,12)[0]; g=json.loads(d[20:20+n]); acc,N=nodes(g,d[28+n:]); big=int(sys.argv[4]) if len(sys.argv)>4 else 20
    for i,x,m in N:
        if x.get("name")!=sys.argv[2]: continue
        for k,p in enumerate(g["meshes"][x["mesh"]]["primitives"]):
            if p["material"]!=int(sys.argv[3]): continue
            v=acc(p["attributes"]["POSITION"]); v=(np.c_[v,np.ones(len(v))]@m.T)[:,:3]; f=acc(p["indices"]).reshape(-1,3).astype(int); l=pieces(v,f)
            for a in np.unique(l):
                t=v[f[l==a]].reshape(-1,3)
                if (l==a).sum()>=big: print("prim",k,"piece",a,"tri",(l==a).sum(),"from",t.min(0).round(3).tolist(),"to",t.max(0).round(3).tolist())
