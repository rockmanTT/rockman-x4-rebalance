"""X 플라즈마 잔존 구체(ID 21) 그래픽 추출 → tools/data/plasma_residue.bin (v1.3 제로 잔존 구체용).

원본: X로 플레이 중인 DuckStation 세이브 스테이트(압축 해제본, VRAM)와 같은 판의 RAM 덤프(X 그래픽 묶음).
  텍스처: VRAM (896,224) 64x16, (960,176) 48x16 (4비트, 조각 0x300~0x30F / 0x320~0x32B), 팔레트 (32,480) 16색
  프레임: X 묶음 0x30 항목(0x801AF928)의 프레임 19~26 (잔존 구체 애니 0x1E/0x1F가 쓰는 프레임)
출력 구성: 텍스처A 2048B + 텍스처B 1536B + 팔레트 32B + 프레임 표(27항목 x 4B + 조각들)

사용법: python tools/extract_plasma.py <세이브스테이트 압축해제본> <X RAM 덤프>
"""
import os
import struct
import sys

FRAMES = range(19, 27)


def main():
    s = open(sys.argv[1], 'rb').read()
    o = s.find(b'GPU-VRAM')
    V = s[o + 8:o + 8 + 0x100000]
    ram = open(sys.argv[2], 'rb').read()

    def rect(x, y, w, h):
        return b''.join(V[((y + r) * 1024 + x) * 2:((y + r) * 1024 + x + w) * 2] for r in range(h))
    tex = rect(896, 224, 64, 16) + rect(960, 176, 48, 16) + rect(32, 480, 16, 1)

    H = lambda a: struct.unpack_from('<H', ram, a & 0x1FFFFF)[0]  # noqa: E731
    st = 0x801AF928
    table, parts = [], b''
    base = 4 * 27
    for idx in range(27):
        if idx not in FRAMES:
            table.append((0, 0))
            continue
        cnt, ofs = H(st + 4 * idx), H(st + 4 * idx + 2)
        p = ram[(st + 4 * ofs) & 0x1FFFFF:((st + 4 * ofs) & 0x1FFFFF) + 4 * cnt]
        table.append((cnt, (base + len(parts)) // 4))
        parts += p
    fset = b''.join(struct.pack('<HH', c, f) for c, f in table) + parts
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'plasma_residue.bin')
    open(out, 'wb').write(tex + fset)
    print(out, len(tex), '+', len(fset))


if __name__ == '__main__':
    main()
