"""controls.py: reads the game's list of inputs from its exe FILE (never the running game) and names what RDR2-style names fit. Output: tools/logs/controls.txt"""
import mmap,struct,sys
def j(s):
    h=0
    for c in s.lower().encode(): h=(h+c)&0xffffffff; h=(h+(h<<10))&0xffffffff; h^=h>>6
    h=(h+(h<<3))&0xffffffff; h^=h>>11; return (h+(h<<15))&0xffffffff
f=open(str(__import__("places").game()/"game_scarlett_master.exe"),"rb"); m=mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ)
known=[0xA987235F,0xD2047988,0xB2F377E8,0x2277FAE9,0xADEAF48C,0xF2BB78BB]
at={}
for k in known:
    p=-1; L=[]
    while (p:=m.find(struct.pack("<I",k),p+1))>=0 and len(L)<60: L.append(p)
    at[k]=L; print(hex(k),len(L),[hex(x) for x in L[:12]])
base=0x6190040; T=[]; i=0
while len(T)<1400:
    v=struct.unpack_from("<I",m,base+4*i)[0]
    if v==0 and i>50 and struct.unpack_from("<I",m,base+4*i+4)[0]==0: break
    T.append(v); i+=1
S={v:i for i,v in enumerate(T)}
A="VEH FRONTEND GAME_MENU SHOP INTERACT INTERACTION CURSOR SCRIPT MENU PROMPT CONTEXT MELEE SPRINT JUMP UI HUD QUICK_SELECT PHONE CELLPHONE REPLAY MP MINIGAME PC PHOTO CREATOR MAP INSPECT RADIAL_MENU SELECT RADIO VEHICLE MODSHOP MOD_SHOP CAR DIALOG DIALOGUE POPUP ALERT CONFIRM GARAGE CUSTOMIZE".split()
B="ACCEPT CANCEL UP DOWN LEFT RIGHT SELECT BACK CONFIRM X Y RUP RDOWN RLEFT RRIGHT LB RB LT RT L3 R3 LS RS RS_UP TAB_LEFT TAB_RIGHT NAV_UP NAV_DOWN NAV_LEFT NAV_RIGHT OPTION EXTRA_OPTION AXIS_X AXIS_Y RIGHT_AXIS_X RIGHT_AXIS_Y BUY SELL SPECIAL_FORMAT ACCELERATE BRAKE ATTACK MOVE_LR MOVE_UD HORN HANDBRAKE EXIT HEADLIGHT OPEN CLOSE INFO TOGGLE LEADERBOARD SOCIAL_CLUB DELETE ENDSCREEN_ACCEPT SELECT_AXIS CONTINUE PRIMARY SECONDARY TERTIARY CHANGE_BET INSPECT_ZOOM INSPECT SCROLL_FORWARD SCROLL_BACKWARD SCROLL_UP SCROLL_DOWN SCROLL_LEFT SCROLL_RIGHT ENTER 1 2 3 4 A B C PAUSE PAUSE_ALTERNATE KEYBOARD_ACCEPT KEYBOARD_CANCEL MOUSE_ACCEPT LEFT_AXIS_X LEFT_AXIS_Y STICKY NEXT PREV PURCHASE EQUIP COMPARE APPLY REMOVE VIEW ZOOM ROTATE".split()
names={}
for a in A:
    for b in [""]+B:
        n="INPUT_"+a+("_"+b if b else "")
        if j(n) in S: names[S[j(n)]]=n
for b in B:
    if j("INPUT_"+b) in S: names[S[j("INPUT_"+b)]]="INPUT_"+b
open("tools/logs/controls.txt","w").write("\n".join("%d %08x %s"%(i,v,names.get(i,"")) for i,v in enumerate(T)))
print(len(T),"inputs,",len(names),"named"); print(" ".join("%d:%s"%(i,names[i][6:]) for i in sorted(names)))
