"""패치로 생성한 코드의 R3000 로드 지연 해저드 검사.

R3000은 로드 결과를 바로 다음 명령에서 쓸 수 없다(인터록 없음 → 이전 값 사용).
lb/lbu/lh/lhu/lw 바로 다음 명령(분기 지연 슬롯 포함)이 그 레지스터를 읽으면 오류로 보고한다.
사용법: python tools/hazard.py
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(__file__))
import patches  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOADS = {0x20, 0x21, 0x23, 0x24, 0x25}


def reads(w):
    op, rs, rt = w >> 26, (w >> 21) & 31, (w >> 16) & 31
    if w == 0:
        return set()
    if op == 0:
        fn = w & 63
        if fn in (0, 2, 3):
            return {rt}
        if fn in (8, 9):
            return {rs}
        if fn in (0x10, 0x12):
            return set()
        return {rs, rt}
    if op in (2, 3, 0x0F):
        return set()
    if op in (4, 5):
        return {rs, rt}
    if op in (1, 6, 7):
        return {rs}
    if op >= 0x28:
        return {rs, rt}  # 저장: 주소 + 값
    return {rs}


def check(name, addr, code):
    errs = []
    ws = [struct.unpack_from('<I', code, i)[0] for i in range(0, len(code) - len(code) % 4, 4)]
    for i in range(len(ws) - 1):
        w = ws[i]
        if w >> 26 in LOADS:
            rt = (w >> 16) & 31
            if rt and rt in reads(ws[i + 1]):
                errs.append(f'{name} @ {addr + 4 * i + 4:08X}: 직전 로드 결과(r{rt})를 바로 사용')
    return errs


def main():
    exe = open(os.path.join(ROOT, 'work', 'SLPS_009.02'), 'rb').read()
    errs = []
    for name, addr, old, new in patches.all_patches(exe):
        if name in ('damage_tables', 'tenkuuha_alt_boxes', 'boot_entry', 'rakuhouha_orb_data', 'sbeast_data', 'boss_rage_data', 'alc_aim_data') or len(new) < 8:
            continue
        if any(name.startswith(p) for p in ('raijingeki_box', 'shippuuga_recovery', 'dc_spawn', 'gh_max', 'gh_fire', 'rf_rec', 'al_charge_move', 'al_charge_lock')) or name.endswith('_ptr'):
            continue
        run = patches.src_to_run(addr) or addr
        errs += check(name, run, new)
    for e in errs:
        print(e)
    print('해저드', len(errs), '건')
    return len(errs)


if __name__ == '__main__':
    sys.exit(1 if main() else 0)
