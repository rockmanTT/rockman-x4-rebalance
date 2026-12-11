"""사이버 피콕 피격 구체 그래픽 추출 → tools/data/peacock_orb.bin (v1.3 제로 낙봉파 잔존 구체용).

원본: 사이버 피콕 보스전 중(구체가 화면에 있는) DuckStation 세이브 스테이트(압축 해제본, VRAM)와 같은 순간의 RAM 덤프.
  북미판 기준: 스테이지 그래픽 묶음 0x801BD74C, 객체 +0 = 0x41(조각 번호 0x40 재배치), +0x40 = 0xB0, 팔레트 0x78C8
  큰 구체: 프레임 130(짙은 파랑)·131(흰색, 팔레트 +2)·132(하늘색). 고유 조각 4개를 4방향 대칭 배치(16조각).
  작은 구체(이펙트 ID 49 서브 4, 애니 30): 프레임 133(짙은 파랑)·134(하늘색)·144(흰색).
출력: 조각 15개를 한 줄로 이어 붙인 텍스처(240x16, 4비트) 1920B + 팔레트 2개(32색) 64B
      + 프레임 표(6항목 x 4B + 조각들: 0~2 큰 구체, 3~5 작은 구체).
      조각 번호는 0~14(+0x40 기준값에 더함), 팔레트 비트는 0/1로 다시 매김.

사용법: python tools/extract_peacock_orb.py <세이브스테이트 압축해제본> <같은 순간 RAM 덤프>
"""
import os
import struct
import sys

SET, BASE, CLUT = 0x801BD74C, 0xB0, 0x78C8
FRAMES = (130, 131, 132, 133, 134, 144)


def main():
    s = open(sys.argv[1], 'rb').read()
    o = s.find(b'GPU-VRAM')
    V = s[o + 8:o + 8 + 0x100000]
    ram = open(sys.argv[2], 'rb').read()
    H = lambda a: struct.unpack_from('<H', ram, a & 0x1FFFFF)[0]  # noqa: E731

    def cell(t):                     # 그리기 함수 0x80024540: +0 비트 0x40 재배치
        q = t // 176
        return (q << 8) + (t - q * 176) + 0x600

    def tile_rows(s2):               # 16x16 4비트 조각 = VRAM 4x16 하프워드
        x = (s2 >> 8 & 15) * 64 + (s2 & 15) * 4
        y = (s2 >> 12 & 1) * 256 + (s2 & 0xF0)
        return [V[((y + r) * 1024 + x) * 2:((y + r) * 1024 + x + 4) * 2] for r in range(16)]

    cells, pals, frames = [], [], []
    for idx in FRAMES:
        cnt, ofs = H(SET + 4 * idx), H(SET + 4 * idx + 2)
        a = (SET + 4 * ofs) & 0x1FFFFF
        parts = b''
        for k in range(cnt):
            at, tl, x, y = ram[a + 4 * k:a + 4 * k + 4]
            s2 = cell(BASE + (tl | (at & 3) << 8))
            if s2 not in cells:
                cells.append(s2)
            p = (at & 0xC) >> 2
            if p not in pals:
                pals.append(p)
            parts += bytes([(at & 0xF0) | pals.index(p) << 2, cells.index(s2), x, y])
        frames.append((cnt, parts))
    assert len(cells) == 15 and len(pals) == 2, (cells, pals)

    rows = [tile_rows(c) for c in cells]
    tex = b''.join(b''.join(rows[i][r] for i in range(len(cells))) for r in range(16))
    pal = b''
    for p in pals:
        c = CLUT + p
        pal += V[((c >> 6) * 1024 + (c & 0x3F) * 16) * 2:((c >> 6) * 1024 + (c & 0x3F) * 16 + 16) * 2]
    head, body = b'', b''
    for cnt, parts in frames:
        head += struct.pack('<HH', cnt, (4 * len(frames) + len(body)) // 4)
        body += parts
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'peacock_orb.bin')
    open(out, 'wb').write(tex + pal + head + body)
    print(out, len(tex), '+', len(pal), '+', len(head) + len(body), '조각', [hex(c) for c in cells])


if __name__ == '__main__':
    main()
