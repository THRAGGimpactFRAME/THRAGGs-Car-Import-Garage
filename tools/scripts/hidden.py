"""hidden.py: products of parts that fit the car in the test clone, have their own name label, and whose slot has no page in the mod shops"""
import collections,sys
R="tools/logs/"
W={l.split(" ",1)[0].zfill(8):l.rstrip("\n").split(" ",1)[1] for l in open(R+"words-products.txt",encoding="utf-8",errors="replace") if " " in l}
ui={}
for l in open(R+"uidata.txt"):
    q=[x.split() for x in l.split("|")]; ui[q[0][0].zfill(8)]={e[0]:e[1].zfill(8) for e in q[1:]}
lab=collections.Counter(v.get("73186832") for v in ui.values()); S={l.split()[0].zfill(8):l.split()[1].zfill(8) for l in open(R+"all-items.txt")}
own=set(l.split()[1].zfill(8) for l in open(R+(sys.argv[1] if len(sys.argv)>1 else "car-items.txt"))); M={l.split()[0].zfill(8):int(l.split()[2],16) for l in open(R+"masks.txt")}
leaf=set(l.split()[2].zfill(8) for l in open(R+"labels.txt",encoding="utf-8",errors="replace") if l.split()[0] in("497f3bbe","676bdeec"))
c=collections.defaultdict(list)
for l in open(R+"products.txt"):
    p=l.split(); n=ui.get(p[0],{}).get("73186832"); s=S.get(p[4])
    if n in W and s and p[4] in own: c[(s,s in leaf)].append((p[0],n,W[n],[b for b in range(48) if M[p[4]]>>b&1],lab[n]))
for (s,t),v in sorted(c.items(),key=lambda x:(x[0][1],-len(x[1]))):
    if not t: print(s,"NO PAGE",len(v),"own label",sum(x[4]==1 for x in v),[(x[2],x[3]) for x in v[:3]])
print("slots with a page",sum(t for s,t in c),"without",sum(not t for s,t in c))
