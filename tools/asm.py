"""패치용 최소 MIPS R3000 어셈블러. asm(addr, [문자열...]) -> bytes

지원: nop, move, li(16bit), lui, addiu, andi, ori, xori, slti, sltiu,
      lb, lbu, lh, lhu, lw, sb, sh, sw, addu, subu, and, or, slt, sltu, sll, sra, srl,
      beq, bne, beqz, bnez, blez, bgtz, bltz, bgez, j, jal, jr, jalr
라벨: 'name:' 정의, 분기/점프 대상에 라벨 또는 0x주소.
"""
import re
import struct

REGS = {n: i for i, n in enumerate(
    'zero at v0 v1 a0 a1 a2 a3 t0 t1 t2 t3 t4 t5 t6 t7 s0 s1 s2 s3 s4 s5 s6 s7 t8 t9 k0 k1 gp sp fp ra'.split())}

I_ARITH = {'addiu': 9, 'slti': 10, 'sltiu': 11, 'andi': 12, 'ori': 13, 'xori': 14}
MEM = {'lb': 0x20, 'lh': 0x21, 'lw': 0x23, 'lbu': 0x24, 'lhu': 0x25, 'sb': 0x28, 'sh': 0x29, 'sw': 0x2B}
R3 = {'addu': 0x21, 'subu': 0x23, 'and': 0x24, 'or': 0x25, 'xor': 0x26, 'slt': 0x2A, 'sltu': 0x2B}
SHIFT = {'sll': 0, 'srl': 2, 'sra': 3}


def _r(s):
    return REGS[s.strip().lstrip('$')]


def _imm(s, labels=None):
    s = s.strip()
    if labels and s in labels:
        return labels[s]
    return int(s, 0)


def asm(addr, lines):
    # 1차: 라벨 수집
    labels, code, pc = {}, [], addr
    for ln in lines:
        ln = ln.split('#')[0].strip()
        if not ln:
            continue
        if ln.endswith(':'):
            labels[ln[:-1]] = pc
            continue
        code.append((pc, ln))
        pc += 4
    out = b''
    for pc, ln in code:
        out += struct.pack('<I', _enc(pc, ln, labels))
    return out


def _enc(pc, ln, L):
    m = ln.split(None, 1)
    op = m[0]
    a = [x.strip() for x in m[1].split(',')] if len(m) > 1 else []

    def br(target):
        off = (_imm(target, L) - (pc + 4)) >> 2
        assert -0x8000 <= off < 0x8000, ln
        return off & 0xFFFF

    if op == 'nop':
        return 0
    if op == 'move':
        return (_r(a[1]) << 21) | (_r(a[0]) << 11) | 0x21
    if op == 'li':
        v = _imm(a[1]) & 0xFFFF
        return (9 << 26) | (_r(a[0]) << 16) | v
    if op == 'lui':
        return (15 << 26) | (_r(a[0]) << 16) | (_imm(a[1]) & 0xFFFF)
    if op in I_ARITH:
        return (I_ARITH[op] << 26) | (_r(a[1]) << 21) | (_r(a[0]) << 16) | (_imm(a[2]) & 0xFFFF)
    if op in MEM:
        mm = re.match(r'(.*)\((.*)\)', a[1])
        return (MEM[op] << 26) | (_r(mm.group(2)) << 21) | (_r(a[0]) << 16) | (_imm(mm.group(1) or '0') & 0xFFFF)
    if op in R3:
        return (_r(a[1]) << 21) | (_r(a[2]) << 16) | (_r(a[0]) << 11) | R3[op]
    if op in SHIFT:
        return (_r(a[1]) << 16) | (_r(a[0]) << 11) | ((_imm(a[2]) & 31) << 6) | SHIFT[op]
    if op in ('mult', 'multu'):
        return (_r(a[0]) << 21) | (_r(a[1]) << 16) | (0x18 if op == 'mult' else 0x19)
    if op in ('div', 'divu'):
        return (_r(a[0]) << 21) | (_r(a[1]) << 16) | (0x1A if op == 'div' else 0x1B)
    if op in ('mflo', 'mfhi'):
        return (_r(a[0]) << 11) | (0x12 if op == 'mflo' else 0x10)
    if op in ('sllv', 'srlv', 'srav'):
        f = {'sllv': 4, 'srlv': 6, 'srav': 7}[op]
        return (_r(a[2]) << 21) | (_r(a[1]) << 16) | (_r(a[0]) << 11) | f
    if op in ('beq', 'bne'):
        return ((4 if op == 'beq' else 5) << 26) | (_r(a[0]) << 21) | (_r(a[1]) << 16) | br(a[2])
    if op in ('beqz', 'bnez'):
        return ((4 if op == 'beqz' else 5) << 26) | (_r(a[0]) << 21) | br(a[1])
    if op in ('blez', 'bgtz'):
        return ((6 if op == 'blez' else 7) << 26) | (_r(a[0]) << 21) | br(a[1])
    if op in ('bltz', 'bgez'):
        return (1 << 26) | (_r(a[0]) << 21) | ((0 if op == 'bltz' else 1) << 16) | br(a[1])
    if op in ('j', 'jal'):
        return ((2 if op == 'j' else 3) << 26) | ((_imm(a[0], L) & 0x0FFFFFFF) >> 2)
    if op == 'jr':
        return (_r(a[0]) << 21) | 8
    if op == 'jalr':
        return (_r(a[0]) << 21) | (31 << 11) | 9
    raise ValueError('알 수 없는 명령: ' + ln)
