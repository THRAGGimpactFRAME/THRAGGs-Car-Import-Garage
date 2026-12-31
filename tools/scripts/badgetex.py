"""badgetex.py <out.png> <car:material>...: the picture of a material, on grey, plus its see-through layer"""
import json,struct,sys,io,pathlib; import numpy as np; from PIL import Image,ImageDraw
o=[]
for a in sys.argv[2:]:
    c,m=a.split(":"); d=(pathlib.Path("cars")/c/"body.glb").read_bytes(); n=struct.unpack('<I',d[12:16])[0]; g=json.loads(d[20:20+n]); b=d[28+n:]; M=g['materials'][int(m)]
    t=M.get('pbrMetallicRoughness',{}).get('baseColorTexture'); im=g['images'][g['textures'][t['index']]['source']]; v=g['bufferViews'][im['bufferView']]; q=Image.open(io.BytesIO(b[v.get('byteOffset',0):v.get('byteOffset',0)+v['byteLength']])).convert("RGBA"); print(a,M['name'],q.size,M.get('alphaMode'),t.get('texCoord',0))
    e=Image.new("RGBA",q.size,(120,120,120,255)); e.alpha_composite(q); w=Image.new("RGB",(520,280),"white"); w.paste(e.convert("RGB").resize((256,256)),(0,20)); w.paste(q.getchannel("A").convert("RGB").resize((256,256)),(262,20)); ImageDraw.Draw(w).text((2,4),a+" "+M['name'][:40],fill="black"); o.append(w)
for f in ("cars/m240i/logo.png","cars/m240i/ring.png"):
    w=Image.new("RGB",(520,280),"white"); w.paste(Image.open(f).convert("RGBA").getchannel("A").convert("RGB").resize((256,256)),(0,20)); ImageDraw.Draw(w).text((2,4),f,fill="black"); o.append(w)
W=Image.new("RGB",(1560,280*((len(o)+2)//3)),"white"); [W.paste(w,(520*(i%3),280*(i//3))) for i,w in enumerate(o)]; W.save(sys.argv[1])
