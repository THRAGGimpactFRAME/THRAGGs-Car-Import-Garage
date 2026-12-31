"""names.py: guess the words behind the game's name hashes (materials MAT, color slots SLOT, all slots ALL)"""
import numpy as np, sys, time
np.seterr(all="ignore"); u=np.uint32
def feed(h,s):
    for b in s.encode(): h=h+u(b); h=h+(h<<u(10)); h=h^(h>>u(6))
    return h
def fin(h): h=h+(h<<u(3)); h=h^(h>>u(11)); return h+(h<<u(15))
U="54d80c3f 80335341 68631cb6 42725904 ba1bc026 03730e15 1ecfc4ce 653cd1a7 3e1a1c58 cafc226f 4030cd4e 258bce24 73f28be6 ea45bdf1 2addb2f6 281795fd 1ae012fb 87966a6b a1d46c55 b3f3793e c274c82d b849aa9d e8971e4b 6fe585fc 2ddf822e 2a13d29a 5015ed7c 9dc48778 a4a56fb8 97bc55e6 e9559bc7 6a497532 fabf9bbe 8f58f18c e5194973 73796693 de85c472 f3b15bc2 8e0e0420 42dcc4c6 070f2eb7 9d1f8d25".split()
S="1966440b 25a87527 32a87bf6 3ff7d4b1 4240f27e 5dea4cac 6333473d 7eb78bc5 838441f1 8ac08784 a00e9bb6".split()
T={int(x,16):"MAT" for x in U}; T.update({int(x,16):"SLOT" for x in S})
W="""paint paint1 paint2 paint3 paint4 paint5 paint6 carpaint primary secondary tertiary colour color colours livery decal sticker wrap interior int ext exterior trim accent dash dashboard seat seats stitch stitching leather leather1 leather2 suede fabric cloth carpet alcantara vinyl rim rims wheel wheels hub spoke lip barrel caliper calipers brake disc discs tyre tyres tire smoke neon underglow headlight headlights taillight taillights xenon light lights lamp led window windows windscreen tint glass body bodywork roof bonnet hood main pearl pearlescent chrome plastic metal rubber engine exhaust chassis frame carbon fibre fiber vehicle veh mat material mtl base type front rear left right side badge emblem logo grille mirror mirrors spoiler wing bumper skirt splitter diffuser underbody horn decal stripe stripes number numbers plate numberplate screen rollcage roll cage bolt bolts nut nuts wheelnut wheel_nut lugnut cover dirt mud rust worn used old new default generic black white grey gray red blue green yellow orange brown silver gold dark light matte gloss glossy satin shiny rough smooth brushed polished cast steel aluminium aluminum iron copper brass titanium wood bare raw painted powder coat coated anodised anodized 1 2 3 4 5 6 7 8 01 02 03 04 05 06 a b c d mod kit custom item valve block cover pipe hose turbo filter intake intakes manifold spring springs shock suspension strut arm belt belts seatbelt seatbelts harness steering steeringwheel gear gearstick knob handle door doors boot trunk bar bars bullbar rack roofrack aerial antenna reflector emissive unlit paintable tintable parts part detail details inner outer top bottom upper lower misc extra extras sidewall text letter letters lettering outline print tread under inside backing back base1 base2 mesh net grill lens clear smoked plate_text sign tow hook hydraulics hydraulic audio speaker speakers subwoofer sound tank nitrous nos bottle fuel tarp canvas soft softtop hardtop convertible fuzzy fur dice ornament plush paint_1 paint_2 1st 2nd 3rd""".split()
W=list(dict.fromkeys(W)); keys=np.array(sorted(T),dtype=u); t0=time.time()
def hits(h,name):
    k=fin(h); i=np.flatnonzero(np.isin(k,keys))
    for q in i: print(T[int(k[q])],"%08x"%int(k[q]),repr(name(q)),flush=True)
z=np.zeros(1,u); one=np.concatenate([feed(z,w) for w in W]); 
for a,w in enumerate(W):
    if int(fin(one[a:a+1])[0]) in T: print("one",hex(int(fin(one[a:a+1])[0])),w)
for sep in ("_"," ",""):
    two=np.concatenate([feed(one,sep+w) for w in W]); nm=lambda q,s=sep:W[q%len(W)]+s+W[q//len(W)]
    hits(two,nm)
    for w in W+["colour"]:
        for s2 in {sep,""}:
            if time.time()-t0>100: sys.exit("time")
            hits(feed(two,s2+w),lambda q,s=sep,w=w,s2=s2:W[q%len(W)]+s+W[q//len(W)]+s2+w)
