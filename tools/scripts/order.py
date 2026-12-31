"""order.py <slot hash> [step]: items of one slot in catalogue order, from tools/logs/dump.txt"""
import sys
r=[l.split() for l in open(r"tools\logs\dump.txt")]
print(*[a[0] for a in sorted((x for x in r if x[1]==sys.argv[1]),key=lambda x:int(x[8]+x[7].zfill(8),16))][::int(sys.argv[2]) if len(sys.argv)>2 else 1])
