#!/bin/bash
# press.sh INPUT_NAME[:ms[:value]] | +seconds ... : gives inputs to the game from the inside of my test clone (no key goes to the window). 0.45 s between two inputs.
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; python -I - "${RSCRIPTS:-build/main/rehearsal/bin/scripts}/rcb_press.luau" "$@" <<'P'
import sys,time
def j(s):
    h=0
    for c in s.lower().encode(): h=(h+c)&0xffffffff; h=(h+(h<<10))&0xffffffff; h^=h>>6
    h=(h+(h<<3))&0xffffffff; h^=h>>11; return (h+(h<<15))&0xffffffff
t,rows=.3,[]
for a in sys.argv[2:]:
    if a[0]=="+": t+=float(a[1:]); continue
    p=a.split(":"); ms=float(p[1]) if len(p)>1 else 120; v=float(p[2]) if len(p)>2 else 1
    rows.append((t,t+ms/1000,j("INPUT_"+p[0]) if not p[0].startswith("0x") else int(p[0],16),v)); t+=ms/1000+.45
open(sys.argv[1],"w",newline="\n").write("--!strict\n-- test inputs, made by tools/scripts/press.sh\nlocal PAD = "+__import__("os").environ.get("PAD","0")+"\nlocal LIST: { { number } } = {\n"+"".join("\t{ %.2f, %.2f, 0x%08X, %.2f },\n"%r for r in rows)+"}\nlocal t = 0.0\nvise.on_tick(function(dt: number)\n\tt += dt\n\tfor _, r in LIST do\n\t\tif t >= r[1] and t < r[2] then\n\t\t\tlocal ok, was = pcall(vise.native.call, \"PAD::SET_CONTROL_VALUE_NEXT_FRAME\", \"i32,u32,f32->b\", PAD, r[3], r[4])\n\t\t\tif not r[5] then r[5] = 1; vise.log(\"rcb_press \" .. string.format(\"%08X\", r[3]) .. \" \" .. tostring(ok) .. \" \" .. tostring(was)) end\n\t\tend\n\tend\nend)\n")
time.sleep(t+1.2)
P
