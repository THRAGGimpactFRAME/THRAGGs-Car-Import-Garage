"""gamedis.py <rva hex> [lines]: disassembles the game's exe FILE at this place (reading only; never touches the running game). Needs the system python (capstone)."""
import sys, struct
from capstone import Cs, CS_ARCH_X86, CS_MODE_64
EXE = str(__import__("places").game()/"game_scarlett_master.exe")
f = open(EXE, "rb"); h = f.read(4096); pe = struct.unpack_from("<I", h, 60)[0]; n, o = struct.unpack_from("<H", h, pe+6)[0], struct.unpack_from("<H", h, pe+20)[0]
S = [struct.unpack_from("<IIII", h, pe+24+o+40*i+8) for i in range(n)]
def raw(rva, size):
    for vs, va, rs, ro in S:
        if va <= rva < va+max(vs, rs): f.seek(ro+rva-va); return f.read(size)
    return b""
if __name__ == "__main__":
    rva = int(sys.argv[1], 16); rva -= 0x140000000 if rva >= 0x140000000 else 0; lim = int(sys.argv[2]) if len(sys.argv) > 2 else 60
    if "-s" in sys.argv: print([(hex(a), hex(b), hex(c), hex(d)) for a, b, c, d in S])
    for k, i in enumerate(Cs(CS_ARCH_X86, CS_MODE_64).disasm(raw(rva, 16*lim), 0x140000000+rva)):
        if k >= lim: break
        print(f"{i.address:x}  {i.mnemonic} {i.op_str}")
        if i.mnemonic in ("int3",): break
