"""List parts and materials of a converted car. usage: parts.py <vehicle.glb>"""
import json,struct,sys
d=open(sys.argv[1],'rb').read(); n=struct.unpack('<I',d[12:16])[0]; g=json.loads(d[20:20+n]); use={}; tri={}
for x in g['nodes']:
    if 'mesh' in x:
        for p in g['meshes'][x['mesh']]['primitives']:
            c=g['accessors'][p['indices']]['count']//3; use.setdefault(p['material'],{}); use[p['material']][x['name']]=use[p['material']].get(x['name'],0)+c; tri[x['name']]=tri.get(x['name'],0)+c
print('PARTS',tri)
for i,m in enumerate(g['materials']):
    p=m.get('pbrMetallicRoughness',{}); print(i,m['name'][:50],m.get('alphaMode',''),p.get('baseColorFactor'),'tex' if 'baseColorTexture' in p else '-',dict(sorted(use.get(i,{}).items(),key=lambda k:-k[1])[:5]))
