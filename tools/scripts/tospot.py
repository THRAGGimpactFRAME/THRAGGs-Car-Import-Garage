# tospot.py "<answer of 'probe where'>": the next hop (at most 140 m) to the fixed test spot on the road, then 1 when it gets there
import sys
p=[float(v) for v in sys.argv[1].split()[1:4]]; t=[-71.9,-931.8,9.7]; d=[t[i]-p[i] for i in range(3)]; n=sum(v*v for v in d)**.5; k=min(1,140/n) if n else 1
print(" ".join("%.1f"%(v*k) for v in d), int(n<=140))
