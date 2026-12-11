"""원본 BIN을 복사해 패치를 적용한 BIN/CUE를 만든다.

사용법: python tools/build.py  [원본.bin] [출력.bin]

원본 디스크의 실행 파일(SYSTEM.CNF의 BOOT)을 보고 판을 고른다.
  SLPS_009.02 (한글 정식 발매판/일본판) : patches.py 그대로
  그 밖의 판 (예: 북미판 SLUS_005.61) : 한글판 실행 파일(work/SLPS_009.02) 기준 패치를 port.py로 이식

패치가 원본 실행 파일 끝을 넘으면(확장 영역) 실행 파일을 섹터 단위로 늘린다:
  실행 파일 바로 뒤의 작은 파일(한글판 SYSTEM.CNF)은 뒤로 밀고, 그 뒤의 더미 파일 ZNULL.DAT 앞부분을 잘라 쓴다.
  ISO 디렉터리 기록, 실행 파일 헤더 t_size, 실행 파일 안의 파일 위치표({LBA, 크기} 항목)를 함께 고친다.
"""
import os
import re
import shutil
import struct
import sys

sys.path.insert(0, os.path.dirname(__file__))
from disc import Disc, fix_form1, SECTOR, HDR, DATA  # noqa: E402
import patches  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'Rockman X4.bin')
OUT = os.path.join(ROOT, 'build', 'Rockman X4 (Balance).bin')
KR_EXE = os.path.join(ROOT, 'work', 'SLPS_009.02')
DUMMY = '/ZNULL.DAT'


def boot_exe(d, files):
    lba, size = files['/SYSTEM.CNF']
    cnf = d.read_data(lba, size).decode('ascii', 'replace')
    m = re.search(r'cdrom:\\?([A-Z0-9_.]+)', cnf)
    return '/' + m.group(1)


def secs(n):
    return (n + DATA - 1) // DATA


def write_sector(w, lba, sub, data):
    sec = w.read_sector(lba)
    sec[0x10:0x18] = sub
    sec[HDR:HDR + DATA] = data.ljust(DATA, b'\0')
    fix_form1(sec)
    w.f.seek(lba * SECTOR)
    w.f.write(sec)


def dir_records(d, files):
    """루트 디렉터리의 파일 기록 위치 {경로: (디렉터리 LBA, 바이트 오프셋)}"""
    pvd = d.read_data(16, DATA)
    root = pvd[156:156 + 34]
    rl, rs = struct.unpack_from('<I', root, 2)[0], struct.unpack_from('<I', root, 10)[0]
    data = d.read_data(rl, rs)
    res, i = {}, 0
    while i < len(data):
        ln = data[i]
        if ln == 0:
            i = (i // DATA + 1) * DATA
            continue
        nl = data[i + 32]
        name = data[i + 33:i + 33 + nl].split(b';')[0].decode('ascii', 'replace')
        res['/' + name] = (rl, i)
        i += ln
    return res


def set_dir(w, rec, lba, size):
    dl, off = rec
    w.write_data(dl, off + 2, struct.pack('<I', lba) + struct.pack('>I', lba) +
                 struct.pack('<I', size) + struct.pack('>I', size))


def relayout(w, files, exe_name, exe, n_ext):
    """실행 파일을 n_ext섹터 늘리는 배치 변경. 반환: (새 실행 파일 바이트(헤더·파일표 수정, 0 확장), 로그)"""
    elba, esz = files[exe_name]
    S = secs(esz)
    start = elba + S
    zl, zs = files[DUMMY]
    movers = sorted((l, s, n) for n, (l, s) in files.items() if start <= l < zl)
    assert sum(secs(s) for l, s, n in movers) == zl - start, '실행 파일과 ZNULL 사이 배치가 예상과 다름'
    assert zs > (n_ext + 64) * DATA
    # ZNULL 앞부분이 정말 비어 있는지 (새 실행 파일·이동 파일이 덮을 구간)
    for l in range(zl, zl + n_ext):
        assert not any(w.read_sector(l)[HDR:HDR + DATA]), f'ZNULL 섹터 {l}가 비어 있지 않음'
    subs = [bytes(w.read_sector(elba + i)[0x10:0x18]) for i in range(S)]
    assert len(set(subs[:-1])) == 1, '실행 파일 섹터 서브헤더가 일정하지 않음'
    sub_mid, sub_last = subs[0], subs[-1]
    moved = [(l, s, n, w.read_data(l, s), [bytes(w.read_sector(l + i)[0x10:0x18]) for i in range(secs(s))])
             for l, s, n in movers]

    exe = bytearray(exe)
    log = []
    # 헤더 t_size
    t_size = struct.unpack_from('<I', exe, 0x1C)[0]
    assert t_size == esz - patches.EXE_HDR
    struct.pack_into('<I', exe, 0x1C, t_size + n_ext * DATA)
    # 실행 파일 안의 파일 위치표 {LBA, 크기}
    fixes = [(elba, esz, elba, esz + n_ext * DATA)] + [(l, s, l + n_ext, s) for l, s, n, _, _ in moved] + \
            [(zl, zs, zl + n_ext, zs - n_ext * DATA)]
    for ol, os_, nl, ns in fixes:
        pat = struct.pack('<II', ol, os_)
        hits = [m.start() for m in re.finditer(re.escape(pat), bytes(exe)) if m.start() % 4 == 0]
        for h in hits:
            struct.pack_into('<II', exe, h, nl, ns)
        log.append(f'  파일표 {ol}/{os_} -> {nl}/{ns}: {len(hits)}곳')
    # 이동 파일 다시 쓰기, 디렉터리 기록
    recs = dir_records(w, files)
    for l, s, n, data, sb in moved:
        for i in range(secs(s)):
            write_sector(w, l + n_ext + i, sb[i], data[i * DATA:(i + 1) * DATA])
        set_dir(w, recs[n], l + n_ext, s)
        log.append(f'  {n[1:]}: LBA {l} -> {l + n_ext}')
    set_dir(w, recs[DUMMY], zl + n_ext, zs - n_ext * DATA)
    set_dir(w, recs[exe_name], elba, esz + n_ext * DATA)
    log.append(f'  {DUMMY[1:]}: LBA {zl} -> {zl + n_ext}, 크기 {zs} -> {zs - n_ext * DATA}')
    log.append(f'  {exe_name[1:]}: {S} -> {S + n_ext}섹터 (+{n_ext * DATA:#x} B)')
    exe += bytes(n_ext * DATA)
    return exe, sub_mid, sub_last, log


def main():
    src = sys.argv[1] if len(sys.argv) > 1 else SRC
    out = sys.argv[2] if len(sys.argv) > 2 else OUT
    os.makedirs(os.path.dirname(out), exist_ok=True)

    d = Disc(src)
    files = d.files()
    exe_name = boot_exe(d, files)
    lba, size = files[exe_name]
    exe = d.read_data(lba, size)
    print(f'실행 파일: {exe_name[1:]}')
    if exe_name == '/SLPS_009.02':
        plist = patches.all_patches(exe)
    else:
        import port
        kr = open(KR_EXE, 'rb').read()
        plist = port.port_patches(kr, exe, port.VERSIONS.get(exe_name[1:], {}))
        print(f'  한글판 기준 패치 {len(plist)}개 이식 (원본 바이트 전부 대조 완료)')

    off = lambda a: a - patches.EXE_BASE + patches.EXE_HDR  # noqa: E731
    need = max(off(a) + len(n) for _, a, o, n in plist)
    n_ext = secs(need - size) if need > size else 0
    ext = exe + bytes(n_ext * DATA)
    for name, addr, old, new in plist:
        o = off(addr)
        if ext[o:o + len(old)] != old:
            sys.exit(f'[중단] {name}: 원본 바이트 불일치 @ {addr:08X}')

    print('복사 중...')
    shutil.copyfile(src, out)
    w = Disc(out, write=True)
    if n_ext:
        print(f'실행 파일 확장: {n_ext}섹터')
        exe2, sub_mid, sub_last, log = relayout(w, files, exe_name, exe, n_ext)
        print('\n'.join(log))
    else:
        exe2 = bytearray(exe)
    changed = 0
    for name, addr, old, new in plist:
        o = off(addr)
        exe2[o:o + len(new)] = new
        n = sum(1 for a, b in zip(old, new) if a != b)
        changed += n
        print(f'  {name:32s} {addr:08X}  {n:4d} bytes')
    if n_ext:
        total = secs(len(exe2))
        for i in range(total):
            chunk = bytes(exe2[i * DATA:(i + 1) * DATA])
            sub = sub_last if i == total - 1 else sub_mid
            if i < secs(size) - 1 and chunk == exe[i * DATA:(i + 1) * DATA]:
                continue
            write_sector(w, lba + i, sub, chunk)
    else:
        for name, addr, old, new in plist:
            w.write_data(lba, off(addr), new)
    w.f.close()

    with open(os.path.splitext(out)[0] + '.cue', 'w') as f:
        f.write(f'FILE "{os.path.basename(out)}" BINARY\n  TRACK 01 MODE2/2352\n    INDEX 01 00:00:00\n')
    print(f'완료: {out}  (총 {changed} 바이트 변경)')


if __name__ == '__main__':
    main()
