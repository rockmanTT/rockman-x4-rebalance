"""RAM 덤프(2MB) 기반 MIPS R3000 역어셈블/참조 검색 도우미."""
import struct
import capstone

_cs = capstone.Cs(capstone.CS_ARCH_MIPS, capstone.CS_MODE_MIPS32 + capstone.CS_MODE_LITTLE_ENDIAN)
_cs.skipdata = True

BASE = 0x80000000


class Ram:
    def __init__(self, path):
        self.d = open(path, 'rb').read()

    def u8(self, a): return self.d[a & 0x1FFFFF]
    def u16(self, a): return struct.unpack_from('<H', self.d, a & 0x1FFFFF)[0]
    def s16(self, a): return struct.unpack_from('<h', self.d, a & 0x1FFFFF)[0]
    def u32(self, a): return struct.unpack_from('<I', self.d, a & 0x1FFFFF)[0]

    def dis(self, addr, n=32):
        o = addr & 0x1FFFFF
        lines = []
        for ins in _cs.disasm(self.d[o:o + n * 4], BASE | o):
            lines.append(f'{ins.address:08X}: {struct.unpack_from("<I", ins.bytes)[0]:08X}  {ins.mnemonic:8s} {ins.op_str}')
        return '\n'.join(lines)

    def xrefs(self, target, lo=0x10000, hi=0x200000):
        """lui+addiu/lw/sw 등으로 절대주소 target을 만드는 위치 탐색."""
        target &= 0xFFFFFFFF
        res = []
        d = self.d
        for o in range(lo, hi - 4, 4):
            w = struct.unpack_from('<I', d, o)[0]
            if w >> 26 != 0x0F:  # lui
                continue
            rt = (w >> 16) & 31
            hi16 = w & 0xFFFF
            for k in range(1, 12):
                w2 = struct.unpack_from('<I', d, o + 4 * k)[0]
                op = w2 >> 26
                if op in (0x08, 0x09, 0x20, 0x21, 0x23, 0x24, 0x25, 0x28, 0x29, 0x2B, 0x0D) and ((w2 >> 21) & 31) == rt:
                    imm = w2 & 0xFFFF
                    if op != 0x0D and imm & 0x8000:
                        imm -= 0x10000
                    if ((hi16 << 16) + imm) & 0xFFFFFFFF == target:
                        res.append(BASE | (o + 4 * k))
                if op == 0x0F and ((w2 >> 16) & 31) == rt:
                    break
        return res

    def calls(self, target, lo=0x10000, hi=0x200000):
        """jal target 호출 위치."""
        w = (0x03 << 26) | ((target & 0x0FFFFFFF) >> 2)
        pat = struct.pack('<I', w)
        res, i = [], self.d.find(pat, lo)
        while i != -1 and i < hi:
            if i % 4 == 0:
                res.append(BASE | i)
            i = self.d.find(pat, i + 1)
        return res
