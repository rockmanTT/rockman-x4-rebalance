import sys, struct
sys.path.insert(0, 'tools')
from mips import Ram

def looks(d, o):
    nz = 0
    for i in range(64):
        f, v = d[o+2*i], d[o+2*i+1]
        if f not in (0, 1, 2, 3, 0xFF): return False
        if v > 0x7F: return False
        if f in (0, 1) and v: nz += 1
    return nz >= 8

def pointers(d):
    """+0x58 에 저장될 법한 포인터: 메모리 전체에서 4바이트 정렬 워드로 등장하는 주소"""
    s = {}
    for o in range(0, len(d), 4):
        w = struct.unpack_from('<I', d, o)[0]
        if 0x80010000 <= w < 0x80200000: s[w] = s.get(w, 0) + 1
    return s

if __name__ == '__main__':
    r = Ram(sys.argv[1]); d = r.d
    ptr = pointers(d)
    for o in range(0x10000, 0x1F0000 - 128, 2):
        if looks(d, o) and (0x80000000 | o) in ptr:
            print(hex(0x80000000 | o), ptr[0x80000000 | o], ' '.join(f'{d[o+2*i]:02X}:{d[o+2*i+1]:X}' for i in range(40)))
