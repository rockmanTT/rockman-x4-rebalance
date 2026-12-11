"""RAM 덤프에 현재 패치를 적용한 뒤 게임 프레임 루틴을 에뮬레이션 (로직 오류·무한 루프 확인용).

사용법: python tools/simulate.py <덤프.bin> [프레임 수]
그리기(GPU)·사운드·GTE는 실행되지 않으므로 렌더링 문제는 잡지 못한다.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from emu import Emu  # noqa: E402
import patches  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FRAME_FNS = [0x80021C60, 0x80031240, 0x8002138C, 0x80021280, 0x80021498, 0x800215A4, 0x800216B8,
             0x80021798, 0x800218A4, 0x80021A6C, 0x80028E78, (0x8002C668, 0x801419A8), 0x800278A4,
             0x80027D94, 0x8002823C, 0x80021B80, 0x8002A4D8, 0x80021DD0, 0x80021D14,
             0x80015E88]  # 마지막: VRAM 업로드 대기열 처리·초기화 (원래는 그리기 단계)


def patched_ram(dump):
    ram = bytearray(open(dump, 'rb').read())
    exe = open(os.path.join(ROOT, 'work', 'SLPS_009.02'), 'rb').read()
    for name, addr, old, new in patches.all_patches(exe):
        if name == 'boot_entry':
            continue
        run = patches.src_to_run(addr)
        if run is not None:
            addr = run
        o = addr & 0x1FFFFF
        ram[o:o + len(new)] = new
    return ram


def run(dump, frames=60, watch=None):
    e = Emu(patched_ram(dump))
    for fr in range(frames):
        for f in FRAME_FNS:
            fn, args = (f, ()) if isinstance(f, int) else (f[0], f[1:])
            e.call(fn, *args, max_steps=3000000)
        if watch:
            watch(e, fr)
    return e


if __name__ == '__main__':
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 60
    run(sys.argv[1], n)
    print(f'{n}프레임 정상 종료')
