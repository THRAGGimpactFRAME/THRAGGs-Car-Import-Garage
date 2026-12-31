import sys,re
from collections import defaultdict
S=defaultdict(list)
for l in open(sys.argv[1]):
    m=re.match(r"item (\w+) slot (\w+) (rgb|none) (-?\d+),(-?\d+),(-?\d+)",l)
    if m: S[m[2]].append((m[1],m[3],tuple(map(int,m.groups()[3:]))))
for k,v in S.items():
    print(k,len(v),"no rgb",sum(x[1]=="none" for x in v))
    for n,t in dict(red=(200,10,10),green=(10,180,10),blue=(10,30,220),yellow=(240,220,10),white=(250,250,250),magenta=(230,20,200)).items():
        b=min((x for x in v if x[1]=="rgb"),key=lambda x:sum((a-c)**2 for a,c in zip(x[2],t)),default=None); print("  ",n,b)
    print("   current:",[x for x in v if x[0] in ("5a7e41de","4f348581")])
