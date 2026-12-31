"""windowsheet.py <name>...: the sheets of windowtest.sh"""
import sys; from PIL import Image,ImageDraw
N=sys.argv[1:]
for s in range(0,len(N),4):
    M=N[s:s+4]; W=Image.new("RGB",(6*400,len(M)*232)); d=ImageDraw.Draw(W)
    for r,n in enumerate(M):
        for j in range(6): im=Image.open(f"pictures/test/wt-{n}-{j}.png").convert("RGB"); w,h=im.size; W.paste(im.crop((int(w*.12),int(h*.12),int(w*.88),int(h*.88))).resize((398,224)),(400*j,232*r))
        d.text((6,232*r+4),n+" | shut, on its way, down, down from ahead, door open, shut again",fill=(255,60,200))
    W.save(f"tools/logs/check/windows-{s//4}.png")
