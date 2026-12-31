"""rundis.py <rva hex> [lines]: disassembles the runner's exe FILE at this place (reading only). Needs the system python (capstone)."""
import sys, struct
from capstone import Cs, CS_ARCH_X86, CS_MODE_64
EXE = r"build\main\rehearsal\bin\larp.exe"
f = open(EXE, "rb"); h = f.read(4096); pe = struct.unpack_from("<I", h, 60)[0]; n, o = struct.unpack_from("<H", h, pe+6)[0], struct.unpack_from("<H", h, pe+20)[0]
S = [struct.unpack_from("<IIII", h, pe+24+o+40*i+8) for i in range(n)]
def raw(rva, size):
    for vs, va, rs, ro in S:
        if va <= rva < va+max(vs, rs): f.seek(ro+rva-va); return f.read(size)
    return b""
if __name__ == "__main__":
    a = int(sys.argv[1], 16); k = int(sys.argv[2]) if len(sys.argv) > 2 else 60
    for i in list(Cs(CS_ARCH_X86, CS_MODE_64).disasm(raw(a, k*12), a))[:k]: print(f"{i.address:x}  {i.mnemonic} {i.op_str}")
