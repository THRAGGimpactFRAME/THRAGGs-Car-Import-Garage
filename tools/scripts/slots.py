"""slots.py <build> <material>...: what the finished car file (closest detail) holds for a material: base material, pictures, numbers, extra vertex channels"""
import sys,struct,json,hashlib,glob
sys.path.append("src/vehicle-forge/compiler")
b=sys.argv[1]; R=f"appdata/Local/VehicleForge/Builds/{b}"; n=b.split("-")[0]; D=open(f"{R}/native/{n}_hi.zft","rb").read(); vs,ps=(x&~15 for x in struct.unpack_from("<II",D,8)); V=D[16:16+vs]; P=D[16+vs:]
p=lambda at: struct.unpack_from("<Q",V,at)[0]-0x50000000
draw=p(24); grp=p(draw+16); tab=p(grp+16); N=struct.unpack_from("<H",V,grp+24)[0]; A=json.load(open(f"{R}/resources/import.json"))["sourceAppearance"]; base=N-len(A["materials"]); model=p(p(p(draw+80))); ng=struct.unpack_from("<H",V,model+16)[0]; slots=struct.unpack_from(f"<{ng}H",V,p(model+32)); print(b,"materials",N,"first own",base)
for m in map(int,sys.argv[2:]):
    s=p(tab+8*(base+m)); info=p(s+32); blk=p(s+8); sl=p(s+16); print("mat",m,A["materials"][m]["name"][-28:],"family",hex(struct.unpack_from("<I",V,s)[0]),"head",V[s+4:s+8].hex(),V[s+24:s+32].hex(),V[s+40:s+64].hex())
    for j in range(V[info+1]):
        v=struct.unpack_from("<Q",V,sl+8*j)[0]
        if v:
            t=v-0x50000000
            if 0<=t<len(V): q=struct.unpack_from("<Q",V,t+24)[0]-0x60000000; print("   picture",j,V[t:t+24].hex(),"at",hex(q),"data",P[q:q+16].hex() if 0<=q<len(P) else "?",V[t+48:t+72].hex())
            else: print("   picture",j,"outside",hex(v))
        else: print("   picture",j,"-")
    print("   numbers",hashlib.md5(V[blk+8*V[info]:sl]).hexdigest()[:8],[round(x,3) if abs(x)<1e4 else "big" for x in struct.unpack_from(f"<{(sl-blk)//4-2*V[info]}f",V,blk+8*V[info])][:60])
    for i,k in enumerate(slots):
        if k-base!=m: continue
        vb=p(p(p(model+8)+8*i)+8); st=struct.unpack_from("<Q",V,vb+24)[0]-0x60000000; ct=struct.unpack_from("<Q",V,p(vb+64)+312)[0]>>10; o=[]
        for c in range(24):
            w=struct.unpack_from("<I",P,st+4*c)[0]
            if w&255 and w>>8: o.append((c,hex(w&255),P[st+2*(w>>8):st+2*(w>>8)+8].hex()))
        print("   part",i,"points",ct,o); break
