"""록맨 X4 (SLPS_009.02) 밸런스 패치 정의.

모든 주소는 RAM 주소(0x8001xxxx~). 실행 파일 오프셋 = addr - 0x80010000 + 0x800.
각 패치는 (주소, 원본 바이트, 새 바이트) — 빌드 시 원본 일치를 확인한다.
"""
import struct
import math

EXE_BASE = 0x80010000
EXE_HDR = 0x800


def w32(v):
    return struct.pack('<I', v)


# ---------------------------------------------------------------- 무기 ID
# 데미지 테이블 = 64개 x 2바이트 (반응 플래그, 데미지). 플래그 FF=면역(튕김), 02=무시(통과)
BUSTER_LEMON, BUSTER_SEMI = 0, 9
BUSTER_FULL = (18, 19, 20)       # 풀차지 / 스톡 / 플라즈마 본탄
PLASMA_RESIDUE = 21
LW, FT, SB, RF, GH, AL, DC, TS = 1, 2, 3, 4, 5, 6, 7, 8   # 차지 = +9
CHG = 9
X_SPECIALS = (LW, FT, SB, RF, GH, AL, DC, TS)
Z_GROUND = (24, 25, 26)          # 지상 1~3타
Z_AIR, Z_AIR2, Z_DASH, Z_WALL = 27, 28, 30, 31
Z_SHIPPUUGA, Z_RAIJINGEKI, Z_HYOURETSUZAN, Z_KUUENZAN, Z_RYUENJIN, Z_RAKUHOUHA = 29, 32, 33, 34, 35, 36

# 보스 테이블 (TAS 데미지표와 전 항목 대조로 확인)
BOSSES = {
    'Web Spider':     (0x80107730, TS),
    'Split Mushroom': (0x80107D34, LW),
    'Cyber Peacock':  (0x80107E38, SB),
    'Storm Owl':      (0x80107CB4, AL),
    'Magma Dragoon':  (0x80107EB8, DC),
    'Frost Walrus':   (0x80107BB4, RF),
    'Jet Stingray':   (0x80107B34, FT),
    'Slash Beast':    (0x80107A34, GH),
    'Colonel':        (0x801081C0, FT),
    'Double':         (0x80108340, DC),
    'General':        (0x801084C0, TS),
    'Sigma':          (0x80108140, LW),
    'Ground Sigma':   (0x80108440, GH),
    'Wall Sigma':     (0x801083C0, SB),
}
IRIS = 0x80107FC0  # 제로 전용 보스 (X 무기 면역 유지)

# 사양서 4.2 — (일반 비약점, 일반 약점, 차지 비약점, 차지 약점)
X_SPEC = {
    RF: (2, 3, 4, 5),
    GH: (2, 3, 3, 4),
    AL: (2, 3, 2, 3),
    TS: (1, 2, 2, 3),
    DC: (1, 2, 3, 4),
    LW: (1, 2, 1, 2),
    FT: (2, 3, 2, 3),
    SB: (2, 3, 2, 3),
}
# 사양서 5.4 — (비약점, 약점). 원본에서 4 이상이던 보스를 약점으로 본다.
Z_SPEC = {
    Z_SHIPPUUGA: (3, 4),
    Z_RAIJINGEKI: (4, 5),
    Z_RYUENJIN: (4, 5),
    Z_HYOURETSUZAN: (4, 5),
}

TABLE_LO, TABLE_HI = 0x801061AC, 0x80108840

# 코드 케이브
#   CAVE(실행 파일 안의 0 영역)는 부팅 중 게임이 0으로 지운다(BSS). 그래서 코드는 여기에 '보관'만 하고,
#   진입점 로더가 지워지기 전에 RUN(커널 영역 위쪽, 모든 RAM 덤프에서 항상 0인 2KB)으로 복사해 실행한다.
#   케이브 코드의 모든 주소(점프·포인터)는 RUN 기준.
CAVE, CAVE_END = 0x8011CD00, 0x8011DA40   # 0x8011D7C0~ 도 실행 중 게임이 쓰는 버퍼(파일상 0)
#   보관 영역 2: 실행 파일 끝부분 중 진입점의 BSS 초기화(0x8012F510~)에 포함되는 구간. 로더 실행 직후 지워진다.
#   끝 LOADER_SIZE 바이트에는 로더 자체를 둔다.
CAVE2, CAVE2_END = 0x8012F510, 0x8012F800
LOADER_SIZE = 0x70
CAVE_A = CAVE_END - CAVE                     # 보관 영역 1 크기
RUN, RUN_END = 0x8000F000, 0x80010000
EXE_ENTRY = 0x800DB068


def src_to_run(addr):
    """보관 주소 -> 실행 주소 (보관 영역이 아니면 None)."""
    if CAVE <= addr < CAVE_END:
        return RUN + (addr - CAVE)
    if CAVE2 <= addr < CAVE2_END - LOADER_SIZE:
        return RUN + CAVE_A + (addr - CAVE2)
    return None


def table_starts(exe):
    """코드가 참조하는 데미지 테이블 시작 주소들 (분석 결과 고정 목록)."""
    return [0x8010642C, 0x801064AC, 0x8010652C, 0x801065AC, 0x8010662C, 0x801066AC, 0x8010672C,
            0x801067AC, 0x8010682C, 0x801068AC, 0x8010692C, 0x801069AC, 0x80106A2C, 0x80106AB0,
            0x80106B30, 0x80106BB0, 0x80106C30, 0x80106CB0, 0x80106D30, 0x80106DB0, 0x80106E30,
            0x80106EB0, 0x80106F30, 0x80106FB0, 0x80107030, 0x801070B0, 0x80107130, 0x801071B0,
            0x80107230, 0x801072B0, 0x80107330, 0x801073B0, 0x80107430, 0x801074B0, 0x80107530,
            0x801075B0, 0x80107630, 0x80107730, 0x801077B4, 0x80107834, 0x801078B4, 0x80107934,
            0x801079B4, 0x80107A34, 0x80107AB4, 0x80107B34, 0x80107BB4, 0x80107C34, 0x80107CB4,
            0x80107D34, 0x80107DB4, 0x80107E38, 0x80107EB8, 0x80107F38, 0x80107FC0, 0x80108040,
            0x801080C0, 0x80108140, 0x801081C0, 0x80108240, 0x801082C0, 0x80108340, 0x801083C0,
            0x80108440, 0x801084C0, 0x80108540, 0x801085C0, 0x80108640, 0x801086C0, 0x80108740,
            0x801087C0]


def damage_table_patches(exe):
    """사양서 2.1(면역 제거) + 2.2/4.2/5.4(B안 대미지) 적용."""
    def off(a):
        return a - EXE_BASE + EXE_HDR

    buf = bytearray(exe[off(TABLE_LO):off(TABLE_HI)])

    def get(t, i):
        o = t - TABLE_LO + 2 * i
        return buf[o], buf[o + 1]

    def put(t, i, dmg):
        o = t - TABLE_LO + 2 * i
        buf[o], buf[o + 1] = 0, dmg

    boss_tables = {t for t, _ in BOSSES.values()} | {IRIS}

    # 1) 보스: B안 적용 (면역 해제 포함)
    for name, (t, weak) in BOSSES.items():
        put(t, BUSTER_LEMON, 1)
        put(t, BUSTER_SEMI, 2)
        for i in BUSTER_FULL:
            put(t, i, 3)
        put(t, PLASMA_RESIDUE, 1)
        for w, (n, nw, c, cw) in X_SPEC.items():
            put(t, w, nw if w == weak else n)
            put(t, w + CHG, cw if w == weak else c)
    # 제로 필살기: 일반 보스 + 아이리스
    for t in [t for t, _ in BOSSES.values()] + [IRIS]:
        for z, (n, wk) in Z_SPEC.items():
            f, v = get(t, z)
            orig = 0 if f == 0xFF else v
            put(t, z, wk if orig >= 4 else n)

    # 2) 일반/중형 적: 특수무기 면역만 해제 (최소 유효타 1)
    #    대부분이 면역인 테이블(방패·무적 상태 테이블)은 가드 판정 유지를 위해 건드리지 않는다.
    for t in table_starts(exe):
        if t in boss_tables:
            continue
        ids = list(range(0, 37))
        immune = sum(1 for i in ids if get(t, i)[0] == 0xFF)
        passthru = sum(1 for i in ids if get(t, i)[0] == 0x02)
        if immune * 2 >= len(ids) or passthru * 2 >= len(ids):
            continue
        for w in X_SPECIALS:
            for i in (w, w + CHG):
                f, v = get(t, i)
                if f == 0xFF:
                    put(t, i, 1)

    orig = exe[off(TABLE_LO):off(TABLE_HI)]
    return [(TABLE_LO, bytes(orig), bytes(buf))]


# ---------------------------------------------------------------- 코드 패치
CODE_PATCHES = [
    # 3.2 호버 이동 페널티 삭제: 이동 시 호버 타이머(+0xD5)에 40을 넣는 sb 제거
    ('hover_no_move_penalty', 0x80038A90, w32(0xA20200D5), w32(0x00000000)),
    # 3.1 스톡 차지 2+2: 120프레임 단계(3발)를 2발로 (+0x9D / +0x9E 두 차지 카운터)
    ('stock_2plus2_a', 0x80038394, w32(0x24020003), w32(0x24020002)),
    ('stock_2plus2_b', 0x800384A4, w32(0x24020003), w32(0x24020002)),
    # 3.1 플라즈마 잔여 구체 다단히트 제한 (ID 21)
    #   원본: 4프레임마다 히트 그룹(+0x64)을 바꿔 90프레임 동안 계속 재타격
    #   변경: 45프레임에 한 번만 그룹 변경 → 구체당 최대 2틱 (본탄 3 + 1~2 = 4~5)
    ('plasma_residue_first_tick', 0x80092AB8, w32(0x24020004), w32(0x2402002D)),
    ('plasma_residue_next_tick', 0x80092CB4, w32(0x24030004), w32(0x2403007F)),

    # 4.1-2 그라운드 헌터 (ID 5 일반 / ID 14 차지)
    #   발사 테이블: 동시 탄 수 0x800F8E08[ID], 쿨타임(모션, 재발사 잠금) 0x800F8D88[ID*2]
    ('gh_max_shots_5', 0x800F8E08 + GH, b'\x03', b'\x05'),
    ('gh_fire_rate', 0x800F8D88 + GH * 2, bytes([20, 10]), bytes([18, 9])),
    #   탄속 ±6.0 -> ±7.0 px/f (lui 단위, +16.7%. 단일 명령으로 표현 가능한 가장 가까운 값)
    ('gh_speed_init_r', 0x80095924, w32(0x3C020006), w32(0x3C020007)),
    ('gh_speed_init_l', 0x80095928, w32(0x3C02FFFA), w32(0x3C02FFF9)),
    ('gh_speed_floor_r', 0x80095D18, w32(0x3C020006), w32(0x3C020007)),
    ('gh_speed_floor_l', 0x80095D1C, w32(0x3C02FFFA), w32(0x3C02FFF9)),
    ('gh_speed_wall', 0x80095D64, w32(0x3C02FFFA), w32(0x3C02FFF9)),
    #   차지: 추가 입력(+0x7C & 0x0C) 없이 발사 즉시 분기 시작
    ('ghc_auto_split', 0x80096054, w32(0x10400006), w32(0x00000000)),
    #   차지: 분기 간격 4 -> 8프레임 (본탄 수명 20 -> 40프레임, 사거리 약 2배)
    ('ghc_lifetime_x2', 0x800960AC, w32(0x24020004), w32(0x24020008)),

    # 4.1-4 트윈 슬래셔 (ID 8): 두 탄 각도 ±22.5° -> ±11.25° (32분할 각도 2/30 -> 1/31)
    ('ts_angle_a', 0x800979AC, w32(0x24050002), w32(0x24050001)),
    ('ts_angle_b', 0x800979B4, w32(0x2405001E), w32(0x2405001F)),
    # 4.1-4 더블 사이클론 (ID 7): 생성 X 오프셋 (뒤 -17, 앞 +26) -> (뒤 -6, 앞 +16)
    ('dc_spawn_back', 0x80108B10, bytes([0xEF]), bytes([0xFA])),
    ('dc_spawn_front', 0x80108B12, bytes([26]), bytes([16])),
    # 4.1-1 에이밍 레이저 차지 (ID 15): 3차 피드백으로 원작 고정 발사 자세(상태 0x20)로 되돌림.
    #   (이동 사격 경로에서는 발동 순간 버스터 자세가 나오지 않음) 피격 슈퍼아머는 asm_patches에서 유지.
    # 4.1-4 더블 사이클론 (3차 피드백)
    #   일반(ID 7): 적중 시 소멸 플래그(적중 동작표 0x800F4760 + ID*5 + 2) 1 -> 0 = 관통
    ('dc_pierce', 0x800F4760 + DC * 5 + 2, b'\x01', b'\x00'),
    #   차지(ID 16): X 피격 플래그(+0xBF) 검사로 소멸하던 것 제거
    ('dcc_keep_on_player_hit', 0x80097400, w32(0x24050001), w32(0x00000000)),
    #   차지 판정 박스 0x80108AFC (-12,-28,24,54) -> (-12,-48,24,96): 화면 판정 크기(위아래 48)와 일치
    ('dcc_box_y', 0x80108AFC, bytes([0xF4, 0xE4, 24, 54]), bytes([0xF4, 0xD0, 24, 96])),
    # 4.1-4 라이징 파이어 (ID 4): 발사 모션/재발사 잠금 10/10 -> 6/6
    ('rf_recovery', 0x800F8D88 + RF * 2, bytes([10, 10]), bytes([6, 6])),

    # ---- 2차 패치
    # 프로스트 타워 (ID 2 / 차지 11 공용): 엑스 발동 자세 = 상태 0x26, 애니 0x5F(0x80119D58, 엑스 전용)
    #   [길이, 이벤트, 진행, 프레임] × n. 1번 항목(이벤트 0x80)에서 타워 생성, 진행 0 항목에 닿으면 자세 해제.
    #   생성까지 4 -> 3f, 생성 후 경직 3+2+2+20 = 27 -> 2+2+2+10 = 16f (총 31 -> 19f)
    ('ft_pose_startup', 0x80119D58, bytes([4]), bytes([3])),
    ('ft_pose_recovery_a', 0x80119D5C, bytes([3]), bytes([2])),
    ('ft_pose_recovery_b', 0x80119D68, bytes([20]), bytes([10])),
    #   타워 객체 형성 애니 0x8011BA88: 2+2+2+20(+이벤트 0x80에서 완성) -> 1+1+1+12. 완성 전에는 공중이어도 낙하하지 않음
    ('ft_form_a', 0x8011BA88, bytes([2]), bytes([1])),
    ('ft_form_b', 0x8011BA8C, bytes([2]), bytes([1])),
    ('ft_form_c', 0x8011BA90, bytes([2]), bytes([1])),
    ('ft_form_d', 0x8011BA94, bytes([20]), bytes([12])),
    #   낙하 중력 0x4200 -> 0x8000 (/65536 px/f², 최고 낙하 속도 6.5 px/f는 공용 상한이라 그대로)
    ('ft_fall_gravity', 0x80094080, w32(0x24024200), w32(0x34028000)),   # ori v0, zero, 0x8000

    # 빙열참 급강하 시작 속도 -3.0 -> -5.0 px/f (중력 0x4200 그대로, 상한 -6.5 도달 13.6f -> 5.8f)
    ('hyouretsuzan_dive_speed', 0x8003ABE0, w32(0x3C02FFFD), w32(0x3C02FFFB)),
]


def asm_patches(exe):
    from asm import asm

    def orig(a, n):
        o = a - EXE_BASE + EXE_HDR
        return exe[o:o + n]

    out = []

    # 3.1 L1+R1 실시간 암 전환
    #   원본 0x8003703C: L1+R1 동시 입력 시 버스터로 복귀하는 분기 (13워드)
    #   변경: 새로 눌린 입력(a2 = +0x80)에 L1/R1이 있을 때만 1회 발동
    #         암(+0xB8, 전역 0x801722C0)을 1<->2 교환 -> 차지/오라/사운드 초기화 -> 무기 교체 SE -> 스톡 0 -> 버스터 복귀
    #   입력 비트: 0x200 = R1, 0x400 = L1 (키 설정표 0x800EE60C)
    #   차지샷 선택(0x800371E0): 스톡 잔탄 있으면 ID 19, 풀차지면 +0xB8 != 0 ? 20(플라즈마) : 18
    a = 0x8003703C
    new = asm(a, [
        'andi v0, a2, 0x600',
        'lbu v1, 0xb8(s0)',
        'beqz v0, 0x80037144',
        'nop',
        'beqz v1, 0x80037144',      # 암 파츠 없음
        'xori v1, v1, 3',           # 1(스톡) <-> 2(플라즈마)
        'sb v1, 0xb8(s0)',
        'lui at, 0x8017',
        'sb v1, 0x22c0(at)',
        'jal 0x80038520',           # 차지 타이머/레벨/오라/사운드 초기화
        'move a0, s0',
        'j 0x80037130',             # 기존 무기교체 SE 호출 + 스톡(+0xA6)=0 재사용
        'sb zero, 0x93(s0)',        # 버스터로 복귀 (L1/R1이 1~2프레임 어긋나 먼저 넘어간 무기를 되돌림)
    ])
    out.append(('arm_toggle_L1R1', a, orig(a, len(new)), new))

    # ---- 제로 세이버 판정 박스 (0x80108B8C, 4바이트 = x, y, w, h / x 음수 = 전방)
    BOX = 0x80108B8C

    def box(i):
        o = BOX - EXE_BASE + EXE_HDR + 4 * i
        x, y, w, h = struct.unpack_from('<bbBB', exe, o)
        return [x, y, w, h]

    def extend(b, px):
        x, y, w, h = b
        nx = max(-128, x - px)
        return [nx, y, w + (x - nx), h]

    # 5.2-4 뇌신격 전방 리치 연장: 찌르기 박스 38~42를 16px 앞으로 (43·44는 이미 x=-128 한계)
    for i in range(38, 43):
        b = box(i)
        nb = extend(b, 16)
        out.append((f'raijingeki_box{i}', BOX + 4 * i, struct.pack('<bbBB', *b), struct.pack('<bbBB', *nb)))

    # 5.3 천공패 세이버 익스텐드: 천공패 보유(+0xB9 & 0x40) 시 기본 공격(ID 24~28, 30, 31)만
    #     전방 박스를 늘린 대체 박스표를 사용. 대체표·코드는 미사용 영역(코드 케이브)에 둔다.
    #     3차 피드백: 14px는 체감 불가 → 40/8px, 4차 피드백: 너무 김 → 전방 +20px, 위아래 각 +4px
    TENKUUHA_FWD, TENKUUHA_VERT = 20, 4   # 4차 피드백: 40/8은 너무 김 → 증가분 절반
    BASIC_BOXES = list(range(1, 17)) + list(range(22, 36))
    alt = bytearray()
    for i in range(64):
        b = box(i)
        if i in BASIC_BOXES and b[0] < 0:
            b = extend(b, TENKUUHA_FWD)
            b[1] = max(-128, b[1] - TENKUUHA_VERT)
            b[3] = min(255, b[3] + 2 * TENKUUHA_VERT)
        alt += struct.pack('<bbBB', *b)
    def put(name, run_addr, code):
        """RUN 주소용으로 조립한 코드를 보관 영역(1 → 2 순)에 보관 (로더가 RUN으로 복사)."""
        assert RUN <= run_addr and run_addr + len(code) <= RUN_END
        off, pos, part = run_addr - RUN, 0, 0
        while pos < len(code):
            if off + pos < CAVE_A:
                src, room = CAVE + off + pos, CAVE_A - (off + pos)
            else:
                k = off + pos - CAVE_A
                src, room = CAVE2 + k, (CAVE2_END - LOADER_SIZE) - (CAVE2 + k)
                assert room > 0, f'보관 영역 부족 {name} {run_addr:#x} {len(code)}'
            n = min(room, len(code) - pos)
            out.append((name if part == 0 else f'{name}#{part}', src, orig(src, n), code[pos:pos + n]))
            pos += n
            part += 1

    ALT = RUN
    put('tenkuuha_alt_boxes', ALT, bytes(alt))

    stub_at = ALT + len(alt)
    stub = asm(stub_at, [
        'lui v1, 0x8011',
        'addiu v1, v1, -0x7474',     # 원본 박스표
        'lbu t0, 0xb9(a1)',          # a1 = 플레이어
        'lbu t1, 1(a0)',             # a0 = 세이버 객체, +1 = 공격 ID
        'andi t0, t0, 0x40',         # 천공패 보유
        'beqz t0, done',
        'addiu t1, t1, -24',
        'sltiu t2, t1, 8',
        'beqz t2, done',
        'li t2, 1',
        'sllv t2, t2, t1',
        'andi t2, t2, 0xdf',         # ID 24,25,26,27,28,30,31 (29 질풍아 제외)
        'beqz t2, done',
        'nop',
        f'lui v1, {(ALT + 0x8000) >> 16 & 0xFFFF:#x}',
        f'addiu v1, v1, {((ALT & 0xFFFF) ^ 0x8000) - 0x8000:#x}',
        'done:',
        'j 0x800981a4',              # 원래 흐름: addu v0, v0, v1 / sw v0, 0x50(a0)
        'nop',
    ])
    put('tenkuuha_stub', stub_at, stub)
    # 0x80098198 sll v0,v1,2 는 그대로 두고, 박스표 주소를 만드는 lui/addiu 두 워드를 점프로 교체
    hook = asm(0x8009819C, [f'j {stub_at:#x}', 'nop'])
    out.append(('tenkuuha_hook', 0x8009819C, orig(0x8009819C, 8), hook))

    # ---------------- 5.2 제로 캔슬 시스템 (상태 함수표 포인터를 케이브 래퍼로 교체)
    # 원작 함수:
    #   0x80033A34 공중 행동 시도: 공원무(2단 점프, 비트 0x04) 또는 비연각(공중 대시, 비트 0x10).
    #              +0x86(공중 자원 사용 기록)이 0일 때만 동작 = 순정 '택1' 규칙 그대로
    #   0x80039DE0 공원무 단독 시도 (대시 점프 후 빙열참 캔슬용)
    #   0x80033468 지상 대시/점프 시도 (+0x84 != 0 이면 점프가 대시 점프로 판정)
    #   0x8003A044 질풍아 시도 (비트 0x80 + 특수 버튼)
    # +0x89 & 8 = 착지, +0x24 = Y 속도(양수 = 상승), +0x05 = 상태
    pc = [stub_at + len(stub)]
    pc[0] = (pc[0] + 15) & ~15

    def cave(name, lines):
        a = pc[0]
        code = asm(a, lines)
        put(name, a, code)
        pc[0] = (a + len(code) + 15) & ~15
        return a

    PRO = ['addiu sp, sp, -0x20', 'sw ra, 0x18(sp)', 'sw s0, 0x14(sp)', 'move s0, a0']
    EPI = ['out:', 'lw ra, 0x18(sp)', 'lw s0, 0x14(sp)', 'jr ra', 'addiu sp, sp, 0x20']

    def ptr_patch(name, table_addr, old_fn, new_fn):
        out.append((name, table_addr, w32(old_fn), w32(new_fn)))

    # 용염인 (상태 0x39, 서브상태표 0x800F8EF4): 상승 시작(서브상태 1, 판정 발생 후)부터 공원무/비연각 택1 캔슬
    #   (2차 피드백: 정점 이후만 가능하던 것을 발동 중에도 가능하게)
    #   2차 패치: 비연각(비트 0x10) 보유 시 빙열참(0x80039D08: 비트 0x02 + 아래 + 특수)으로도 캔슬.
    #   빙열참 시도 함수는 +0x8E(기술 사용 중)가 0이어야 동작하므로 잠시 지웠다가 실패하면 되돌린다.
    #   서브상태 1·2 래퍼를 하나로 합치고 +0x06으로 원래 함수를 고른다 (보관 영역 절약).
    w = cave('ryuenjin_cancel', PRO + [
        'lbu v0, 0x89(s0)',
        'nop',
        'andi v0, v0, 8',
        'bnez v0, orig',            # 착지 중이면 캔슬 없음
        'nop',
        'jal 0x80033a34',
        'move a0, s0',
        'beqz v0, hyou',
        'nop',
        'sb zero, 0x8e(s0)',        # 기술 사용 중 플래그 해제 (안 하면 특수기·세이버 입력이 잠김: 3차 버그1)
        'j out',
        'sb zero, 0x7a(s0)',        # 용염인 무적 해제
        'hyou:',
        'lbu v0, 0xb9(s0)',
        'nop',
        'andi v0, v0, 0x10',
        'beqz v0, orig',            # 비연각 미보유
        'lb v0, 0x8e(s0)',
        'sb zero, 0x8e(s0)',
        'sw v0, 0x10(sp)',
        'jal 0x80039d08',           # 성공 시 +0x8E = 1, 상태 0x36으로 전환
        'move a0, s0',
        'lw v1, 0x10(sp)',
        'beqz v0, restore',
        'nop',
        'j out',
        'sb zero, 0x7a(s0)',        # 용염인 무적 해제
        'restore:',
        'sb v1, 0x8e(s0)',
        'orig:',
        'lb v0, 6(s0)',
        'li v1, 1',
        'bne v0, v1, sub2',
        'nop',
        'jal 0x8003af24',
        'move a0, s0',
        'j out',
        'nop',
        'sub2:',
        'jal 0x8003af64',
        'move a0, s0',
    ] + EPI)
    for sub, fn in ((1, 0x8003AF24), (2, 0x8003AF64)):
        ptr_patch(f'ryuenjin_sub{sub}_ptr', 0x800F8EF4 + 4 * sub, fn, w)

    # 빙열참 (상태 0x36, 서브상태표 0x800F8EE8[1] = 급강하): 남은 공중 자원으로 캔슬
    #   일반 점프 후: 공원무/비연각 택1, 대시 점프(+0x86 == 2) 후: 공원무만, 이미 사용: 불가
    w = cave('hyouretsuzan_cancel', PRO + [
        'lbu v0, 0x89(s0)',
        'lb v1, 0x86(s0)',
        'andi v0, v0, 8',
        'bnez v0, orig',
        'li v0, 2',
        'bne v1, v0, generic',
        'nop',
        'jal 0x80039de0',
        'move a0, s0',
        'j check',
        'nop',
        'generic:',
        'jal 0x80033a34',
        'move a0, s0',
        'check:',
        'beqz v0, orig',
        'nop',
        'sb zero, 0x8e(s0)',            # 기술 사용 중 플래그 해제
        'j out',
        'sb zero, 0x7a(s0)',
        'orig:',
        'jal 0x8003ac24',
        'move a0, s0',
    ] + EPI)
    ptr_patch('hyouretsuzan_sub1_ptr', 0x800F8EE8 + 4, 0x8003AC24, w)

    # 질풍아 (상태 0x3B, 상태표 0x800F8ACC + 0x3B*4): 판정 발생 후 지상에서 점프(대시 점프)/대시 캔슬
    #   판정 발생 = 애니메이션(0x68)이 생성 이벤트 프레임(0x8011AFF0)을 지났을 때
    w = cave('shippuuga_cancel', ['addiu sp, sp, -0x20', 'sw ra, 0x18(sp)', 'sw s0, 0x14(sp)', 'move s0, a0',
        'jal 0x8003b290',
        'nop',
        'lb v0, 5(s0)',
        'li v1, 0x3b',
        'beq v0, v1, active',
        'nop',
        # --- 질풍아 종료: 공중(비연각에서 발동)이면 지상 상태로 넘어가 공중에 서 버리므로 낙하 상태로 전환
        #     착지 X이고 새 상태가 낙하·공중 베기·빙열참이 아니면 → 낙하(7) + 공중 자원 '사용함'(+0x86 = 3)
        #     (4차 피드백: 질풍아 시작 함수 0x80036088이 +0x86을 0으로 지우므로 +0x86 조건은 쓰지 않는다)
        'lbu v1, 0x89(s0)',
        'nop',
        'andi v1, v1, 8',
        'bnez v1, out',
        'li v1, 7',
        'beq v0, v1, out',
        'li v1, 0x32',
        'beq v0, v1, out',
        'li v1, 0x38',
        'beq v0, v1, out',
        'li v1, 0x36',
        'beq v0, v1, out',
        'nop',
        'move a0, s0',
        'jal 0x80038568',           # 낙하 애니 (점프 상태가 정점에서 쓰는 것과 동일)
        'li a1, 0xb',
        'li v0, -1',
        'sb v0, 0x67(s0)',
        'li v0, 7',
        'sb v0, 5(s0)',
        'sb zero, 6(s0)',
        'sw zero, 0x24(s0)',
        'sw zero, 0x20(s0)',
        'sw zero, 0x28(s0)',
        'li v0, 0x4200',
        'sw v0, 0x2c(s0)',          # 중력 (질풍아가 0으로 지워 둠 → 5차: 낙하 상태에서도 떠 있던 원인)
        'li v0, 3',
        'sb v0, 0x86(s0)',          # 착지 전까지 공원무·비연각 불가
        'sb zero, 0x8e(s0)',
        'j out',
        'sb zero, 0x7a(s0)',
        'active:',
        'lbu v0, 0x89(s0)',
        'lw v1, 0x34(s0)',
        'andi v0, v0, 8',
        'beqz v0, out',             # 공중(비연각 중 질풍아)은 캔슬 없음
        'lui v0, 0x8011',
        'ori v0, v0, 0xaff4',
        'sltu v0, v1, v0',
        'bnez v0, out',             # 아직 판정 전
        'lb v0, 0x84(s0)',
        'li v1, 1',
        'sb v0, 0x10(sp)',
        'sb v1, 0x84(s0)',          # 점프 캔슬 = 대시 점프 판정
        'jal 0x80033468',
        'move a0, s0',
        'beqz v0, restore',
        'lb v0, 0x10(sp)',
        'sb zero, 0x8e(s0)',        # 캔슬 성공: 기술 사용 중 플래그 해제
        'j out',
        'sb zero, 0x7a(s0)',
        'restore:',
        'nop',                      # 로드 지연 슬롯 (R3000: 바로 다음 명령은 이전 값을 봄)
        'sb v0, 0x84(s0)',          # 캔슬 안 했으면 원래 값 복원
    ] + EPI)
    ptr_patch('shippuuga_state_ptr', 0x800F8ACC + 4 * 0x3B, 0x8003B290, w)

    # 뇌신격 발동 속도 1.5배 (2차 피드백): 플레이어 애니 0x5F + 공격 객체 애니 119의 프레임 길이를 2/3로
    #   (2,2,2 -> 1,1,2 처럼 오차 누적 반올림. 마지막 정지 프레임(96)은 유지) → 이벤트 순서·판정 박스는 그대로
    def scale_anim(name, start, count):
        acc = 0.0
        for k in range(count):
            fa = start + 4 * k
            d0 = exe[fa - EXE_BASE + EXE_HDR]
            if d0 >= 96:
                continue
            acc += d0 * 2 / 3
            nd = max(1, int(acc + 0.5))
            acc -= nd
            if nd != d0:
                out.append((f'{name}_{fa:x}', fa, bytes([d0]), bytes([nd])))
    scale_anim('raijingeki_player_anim', 0x8011AC2C, 40)
    scale_anim('raijingeki_object_anim', 0x8011AD70, 32)

    # 질풍아 후딜 감소: 애니 0x68 종료부 프레임 길이 2/4/6/4 -> 1/2/3/2
    for fa, (o_, n_) in zip((0x8011B018, 0x8011B01C, 0x8011B020, 0x8011B024), ((2, 1), (4, 2), (6, 3), (4, 2))):
        out.append((f'shippuuga_recovery_{fa:x}', fa, bytes([o_]), bytes([n_])))

    # 공중 질풍아: 비연각(상태 0x0D) 중 제로면 질풍아 입력 확인.
    #   0x80032550 (jal 0x80015DFC / move a0,s0) 를 케이브로 점프시키고, 발동 시 함수 끝으로 복귀
    w = cave('air_shippuuga', [
        'lb v0, 2(s0)',
        'nop',
        'beqz v0, normal',
        'nop',
        'jal 0x8003a044',
        'move a0, s0',
        'beqz v0, normal',
        'nop',
        'j 0x8003257c',
        'nop',
        'normal:',
        'jal 0x80015dfc',
        'move a0, s0',
        'j 0x80032558',
        'nop',
    ])
    out.append(('air_shippuuga_hook', 0x80032550, orig(0x80032550, 8), asm(0x80032550, [f'j {w:#x}', 'nop'])))

    # ---------------- 4.1-1 에이밍 레이저 (ID 6 일반)
    #   원본 0x800964E4~0x80096534: 위/아래 입력으로 조준 커서(+0x8C, 8 = 정면) 이동.
    #   록온 원리: 커서 박스(40x40)가 적과 겹치면 그 적에게 레이저 생성(0x80096668), 최대 3기(+0xC8/CC/D0).
    #   변경(2차 피드백): 조준선은 보이지 않게 하고, 전방 반원(반경 160px) 안의 아직 록온 안 된
    #         가장 가까운 적 위치로 커서를 매 프레임 옮긴다 → 원작 록온 루틴이 그대로 조준.
    #   1) 위/아래 입력 처리(0x800964E4~0x80096534) 건너뜀
    out.append(('aiming_laser_skip_updown', 0x800964E4, orig(0x800964E4, 8),
                asm(0x800964E4, ['j 0x80096538', 'nop'])))
    #   2) 커서 위치 계산(0x800965B0) 직후 0x80096544에서 적 위치로 덮어쓰기. s2 = 커서, s1 = 플레이어
    AL_RADIUS = 160
    w = cave('aiming_laser_autoaim', [
        'lh t4, 0xa(s1)',            # 플레이어 x
        'lh t5, 0xe(s1)',            # 플레이어 y
        'lbu t6, 0x15(s1)',          # 방향 (0 = 왼쪽)
        'lw t7, 0xc8(s1)',           # 이미 록온한 적
        'lw t8, 0xcc(s1)',
        'lw t9, 0xd0(s1)',
        'lui t0, 0x8014',
        'addiu t0, t0, -0x4050',     # 적 배열
        'addiu t1, t0, 0x1d40',
        f'li t2, {AL_RADIUS + 1}',
        'move t3, zero',
        'loop:',
        'lbu v0, 0(t0)',
        'lw a3, 0x54(t0)',
        'beqz v0, next',
        'andi v1, v0, 4',
        'bnez v1, next',
        'lb v1, 0x5c(t0)',
        'beqz a3, next',
        'lb a2, 0x7a(t0)',
        'blez v1, next',
        'nop',
        'bnez a2, next',             # 무적 상태 적 제외
        'nop',
        'beq t0, t7, next',
        'nop',
        'beq t0, t8, next',
        'nop',
        'beq t0, t9, next',
        'nop',
        'lh a0, 0xa(t0)',
        'lh a1, 0xe(t0)',
        'subu a0, a0, t4',           # dx
        'subu a1, a1, t5',           # dy
        'bnez t6, right',
        'nop',
        'subu a0, zero, a0',         # 왼쪽을 보면 dx 반전 → 전방 = 양수
        'right:',
        'slti v0, a0, -8',
        'bnez v0, next',             # 뒤쪽(반원 밖)
        'nop',
        'bgez a0, p1',
        'nop',
        'subu a0, zero, a0',
        'p1:',
        'bgez a1, p2',
        'nop',
        'subu a1, zero, a1',
        'p2:',
        'slt v0, a0, a1',
        'beqz v0, p3',
        'nop',
        'move a0, a1',               # 거리 = max(|dx|, |dy|)
        'p3:',
        'slt v0, a0, t2',
        'beqz v0, next',
        'nop',
        'move t2, a0',
        'move t3, t0',
        'next:',
        'addiu t0, t0, 0x9c',
        'sltu v0, t0, t1',
        'bnez v0, loop',
        'nop',
        'beqz t3, done',
        'nop',
        'lw v0, 8(t3)',
        'lw v1, 0xc(t3)',
        'sw v0, 8(s2)',              # 커서를 적 위치로
        'sw v1, 0xc(s2)',
        'done:',
        'lui v0, 0x8011',            # 원래 명령 2개
        'addiu v0, v0, -0x7534',
        'j 0x8009654c',
        'nop',
    ])
    out.append(('aiming_laser_autoaim_hook', 0x80096544, orig(0x80096544, 8), asm(0x80096544, [f'j {w:#x}', 'nop'])))
    #   3) 조준선 숨김: 함수 끝(0x80096590)에서 표시 플래그 +3 = 0
    w = cave('aiming_laser_hide', [
        'lw ra, 0x20(sp)',
        'lw s3, 0x1c(sp)',
        'j 0x80096598',
        'nop',
    ])
    out.append(('aiming_laser_hide_hook', 0x80096590, orig(0x80096590, 8),
                asm(0x80096590, [f'j {w:#x}', 'sb zero, 3(s2)'])))

    # ---------------- 4.1-1 차지 에이밍 레이저 슈퍼아머
    #   피격 시 HP 바이트에 0x80 플래그 → 0x80033D48에서 경직 함수 0x80033DA8 호출(넉백·피격 상태 0x11).
    #   차지 레이저 발사 중(+0x97 == 15 && +0x99 != 0)이고 죽지 않는 피격이면:
    #   플래그만 지우고 무적 프레임(+0x61)·깜빡임(+0xA4)·피격음만 적용, 경직/넉백 없음 → 레이저 유지.
    w = cave('al_charge_super_armor', [
        'lbu v0, 0x97(a0)',
        'lbu v1, 0x99(a0)',
        'li t0, 15',
        'bne v0, t0, normal',
        'nop',
        'beqz v1, normal',
        'nop',
        'lbu v0, 0x5c(a0)',
        'nop',
        'andi v0, v0, 0x7f',
        'beqz v0, normal',           # HP 0 = 사망 처리는 원작대로
        'nop',
        'addiu sp, sp, -0x20',
        'sw ra, 0x18(sp)',
        'sb v0, 0x5c(a0)',           # 피격 플래그 제거
        'li v0, 60',
        'sb v0, 0x61(a0)',           # 무적 프레임
        'li v0, 1',
        'sb v0, 0xa4(a0)',           # 깜빡임
        'move a2, a0',
        'li a0, 3',
        'jal 0x80015440',            # 피격음
        'li a1, 1',
        'lw ra, 0x18(sp)',
        'nop',                       # 로드 지연 슬롯
        'jr ra',
        'addiu sp, sp, 0x20',
        'normal:',
        'j 0x80033da8',
        'nop',
    ])
    out.append(('al_charge_super_armor_hook', 0x80033D48, w32(0x0C00CF6A), asm(0x80033D48, [f'jal {w:#x}'])))

    # ---------------- 4.1-3 소울 바디 차지 리워크 (ID 12)
    #   원작: 차지 시 X가 홀로그램 상태(0x23)로 진입.  변경: 반투명 분신 탄(ID 12)을 30프레임 간격으로 6발.
    #   각 분신은 생성 순간 가장 가까운 적의 좌표를 스냅샷 조준해 8px/f로 직선 돌진(45프레임 후 소멸).
    #   분신이 살아 있는 동안 X 무적(+0x7A, 피격 함수가 0이 아니면 대미지 무시). 분신이 소멸할 때 해제.
    #   분신 외형 = 일반 소울 바디와 같은 방식(X의 현재 스프라이트 복사, 반투명 플래그 +0x16=1)
    #   대미지 = ID 12 테이블 값(사양서 발당 2, 약점 3)
    SB_SPEED_SHIFT = 19   # 8.0px/f = (d << 16) * 8 / max(|dx|,|dy|)
    clone = cave('soul_body_clone', [
        'addiu sp, sp, -0x20', 'sw ra, 0x18(sp)', 'sw s0, 0x14(sp)', 'sw s1, 0x10(sp)',
        'move s0, a0',
        'lui s1, 0x8014',
        'addiu s1, s1, 0x19a8',      # 플레이어
        'lb v0, 4(s0)',
        'nop',
        'bnez v0, run',
        'li v0, 1',
        # --- 초기화
        'sb v0, 4(s0)',
        'sb v0, 3(s0)',
        'sb v0, 0x64(s0)',
        'sb v0, 0x16(s0)',           # 반투명
        'sb zero, 0x90(s0)',
        'lw v0, 0x30(s1)',
        'lw v1, 0x38(s1)',
        'sw v0, 0x30(s0)',
        'sw v1, 0x38(s0)',
        'lw v0, 0x3c(s1)',
        'li v1, 71',                 # X 대시 스프라이트 프레임 (ms 덤프: 대시 중 +0x47 = 71, 정의표는 고정 데이터)
        'sw v0, 0x3c(s0)',
        'sb v1, 0x47(s0)',
        # X 그래픽은 현재 프레임만 VRAM (0x140, 0)에 올라감(+0x40 = 0x500). 분신은 무기 탄용 영역
        # (0x140, 0x20)에 대시 프레임을 직접 올리고 +0x40 = 0x520(페이지 5, v 0x20)으로 그린다(5차: 그래픽 깨짐 수정)
        'li v0, 0x520',
        'sh v0, 0x40(s0)',
        'li v0, 0xff',
        'sb v0, 0x48(s0)',           # 업로드 캐시 무효화 → 첫 프레임에 업로드
        'sb zero, 0x49(s0)',         # 압축 해제 버퍼 0번 (무기 탄용, 차지 소울 바디 중엔 미사용)
        'li v0, 0x7801',
        'sh v0, 0x42(s0)',
        'lui v0, 0x8011',
        'addiu v0, v0, -0x75e0',     # 일반 소울 바디 판정 박스
        'sw v0, 0x50(s0)',
        'lw v0, 8(s1)',
        'lw v1, 0xc(s1)',
        'sw v0, 8(s0)',
        'sw v1, 0xc(s0)',
        'sw zero, 0x28(s0)',
        'sw zero, 0x2c(s0)',
        # --- 가장 가까운 적 탐색 (적 배열 0x8013BFB0, 0x9C x 48)
        'lui t0, 0x8014',
        'addiu t0, t0, -0x4050',
        'addiu t1, t0, 0x1d40',
        'li t2, 0x7fff',
        'move t3, zero',
        'lh t4, 0xa(s0)',
        'lh t5, 0xe(s0)',
        'loop:',
        'lbu v0, 0(t0)',
        'lw a3, 0x54(t0)',
        'beqz v0, next',
        'andi v1, v0, 4',
        'bnez v1, next',
        'lb v1, 0x5c(t0)',
        'beqz a3, next',
        'nop',
        'blez v1, next',
        'nop',
        'lh a0, 0xa(t0)',
        'lh a1, 0xe(t0)',
        'subu a0, a0, t4',
        'subu a1, a1, t5',
        'bgez a0, p1',
        'nop',
        'subu a0, zero, a0',
        'p1:',
        'bgez a1, p2',
        'nop',
        'subu a1, zero, a1',
        'p2:',
        'addu a2, a0, a1',
        'slt v0, a2, t2',
        'beqz v0, next',
        'nop',
        'move t2, a2',
        'move t3, t0',
        'next:',
        'addiu t0, t0, 0x9c',
        'sltu v0, t0, t1',
        'bnez v0, loop',
        'nop',
        'beqz t3, fwd',
        'nop',
        # --- 목표 방향 속도: v = d * 8 / max(|dx|,|dy|)
        'lh a0, 0xa(t3)',
        'lh a1, 0xe(t3)',
        'subu a0, a0, t4',           # dx
        'subu a1, a1, t5',           # dy (화면 아래 +)
        'move a2, a0',
        'bgez a2, q1',
        'move a3, a1',
        'subu a2, zero, a2',
        'q1:',
        'bgez a3, q2',
        'nop',
        'subu a3, zero, a3',
        'q2:',
        'slt v0, a2, a3',
        'beqz v0, q3',
        'nop',
        'move a2, a3',
        'q3:',
        'beqz a2, fwd',
        'nop',
        f'sll v0, a0, {SB_SPEED_SHIFT}',
        'div v0, a2',
        'mflo v0',
        f'sll v1, a1, {SB_SPEED_SHIFT}',
        'sw v0, 0x20(s0)',
        'slt v0, zero, v0',
        'sll v0, v0, 6',
        'sb v0, 0x15(s0)',           # 진행 방향으로 향함
        'div v1, a2',
        'mflo v1',
        'nop',
        'nop',
        'subu v1, zero, v1',         # +0x24 양수 = 위
        'j run',
        'sw v1, 0x24(s0)',
        'fwd:',
        'lbu v1, 0x15(s1)',
        'lui v0, 8',
        'bnez v1, f1',
        'nop',
        'lui v0, 0xfff8',
        'f1:',
        'sw v0, 0x20(s0)',
        'sw zero, 0x24(s0)',
        'sb v1, 0x15(s0)',
        # --- 매 프레임
        'run:',
        'lbu v0, 0x90(s0)',
        'li v1, 30',
        'addiu v0, v0, 1',
        'bne v0, v1, nospawn',
        'sb v0, 0x90(s0)',
        'lbu v1, 0x92(s0)',
        'nop',
        'beqz v1, nospawn',
        'li a0, 1',
        'li a1, 12',
        'move a2, zero',
        'jal 0x80036df4',            # 다음 분신
        'move a3, zero',
        'beqz v0, spawnfail',
        'lbu v1, 0x92(s0)',
        'sb zero, 4(v0)',
        'addiu v1, v1, -1',
        'sb v1, 0x92(v0)',
        'li v1, 0xff',
        'j nospawn',
        'sb v1, 0x92(s0)',           # 0xFF = 다음 분신에게 넘김
        'spawnfail:',
        'sb zero, 0x92(s0)',         # 생성 실패 → 이 분신이 마지막
        'nospawn:',
        'lbu v0, 0x90(s0)',
        'nop',
        'sltiu v0, v0, 45',
        'bnez v0, alive',
        'nop',
        # --- 소멸: 마지막 분신이면 X의 발동 자세(상태 0x23, +0xDE 대기)와 무적을 해제
        'lbu v0, 0x92(s0)',
        'li v1, 0xff',
        'beq v0, v1, del',
        'nop',
        'sb zero, 0xde(s1)',
        'sb zero, 0x7a(s1)',
        'del:',
        'jal 0x8002b190',
        'move a0, s0',
        'j out',
        'nop',
        'alive:',
        'li v0, 1',
        'sb v0, 0x7a(s1)',           # X 무적 유지
        'jal 0x8002b6e8',            # 속도 적용
        'move a0, s0',
        'move a0, s0',
        'li a1, 0x140',
        'jal 0x80015f00',            # 대시 프레임 그래픽을 VRAM (0x140, 0x20)에 업로드 (바뀔 때만 실제 전송)
        'li a2, 0x20',
        'move a0, s0',
        'li a1, 0x80',
        'jal 0x8002b36c',
        'li a2, 0x20',
        'out:',
        'lw ra, 0x18(sp)', 'lw s0, 0x14(sp)', 'lw s1, 0x10(sp)', 'jr ra', 'addiu sp, sp, 0x20',
    ])
    ptr_patch('soul_body_clone_ptr', 0x800F2740 + 4 * (SB + CHG), 0x80092304, clone)

    fire = cave('soul_body_fire', [
        'addiu sp, sp, -0x20', 'sw ra, 0x18(sp)',
        'li a0, 1',
        'li a1, 12',
        'move a2, zero',
        'jal 0x80036df4',
        'move a3, zero',
        'beqz v0, out',
        'li v1, 5',
        'sb zero, 4(v0)',
        'sb v1, 0x92(v0)',           # 이후 5발 추가 = 총 6발
        'out:',
        'lw ra, 0x18(sp)', 'nop', 'jr ra', 'addiu sp, sp, 0x20',   # nop = 로드 지연 슬롯 (1차 크래시 원인)
    ])
    # 3차 피드백: 원작처럼 X는 발동 자세로 고정·무적(상태 0x23, +0xDE/+0x7A = 1)이 되고,
    #   원작 홀로그램 대신 분신을 생성. 상태 0x23 초기화(0x800391A4)의 애니 이벤트 시점에서
    #   0x800391F0~0x800391FC (홀로그램 효과 함수 호출·홀로그램 객체 설정 시작)를 분신 발사로 교체하고
    #   홀로그램 설정 전체(~0x8003924C)를 건너뛴다. X는 서브상태 1에서 +0xDE가 0이 될 때까지 대기
    #   → 마지막 분신이 소멸할 때 +0xDE를 지워 원래 상태로 복귀.
    out.append(('soul_body_state23_hook', 0x800391F0, orig(0x800391F0, 16),
                asm(0x800391F0, [f'jal {fire:#x}', 'nop', 'j 0x80039250', 'nop'])))

    # ---------------- 라이트닝 웹 다단히트 + 약점 마비 (4차 피드백)
    #   적 배열 0x8013BFB0 (0x9C x 48). 적별 상태표(실행 영역, 0으로 초기화): stun[48], tick[48]
    #   stun: 0 = 없음, 61 이상 = 마비 중, 1~60 = 마비 후 재마비 금지(무한 마비 방지)
    ENEMY_BASE = 0x8013BFB0
    STUN_LEN = {LW: 60, LW + CHG: 90}
    STUN_COOL = 60
    REHIT = 12          # 웹이 닿아 있는 동안 재타격 간격(프레임)
    STUN_TICK = 15      # 마비 중 웹 대미지 간격
    tbl = pc[0]
    put('lw_enemy_tables', tbl, bytes(96))
    pc[0] = (tbl + 96 + 15) & ~15
    THI, TLO = (tbl + 0x8000) >> 16 & 0xFFFF, ((tbl & 0xFFFF) ^ 0x8000) - 0x8000

    #   1) 피격 함수 래퍼 (호출 위치 0x8002DE2C, a0 = 적, a1 = 탄). 반환값 v0는 그대로 돌려준다.
    w = cave('lw_damage_wrapper', [
        'addiu sp, sp, -0x28', 'sw ra, 0x20(sp)', 'sw s0, 0x1c(sp)', 'sw s1, 0x18(sp)',
        'move s0, a0',
        'jal 0x8002de84',
        'move s1, a1',
        'lbu t0, 1(s1)',             # 무기 ID
        'li t1, 1',
        'beq t0, t1, web',
        'li t1, 10',
        'bne t0, t1, done',
        'nop',
        'web:',
        'lui t2, 0x8014',
        'addiu t2, t2, -0x4050',
        'subu t3, s0, t2',
        'sltiu t4, t3, 0x1d40',
        'beqz t4, done',             # 적 배열 밖
        'li t4, 0x9c',
        'divu t3, t4',
        'mflo t3',
        f'lui t2, {THI:#x}',
        f'addiu t2, t2, {TLO:#x}',
        'addu t2, t2, t3',           # t2 = &stun[i], tick = +48
        'sll t4, v0, 24',
        'sra t4, t4, 24',
        'li t5, 0x7e',
        'bne t4, t5, hit',
        'nop',
        # 같은 히트 그룹(이미 맞은 상태로 계속 접촉) → REHIT 프레임마다 적의 히트 기록(+0x65) 해제
        'lbu t5, 48(t2)',
        'nop',
        'addiu t5, t5, 1',
        f'sltiu t6, t5, {REHIT}',
        'bnez t6, savetick',
        'nop',
        'li t5, 0',
        'sb zero, 0x65(s0)',
        'savetick:',
        'j done',
        'sb t5, 48(t2)',
        'hit:',
        'beqz t4, done',             # 판정 무시
        'li t5, 0x7f',
        'beq t4, t5, done',          # 면역
        'lbu t5, 0(t2)',             # (지연 슬롯) 마비 상태
        'bltz t4, done',             # 처치
        'sb zero, 48(t2)',           # (지연 슬롯) 재타격 틱 초기화
        'lw t6, 0x58(s0)',           # 데미지 테이블
        'bnez t5, done',             # 마비 중/재마비 금지
        f"lui t7, {(BOSSES['Sigma'][0] + 0x8000) >> 16:#x}",
        'beqz t6, done',
        f"addiu t7, t7, {((BOSSES['Sigma'][0] & 0xFFFF) ^ 0x8000) - 0x8000:#x}",
        'beq t6, t7, done',          # 시그마(웹 약점 형태): 원작처럼 약점 대미지만, 마비 없음 (15차 피드백)
        'nop',
        'lbu t7, 0(t6)',             # 레몬 반응
        'lbu t8, 1(t6)',             # 레몬 대미지
        'lbu t9, 2(t6)',             # 웹 반응
        'lbu a2, 3(t6)',             # 웹 대미지
        'nop',
        'bnez t9, done',
        'nop',
        'bnez t7, done',
        'sltu a3, t8, a2',           # 약점 = 웹 대미지 > 레몬 대미지
        'beqz a3, done',
        'li t7, 10',
        'bne t0, t7, setst',
        f'li t5, {STUN_LEN[LW] + STUN_COOL}',
        f'li t5, {STUN_LEN[LW + CHG] + STUN_COOL}',
        'setst:',
        'sb t5, 0(t2)',
        'done:',
        'lw ra, 0x20(sp)', 'lw s0, 0x1c(sp)', 'lw s1, 0x18(sp)', 'jr ra', 'addiu sp, sp, 0x28',
    ])
    out.append(('lw_damage_hook', 0x8002DE2C, w32(0x0C00B7A1), asm(0x8002DE2C, [f'jal {w:#x}'])))

    #   2) 적 갱신 분기(0x80021334): 마비 중이면 갱신을 건너뛰고(행동 정지·피격 깜빡임 유지)
    #      STUN_TICK 프레임마다 웹 대미지 1 (HP 1 미만으로는 내리지 않음 = 틱으로는 처치하지 않음)
    w = cave('lw_stun_dispatch', [
        'lui t0, 0x8014',
        'addiu t0, t0, -0x4050',
        'subu t1, a0, t0',
        'sltiu t2, t1, 0x1d40',
        'beqz t2, normal',
        'li t3, 0x9c',
        'divu t1, t3',
        'mflo t1',
        f'lui t2, {THI:#x}',
        f'addiu t2, t2, {TLO:#x}',
        'addu t2, t2, t1',
        'lbu t3, 0(t2)',
        'nop',
        'beqz t3, normal',
        'addiu t3, t3, -1',
        'sb t3, 0(t2)',
        f'sltiu t4, t3, {STUN_COOL + 1}',
        'bnez t4, normal',           # 재마비 금지 구간 = 정상 갱신
        f'li t4, {STUN_TICK}',
        'divu t3, t4',
        'mfhi t4',
        'nop',
        'bnez t4, skip',
        'nop',
        'lb t5, 0x5c(a0)',
        'nop',
        'slti t6, t5, 2',
        'bnez t6, skip',
        'addiu t5, t5, -1',
        'sb t5, 0x5c(a0)',
        'lhu t6, 0x42(a0)',
        'nop',
        'ori t6, t6, 0x8000',
        'sh t6, 0x42(a0)',
        'skip:',
        'j 0x80021354',
        'nop',
        'normal:',
        'lb v0, 1(a0)',
        'nop',
        'sll v0, v0, 2',
        'addu v0, v0, s1',
        'lw v0, 0(v0)',
        'nop',
        'jalr v0',
        'nop',
        'j 0x80021354',
        'nop',
    ])
    out.append(('lw_stun_dispatch_hook', 0x80021334, orig(0x80021334, 8), asm(0x80021334, [f'j {w:#x}', 'nop'])))

    # ---------------- 천공패 세이버 익스텐드 표시 (10차 피드백: X6 세이버 익스텐드의 곡률·모션)
    #   X6 영상 실측(게임 px): 높이 63, 바깥 볼록 0.33h, 안쪽 볼록 0.17h, 두께 0.16h인 얇은 초승달이
    #   늘어난 판정 끝에 떨어져 생기고, 첫 프레임 백색 번쩍 → 3프레임 유지 → 바깥 중심점 쪽으로
    #   (폭이 높이보다 빨리) 줄어들며 사라짐. 휘두르기가 끝나도 남음. 가로 베기에도 같은 세로 초승달.
    #   발동: 정점 판정 프레임(대체표 x <= -72) 첫 프레임에 1회. 크기 = 박스 높이(최소 48) 비례.
    #   색: 더블 사이클론 띠 3단 구로 셰이딩, 가산 반투명(마지막 3프레임은 B+F/4로 감쇠).
    #   11차 피드백: 색·그러데이션을 세이버와 일치(불투명 구로), 두께 축소·곡률 완화, 16분할로 매끄럽게,
    #   높이는 공격별 보정(1타 +23, 3타 +13px 아래로).
    #   13차 피드백: 바깥 원호·위아래 끝점은 끝까지 고정, 소멸은 안쪽 원호만 바깥으로 당겨 두께를 깎고
    #   밝기를 100% → 50% → 20%(가산)로 감쇠. 원본 세이버와 동기화: 정점 판정 동안 유지, 판정이 정점을
    #   벗어나면 감쇠 시작, 원본 세이버가 사라지거나 숨겨지면 그 프레임에 즉시 소멸(단독 잔존 없음).
    #   표시 객체(탄 ID 41): +0x7C 원본 세이버, +0x88 발동 시 판정 박스, +0x8C 발동 공격 ID,
    #   +0x90 단계(0 = 대기, 1 번쩍임, 2 유지, 3 50%, 4 20%)
    WIND = 41
    BASIC_IDS = (24, 25, 26, 27, 28, 30, 31)
    REACH = -72                       # 대체표 x 기준 (원래 박스 -52 + 연장 -20)
    # 단계 1..4별 (선별 볼록 3B, 색 묶음 오프셋): 바깥 42 고정, 두께 13 → 13 → 8 → 4 (H/128)
    STAGES = [((42, 36, 29), 12), ((42, 36, 29), 0), ((42, 38, 34), 24), ((42, 40, 38), 36)]
    LIFE = len(STAGES)
    w = cave('tenkuuha_saber_wrapper', PRO + [
        'lb v0, 4(s0)',
        'nop',
        'bnez v0, run',
        'nop',
        'sb zero, 0x93(s0)',         # 새 세이버: 표시 객체 생성 표시 초기화 (세이버 객체가 쓰지 않는 필드)
        'run:',
        'jal 0x80097f18',            # 원래 세이버 갱신
        'move a0, s0',
        'lbu v0, 0(s0)',
        'lbu v1, 0x93(s0)',
        'beqz v0, out',              # 세이버 소멸
        'nop',
        'bnez v1, out',              # 이미 생성
        'lui t0, 0x8014',
        'lbu t0, 0x1a61(t0)',        # 플레이어(0x801419A8) +0xB9
        'nop',
        'andi t0, t0, 0x40',
        'beqz t0, out',              # 천공패 미보유
        'nop',
        'jal 0x8002ac60',            # 탄 슬롯 할당
        'nop',
        'beqz v0, out',
        'li t0, 1',
        'sb t0, 0(v0)',
        f'li t0, {WIND}',
        'sb t0, 1(v0)',
        'sb zero, 2(v0)',
        'sb zero, 3(v0)',
        'sb zero, 4(v0)',
        'sb zero, 0x90(v0)',
        'sw s0, 0x7c(v0)',
        'li v0, 1',
        'sb v0, 0x93(s0)',
    ] + EPI)
    for sid in BASIC_IDS:
        ptr_patch(f'tenkuuha_saber_ptr_{sid}', 0x800F2740 + 4 * sid, 0x80097F18, w)

    g = cave('tenkuuha_wind_update', PRO + [
        'sw zero, 0x50(s0)',         # 충돌 없음
        'lw t0, 0x7c(s0)',           # 원본 세이버
        'nop',
        'beqz t0, kill',
        'nop',
        'lbu v0, 0(t0)',
        'lbu v1, 0x93(t0)',
        'beqz v0, kill',             # 원본 소멸 → 같이 소멸 (단독 잔존 없음)
        'nop',
        'beqz v1, kill',             # 슬롯이 다른 세이버로 재사용됨
        'nop',
        'lw v0, 8(t0)',
        'lw v1, 0xc(t0)',
        'sw v0, 8(s0)',
        'sw v1, 0xc(s0)',
        'lbu v0, 0x14(t0)',
        'lbu v1, 0x15(t0)',
        'sb v0, 0x14(s0)',
        'sb v1, 0x15(s0)',
        'lbu v0, 0x16(t0)',
        'lbu t1, 0x90(s0)',          # 나이
        'sb v0, 0x16(s0)',
        'lw v1, 0x50(t0)',           # 현재 판정 박스 (천공패 대체표)
        'bnez t1, live',             # 이미 발동
        'lbu v0, 3(t0)',
        # 발동 = 원본 보임 && 판정 박스 있음 && 정점 판정 프레임(박스 x <= REACH)
        'beqz v1, out',
        'nop',
        'beqz v0, out',
        'lb t2, 0(v1)',
        'nop',
        f'slti t2, t2, {REACH + 1}',
        'beqz t2, out',
        'nop',
        'lbu v0, 1(t0)',             # 공격 ID (높이 보정용)
        'sw v1, 0x88(s0)',
        'j age',
        'sb v0, 0x8c(s0)',
        'live:',
        'beqz v1, age',              # 판정 끝남 → 감쇠 진행
        'sltiu t2, t1, 2',
        'bnez t2, age',              # 번쩍임 → 유지
        'lb t3, 0(v1)',
        'beqz v0, kill',             # 원본 숨김 → 즉시 소멸
        f'slti t3, t3, {REACH + 1}',
        'bnez t3, vis',              # 아직 정점 판정 → 유지 단계에 머묾
        'nop',
        'age:',
        'addiu t1, t1, 1',
        f'sltiu v0, t1, {LIFE + 1}',
        'beqz v0, kill',
        'sb t1, 0x90(s0)',
        'vis:',
        'lui t2, 0x8014',
        'lbu t2, 0x1a09(t2)',        # 플레이어 +0x61 무적(피격) 시간: 피격·점멸 중엔 숨김
        'nop',
        'sltiu t2, t2, 1',
        'j out',
        'sb t2, 3(s0)',
        'kill:',
        'jal 0x8002b190',
        'move a0, s0',
    ] + EPI)
    ptr_patch(f'tenkuuha_wind_ptr_{WIND}', 0x800F2740 + 4 * WIND, 0x80092304, g)

    # ---- 도형 표 (꼭짓점은 공통 곡선 비율로 계산)
    #      +0  색 묶음 4개 × 3선 (GPU 구로 명령 포함; 바깥(볼록)/중간/안쪽(오목) 선)
    #          0 기본(불투명), 12 번쩍임(불투명), 24 50%(가산), 36 20%(가산)
    #      +48 단계별 (선별 볼록 3B, 색 묶음 1B), +64 공격 ID 24~31별 높이 보정 8B, +72 볼록 비율 17B (/128, 원호)
    #      꼭짓점(선 b, 행 k=0..16): dxf = 볼록[b]*비율[k]/128 - TIP  (H/128 단위, 0 이하)
    #        화면 x = 바깥 중심점 + 방향*(H*dxf)>>7,  화면 y = 박스 중간 + 보정 + (H*(k-8))>>4
    #        → 바깥 선(볼록 42 고정)과 위아래 끝점(비율 0)은 단계와 무관하게 같은 좌표
    #      띠 0 = 선 0-1, 띠 1 = 선 1-2, 각 16분할
    #   (14차 피드백의 32분할·중심 하이라이트 가산판(v17)은 톱니가 남아 v16 외형으로 되돌림)
    COLORS = [(240, 232, 247), (205, 165, 225), (148, 74, 189)]  # 세이버 실측: 흰 가장자리 / 라벤더 / 보라
    FLASH = [(255, 255, 255), (245, 238, 250), (220, 200, 235)]  # 발동 첫 프레임 백색 번쩍임
    TIP = 42                                                     # 양 끝 = 바깥 중심점 -0.33H (v12 곡률)
    Y_OFS = {24: 23, 26: 13}                                     # 1타·3타 높이 보정(px, 아래로)
    # 볼록 비율: 포물선은 중앙이 평평하고 위·아래가 꺼져 보여(12차 피드백) 바깥 원호(시상 0.66) 비율로
    ARC_R = (1 + 0.66 ** 2) / (2 * 0.66)
    prof = [round(128 * (math.sqrt(ARC_R ** 2 - ((k - 8) / 8) ** 2) - (ARC_R - 0.66)) / 0.66) for k in range(17)]

    def colw(c, k=1.0, cmd=0x38):
        c = [round(v * k) for v in c]
        return struct.pack('<I', (cmd << 24) | (c[2] << 16) | (c[1] << 8) | c[0])

    data = b''.join(colw(c) for c in COLORS) + b''.join(colw(c) for c in FLASH)
    data += b''.join(colw(c, 0.5, 0x3A) for c in COLORS)        # 가산 반투명 (E1 방식 1: B+F)
    data += b''.join(colw(c, 0.2, 0x3A) for c in COLORS)
    for bulge, cs in STAGES:
        data += bytes(bulge) + bytes([cs])
    data += bytes(Y_OFS.get(i, 0) & 0xFF for i in range(24, 32))
    data += bytes(prof)
    dat_at = pc[0]
    put('tenkuuha_extend_data', dat_at, data)
    pc[0] = (dat_at + len(data) + 15) & ~15
    DH, DL = (dat_at + 0x8000) >> 16 & 0xFFFF, ((dat_at & 0xFFFF) ^ 0x8000) - 0x8000
    MIN_H = 48
    NPRIM = 32
    BUF = 0x20                        # 스택: 꼭짓점 51개 × (xy, 색) 8B

    d = cave('tenkuuha_wind_draw', [
        'addiu sp, sp, -0x1c0',
        'sw s0, 0x00(sp)', 'sw s1, 0x04(sp)', 'sw s3, 0x0c(sp)',
        'sw s5, 0x14(sp)', 'sw fp, 0x18(sp)',
        'lw t9, 0x88(a0)',           # 판정 박스
        'lui v0, 0x1f80',
        'lw v0, 0x124(v0)',          # 이번 프레임 프리미티브 수
        'beqz t9, done',
        f'slti v0, v0, {0x3E8 - NPRIM - 4}',
        'beqz v0, done',
        'nop',
        # 화면 좌표 (그리기 함수와 같은 카메라 보정)
        'lh s0, 0xa(a0)',
        'lh s1, 0xe(a0)',
        'lb t2, 0x14(a0)',
        'nop',
        'bltz t2, raw',
        'sll v0, t2, 2',
        'addu v0, v0, t2',
        'sll v0, v0, 2',
        'addu v0, v0, t2',
        'sll v0, v0, 2',             # idx * 84
        'lui v1, 0x8014',
        'addu v1, v1, v0',
        'lh t3, 0x1a9a(v1)',
        'lh t4, 0x1a9e(v1)',
        'nop',
        'subu s0, s0, t3',
        'subu s1, s1, t4',
        'raw:',
        'lb t3, 0(t9)',              # 박스 x (대체표)
        'lb t4, 1(t9)',              # 박스 y
        'lbu s3, 3(t9)',             # 박스 h
        'lbu t7, 0x15(a0)',
        'addu s1, s1, t4',           # 박스 위 y
        'srl t0, s3, 1',
        'addu s1, s1, t0',           # 박스 중간 y
        f'slti t0, s3, {MIN_H}',
        'beqz t0, hok',
        'andi t7, t7, 0x40',
        f'li s3, {MIN_H}',
        'hok:',
        'beqz t7, left',
        'li t8, -1',
        'move t8, zero',             # 오른쪽
        'left:',
        'addiu t5, t3, -2',          # 늘어난 판정 끝 + 2px = 바깥 중심점
        'xor t5, t5, t8',
        'subu t5, t5, t8',
        'subu s0, s0, t5',
        # 나이 → 배율, 색 / 공격별 높이 보정
        'lbu t0, 0x90(a0)',          # 단계
        'lbu t4, 0x8c(a0)',          # 발동 공격 ID
        f'lui s5, {DH:#x}',
        f'addiu s5, s5, {DL:#x}',    # 색
        'sll t1, t0, 2',
        'addu t9, s5, t1',           # 단계 레코드 (표 48 + (단계-1)*4)
        'addu t4, t4, s5',
        'lb t4, 40(t4)',             # 높이 보정 (표 64 + ID-24)
        'lbu t1, 47(t9)',            # 색 묶음 오프셋
        'addiu v0, s5, 72',          # 볼록 비율
        'addu s1, s1, t4',
        'addu s5, s5, t1',
        'addiu t9, t9, 44',          # 선별 볼록
        f'addiu a1, sp, {BUF}',
        'li v1, 3',
        # 1단계: 꼭짓점 51개 → 스택 (xy, 색 명령)
        'lloop:',
        'lw t3, 0(s5)',              # 이 선의 색
        'lbu t4, 0(t9)',             # 이 선의 볼록
        'addiu s5, s5, 4',
        'addiu t9, t9, 1',
        'li a3, 16',
        'vloop:',
        'addu t0, v0, a3',
        'lbu t0, 0(t0)',             # 비율[k]
        'addiu t1, a3, -8',          # yv
        'mult t0, t4',
        'mflo t0',
        'sra t0, t0, 7',
        f'addiu t0, t0, -{TIP}',     # dxf
        'mult t0, s3',
        'mflo t0',
        'sra t0, t0, 7',
        'xor t0, t0, t8',
        'mult t1, s3',
        'subu t0, t0, t8',
        'addu t0, t0, s0',           # x
        'andi t0, t0, 0xffff',
        'mflo t1',
        'sra t1, t1, 4',
        'addu t1, t1, s1',           # y
        'sll t1, t1, 16',
        'or t0, t0, t1',
        'sw t0, 0(a1)',
        'sw t3, 4(a1)',
        'addiu a1, a1, 8',
        'bnez a3, vloop',
        'addiu a3, a3, -1',
        'addiu v1, v1, -1',
        'bnez v1, lloop',
        'lui fp, 0x00ff',            # (지연 슬롯: 2단계용 마스크 상위)
        # 2단계: 띠 2개 × 16분할 사각형을 프리미티브로
        'ori fp, fp, 0xffff',
        'lui v0, 0x1f80',
        'lw a1, 0x100(v0)',          # 프리미티브 버퍼
        'lw a2, 0x104(v0)',          # 사슬 요소
        'lui t0, 0xe100',
        'ori t0, t0, 0x20',          # E1: 반투명 방식 1 (B+F, 감쇠 단계용; 불투명 단계엔 무관)
        'sw t0, 4(a2)',
        'and t0, a1, fp',
        'lui t1, 0x0100',
        'or t0, t0, t1',
        'sw t0, 0(a2)',              # 요소 → 첫 프리미티브
        f'addiu t9, sp, {BUF}',      # 꼭짓점 포인터 (띠 시작)
        'li a3, 2',
        'bandloop:',
        'li v1, 16',
        'qloop:',
        'addiu t7, a1, 0x24',
        'and t7, t7, fp',
        'lui t6, 0x0800',            # 길이 8워드
        'or t7, t7, t6',
        'sw t7, 0(a1)',
        'lw t0, 4(t9)',              # A: 선 b, 행 i
        'lw t1, 0(t9)',
        'lw t2, 12(t9)',             # B: 선 b, 행 i+1
        'lw t3, 8(t9)',
        'lw t4, 140(t9)',            # C: 선 b+1, 행 i  (+17개 × 8B = 136)
        'lw t5, 136(t9)',
        'lw t6, 148(t9)',            # D: 선 b+1, 행 i+1
        'lw t7, 144(t9)',
        'sw t0, 4(a1)',
        'sw t1, 8(a1)',
        'sw t2, 12(a1)',
        'sw t3, 16(a1)',
        'sw t4, 20(a1)',
        'sw t5, 24(a1)',
        'sw t6, 28(a1)',
        'sw t7, 32(a1)',
        'addiu a1, a1, 0x24',
        'addiu v1, v1, -1',
        'bnez v1, qloop',
        'addiu t9, t9, 8',
        'addiu a3, a3, -1',
        'bnez a3, bandloop',
        'addiu t9, t9, 8',           # 행 8 건너뛰고 다음 선
        # 마지막 프리미티브 → 다음 요소 (원작과 같은 규칙)
        'addiu t0, a2, 8',
        'and t0, t0, fp',
        'lui t1, 0x0800',
        'or t0, t0, t1',
        'sw t0, -0x24(a1)',
        # 층 칸 꼬리 뒤에 연결
        'lui v0, 0x1f80',
        'lw t0, 0(v0)',              # 프레임 번호
        'lbu t1, 0x16(a0)',
        'sll t0, t0, 7',
        'lui t2, 0x8014',
        'addiu t2, t2, -0x42e0',     # 0x8013BD20
        'addu t0, t0, t2',
        'srl t2, t1, 4',
        'sll t2, t2, 5',
        'addu t0, t0, t2',
        'andi t1, t1, 0xf',
        'sll t1, t1, 2',
        'addu t0, t0, t1',           # 칸 주소
        'lw t1, 0(t0)',              # 꼬리
        'nop',
        'lw t2, 0(t1)',
        'lui t3, 0xff00',
        'and t2, t2, t3',
        'and t3, a2, fp',
        'or t2, t2, t3',
        'sw t2, 0(t1)',
        'addiu t2, a1, -0x24',
        'sw t2, 0(t0)',              # 새 꼬리
        'addiu a2, a2, 8',
        'sw a1, 0x100(v0)',
        'sw a2, 0x104(v0)',
        'lw t0, 0x124(v0)',
        'nop',
        f'addiu t0, t0, {NPRIM}',
        'sw t0, 0x124(v0)',
        'done:',
        'lw s0, 0x00(sp)', 'lw s1, 0x04(sp)', 'lw s3, 0x0c(sp)',
        'lw s5, 0x14(sp)', 'lw fp, 0x18(sp)',
        'jr ra',
        'addiu sp, sp, 0x1c0',
    ])

    # 그리기 함수 입구 0x80024388: 탄 배열의 ID 41 객체면 초승달 그리기로 (복귀 주소는 원래 호출자)
    hk = cave('tenkuuha_draw_hook', [
        'lbu t0, 1(a0)',
        'lui t2, 0x8014',
        'addiu t2, t2, 0x7d8',       # 탄 배열
        'subu t3, a0, t2',
        'sltiu t3, t3, 0x9c0',
        f'addiu t0, t0, -{WIND}',
        'beqz t3, orig',
        'lui v0, 0x1f80',            # 원래 명령 1
        f'beqz t0, {d:#x}',
        'nop',
        'orig:',
        'j 0x80024390',
        'lw v0, 0x124(v0)',          # 원래 명령 2
    ])
    out.append(('tenkuuha_draw_hook_entry', 0x80024388, orig(0x80024388, 8), asm(0x80024388, [f'j {hk:#x}', 'nop'])))

    # ---------------- 부팅 로더
    #   실행 파일 진입점(헤더 pc0)을 로더로 바꾼다. 로더는 보관 영역이 지워지기 전에 실행되어
    #   보관 영역 1·2 -> RUN 복사, FlushCache(BIOS A0:44), 원래 진입점으로 점프.
    size = pc[0] - RUN
    a_len = min(size, CAVE_A)
    b_len = max(0, size - CAVE_A)
    loader_at = CAVE2_END - LOADER_SIZE

    def hilo(v):
        return (v + 0x8000) >> 16 & 0xFFFF, ((v & 0xFFFF) ^ 0x8000) - 0x8000
    lines = []
    for src, dst, n in ((CAVE, RUN, a_len), (CAVE2, RUN + CAVE_A, b_len)):
        if n <= 0:
            continue
        sh, sl = hilo(src)
        dh, dl = hilo(dst)
        lab = f'copy{len(lines)}'
        lines += [f'lui t0, {sh:#x}', f'addiu t0, t0, {sl:#x}', f'lui t1, {dh:#x}', f'addiu t1, t1, {dl:#x}',
                  f'li t2, {(n + 3) // 4:#x}', f'{lab}:', 'lw t3, 0(t0)', 'addiu t0, t0, 4', 'addiu t2, t2, -1',
                  'sw t3, 0(t1)', f'bnez t2, {lab}', 'addiu t1, t1, 4']
    lines += ['li t1, 0x44',            # FlushCache
              'jal 0x800000a0', 'nop', f'j {EXE_ENTRY:#x}', 'nop']
    loader = asm(loader_at, lines)
    assert len(loader) <= LOADER_SIZE
    out.append(('boot_loader', loader_at, orig(loader_at, len(loader)), loader))
    # 헤더 pc0 (파일 오프셋 0x10) = 주소 EXE_BASE - EXE_HDR + 0x10 로 표현
    out.append(('boot_entry', EXE_BASE - EXE_HDR + 0x10, w32(EXE_ENTRY), w32(loader_at)))
    return out


def all_patches(exe):
    out = [(name, a, o, n) for name, a, o, n in CODE_PATCHES]
    out += asm_patches(exe)
    out += [('damage_tables', a, o, n) for a, o, n in damage_table_patches(exe)]
    return out
