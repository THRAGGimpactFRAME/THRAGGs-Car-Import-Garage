"""Print a `fit` command: fit.py name:number ... (number = which item of that slot)"""
import sys,collections
N={"rims":0x5fbd8e4d,"rims_rear":0xcd3c05e8,"tyres":0x85be39be,"tyres_rear":0xcdad26d9,"sidewall":0x1e262ed5,"size":0x39d5e253,"wsize":0x70cc453c,"width":0xaff34718,"camber":0x22102152,"calipers":0xe2f7859b,"calipers_rear":0xc98dbea6,"discs":0x814a6407,"suspension":0xe6de018f,"caliper_sticker":0xddb76582,"livery":0x805d8f10,"offset":0x6132676b,"wheels":0x975ac445,"windows":0xbf7dcc43,"finish":0xc22b0bd3,"rims_front":0xbb36e0ee}
by=collections.defaultdict(list)
for l in open(r"tools\logs\all-items.txt"): a,b=l.split(); by[int(b,16)].append(a)
print("probe probe.dll fit "+" ".join(f"{N[k]:x} {by[N[k]][int(i)]}" for k,i in (a.split(":") for a in sys.argv[1:])))
