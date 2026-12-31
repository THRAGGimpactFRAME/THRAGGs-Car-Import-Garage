"""standins.py: parts of the slot 46268fee (liveries) that have their own name label and don't belong to the car in the test clone -> tools/logs/cand.txt: part product label words"""
import collections
R="tools/logs/"
W=dict(l.rstrip("\n").split(" ",1) for l in open(R+"words-products.txt",encoding="utf-8",errors="replace") if " " in l); W={k.zfill(8):v for k,v in W.items()}
ui={}
for l in open(R+"uidata.txt"):
    q=[x.split() for x in l.split("|")]; ui[q[0][0].zfill(8)]={e[0]:e[1].zfill(8) for e in q[1:]}
P=[l.split() for l in open(R+"products.txt")]; own=set(l.split()[1].zfill(8) for l in open(R+"car-items.txt"))
slot={l.split()[0].zfill(8):l.split()[1] for l in open(R+"all-items.txt")}
lab=collections.Counter(ui.get(p[0],{}).get("73186832") for p in P); out=[]
for p in P:
    u=ui.get(p[0],{}); n=u.get("73186832")
    if n and lab[n]==1 and n in W and slot.get(p[4])=="46268fee" and p[4] not in own: out.append((p[4],p[0],n,u.get("1e32a1bb"),W[n]))
open(R+"cand.txt","w",encoding="utf-8").writelines(" ".join(o)+"\n" for o in out); print(len(out),"candidates")
