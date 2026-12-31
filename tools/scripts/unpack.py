"""Keep the readable parts of a GTA V car: unpack.py <download folder> <out folder>"""
import sys; from pathlib import Path; import xml.etree.ElementTree as ET
R=Path(__file__).resolve().parents[2]; F=R/"src/vehicle-forge"; sys.path[:0]=[str(F),str(F/"studio"),str(F/"compiler"),str(F/"research")]
from gta5_archive import discover; from gta5_convert import models,resources,read_source,built_in
files=discover(Path(sys.argv[1]).resolve()); key=list(models(files))[0][0]; name,parts,row,_=resources(files,key); out=Path(sys.argv[2]).resolve()
for n,d in parts.items(): (out/n).write_bytes(d)
print(name,{n:len(d) for n,d in parts.items()}); root=read_source(parts,out)      # pictures as 0.dds.., their names in textures.json
if built_in(): (out/"model.yft.xml").write_bytes(ET.tostring(root,"utf-8"))      # names, joints, materials, lamps; the old reader (RCB_READER=old) writes the points too
