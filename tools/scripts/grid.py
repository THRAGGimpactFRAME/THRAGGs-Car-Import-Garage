"""grid.py <out.png> <car>...: the previews of several cars in one picture"""
import sys; from PIL import Image, ImageDraw
P=[]
for c in sys.argv[2:]:
    im=Image.open(f"cars/{c}/preview.png").convert("RGB"); im=im.resize((900,int(im.height*900/im.width))); ImageDraw.Draw(im).text((8,6),c,fill="black"); P.append(im)
r=(len(P)+1)//2; W=Image.new("RGB",(1806,r*P[0].height),"white")
for i,im in enumerate(P): W.paste(im,(906*(i%2),P[0].height*(i//2)))
W.save(sys.argv[1])
