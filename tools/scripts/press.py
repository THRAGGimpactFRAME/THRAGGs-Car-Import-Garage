"""press.py [pad=N] INPUT_NAME[:ms[:value]] | +seconds ... : gives inputs to the game from the inside of my test clone (no key goes to its window). 0.45 s between two. pad 0 = player, 1, 2 = menus."""
import sys,time
def j(s):
    h=0
    for c in s.lower().encode(): h=(h+c)&0xffffffff; h=(h+(h<<10))&0xffffffff; h^=h>>6
    h=(h+(h<<3))&0xffffffff; h^=h>>11; return (h+(h<<15))&0xffffffff
t,rows,pad=.3,[],2
for a in sys.argv[1:]:
    if a[0]=="+": t+=float(a[1:]); continue
    if a.startswith("pad="): pad=int(a[4:]); continue
    p=a.split(":"); ms=float(p[1]) if len(p)>1 else 120; v=float(p[2]) if len(p)>2 else 1
    rows.append((t,t+ms/1000,j("INPUT_"+p[0]) if not p[0].startswith("0x") else int(p[0],16),v,pad)); t+=ms/1000+.45
body="".join("\t{ %.2f, %.2f, 0x%08X, %.2f, %d },\n"%r for r in rows)
open("build/main/rehearsal/bin/scripts/rcb_press.luau","w",newline="\n").write('''--!strict
-- test inputs, made by tools/scripts/press.py
local LIST: { { number } } = {
'''+body+'''}
local t = 0.0
vise.on_tick(function(dt: number)
	t += dt
	for _, r in LIST do
		if t >= r[1] and t < r[2] then
			pcall(vise.native.call, "PAD::SET_CONTROL_VALUE_NEXT_FRAME", "i32,u32,f32->b", r[5], r[3], r[4])
		end
	end
end)
''')
time.sleep(t+1.0)
