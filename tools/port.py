"""한글판(SLPS_009.02) 기준 패치를 다른 판 실행 파일로 옮긴다 (주소 재배치).

원리
  1) 두 실행 파일을 4바이트 워드 단위로 정렬한다. 비교할 때 주소가 들어가는 필드
     (j/jal 타깃, 로드·스토어·addiu·ori 즉시값)는 지워서 본다. → KR 주소 → 대상 주소 표
  2) 실행 파일 밖(BSS: 플레이어·적·탄 배열, 전역 플래그)은 정렬된 원본 코드의 lui+즉시값
     참조 쌍을 모아 주소별 이동량을 구한다.
  3) 패치 코드 안의 절대 주소(j/jal 타깃, lui+즉시값 쌍, 포인터)와 원본 코드 쪽 분기 오프셋을 다시 계산한다.
  4) 검증: 같은 재배치를 KR 원본 코드 전체에 적용해 대상 판 원본과 일치하는지 본다.
"""
import bisect
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(__file__))
import patches as P  # noqa: E402

B, H = P.EXE_BASE, P.EXE_HDR
IMM_OPS = {0x08, 0x09, 0x0D, 0x20, 0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x28, 0x29, 0x2A, 0x2B, 0x2E}
MEM_OPS = {0x20, 0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x28, 0x29, 0x2A, 0x2B, 0x2E}
BRANCH_OPS = {0x01, 0x04, 0x05, 0x06, 0x07, 0x14, 0x15, 0x16, 0x17}


def words(buf):
    return list(struct.unpack_from(f'<{len(buf) // 4}I', buf))


def mask(w):
    op = w >> 26
    if op in (2, 3):
        return w & 0xFC000000
    if op == 0x0F or op in IMM_OPS or op in BRANCH_OPS:
        return w & 0xFFFF0000
    return w


def simm(v):
    return v - 0x10000 if v & 0x8000 else v


def hilo(v):
    return (v + 0x8000) >> 16 & 0xFFFF, simm(v & 0xFFFF)


class Port:
    def __init__(self, kr, dst, code_end=None):
        self.kr, self.dst = kr, dst
        self.kw, self.dw = words(kr[H:]), words(dst[H:])
        self.align()
        self.ram_evidence()

    # ------------------------------------------------------------ 1) 워드 정렬
    def align(self):
        km = [mask(w) for w in self.kw]
        dm = [mask(w) for w in self.dw]
        # 고유한 8워드 묶음을 닻으로 삼는다
        K = 8
        def index(m):
            d = {}
            for i in range(len(m) - K):
                key = tuple(m[i:i + K])
                if key.count(0) > 4:
                    continue
                d[key] = -1 if key in d else i
            return d
        ki, di = index(km), index(dm)
        anchors = sorted((i, di[k]) for k, i in ki.items() if i >= 0 and di.get(k, -1) >= 0)
        # 단조 증가하는 닻만 남긴다 (최장 증가 부분열)
        tails, prev = [], [None] * len(anchors)
        for n, (i, j) in enumerate(anchors):
            lo, hi = 0, len(tails)
            while lo < hi:
                mid = (lo + hi) // 2
                if anchors[tails[mid]][1] < j:
                    lo = mid + 1
                else:
                    hi = mid
            prev[n] = tails[lo - 1] if lo else None
            if lo == len(tails):
                tails.append(n)
            else:
                tails[lo] = n
        chain = []
        n = tails[-1] if tails else None
        while n is not None:
            chain.append(anchors[n])
            n = prev[n]
        chain.reverse()
        # 닻 사이를 앞·뒤에서 같은 워드로 확장 → 워드별 대응 (없으면 None)
        m = [None] * len(km)
        for i, j in chain:
            for k in range(K):
                m[i + k] = j + k
        for (i0, j0), (i1, j1) in zip(chain, chain[1:]):
            a, b = i0 + K, j0 + K
            while a < i1 and b < j1 and km[a] == dm[b]:
                m[a] = b
                a += 1
                b += 1
            c, d = i1 - 1, j1 - 1
            while c >= a and d >= b and km[c] == dm[d]:
                m[c] = d
                c -= 1
                d -= 1
        self.wmap = m

    def exe_end(self, buf):
        return B + len(buf) - H

    def in_exe(self, a):
        return B <= a < self.exe_end(self.kr)

    def map_exact(self, a):
        """실행 파일 안 주소 → 대상 주소 (워드 단위 정렬 결과, 워드 안 바이트 위치 유지). 모르면 None."""
        i = (a - B) >> 2
        if not (0 <= i < len(self.wmap)) or self.wmap[i] is None:
            return None
        return B + (self.wmap[i] << 2) + (a & 3)

    def map_near(self, a, span=0x40):
        """정렬되지 않은 워드(0 영역·변경된 워드 등): 가장 가까운 정렬 워드의 이동량을 쓴다. 앞뒤 이동량이 같아야 함."""
        r = self.map_exact(a)
        if r is not None:
            return r
        i = (a - B) >> 2
        lo = next((self.wmap[k] - k for k in range(i - 1, max(-1, i - span), -1) if self.wmap[k] is not None), None)
        hi = next((self.wmap[k] - k for k in range(i + 1, min(len(self.wmap), i + span)) if self.wmap[k] is not None), None)
        if lo is None or hi is None or lo != hi:
            raise ValueError(f'주소 {a:08X}: 주변 이동량 불확실 ({lo}, {hi})')
        return a + (lo << 2)

    # ------------------------------------------------------------ 2) BSS 주소
    def ram_evidence(self):
        ev = {}
        n = len(self.kw)
        for i in range(n - 2):
            w = self.kw[i]
            if w >> 26 != 0x0F or self.wmap[i] is None:
                continue
            rt = (w >> 16) & 31
            for k in (1, 2):
                u = self.kw[i + k]
                if u >> 26 in IMM_OPS and (u >> 21) & 31 == rt and u >> 26 != 0x0D:
                    a = ((w & 0xFFFF) << 16) + simm(u & 0xFFFF) & 0xFFFFFFFF
                    j, jk = self.wmap[i], self.wmap[i + k] if i + k < len(self.wmap) else None
                    if jk is None or jk - j != k:
                        break
                    dw_, du = self.dw[j], self.dw[jk]
                    b = ((dw_ & 0xFFFF) << 16) + simm(du & 0xFFFF) & 0xFFFFFFFF
                    if not self.in_exe(a) and 0x80000000 <= a < 0x80200000:
                        ev.setdefault(a, {}).setdefault(b - a, 0)
                        ev[a][b - a] += 1
                    break
        self.ram = {a: max(d.items(), key=lambda x: x[1])[0] for a, d in ev.items()}
        self.ram_conflict = {a: d for a, d in ev.items() if len(d) > 1}
        self.ram_keys = sorted(self.ram)

    def map_ram(self, a):
        """BSS 주소: 같은 주소의 참조가 있으면 그 값, 없으면 아래쪽 가장 가까운 참조 주소(구조체 시작)의 이동량."""
        if a in self.ram:
            return a + self.ram[a], 'exact'
        k = bisect.bisect_right(self.ram_keys, a) - 1
        if k < 0:
            raise ValueError(f'RAM {a:08X}: 근거 없음')
        base = self.ram_keys[k]
        nxt = self.ram_keys[k + 1] if k + 1 < len(self.ram_keys) else None
        d = self.ram[base]
        if nxt is not None and self.ram[nxt] != d and a - base > 0x200:
            raise ValueError(f'RAM {a:08X}: 근거 {base:08X}({d:+#x}) / {nxt:08X}({self.ram[nxt]:+#x}) 사이')
        return a + d, f'near {base:08X}'

    # ------------------------------------------------------------ 주소 변환 (종류별)
    def addr(self, a, why=''):
        """임의의 절대 주소 변환. 커널 영역·RUN(0x8000xxxx)·하드웨어는 그대로."""
        if not (0x80010000 <= a < 0x80200000):
            return a
        if self.in_exe(a):
            return self.map_near(a)
        return self.map_ram(a)[0]

    # ------------------------------------------------------------ 3) 코드 재배치
    def reloc_code(self, code, src, dst, log=None, strict=True):
        """KR 주소 src에 있던(또는 RUN용으로 조립된) 코드 code를 대상 주소 dst용으로 다시 쓴다.
        버퍼 안을 가리키는 분기·점프는 버퍼 기준 그대로, 밖은 주소 변환."""
        ws = words(code)
        out = list(ws)
        n = len(ws)
        end = src + 4 * n

        def tgt(t):
            if src <= t < end:
                return dst + (t - src)
            return self.addr(t)

        # 버퍼 안 분기 대상(라벨) — lui 추적을 끊는 지점
        labels = set()
        for k, w in enumerate(ws):
            op = w >> 26
            if op in BRANCH_OPS:
                t = src + 4 * k + 4 + 4 * simm(w & 0xFFFF)
                if src <= t < end:
                    labels.add((t - src) >> 2)
            elif op in (2, 3):
                t = (src & 0xF0000000) | ((w & 0x03FFFFFF) << 2)
                if src <= t < end:
                    labels.add((t - src) >> 2)

        for k, w in enumerate(ws):
            op = w >> 26
            pc, npc = src + 4 * k, dst + 4 * k
            if op in (2, 3):
                t = (pc & 0xF0000000) | ((w & 0x03FFFFFF) << 2)
                nt = tgt(t)
                out[k] = (w & 0xFC000000) | ((nt >> 2) & 0x03FFFFFF)
                if log is not None and nt != t:
                    log.append(f'{npc:08X} {"jal" if op == 3 else "j"} {t:08X} -> {nt:08X}')
            elif op in BRANCH_OPS:
                t = pc + 4 + 4 * simm(w & 0xFFFF)
                nt = tgt(t)
                off = (nt - npc - 4) >> 2
                assert -0x8000 <= off < 0x8000
                out[k] = (w & 0xFFFF0000) | (off & 0xFFFF)
            elif op == 0x0F:
                self._lui(ws, out, k, labels, dst, log, strict)
        return struct.pack(f'<{n}I', *out)

    @staticmethod
    def writes(w):
        op = w >> 26
        if op == 0:
            fn = w & 63
            if fn in (8, 0x18, 0x19, 0x1A, 0x1B, 0x11, 0x13, 0x0C, 0x0D):   # jr, mult/div, mthi/lo, syscall, break
                return None
            return (w >> 11) & 31
        if op == 3:
            return 31
        if op in (0x08, 0x09, 0x0A, 0x0B, 0x0C, 0x0D, 0x0E, 0x0F) or 0x20 <= op <= 0x26:
            return (w >> 16) & 31
        if op == 0x10 or op == 0x12:      # mfc0/mfc2
            if (w >> 21) & 31 == 0:
                return (w >> 16) & 31
        return None

    def _lui(self, ws, out, k, labels, dst, log, strict):
        w = ws[k]
        rt, hi = (w >> 16) & 31, w & 0xFFFF
        if not (0x8001 <= hi <= 0x8020):
            return
        uses = []
        j = k + 1
        stop_after = None
        while j < len(ws) and j < k + 48:
            if j in labels:
                break
            u = ws[j]
            op = u >> 26
            if op in IMM_OPS and (u >> 21) & 31 == rt:
                uses.append(j)
            wr = self.writes(u)
            if wr == rt:
                # 컴파일러 색인 패턴: lui at, hi / addu at, at, rX / lw v0, lo(at) → 상위값 유지
                if op == 0 and (u & 63) in (0x20, 0x21) and rt in ((u >> 21) & 31, (u >> 16) & 31):
                    j += 1
                    continue
                break
            if op == 2 or (op == 0 and (u & 63) == 8):          # j / jr: 지연 슬롯까지
                stop_after = j + 1
            if stop_after is not None and j >= stop_after:
                break
            j += 1
        if not uses:
            if log is not None:
                log.append(f'?? {dst + 4 * k:08X} lui {hi:#x}: 사용처 없음')
            if strict:
                raise ValueError(f'{dst + 4 * k:08X} lui {hi:#x}: 사용처를 못 찾음')
            return
        news = []
        for j in uses:
            u = ws[j]
            lo = u & 0xFFFF
            a = (hi << 16) | lo if u >> 26 == 0x0D else ((hi << 16) + simm(lo)) & 0xFFFFFFFF
            news.append((j, a, self.addr(a)))
        if all(a == na for _, a, na in news):
            return
        nhs = {hilo(na)[0] for _, a, na in news if (ws[j] >> 26) != 0x0D}
        if len(nhs) > 1:
            raise ValueError(f'{dst + 4 * k:08X}: lui 하나에 상위값이 다른 주소들 {[hex(na) for _, _, na in news]}')
        nh = nhs.pop() if nhs else news[0][2] >> 16
        out[k] = (w & 0xFFFF0000) | nh
        for j, a, na in news:
            u = ws[j]
            if u >> 26 == 0x0D:
                assert na >> 16 == nh
                out[j] = (u & 0xFFFF0000) | (na & 0xFFFF)
            else:
                assert hilo(na)[0] == nh
                out[j] = (u & 0xFFFF0000) | (hilo(na)[1] & 0xFFFF)
            if log is not None:
                log.append(f'{dst + 4 * j:08X} addr {a:08X} -> {na:08X}')

    # ------------------------------------------------------------ 4) 자체 검증
    def selftest(self, lo=0x80010800, hi=None):
        """KR 원본 코드를 정렬 구간 단위로 재배치해 대상 원본과 비교. (불일치 워드 목록)"""
        hi = hi or 0x800EE340
        bad = []
        i = (lo - B) >> 2
        last = (hi - B) >> 2
        while i < last:
            if self.wmap[i] is None:
                i += 1
                continue
            s = i
            while i + 1 < last and self.wmap[i + 1] == self.wmap[i] + 1:
                i += 1
            i += 1
            src, dst = B + 4 * s, B + 4 * self.wmap[s]
            code = self.kr[H + 4 * s:H + 4 * i]
            try:
                new = self.reloc_code(code, src, dst, strict=False)
            except (ValueError, AssertionError) as e:
                bad.append((src, 'ERR ' + str(e)))
                continue
            ref = self.dst[H + 4 * self.wmap[s]:H + 4 * self.wmap[s] + len(code)]
            for k in range(0, len(code), 4):
                if new[k:k + 4] != ref[k:k + 4]:
                    bad.append((src + k, f'{int.from_bytes(code[k:k+4], "little"):08X} -> '
                                         f'{int.from_bytes(new[k:k+4], "little"):08X} / 기대 {int.from_bytes(ref[k:k+4], "little"):08X}'))
        return bad


# ================================================================ 패치 이식
CODE_END = 0x800EE000          # KR 코드 영역 끝 (이후는 데이터)
DATA_CAVE = {'tenkuuha_alt_boxes', 'rakuhouha_orb_data', 'sbeast_data', 'boss_rage_data', 'alc_aim_data', 'boss_table_list', 'alc_counter', 'bz_saber_counter', 'tenkuuha_extend_data'}


def base_name(n):
    return n.split('#')[0]


def port_patches(kr, dst, overrides=None, log=None):
    """KR 패치 목록 → 대상 판 패치 목록 [(이름, 주소, 원본, 새 값)].
    모든 항목에서 '재배치한 KR 원본 == 대상 판 원본'을 확인한다 (불일치 시 중단)."""
    overrides = overrides or {}
    log = log if log is not None else []
    pt = Port(kr, dst)
    src = P.all_patches(kr)

    def dst_bytes(a, n):
        o = a - B + H
        return dst[o:o + n]

    def region_delta(a):
        i = (a - B) >> 2
        while pt.wmap[i] is None:
            i -= 1
        return (pt.wmap[i] - i) << 2

    out = []
    # ---- 1) 코드 케이브: RUN 이미지 재구성 → 재배치 → 대상 판 보관 영역에 다시 나눠 담기
    pieces = [(n, a, o, nw) for n, a, o, nw in src if P.src_to_run(a) is not None and n != 'boot_loader']
    run = {}
    for n, a, o, nw in pieces:
        run.setdefault(base_name(n), []).append((P.src_to_run(a), nw))
    new_run = {}
    for name, parts in run.items():
        parts.sort()
        ra = parts[0][0]
        code = b''.join(c for _, c in parts)
        assert all(parts[k][0] == ra + sum(len(c) for _, c in parts[:k]) for k in range(len(parts)))
        if name == 'boss_table_list':
            hs = struct.unpack(f'<{len(code) // 2}H', code)
            nt = [pt.addr(0x80100000 | h) for h in hs]
            assert all(t >> 16 == 0x8010 for t in nt), '보스 표가 0x8010xxxx 밖으로 이동'
            code = struct.pack(f'<{len(nt)}H', *(t & 0xFFFF for t in nt))
            log.append(f'boss_table_list -> {[hex(t) for t in nt]}')
        elif name not in DATA_CAVE:
            code = pt.reloc_code(code, ra, ra, log=log)
        new_run[name] = (ra, code)
    seg_delta = {}
    for s_src, s_run, s_n in P.SEGS:
        d = region_delta(s_src)
        seg_delta[s_src] = d
        z = dst_bytes(s_src + d, s_n)
        assert z.count(0) == len(z), f'대상 판 보관 영역 {s_src + d:08X}가 0이 아님'
    # 확장 영역: KR 실행 파일 끝(XSRC) 대신 대상 판 실행 파일 끝 기준 (원본 = 0)
    dst_xsrc = B + len(dst) - H
    x_delta = dst_xsrc - P.XSRC
    x_end, x2_end = P.XRUN, P.XRUN2
    for n, a, o, nw in pieces:
        ra = P.src_to_run(a)
        r0, code = new_run[base_name(n)]
        if P.XCODE <= a:
            da = a + x_delta
            if ra >= P.XRUN2:
                x2_end = max(x2_end, ra + len(nw))
            else:
                x_end = max(x_end, ra + len(nw))
            out.append((n, da, bytes(len(nw)), code[ra - r0:ra - r0 + len(nw)]))
            continue
        seg = [s for s in P.SEGS if s[0] <= a < s[0] + s[2]][0]
        da = a + seg_delta[seg[0]]
        out.append((n, da, dst_bytes(da, len(nw)), code[ra - r0:ra - r0 + len(nw)]))

    # ---- 2) 부팅 로더 / 진입점 (확장 영역 맨 앞)
    dst_entry = struct.unpack_from('<I', dst, 0x10)[0]
    assert pt.map_exact(P.EXE_ENTRY) == dst_entry, '진입점 대응 불일치'
    dsegs = [(s + seg_delta[s], r, n) for s, r, n in P.SEGS]
    dsegs.append((P.XCODE + x_delta, P.XRUN, ((x_end + 3) & ~3) - P.XRUN))
    if x2_end > P.XRUN2:
        dsegs.append((P.XCODE2 + x_delta, P.XRUN2, ((x2_end + 3) & ~3) - P.XRUN2))
    end = max(r0 + len(c) for r0, c in new_run.values() if r0 >= P.RUN)
    loader = P.make_loader(dsegs, (end + 3) & ~3, dst_xsrc, dst_entry, P.XLOADER_N)
    out.append(('boot_loader', dst_xsrc, bytes(len(loader)), loader))
    out.append(('boot_entry', B - H + 0x10, P.w32(dst_entry), P.w32(dst_xsrc)))

    # ---- 3) 원본 코드·데이터 패치
    for n, a, o, nw in src:
        if P.src_to_run(a) is not None or n in ('boot_loader', 'boot_entry'):
            continue
        da = overrides.get(n) or pt.map_exact(a)
        if da is None:
            da = pt.map_near(a)
        if a < CODE_END:
            if len(o) % 4 or a & 3:
                raise ValueError(f'{n}: 코드 패치 정렬 아님')
            o2 = pt.reloc_code(o, a, da, strict=False)
            n2 = pt.reloc_code(nw, a, da, log=log, strict=False)
        else:
            w_old = struct.unpack('<I', o)[0] if len(o) == 4 and not a & 3 else 0
            w_new = struct.unpack('<I', nw)[0] if len(nw) == 4 and not a & 3 else 0
            if 0x80010000 <= w_old < 0x80200000 and 0x80000000 <= w_new < 0x80200000:
                o2, n2 = P.w32(pt.addr(w_old)), P.w32(pt.addr(w_new))     # 함수 포인터 표
            else:
                o2, n2 = o, nw
        have = dst_bytes(da, len(o2))
        if have != o2:
            raise ValueError(f'{n}: 원본 불일치 KR {a:08X} -> {da:08X}\n  기대 {o2.hex()}\n  실제 {have.hex()}')
        out.append((n, da, o2, n2))
        if da - a != region_delta(a) or n in overrides:
            log.append(f'{n}: {a:08X} -> {da:08X}')
    return out


# 판별 예외: 대상 판에서 코드가 달라 자동 정렬이 다른 워드를 짚는 패치 위치 (원본 바이트 대조로 확인)
VERSIONS = {
    'SLUS_005.61': {   # 북미판: 스톡 차지 함수에 '스톡 4발이면 충전 안 함' 검사가 추가되어 명령 위치가 다름
        'stock_first_60_a': 0x80038318,
        'stock_first_60_b': 0x80038430,
    },
}
