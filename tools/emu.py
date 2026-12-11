"""RAM 덤프 위에서 함수를 실행해 보는 간이 R3000 인터프리터 (디버깅용).

사용: Emu(ram_bytes).call(addr, a0=..., a1=...) -> (v0, steps, trace)
지연 슬롯·로드 지연은 근사(로드 즉시 반영). 범위를 벗어난 접근/무한 루프를 잡는 용도.
"""
import struct

MASK = 0xFFFFFFFF


def s32(x):
    x &= MASK
    return x - (1 << 32) if x & 0x80000000 else x


class Emu:
    def __init__(self, ram):
        self.m = bytearray(ram)
        self.sp = bytearray(0x400)  # 스크래치패드 0x1F800000
        self.r = [0] * 32
        self.hi = self.lo = 0
        self.log = []
        self.stubs = {0x80015440}                 # 효과음 등: 실행하지 않고 즉시 복귀
        self.stub_ranges = [(0x800D0000, 0x80100000)]  # PsyQ 라이브러리 영역

    def _a(self, a, n=1):
        a &= MASK
        assert a % n == 0, f'정렬 오류 {a:08X} (크기 {n})'
        if a >> 24 == 0x1F:  # scratchpad
            return None
        assert (a & 0x1FFFFFFF) < 0x200000 and (a >> 29) in (0, 4, 5), f"잘못된 주소 {a:08X}"
        return a & 0x1FFFFF

    def ld(self, a, n, signed=False):
        o = self._a(a, n)
        if o is None:
            s = a & 0x3FF
            v = int.from_bytes(self.sp[s:s + n], 'little')
        else:
            v = int.from_bytes(self.m[o:o + n], 'little')
        if signed and v >> (8 * n - 1):
            v -= 1 << (8 * n)
        return v & MASK

    def st(self, a, n, v):
        o = self._a(a, n)
        if o is None:
            s = a & 0x3FF
            self.sp[s:s + n] = (v & ((1 << (8 * n)) - 1)).to_bytes(n, 'little')
            return
        self.m[o:o + n] = (v & ((1 << (8 * n)) - 1)).to_bytes(n, 'little')
        self.log.append((a, n, v & ((1 << (8 * n)) - 1)))

    def call(self, pc, a0=0, a1=0, a2=0, a3=0, max_steps=200000, stop=()):
        R = self.r
        R[4], R[5], R[6], R[7] = a0, a1, a2, a3
        R[29] = 0x801FFE00
        R[31] = 0xDEADBEE0
        npc = pc + 4
        steps = 0
        trace = []
        self.trace = trace
        pend = None  # 로드 지연: (레지스터, 값) - 다음 명령 실행 후 반영
        while steps < max_steps:
            if pc == 0xDEADBEE0:
                if pend:
                    R[pend[0]] = pend[1]
                return R[2], steps, trace
            if pc in stop:
                return ('stop', pc), steps, trace
            if (pc & 0x1FFFFFFF) < 0xE000 or (pc & 0xFFF00000) == 0xBFC00000 or pc in self.stubs                     or any(lo <= pc < hi for lo, hi in self.stub_ranges):
                # 커널/BIOS/라이브러리 호출은 실행하지 않고 즉시 복귀 (v0 = 0)
                R[2] = 0
                if pc == R[31]:
                    raise RuntimeError(f'스텁 복귀 루프 @ {pc:08X}')
                pc, npc = R[31], R[31] + 4
                steps += 1
                continue
            w = self.ld(pc, 4)
            trace.append(pc)
            if len(trace) > 64:
                trace.pop(0)
            cur, pc, npc = pc, npc, npc + 4
            op, rs, rt, rd = w >> 26, (w >> 21) & 31, (w >> 16) & 31, (w >> 11) & 31
            sh, fn, imm = (w >> 6) & 31, w & 63, w & 0xFFFF
            simm = imm - 0x10000 if imm & 0x8000 else imm
            def setr(i, v):
                if i:
                    R[i] = v & MASK
            cur_pend, pend = pend, None
            def ldr(i, v):
                nonlocal pend
                pend = (i, v & MASK) if i else None
            if op == 0:
                if fn == 0x00: setr(rd, R[rt] << sh)
                elif fn == 0x02: setr(rd, R[rt] >> sh)
                elif fn == 0x03: setr(rd, s32(R[rt]) >> sh)
                elif fn == 0x04: setr(rd, R[rt] << (R[rs] & 31))
                elif fn == 0x06: setr(rd, R[rt] >> (R[rs] & 31))
                elif fn == 0x07: setr(rd, s32(R[rt]) >> (R[rs] & 31))
                elif fn == 0x08: npc = R[rs]
                elif fn == 0x09: setr(rd, cur + 8); npc = R[rs]
                elif fn == 0x10: setr(rd, self.hi)
                elif fn == 0x12: setr(rd, self.lo)
                elif fn == 0x18:
                    p = s32(R[rs]) * s32(R[rt]); self.lo, self.hi = p & MASK, (p >> 32) & MASK
                elif fn == 0x19:
                    p = R[rs] * R[rt]; self.lo, self.hi = p & MASK, (p >> 32) & MASK
                elif fn == 0x1A:
                    a, b = s32(R[rs]), s32(R[rt])
                    if b:
                        q = abs(a) // abs(b) * (1 if (a < 0) == (b < 0) else -1)
                        self.lo, self.hi = q & MASK, (a - q * b) & MASK
                elif fn == 0x1B:
                    if R[rt]:
                        self.lo, self.hi = R[rs] // R[rt], R[rs] % R[rt]
                elif fn in (0x20, 0x21): setr(rd, R[rs] + R[rt])
                elif fn in (0x22, 0x23): setr(rd, R[rs] - R[rt])
                elif fn == 0x24: setr(rd, R[rs] & R[rt])
                elif fn == 0x25: setr(rd, R[rs] | R[rt])
                elif fn == 0x26: setr(rd, R[rs] ^ R[rt])
                elif fn == 0x27: setr(rd, ~(R[rs] | R[rt]))
                elif fn == 0x2A: setr(rd, int(s32(R[rs]) < s32(R[rt])))
                elif fn == 0x2B: setr(rd, int(R[rs] < R[rt]))
                elif fn in (0x0C, 0x0D): pass  # syscall/break: 무시
                else: raise RuntimeError(f'미지원 SPECIAL {fn:#x} @ {cur:08X}')
            elif op == 1:
                c = s32(R[rs]) < 0 if rt in (0, 16) else s32(R[rs]) >= 0
                if rt in (16, 17): setr(31, cur + 8)
                if c: npc = pc + (simm << 2)
            elif op == 2: npc = (pc & 0xF0000000) | ((w & 0x3FFFFFF) << 2)
            elif op == 3: setr(31, cur + 8); npc = (pc & 0xF0000000) | ((w & 0x3FFFFFF) << 2)
            elif op == 4:
                if R[rs] == R[rt]: npc = pc + (simm << 2)
            elif op == 5:
                if R[rs] != R[rt]: npc = pc + (simm << 2)
            elif op == 6:
                if s32(R[rs]) <= 0: npc = pc + (simm << 2)
            elif op == 7:
                if s32(R[rs]) > 0: npc = pc + (simm << 2)
            elif op in (8, 9): setr(rt, R[rs] + simm)
            elif op == 10: setr(rt, int(s32(R[rs]) < simm))
            elif op == 11: setr(rt, int(R[rs] < (simm & MASK)))
            elif op == 12: setr(rt, R[rs] & imm)
            elif op == 13: setr(rt, R[rs] | imm)
            elif op == 14: setr(rt, R[rs] ^ imm)
            elif op == 15: setr(rt, imm << 16)
            elif op == 0x20: ldr(rt, self.ld(R[rs] + simm, 1, True))
            elif op == 0x21: ldr(rt, self.ld(R[rs] + simm, 2, True))
            elif op == 0x23: ldr(rt, self.ld(R[rs] + simm, 4))
            elif op == 0x24: ldr(rt, self.ld(R[rs] + simm, 1))
            elif op == 0x25: ldr(rt, self.ld(R[rs] + simm, 2))
            elif op == 0x28: self.st(R[rs] + simm, 1, R[rt])
            elif op == 0x29: self.st(R[rs] + simm, 2, R[rt])
            elif op == 0x2B: self.st(R[rs] + simm, 4, R[rt])
            elif op == 0x12: pass  # COP2 (GTE) 무시
            elif op in (0x10,): pass
            else:
                raise RuntimeError(f'미지원 op {op:#x} @ {cur:08X}')
            if cur_pend and not (pend and pend[0] == cur_pend[0]) and not (op == 0 and fn in (0x20, 0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27, 0x2A, 0x2B, 0, 2, 3, 4, 6, 7, 0x10, 0x12, 9) and rd == cur_pend[0]) and not (op in range(8, 16) and rt == cur_pend[0]):
                R[cur_pend[0]] = cur_pend[1]
            steps += 1
        raise RuntimeError(f'무한 루프 의심 (steps={steps}), 최근 PC: ' + ' '.join(f'{p:08X}' for p in trace[-16:]))
