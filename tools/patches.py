"""록맨 X4 (SLPS_009.02) 밸런스 패치 정의.

모든 주소는 RAM 주소(0x8001xxxx~). 실행 파일 오프셋 = addr - 0x80010000 + 0x800.
각 패치는 (주소, 원본 바이트, 새 바이트) — 빌드 시 원본 일치를 확인한다.
"""
import os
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
    RF: (2, 3, 4, 5),            # v1.02: 4차의 일반 +1 철회 (일반 3/4 -> 2/3, 차지 그대로)
    GH: (2, 3, 3, 4),
    AL: (2, 3, 2, 3),
    TS: (2, 3, 2, 3),            # 3차: 일반 1/2 -> 2/3 (차지는 그대로)
    DC: (2, 3, 4, 5),            # 2차: 전 항목 +1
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
    Z_RAKUHOUHA: (3, 4),         # 4차: 낙봉파 보스 대부분 1·면역 4보스 → 3(원본 4 이상인 시그마는 약점 4), 면역 해제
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
LOADER_SIZE = 0xB0
#   보관 영역 0 (2차 프로젝트): 실행 파일의 0 초기화 정적 데이터 0x8011C2E8~0x8011C6FC 중 게임이 쓰지 않는 앞부분.
#   (끝 0x8011C6EC~ 6바이트만 실행 중 사용됨) BSS가 아니라 게임이 지우지 않으므로 로더가 복사 후 0으로 되돌린다.
CAVE0, CAVE0_END = 0x8011C2F0, 0x8011C6E0
CAVE_A = CAVE_END - CAVE                     # 보관 영역 1 크기
CAVE0_N = CAVE0_END - CAVE0
#   실행 영역: 0x8000F000~ 에 영역 0을 아래쪽으로 덧붙여 연속 배치 (0x8000E634~0x8000F000 도 모든 덤프에서 0)
RUN, RUN_END = 0x8000F000 - CAVE0_N, 0x80010000
EXE_ENTRY = 0x800DB068
#   (보관 시작, 실행 시작, 크기) — 실행 주소 순
SEGS = [(CAVE0, RUN, CAVE0_N), (CAVE, RUN + CAVE0_N, CAVE_A),
        (CAVE2, RUN + CAVE0_N + CAVE_A, CAVE2_END - LOADER_SIZE - CAVE2)]

# ---- 확장 영역 (v1.3): 실행 파일 끝에 EXT_N 바이트를 덧붙인다 (디스크 배치·헤더·파일표는 build.py가 고친다)
#   ZNULL.DAT(쓰이지 않는 37MB 더미) 앞 섹터를 실행 파일로 편입. BIOS가 BSS 자리(0x8012F800~)에 함께 읽어 들이고,
#   그 맨 앞의 새 로더가 확장 코드를 빈 RAM 0x8000C000~(덤프 16개 모두 0)으로 복사한다.
EXT_N = 0x2000
XSRC = 0x8012F800                 # 원본 실행 파일 끝 (헤더 t_size 0x11F800)
XLOADER_N = 0x120                 # 확장 영역 앞부분 = 새 로더 (v1.3 2차 실행 영역 추가로 0x100 -> 0x120)
XCODE = XSRC + XLOADER_N          # 확장 코드 보관 시작
XRUN = 0x8000C000                 # 확장 코드 실행 시작
X_HIST = 0x8000D640               # 낙봉파 잔상 위치 기록 (탄 슬롯 오프셋 그대로, 16 x 0x9C = 0x9C0 B, ~0x8000E000)
XRUN_END = X_HIST                 # 확장 코드는 여기까지
#   2차 확장 실행 영역: 0x8000E640~0x8000EC10 (덤프 전부 0, 영역 0 실행 시작 RUN 바로 앞). 보관은 XCODE 구간 바로 뒤.
#   test23: 끝 96바이트(0x8000EBB0~)는 라이트닝 웹 적별 표(LW_TBL, 0 초기값 RAM) 자리. test20~22는 표(당시 0x8000EB00)가
#   코드와 겹쳐 웹이 적에 닿으면 코드가 덮여 멈췄다(bug11).
LW_TBL = 0x8000EBB0
XRUN2, XRUN2_END = 0x8000E640, LW_TBL
assert LW_TBL + 96 <= 0x8000EC10
XCODE2 = XCODE + (XRUN_END - XRUN)
assert XCODE2 + (XRUN2_END - XRUN2) <= XSRC + EXT_N


def src_to_run(addr):
    """보관 주소 -> 실행 주소 (보관 영역이 아니면 None)."""
    if XCODE <= addr < XCODE + (XRUN_END - XRUN):
        return XRUN + (addr - XCODE)
    if XCODE2 <= addr < XCODE2 + (XRUN2_END - XRUN2):
        return XRUN2 + (addr - XCODE2)
    for src, run, n in SEGS:
        if src <= addr < src + n:
            return run + (addr - src)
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
    # 3차: 보스가 너무 빨리 죽음 → 반감(정수 내림 1)
    #   차지 에이밍 레이저(다단 틱) 약점 보스(스톰 올빼미) 틱 3 -> 1
    put(BOSSES['Storm Owl'][0], AL + CHG, 2)   # test31: 틱당 1 -> 2
    #   v1.3: 에이밍 레이저 일반(약점) -> 스톰 아울 3 -> 4 (HP 48 기준 16발 -> 12발; 느린 연사로 체감이 약함)
    put(BOSSES['Storm Owl'][0], AL, 4)
    #   차지 소울 바디 분신 → 거너 시그마(한 객체가 +0x91로 두 표를 바꿔 씀, 0x8008F2A4/0x8008F2B4) 3·2 -> 2·2
    #   (v1.1에서 1·1로 했으나 너무 약하다는 피드백으로 v1.2에서 2·2)
    #   v1.3: 분신 간격 45 -> 30f로 거너 시그마 무적 주기와 어긋나 실대미지가 줄어드므로 2·2 -> 3·3
    for nm in ('Wall Sigma', 'Ground Sigma'):
        put(BOSSES[nm][0], SB + CHG, 3)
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
        # 2차: 더블 사이클론(일반·차지) 대미지 +1 (v1.02: 라이징 파이어 일반 +1은 철회)
        for i in (DC, DC + CHG):
            f, v = get(t, i)
            if f == 0 and 0 < v < 0x7F:
                put(t, i, v + 1)

    # v1.3: 제로 잔존 구체(탄 ID 23, 원본에서 탄으로 쓰이지 않음) = 잔존 플라즈마(ID 21)와 같은 면역·특수 반응,
    #   대미지는 모든 적 1 (5프레임 다단히트라 최소값; 피드백 '1 이하')
    for t in set(table_starts(exe)) | boss_tables:
        f, v = get(t, PLASMA_RESIDUE)
        o = t - TABLE_LO + 2 * 23
        buf[o], buf[o + 1] = (0, 1) if f == 0 and v > 0 else (f, v)

    # v1.3 제로 약점 순환 재정의 (코드 쪽은 asm_patches의 적중 래퍼):
    #   슬래시 비스트 <- 비연각 (충돌 탄 ID 37 = 5, 원작 미사용 ID), 대체 약점이던 뇌신격은 일반 4.
    #   사이버 피콕 <- 공원참 4 (약점), 용염인은 일반 4. 마그마 드라군 <- 천공패 지상 3타(코드), 뇌신격은 일반 4.
    #   ID 37은 다른 모든 적에게 통과(플래그 2 → 피격 함수가 바로 0 반환, 효과 없음)
    sb = BOSSES['Slash Beast'][0]
    put(sb, 32, Z_SPEC[32][0])
    put(BOSSES['Cyber Peacock'][0], 34, 4)
    put(BOSSES['Cyber Peacock'][0], 35, Z_SPEC[35][0])
    # v1.3 소폭 조정: 질풍아 -> 웹 스파이더 4 -> 5, 차지 소울 바디(분신 ID 12) -> 사이버 피콕 3 -> 4
    put(BOSSES['Web Spider'][0], Z_SHIPPUUGA, Z_SPEC[Z_SHIPPUUGA][1] + 1)
    put(BOSSES['Cyber Peacock'][0], SB + CHG, X_SPEC[SB][3] + 1)
    put(BOSSES['Magma Dragoon'][0], 32, Z_SPEC[32][0])
    for t in set(table_starts(exe)) | boss_tables:
        o = t - TABLE_LO + 2 * 37
        buf[o], buf[o + 1] = (0, 2) if t == sb else (2, 0)   # test31: 비연각 충돌 대미지 5 -> 2 (약점 모션·무적은 그대로)

    orig = exe[off(TABLE_LO):off(TABLE_HI)]
    return [(TABLE_LO, bytes(orig), bytes(buf))]


# ---------------------------------------------------------------- 코드 패치
CODE_PATCHES = [
    # 3.2 호버 이동 페널티 삭제: 이동 시 호버 타이머(+0xD5)에 40을 넣는 sb 제거
    ('hover_no_move_penalty', 0x80038A90, w32(0xA20200D5), w32(0x00000000)),
    # 3.1 스톡 차지 2+2: 원본 90f 2발 / 120f 3발 / 150f 4발 (+0x9D / +0x9E 두 차지 카운터)
    #   3차 조정: 120f(원본 3발 시점)에 바로 4발 완충 → 90f 2발, 120f 4발
    ('stock_2plus2_a', 0x80038394, w32(0x24020003), w32(0x24020004)),
    ('stock_2plus2_b', 0x800384A4, w32(0x24020003), w32(0x24020004)),
    #   4차 조정: 1단계 2발 90f -> 60f, 완충(분홍빛 = 차지 2단계 표시, 스톡 암(+0xB8 == 1)만 150f) -> 120f로
    #   실제 4발 완충 시점과 일치. 두 차지 카운터(+0x9D 함수 / +0x9E 함수) 모두
    ('stock_full_glow_a', 0x800382F8, w32(0x24050096), w32(0x24050078)),
    ('stock_full_glow_b', 0x8003841C, w32(0x24050096), w32(0x24050078)),
    #   test29: 특수무기 발사 시 스톡(+0xA6) 0 처리 2곳 제거 (무기 전환·L1R1은 그대로 0). 스톡 보존.
    ('stock_keep_sw_a', 0x800379E8, w32(0xA20000A6), w32(0x00000000)),
    ('stock_keep_sw_b', 0x80037A44, w32(0xA20000A6), w32(0x00000000)),
    ('stock_first_60_a', 0x8003835C, w32(0x2402005A), w32(0x2402003C)),
    ('stock_first_60_b', 0x8003846C, w32(0x2402005A), w32(0x2402003C)),
    # 3.1 플라즈마 잔여 구체 다단히트 제한 (ID 21)
    #   원본: 4프레임마다 히트 그룹(+0x64)을 바꿔 90프레임 동안 계속 재타격
    #   변경: 45프레임에 한 번만 그룹 변경 → 구체당 최대 2틱 (본탄 3 + 1~2 = 4~5)
    #   test30: 간격은 원본(4프레임)으로 복원하고 대신 수명(+0x8C)을 90 -> 45프레임으로 반감
    #           (보스 무적 24~30f 때문에 보스 상대 타수 상한이 수명으로 결정됨, 잡몹·중보스는 최대 약 9타)
    ('plasma_residue_first_tick', 0x80092AB8, w32(0x24020004), w32(0x24020004)),
    ('plasma_residue_next_tick', 0x80092CB4, w32(0x24030004), w32(0x24030004)),
    ('plasma_residue_life', 0x80092AB0, w32(0x2402005A), w32(0x2402002D)),

    # 4.1-2 그라운드 헌터 (ID 5 일반 / ID 14 차지)
    #   발사 테이블: 동시 탄 수 0x800F8E08[ID], 쿨타임(모션, 재발사 잠금) 0x800F8D88[ID*2]
    ('gh_max_shots_5', 0x800F8E08 + GH, b'\x03', b'\x05'),
    ('gh_fire_rate', 0x800F8D88 + GH * 2, bytes([20, 10]), bytes([18, 9])),
    #   탄속 ±6.0 -> ±7.0 px/f (lui 단위, +16.7%. 단일 명령으로 표현 가능한 가장 가까운 값)
    #   2차: ±10.0 px/f (v1.0의 7 대비 1.43배, lui 단위로 표현 가능한 1.5배 근사)
    #   3차: ±8.0 px/f
    ('gh_speed_init_r', 0x80095924, w32(0x3C020006), w32(0x3C020008)),
    ('gh_speed_init_l', 0x80095928, w32(0x3C02FFFA), w32(0x3C02FFF8)),
    ('gh_speed_floor_r', 0x80095D18, w32(0x3C020006), w32(0x3C020008)),
    ('gh_speed_floor_l', 0x80095D1C, w32(0x3C02FFFA), w32(0x3C02FFF8)),
    ('gh_speed_wall', 0x80095D64, w32(0x3C02FFFA), w32(0x3C02FFF8)),
    #   차지: 추가 입력(+0x7C & 0x0C) 없이 발사 즉시 분기 시작
    ('ghc_auto_split', 0x80096054, w32(0x10400006), w32(0x00000000)),
    #   차지: 분기 간격 4 -> 8프레임 (본탄 수명 20 -> 40프레임, 사거리 약 2배)
    #   v1.3: 위아래 분기 탄 간격 1.5배 촘촘하게 (주기 9 -> 6프레임), 분기 수 5 -> 8쌍으로 사거리는 거의 그대로 (45 -> 48프레임)
    ('ghc_lifetime_x2', 0x800960AC, w32(0x24020004), w32(0x24020005)),
    ('ghc_split_count', 0x8009605C, w32(0x24020005), w32(0x24020008)),

    # 4.1-4 트윈 슬래셔 (ID 8): 두 탄 각도 ±22.5° -> ±11.25° (32분할 각도 2/30 -> 1/31)
    ('ts_angle_a', 0x800979AC, w32(0x24050002), w32(0x24050001)),
    ('ts_angle_b', 0x800979B4, w32(0x2405001E), w32(0x2405001F)),
    # 4.1-4 더블 사이클론 (ID 7): 생성 X 오프셋 (뒤 -17, 앞 +26) -> (뒤 -6, 앞 +16)
    #   2차: 몸에 붙어 보여 손 앞으로 (-10, +22)
    #   3차 조정: 생성 위치는 원본(뒤 -17, 앞 +26)으로 되돌림 (패치 항목 삭제)
    # 4.1-1 에이밍 레이저 차지 (ID 15): 3차 피드백으로 원작 고정 발사 자세(상태 0x20)로 되돌림.
    #   (이동 사격 경로에서는 발동 순간 버스터 자세가 나오지 않음) 피격 슈퍼아머는 asm_patches에서 유지.
    # 4.1-4 더블 사이클론 (3차 피드백)
    #   일반(ID 7): 적중 시 소멸 플래그(적중 동작표 0x800F4760 + ID*5 + 2) 1 -> 0 = 관통
    ('dc_pierce', 0x800F4760 + DC * 5 + 2, b'\x01', b'\x00'),
    #   차지(ID 16): X 피격 플래그(+0xBF) 검사로 소멸하던 것 제거
    ('dcc_keep_on_player_hit', 0x80097400, w32(0x24050001), w32(0x00000000)),
    #   차지 판정 박스 0x80108AFC (-12,-28,24,54) -> (-12,-48,24,96): 화면 판정 크기(위아래 48)와 일치
    ('dcc_box_y', 0x80108AFC, bytes([0xF4, 0xE4, 24, 54]), bytes([0xF4, 0xD0, 24, 96])),
    # v1.3 test27: 일반 더블 사이클론 궤적 완만화 (C안). 가로 속도 2.375 -> 2.75 px/f(뒤쪽 -0x26000 -> -0x2C000, 앞쪽 0x26000 -> 0x2C000),
    #   8프레임 뒤 위쪽 가속 -0x3700 -> -0x2900 (약 -25%). 35프레임 기준 전방 83 -> 96px, 상승 81 -> 61px, 끝 각도 68° -> 58°
    ('dc_vx_back', 0x80096F7C, w32(0x3463A000), w32(0x34634000)),
    ('dc_vx_front', 0x80096F98, w32(0x34426000), w32(0x3442C000)),
    ('dc_ay', 0x800971CC, w32(0x2402C900), w32(0x2402D700)),
    # 4.1-4 라이징 파이어 (ID 4): 발사 모션/재발사 잠금 10/10 -> 6/6
    ('rf_recovery', 0x800F8D88 + RF * 2, bytes([10, 10]), bytes([8, 8])),   # 2차: 원본 10/10 대비 1.2배 (2배·동시 2발은 탄 그래픽이 깨져 롤백)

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

    # ---- 2차 프로젝트
    # 동시 잔존 수 표 0x800F8E20[ID] (asm_patches의 fire_limit이 '+0x99 < 값'으로 해석): 웹·타워 2
    #   (라이징 파이어도 VRAM 칸 하나(y 0x40)를 써서 2발이면 탄 그래픽이 깨짐 → 1발 유지)
    #   라이트닝 웹 2발: 2번째부터 그래픽이 깨지던 원인(VRAM 칸 공유)은 asm_patches의 lw_vram_slot에서 분리
    ('limit_lw', 0x800F8E20 + LW, b'\x01', b'\x02'),
    ('limit_ft', 0x800F8E20 + FT, b'\x01', b'\x02'),
    # 라이트닝 웹 전개 수명 105 -> 126f (1.2배)
    ('lw_life_x1_2', 0x800930F8, w32(0x24020069), w32(0x2402007E)),
    # 프로스트 타워(일반): 자세 진입 끔 + 발사 시 탄 수 카운트(+0x98/+0x99)를 일반 경로에서 (라이징 파이어는 2차 피드백으로 롤백)
    ('ft_no_pose', 0x800F8D34 + FT, b'\x01', b'\x00'),
    ('ft_count_98', 0x800F8E38 + FT, b'\x00', b'\x01'),
    ('ft_count_99', 0x800F8E50 + FT, b'\x00', b'\x01'),
    # 라이징 파이어 판정 박스 (-22,-32,42,54) -> 전방으로 폭 2배 (-64,-32,84,54)
    ('rf_box_x2', 0x80108A48, bytes([0xEA, 0xE0, 42, 54]), bytes([0xC0, 0xE0, 84, 54])),
    # 프로스트 타워(일반) 연사 1초 1발: 발사 자세/재발사 잠금 1/1 -> 12/60
    ('ft_fire_rate_1s', 0x800F8D88 + FT * 2, bytes([1, 1]), bytes([12, 60])),
    # 더블 사이클론 판정 1.2배 (-16,-16,32,32) -> (-19,-19,38,38)
    # 3차: 일반 발사 잔탄 (에너지 최대 48, 소모표 0x800F8D1C[ID], 차지 ID 10~17은 그대로)
    #   완충 14발 이하 +50%: 라이트닝 웹 12 -> 18발 (4 -> 2/3/3), 소울 바디 8 -> 12발 (6 -> 4)
    #   14~30발 +25%: 프로스트 타워·라이징 파이어 16 -> 20발 (3 -> 2/2/3). 30발 초과(GH·AL·DC·TS 48발)는 그대로
    #   표에는 기본값(2·2·4·2)을 넣고, 소모 함수(asm_patches cost_fn)가 발사 카운터(+0x9A, 발사마다 0→1→2)로 +1
    ('ammo_lw', 0x800F8D1C + LW, bytes([4]), bytes([2])),
    ('ammo_ft', 0x800F8D1C + FT, bytes([3]), bytes([2])),
    ('ammo_sb', 0x800F8D1C + SB, bytes([6]), bytes([4])),
    ('ammo_rf', 0x800F8D1C + RF, bytes([3]), bytes([2])),
    ('dc_box_x1_2', 0x80108AF8, bytes([0xF0, 0xF0, 32, 32]), bytes([0xED, 0xED, 38, 38])),
    # 에이밍 레이저(일반, ID 6): 빔 수명 60f · 6f마다 판정 그룹 교체(약 10타) -> 30f · 3f (같은 횟수, 2배 빠르게)
    ('al_life_half', 0x800968C0, w32(0x2402003C), w32(0x2402001E)),
    ('al_tick_first', 0x800968C8, w32(0x24020006), w32(0x24020003)),
    ('al_tick_next', 0x80096974, w32(0x24030006), w32(0x24030003)),
    # 차지 프로스트 타워(ID 11): 블록 낙하 파도(1·2·3·4개) 간격 40 -> 46f
    ('ftc_wave_interval', 0x80094340, w32(0x24020028), w32(0x2402002E)),

    # ---- v1.3 낙봉파 (ID 36, 탄 9발, 상태 0x3A 0x8003B16C에서 생성)
    #   관통: 적중 동작표 +2(적중·가드 시 소멸 플래그 → 탄 +0x98) 1 -> 0
    ('rakuhouha_pierce', 0x800F4760 + Z_RAKUHOUHA * 5 + 2, b'\x01', b'\x00'),
    #   1적 1히트: 9발 모두 히트 그룹(+0x64, 원래 0 = 매 프레임 판정)을 0x24로. 적은 마지막 그룹(+0x65)을
    #   기억해 같은 그룹 탄이 닿아 있는 동안 다시 맞지 않는다 (적이 어느 탄과도 안 닿으면 0으로 초기화).
    #   생성 루프의 load 지연 슬롯 nop 자리에 'sb s2(=0x24), 0x64(v1)'
    ('rakuhouha_one_hit', 0x8003B190, w32(0x00000000), w32(0xA0720064)),
    #   제로 잔존 구체(탄 ID 23) 적중 동작: 낙봉파와 같은 불꽃(7, 효과 3번은 캐릭터 묶음을 써서 플라즈마 불꽃 4는 제로에 없음)·제로 적중음(1), 소멸 없음
    #   (ID 21의 적중음은 '효과음 뱅크 1의 0번'인데 뱅크가 캐릭터별이라 제로일 때 엉뚱한 소리)
    ('rakuhouha_orb_hit_action', 0x800F4760 + 23 * 5, bytes(5), bytes([7, 1, 0, 0, 0])),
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
        """RUN 주소용으로 조립한 코드를 보관 영역(0 → 1 → 2 순)에 보관 (로더가 RUN으로 복사)."""
        assert RUN <= run_addr and run_addr + len(code) <= RUN_END
        pos, part = 0, 0
        while pos < len(code):
            ra = run_addr + pos
            seg = [s for s in SEGS if s[1] <= ra < s[1] + s[2]]
            assert seg, f'보관 영역 부족 {name} {run_addr:#x} {len(code)}'
            s_src, s_run, s_n = seg[0]
            src, room = s_src + (ra - s_run), s_run + s_n - ra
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
        'andi t2, t2, 0xc7',         # test28: ID 24,25,26,30,31 (27·28 점프 베기 제외 - 공원참과 같은 조건, 29 질풍아 제외)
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
    pc[0] = (pc[0] + 3) & ~3

    def cave(name, lines):
        a = pc[0]
        code = asm(a, lines)
        put(name, a, code)
        pc[0] = (a + len(code) + 3) & ~3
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
    #   test32: 모든 캔슬은 비연각(+0xB9 비트 0x10) 보유 필수 (아래 'hyou:'의 보유 확인을 맨 앞으로 옮김)
    w = cave('ryuenjin_cancel', PRO + [
        'lbu v0, 0x89(s0)',
        'lbu v1, 0xb9(s0)',
        'andi v0, v0, 8',
        'bnez v0, orig',            # 착지 중이면 캔슬 없음
        'andi v1, v1, 0x10',
        'beqz v1, orig',            # 비연각 미보유: 캔슬 없음
        'nop',
        'jal 0x80033a34',
        'move a0, s0',
        'beqz v0, hyou',
        'lb v0, 0x8e(s0)',          # (지연 슬롯: 성공 경로에선 쓰이지 않음)
        'sb zero, 0x8e(s0)',        # 기술 사용 중 플래그 해제 (안 하면 특수기·세이버 입력이 잠김: 3차 버그1)
        'j out',
        'sb zero, 0x7a(s0)',        # 용염인 무적 해제
        'hyou:',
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
        'lbu t0, 0xb9(s0)',
        'lbu v0, 0x89(s0)',
        'andi t0, t0, 0x10',
        'beqz t0, orig',                # test32: 비연각 미보유 -> 캔슬 없음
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
        'fall:',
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
        'lbu t0, 0xb9(s0)',         # test32: 비연각 미보유 -> 캔슬 없음
        'andi v0, v0, 8',
        'beqz v0, air',             # 공중(비연각 중 질풍아)은 캔슬 없음
        'lui v0, 0x8011',
        'andi t0, t0, 0x10',
        'beqz t0, out',
        'ori v0, v0, 0xaff4',
        'sltu v0, v1, v0',
        'bnez v0, out',             # 아직 판정 전
        'lb v0, 0x84(s0)',
        'li v1, 1',
        'sb v0, 0x10(sp)',
        'sb v1, 0x84(s0)',          # 점프 캔슬 = 대시 점프 판정
        # 4차: 0x80033468은 대시→점프→'걷기(좌우 누르고 있음)'까지 받아 앞키만 눌러도 판정 직후 걷기로 끊겼음(씹힘 원인)
        #   → 걷기 없는 원본 함수 0x800334E8 (대시: 누른 순간·방향 2연타 / 점프: 누른 순간)
        'jal 0x800334e8',
        'move a0, s0',
        'beqz v0, restore',
        'lb v0, 0x10(sp)',
        'sb zero, 0x8e(s0)',        # 캔슬 성공: 기술 사용 중 플래그 해제
        'j out',
        'sb zero, 0x7a(s0)',
        'restore:',
        'j out',
        'sb v0, 0x84(s0)',          # 캔슬 안 했으면 원래 값 복원
        # v1.3 피드백: 공중 질풍아는 후딜(칼 집어넣기, 애니 0x68 종료부 0x8011B018~)에 들어가면 바로 낙하
        'air:',
        'ori v0, v0, 0xb018',
        'sltu v0, v1, v0',
        'beqz v0, fall',
        'nop',
    ] + EPI)
    ptr_patch('shippuuga_state_ptr', 0x800F8ACC + 4 * 0x3B, 0x8003B290, w)

    # 뇌신격 발동 속도 1.5배 (2차 피드백): 플레이어 애니 0x5F + 공격 객체 애니 119의 프레임 길이를 2/3로
    #   (2,2,2 -> 1,1,2 처럼 오차 누적 반올림. 마지막 정지 프레임(96)은 유지) → 이벤트 순서·판정 박스는 그대로
    #   (4차: 1.1배로 바꿨더니 도트가 깨져 v1.0의 1.5배로 원복)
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

    # 4차 시도(롤백): 질풍아 '누르고 있음' 입력·시작 속도 1.3배 → 씹힘이 오히려 심해져 원래대로.
    #   캔슬 시점은 기존 그대로 '판정 생성(이벤트 0x80, 0x8011AFF0) 직후부터'.

    # 질풍아 후딜 감소: 애니 0x68 종료부 프레임 길이 2/4/6/4 -> 1/2/3/2
    #   4차: 모션 전체 1.1배 — 돌진부(0x8011AFEC~, 12f)는 대부분 1f라 그대로, 후딜 8f -> 1/2/2/1 = 6f (전체 20 -> 18f)
    for fa, (o_, n_) in zip((0x8011B018, 0x8011B01C, 0x8011B020, 0x8011B024), ((2, 1), (4, 2), (6, 2), (4, 1))):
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
    #   원작: 차지 시 X가 홀로그램 상태(0x23)로 진입.  변경: 반투명 분신 탄(ID 12)을 30프레임 간격으로 6발 (3차: 45프레임 간격).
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
        'lui t2, 0x7f',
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
        # 3차: 조준점 = 현재 판정 박스(+0x54: x, y, 폭, 높이) 중심. 시그마처럼 한 객체가 몸통(가드 표)과
        #   머리(약점 표) 박스를 번갈아 쓰는 보스는 프레임 끝에 머리 박스가 남아 있어 머리를 노린다.
        'lb a0, 0(a3)',
        'lbu a1, 2(a3)',
        'lbu v1, 0x15(t0)',
        'srl a1, a1, 1',
        'addu a0, a0, a1',
        'andi v1, v1, 0x40',
        'beqz v1, nf',
        'lb a1, 1(a3)',
        'subu a0, zero, a0',
        'nf:',
        'lbu v1, 3(a3)',
        'lh t6, 0xa(t0)',
        'srl v1, v1, 1',
        'addu a1, a1, v1',
        'lh v1, 0xe(t0)',
        'addu a0, a0, t6',           # 중심 x
        'addu a1, a1, v1',           # 중심 y
        'move t8, a0',
        'move t9, a1',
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
        # 3차: 우선순위 = 거리 - 분신 대미지(표 ID 12) x 128, 면역·통과(플래그 != 0)는 +0x4000
        'lw v1, 0x58(t0)',
        'nop',
        'lbu v0, 24(v1)',
        'lbu v1, 25(v1)',
        'nop',
        'beqz v0, pr',
        'sll v1, v1, 7',
        'addiu a2, a2, 0x4000',
        'pr:',
        'subu a2, a2, v1',
        'slt v0, a2, t2',
        'beqz v0, next',
        'nop',
        'move t2, a2',
        'move t3, t0',
        'move t7, t8',
        'sw t9, 0x1c(sp)',           # 선택한 목표 중심 y (스택 빈 슬롯)
        'next:',
        'addiu t0, t0, 0x9c',
        'sltu v0, t0, t1',
        'bnez v0, loop',
        'nop',
        'beqz t3, fwd',
        'nop',
        # --- 목표 방향 속도: v = d * 8 / max(|dx|,|dy|)
        'move a0, t7',
        'lw a1, 0x1c(sp)',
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
        'li v1, 30',                 # 3차: 분신 간격 30 -> 45f, v1.3: 30f (거너 시그마 무적 주기와 어긋나 실대미지 감소 -> 표 +1로 보정)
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
    REHIT = 12          # 웹이 닿아 있는 동안 재타격 간격(프레임)
    #   3차: 보관 영역 절약 — 표는 0 초기값만 필요하므로 보관하지 않고 RUN 아래 빈 RAM(0x8000E634~0x8000EC10,
    #   덤프 16개 모두 0)에 둔다.
    tbl = LW_TBL                    # test23: 0x8000EB00 -> 0x8000EBB0 (2차 확장 코드 영역과 분리)
    assert tbl + 96 <= RUN and tbl >= XRUN2_END
    THI, TLO = (tbl + 0x8000) >> 16 & 0xFFFF, ((tbl & 0xFFFF) ^ 0x8000) - 0x8000

    #   2차 피드백: 마비 제거 (마비 중 대미지가 들어가지 않음) → 재타격 다단히트 + 적중 위치 전개만 유지
    #   1) 피격 함수 래퍼 (호출 위치 0x8002DE2C, a0 = 적, a1 = 탄). 반환값 v0는 그대로 돌려준다.
    AL_BOSS_HITS = 1     # 일반 에이밍 레이저 빔 하나당 보스 최대 타수
    blist = pc[0]
    assert all(t >> 16 == 0x8010 for t, _ in BOSSES.values())
    put('boss_table_list', blist, b''.join(struct.pack('<H', t & 0xFFFF) for t, _ in BOSSES.values()))
    pc[0] = (blist + 2 * len(BOSSES) + 3) & ~3
    BLH, BLL = (blist + 0x8000) >> 16 & 0xFFFF, ((blist & 0xFFFF) ^ 0x8000) - 0x8000
    w = cave('lw_damage_wrapper', [
        'addiu sp, sp, -0x28', 'sw ra, 0x20(sp)', 'sw s0, 0x1c(sp)', 'sw s1, 0x18(sp)',
        'move s0, a0',
        'move s1, a1',
        # 3차: 일반 에이밍 레이저(ID 6)는 빔 하나당 보스에게 1타만 (빔 약 10틱 × 사양 대미지 2/3 = 보스 반피 과잉)
        #   보스 = 대미지 표(+0x58)가 BOSSES 표 중 하나. 빔의 +0x98(생성 시 0으로 초기화)에 보스 적중 수 기록
        'lbu t0, 1(a1)',
        'li t1, 6',
        'bne t0, t1, call',
        'lw t2, 0x58(a0)',
        'ori t6, zero, 0x8010',
        'srl t5, t2, 16',
        'bne t5, t6, call',
        'andi t2, t2, 0xffff',
        f'lui t3, {BLH:#x}',
        f'addiu t3, t3, {BLL:#x}',
        f'li t4, {len(BOSSES)}',
        'bl:',
        'lhu t5, 0(t3)',
        'addiu t4, t4, -1',
        'beq t5, t2, boss',
        'addiu t3, t3, 2',
        'bnez t4, bl',
        'nop',
        'j call',
        'nop',
        'boss:',
        'lbu t5, 0x98(s1)',
        'nop',
        f'sltiu t5, t5, {AL_BOSS_HITS}',
        'beqz t5, done',             # 이미 정해진 타수만큼 보스를 맞힌 빔 → 판정 없음 (v0 = 0, 다음 탄 검사 계속)
        'move v0, zero',
        'jal 0x8002de84',
        'nop',
        'sll t0, v0, 24',
        'sra t0, t0, 24',
        'beqz t0, done',
        'li t1, 0x7e',
        'beq t0, t1, done',
        'li t1, 0x7f',
        'beq t0, t1, done',
        'lbu t1, 0x98(s1)',
        'nop',
        'addiu t1, t1, 1',
        'j done',
        'sb t1, 0x98(s1)',
        'call:',
        'jal 0x8002de84',
        'nop',
        'lbu t0, 1(s1)',             # 무기 ID
        # 3차: 차지 소울 바디 분신(ID 12)의 적중을 보스 코드에는 일반 소울 바디(ID 3, 반환값 4)로 알린다.
        #   보스는 반환값(무기 ID + 1)으로 약점 반응을 고른다(예: 0x8007BE2C 제트 스팅레이 = 3/12/0x22).
        #   원작 차지 소울 바디는 홀로그램이라 ID 12에 약점 반응이 없음 → 공작새 등 약점 미반영.
        'li t1, 12',
        'bne t0, t1, nosb',
        'li t1, 13',
        'bne v0, t1, done',
        'nop',
        'j done',
        'li v0, 4',
        'nosb:',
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
        # 2차: 비행 중(상태 1) 일반 웹이 적에 맞으면 그 적 위치로 옮겨 다음 프레임에 전개 (+0x8D = 1)
        'li t5, 1',
        'bne t0, t5, nospread',
        'lbu t5, 4(s1)',
        'li t6, 1',
        'bne t5, t6, nospread',
        'lw t5, 8(s0)',
        'lw t6, 0xc(s0)',
        'sw t5, 8(s1)',
        'sw t6, 0xc(s1)',
        'li t5, 1',
        'sb t5, 0x8d(s1)',
        'nospread:',
        'sb zero, 48(t2)',           # 새 적중 → 재타격 틱 초기화 (2차 피드백: 마비 제거, 대미지 위주)
        'done:',
        'lw ra, 0x20(sp)', 'lw s0, 0x1c(sp)', 'lw s1, 0x18(sp)', 'jr ra', 'addiu sp, sp, 0x28',
    ])
    out.append(('lw_damage_hook', 0x8002DE2C, w32(0x0C00B7A1), asm(0x8002DE2C, [f'jal {w:#x}'])))


    # ---------------- 2차: 그라운드 헌터(일반, ID 5) 위쪽 단차 오르기 (천장은 타지 않음)
    #   서브상태표 0x80108AA4: 0 발사 직후, 1 바닥 이동, 2 하강(Y -6, +0x67 = 1 세로 뒤집기). 지형 플래그 +0x70:
    #   8 바닥, 1/2 진행 방향 벽(+0x15 ? 1 : 2), 4 천장. 벽 검사 0x80095C64는 바닥+앞 벽이면 폭발(0x80095D8C).
    #   변경: 그 폭발을 '오르기 시작'(애니 4, Y +10)으로. 오르기는 하강 서브상태(2)를 Y 속도 > 0으로 재사용:
    #   앞 벽이 계속되면 상승, 벽이 끝나면 바닥 이동(0x80095CEC), 천장에 닿으면 폭발.
    #   그리기 코드는 상하 반전을 지원하지 않음(+0x67도 반전 아님) → 같은 애니 뱅크의 차지 분기탄 '위로' 애니 4
    #   (차지 서브 1: Y +8, 애니 4 / 서브 2: Y -8, 애니 5)를 오르기에 사용 (2차 피드백: 오르기·하강 모션 구분)
    w = cave('gh_climb_start', PRO + [
        'jal 0x80015d94',
        'li a1, 4',
        'sb zero, 0x67(s0)',
        'lui v0, 8',                 # 3차: 오르기 속도도 탄속과 같은 8
        'sw v0, 0x24(s0)',
        'sw zero, 0x20(s0)',
        'li v0, 2',
        'sb v0, 5(s0)',
    ] + EPI)
    out.append(('gh_climb_hook', 0x80095CA4, w32(0x0C025763), asm(0x80095CA4, [f'jal {w:#x}'])))
    #   3차: 착지 전(공중) 앞 벽에 닿으면 원래 벽을 타고 내려가던 것(0x80095D44)도 오르기로
    out.append(('gh_climb_air_hook', 0x80095CB4, w32(0x0C025751), asm(0x80095CB4, [f'jal {w:#x}'])))
    w = cave('gh_climb_sub2', PRO + [
        'lw v0, 0x24(s0)',
        'nop',
        'blez v0, orig',            # 하강 중 = 원래 처리
        'lbu v1, 0x70(s0)',
        'nop',
        'andi t0, v1, 4',
        'bnez t0, boom',            # 천장
        'lbu t1, 0x15(s0)',
        'li t2, 2',
        'beqz t1, dir',
        'nop',
        'li t2, 1',
        'dir:',
        'and t3, t2, v1',
        'bnez t3, mv',              # 앞 벽 계속 → 상승
        'nop',
        'jal 0x80095cec',           # 벽 끝 → 바닥 이동
        'move a0, s0',
        'j mv',
        'nop',
        'boom:',
        'jal 0x80095d8c',
        'move a0, s0',
        'j out',
        'nop',
        'mv:',
        'jal 0x8002b76c',
        'move a0, s0',
        'move a0, s0',
        'li a1, 0x2c',
        'jal 0x8002b36c',
        'li a2, 0x20',
        'j out',
        'nop',
        'orig:',
        'jal 0x80095b3c',
        'move a0, s0',
    ] + EPI)
    ptr_patch('gh_climb_sub2_ptr', 0x80108AAC, 0x80095B3C, w)

    # ---------------- 2차: 라이트닝 웹 2발 그래픽 분리
    #   웹(ID 1)은 매 프레임 0x80093550 → 0x80015F00(탄, x 0x140, y 0x20)으로 현재 애니 프레임 그림을
    #   압축 해제 버퍼(+0x49)에서 VRAM 고정 칸에 올리고, 그리기는 타일 시작값 +0x40 = 0x500 + y(0x520)를 쓴다.
    #   두 발이 같은 칸·버퍼를 덮어써 깨졌음(2차 피드백). 차지 웹 부품이 y 0x30/0x40(0x530/0x540)을 쓰는 것과 같은 방식으로
    #   이미 칸 A(0x520)를 쓰는 웹이 있으면 새 웹은 칸 B: y 0x60(+0x40 = 0x560, VRAM 0x60~0x9F 비어 있음) + 버퍼 1.
    #   (일반 웹이 있는 동안 버퍼 1을 쓰는 차지 웹·차지 사이클론은 존재하지 않음)
    w = cave('lw_vram_slot', [
        'li v0, 0x520',
        'move t5, zero',
        'lui t0, 0x8014',
        'addiu t0, t0, 0x7d8',
        'li t1, 16',
        'vslp:',
        'lbu t2, 0(t0)',
        'lbu t3, 1(t0)',
        'beq t0, s0, vsnx',
        'lbu t4, 1(s0)',             # 3차: 자기 탄 ID와 비교 (웹 ID 1·라이징 파이어 ID 4 공용)
        'beqz t2, vsnx',
        'nop',
        'bne t3, t4, vsnx',
        'lhu t3, 0x40(t0)',
        'nop',
        'bne t3, v0, vsnx',
        'nop',
        'li v0, 0x560',
        'li t5, 1',
        'vsnx:',
        'addiu t1, t1, -1',
        'bnez t1, vslp',
        'addiu t0, t0, 0x9c',
        'sb t5, 0x49(s0)',
        'jr ra',
        'sh v0, 0x40(s0)',
    ])
    #   초기화 0x8009309C 'li v0, 0x520 / sh v0, 0x40(s0)' → 호출 (함수가 칸·버퍼를 직접 기록), 뒤의 'sb zero, 0x49' 제거
    out.append(('lw_vram_slot_hook', 0x8009309C, orig(0x8009309C, 8), asm(0x8009309C, [f'jal {w:#x}', 'nop'])))
    out.append(('lw_keep_buffer', 0x80093108, w32(0xA2000049), w32(0)))
    #   업로드 y = +0x40 하위 바이트 (0x520 → 0x20, 0x560 → 0x60): 0x80093568 'li a2, 0x20'(지연 슬롯)
    out.append(('lw_upload_y', 0x80093568, w32(0x24060020), asm(0x80093568, ['lbu a2, 0x40(a0)'])))
    #   3차: 라이징 파이어(일반, ID 4)도 같은 구조(칸 y 0x20 / 타일 0x520 / 버퍼 0) → 같은 함수로 칸 분리 후 동시 2발
    #   초기화 0x800952D4 'li v0, 0x520 / sh v0, 0x40(s0)', 버퍼 초기화 0x800953A8, 업로드 y 0x800954C0
    #   (4차 피드백: 칸을 나눠도 2발 시 여전히 깨짐 → 라이징 파이어 2발·칸 분리 롤백, 동시 1발)
    #   3차: 탄속(수직 상승) 7.0 -> 9.8 px/f (4차: 1.4배). 0x8009538C~0x800953A4 재배치:
    #   'li v0, 1 / sb v0, 0x67' 대신 이미 1인 a1(0x80015D94 인자)로 sb
    out.append(('rf_speed_x1_25', 0x8009538C, orig(0x8009538C, 28), asm(0x8009538C, [
        'lui v0, 9', 'ori v0, v0, 0xcccd', 'sw v0, 0x24(s0)', 'sw zero, 0x20(s0)',
        'sw zero, 0x28(s0)', 'sw zero, 0x2c(s0)', 'sb a1, 0x67(s0)'])))

    # ---------------- 2차: 특수무기 동시 잔존 수
    #   발사 검사 0x800377CC: 표 0x800F8E20[ID] != 0 이면 특수탄 수(+0x99)가 0일 때만 발사.
    #   표 값을 '최대 잔존 수'로 쓰도록 검사를 +0x99 < 표 값으로 바꾼다 (1 = 원본과 동일).
    #   프로스트 타워(ID 2)는 한도에 걸리면 가장 오래된(남은 수명 +0x8C 최소) 타워를 깨고 발사.
    w = cave('fire_limit', [
        'lb v1, 0x99(s0)',
        'nop',
        'slt v1, v1, v0',
        'bnez v1, ok',
        'li v1, 2',
        'bne a0, v1, no',
        'nop',
        'addiu sp, sp, -0x20', 'sw ra, 0x18(sp)', 'sw a0, 0x14(sp)', 'sw s1, 0x10(sp)',
        'lui t0, 0x8014',
        'addiu t0, t0, 0x7d8',       # 탄 배열 0x801407D8
        'li t1, 16',
        'move s1, zero',
        'li t3, 0x100',
        'ftlp:',
        'lbu t4, 0(t0)',
        'lbu t5, 1(t0)',
        'beqz t4, ftnx',
        'li t6, 2',
        'bne t5, t6, ftnx',
        'lbu t5, 4(t0)',
        'li t6, 1',
        'bne t5, t6, ftnx',          # 동작 중(상태 1)인 타워만
        'lbu t5, 0x8c(t0)',
        'nop',
        'sltu t6, t5, t3',
        'beqz t6, ftnx',
        'nop',
        'move t3, t5',
        'move s1, t0',
        'ftnx:',
        'addiu t1, t1, -1',
        'bnez t1, ftlp',
        'addiu t0, t0, 0x9c',
        'beqz s1, ftfail',
        'nop',
        'jal 0x80094198',            # 파편 2개
        'move a0, s1',
        'jal 0x80094198',
        'move a0, s1',
        'jal 0x80094130',            # 삭제 + 탄 수(+0x98/+0x99) 감소
        'move a0, s1',
        'li v0, 1',
        'ftfail:',
        'lw ra, 0x18(sp)', 'lw a0, 0x14(sp)', 'lw s1, 0x10(sp)',
        'jr ra',
        'addiu sp, sp, 0x20',
        'no:',
        'jr ra',
        'move v0, zero',
        'ok:',
        'jr ra',
        'li v0, 1',
    ])
    out.append(('fire_limit_hook', 0x800377DC, orig(0x800377DC, 12),
                asm(0x800377DC, [f'jal {w:#x}', 'nop', 'beqz v0, 0x80037994'])))

    # ---------------- 2차: 프로스트 타워(일반) 이동 사격 (라이징 파이어는 탄이 사라져 롤백)
    #   원래는 발사 함수표 0x800F8DB4[ID]가 빈 함수이고 전용 자세 상태(0x26 / 0x27)의 애니 이벤트에서 생성.
    #   발사 함수를 직접 생성으로 바꾸고 자세 진입(0x800F8D34[ID])을 끈다. 생성 인자는 원래 자세 상태와 동일:
    #   타워 (1, 2, 0) + 이펙트 (1, 0x1A, 1, 탄) / 라이징 파이어 (1, 4, 공중이면 1) + 이펙트 (1, 0x1A, 0, 탄)
    w = cave('move_fire_spawn', PRO + [
        'lb a1, 0x96(s0)',
        'move a2, zero',
        'li a0, 1',
        'jal 0x80036df4',
        'move a3, zero',
        'beqz v0, out',
        'move a3, v0',
        'li a0, 1',
        'li a1, 0x1a',
        'jal 0x80036e70',
        'li a2, 1',
    ] + EPI)
    for wid in (FT,):
        out.append((f'move_fire_fn_{wid}', 0x800F8DB4 + 4 * wid, w32(0x80037BE4), w32(w)))

    # ---------------- 3차: 무기 에너지 소모 함수 0x80037B70 (호출 1곳 0x80037928, a0 = 플레이어, a1 = 탄 ID) 제자리 재작성
    #   원본: 소모 = 표[ID], 암 파츠 + 면제 플래그(0x800F8D4C)면 소모 없음, 에너지 바이트에서 뺌
    #   변경: + 발사 카운터 +0x9A가 0이면 마스크 0x14(FT·RF), 아니면 0x02(LW)의 해당 ID 비트만큼 +1 → 평균 2.33 / 2.67
    #   마지막 발에서 에너지가 소모보다 적으면 0으로 (발사 가능 검사는 표의 기본값 기준)
    cost_fn = asm(0x80037B70, [
        'lui at, 0x8010',
        'addu at, at, a1',
        'lb a2, -0x72e4(at)',
        'lbu t0, 0x9a(a0)',
        'beqz a2, ret',
        'li t1, 0x14',
        'beqz t0, z',
        'lb v0, -0x72b4(at)',
        'li t1, 2',
        'z:',
        'srlv t1, t1, a1',
        'andi t1, t1, 1',
        'addu a2, a2, t1',
        'beqz v0, sub',
        'lbu v0, 0xa7(a0)',
        'nop',
        'andi v0, v0, 1',
        'bnez v0, ret',
        'sub:',
        'lb v1, 0x93(a0)',
        'nop',
        'addu v1, a0, v1',
        'lbu v0, 0xa8(v1)',
        'nop',
        'subu v0, v0, a2',
        'bgez v0, ret',
        'sb v0, 0xa8(v1)',
        'sb zero, 0xa8(v1)',
        'ret:',
        'jr ra',
        'nop',
    ])
    assert len(cost_fn) == 0x70
    out.append(('ammo_cost_fn', 0x80037B70, orig(0x80037B70, 0x70), cost_fn))

    # ---------------- 2차: 블랙 제로 = 아머 엑스(바디 파츠)와 같은 방어 (피격 모션은 일반 제로)
    #   블랙 제로 = 캐릭터(+0x02) 제로 && 비밀 커맨드 플래그 0x801722AF != 0 (엑스면 얼티밋 아머)
    #   플레이어 피격 함수(s0 = 플레이어) 0x8002DC14 대미지 2/3 분기의 '바디 파츠 비트 읽기'를
    #   이 함수(v0 = 바디면 2)로 바꾼다. v1·a0·a1 보존. (경직 종류 0x8002DB90은 원본 그대로)
    w = cave('body_or_black_zero', [
        'lbu v0, 0xa7(s0)',
        'lb t0, 2(s0)',
        'lui t1, 0x8017',
        'beqz t0, ret',
        'lb t1, 0x22af(t1)',
        'nop',
        'beqz t1, ret',
        'nop',
        'li v0, 2',
        'ret:',
        'jr ra',
        'nop',
    ])
    #   경직: 반응 4(바디 경감)는 엑스 전용이라 제로는 피격 모션이 사라짐(2차 피드백) → 경감은 유지하되 일반 모션:
    #   블랙 제로는 큰 넉백(+0x63 = 2, 대미지 5 이상)을 일반 작은 경직(1)으로. 0x8002DBE8 'li v0, 2 / j / sb'를 대체
    w2 = cave('bz_small_flinch', [
        f'jal {w:#x}',
        'nop',
        'andi v0, v0, 2',
        'sltiu v0, v0, 1',
        'addiu v0, v0, 1',           # 블랙 제로 1, 그 외 2 (바디 엑스는 앞에서 반응 4로 이미 분기)
        'j 0x8002dbfc',
        'sb v0, 0x63(s0)',
    ])
    out.append(('bz_knockback_small', 0x8002DBE8, orig(0x8002DBE8, 8), asm(0x8002DBE8, [f'j {w2:#x}', 'nop'])))
    out.append(('bz_damage_body', 0x8002DC14, orig(0x8002DC14, 4), asm(0x8002DC14, [f'jal {w:#x}'])))
    #   3차: 두 번째 플레이어 대미지 함수 0x800364C4(리프 함수, ra 저장 없음)도 바디 비트(전역 0x80141A4F)로
    #   2/3 경감을 한다 → 블랙 제로도 같은 경감. 0x800364E8 'lui v0 / lbu v0, 0x1a4f(v0)'를 j로 대체
    w3 = cave('bz_damage_body_g', [
        'lui t1, 0x8014',
        'lbu v0, 0x1a4f(t1)',
        'lb t0, 0x19aa(t1)',
        'lui t1, 0x8017',
        'beqz t0, ret',
        'lb t1, 0x22af(t1)',
        'nop',
        'beqz t1, ret',
        'nop',
        'li v0, 2',
        'ret:',
        'j 0x800364f0',
        'nop',
    ])
    out.append(('bz_damage_body_g_hook', 0x800364E8, orig(0x800364E8, 8), asm(0x800364E8, [f'j {w3:#x}', 'nop'])))

    # ---------------- 2차: 차지 에이밍 레이저(ID 15) 발사 유지 1.5배
    #   +0x8E 카운터 240: 시동(240~210) → 발사(서브 1, 210~30 = 180f) → 종료(30~0). 1바이트라 값은 못 늘리므로
    #   발사 구간에서만 3프레임 중 2프레임만 줄여 180 -> 270f. 0x80096BA8 'addiu v1, v0, -1'을 호출로 교체
    #   (지연 슬롯 'lb a2, 5(a0)'가 먼저 실행, 함수는 ra를 스택에 저장함)
    alc = XRUN_END - 4               # test32: 카운터(RAM 1바이트)를 확장 영역 끝의 빈 4B로 옮겨 캔슬 코드 영역 4B 확보
    AH, AL_ = (alc + 0x8000) >> 16 & 0xFFFF, ((alc & 0xFFFF) ^ 0x8000) - 0x8000
    w = cave('alc_slow_life', [
        'li t1, 1',
        'bne a2, t1, dec',
        f'lui t2, {AH:#x}',
        f'lbu t3, {AL_}(t2)',
        'nop',
        'addiu t3, t3, 1',
        'sltiu t4, t3, 3',
        'bnez t4, keep',
        'nop',
        'move t3, zero',
        'keep:',
        f'sb t3, {AL_}(t2)',
        'beqz t3, hold',
        'nop',
        'dec:',
        'jr ra',
        'addiu v1, v0, -1',
        'hold:',
        'jr ra',
        'move v1, v0',
    ])
    out.append(('alc_slow_life_hook', 0x80096BA8, w32(0x2443FFFF), asm(0x80096BA8, [f'jal {w:#x}'])))

    #   블랙 제로 세이버 1.2배: 세이버 상태 0x30~0x34에서 5프레임마다 1번, 플레이어와 제로 세이버 객체
    #   (탄 ID 24~31)의 애니 남은 길이(+0x44)를 1 줄인다(1이면 그대로 → 프레임 이벤트는 건너뛰지 않음).
    #   상태별 입구가 원래 함수 주소를 t8에 담아 공통부로 점프, 공통부는 끝에서 jr t8 (a0 = 플레이어 유지)
    cnt = XRUN_END - 8               # test32: 위와 같은 이유 (확장 영역 끝 8B는 카운터 전용)
    CH, CL = (cnt + 0x8000) >> 16 & 0xFFFF, ((cnt & 0xFFFF) ^ 0x8000) - 0x8000
    common = cave('bz_saber_speed', [
        'lb t0, 2(a0)',
        'lui t1, 0x8017',
        'beqz t0, go',
        'lb t1, 0x22af(t1)',
        f'lui t2, {CH:#x}',
        'beqz t1, go',
        f'lbu t3, {CL}(t2)',
        'nop',
        'addiu t3, t3, 1',
        'sltiu t4, t3, 3',           # test26: 5(1.2배) -> 3(1.33배)
        'bnez t4, save',
        'nop',
        'move t3, zero',
        'lbu t5, 0x44(a0)',
        'nop',
        'sltiu t6, t5, 2',
        'bnez t6, sabers',
        'addiu t5, t5, -1',
        'sb t5, 0x44(a0)',
        'sabers:',
        'lui t0, 0x8014',
        'addiu t0, t0, 0x7d8',       # 탄 배열
        'li t1, 16',
        'slp:',
        'lbu t4, 0(t0)',
        'lbu t5, 1(t0)',
        'beqz t4, snx',
        'addiu t5, t5, -24',
        'sltiu t5, t5, 8',
        'beqz t5, snx',
        'lbu t5, 0x44(t0)',
        'nop',
        'sltiu t6, t5, 2',
        'bnez t6, snx',
        'addiu t5, t5, -1',
        'sb t5, 0x44(t0)',
        'snx:',
        'addiu t1, t1, -1',
        'bnez t1, slp',
        'addiu t0, t0, 0x9c',
        'save:',
        f'sb t3, {CL}(t2)',
        'go:',
        'jr t8',
        'nop',
    ])
    for st in range(0x30, 0x35):
        fn = struct.unpack_from('<I', exe, 0x800F8ACC + 4 * st - EXE_BASE + EXE_HDR)[0]
        ent = cave(f'bz_saber_entry_{st:x}', [
            f'lui t8, {(fn + 0x8000) >> 16 & 0xFFFF:#x}',
            f'j {common:#x}',
            f'addiu t8, t8, {((fn & 0xFFFF) ^ 0x8000) - 0x8000:#x}',
        ])
        ptr_patch(f'bz_saber_state_{st:x}', 0x800F8ACC + 4 * st, fn, ent)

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

    # ================= 확장 영역 코드 (XRUN = 0x8000C000~, 보관은 실행 파일 뒤에 덧붙인 XCODE~)
    xpc = [XRUN]

    def xcave(name, lines):
        a = xpc[0]
        code = asm(a, lines)
        assert a + len(code) <= XRUN_END, f'확장 영역 부족 {name}'
        out.append((name, XCODE + (a - XRUN), bytes(len(code)), code))
        xpc[0] = (a + len(code) + 3) & ~3
        return a

    x2pc = [XRUN2]

    def xcave2(name, lines):
        a = x2pc[0]
        code = asm(a, lines)
        assert a + len(code) <= XRUN2_END, f'2차 확장 영역 부족 {name}'
        out.append((name, XCODE2 + (a - XRUN2), bytes(len(code)), code))
        x2pc[0] = (a + len(code) + 3) & ~3
        return a

    # ---------------- v1.3 낙봉파 잔상 (대시 잔상과 같은 방식·간격)
    #   대시 잔상(0x80141B90 x3, 갱신 0x800AE82C): 4프레임마다 앞 객체의 직전 위치로 이동, 객체 +0의 0x10 비트 = 반투명.
    #   낙봉파 탄(ID 36)마다 4프레임 간격 위치 3개를 기록(X_HIST + 탄 슬롯 오프셋: +0 틱, +1 개수, +4/+8/+12 = x,y)하고,
    #   탄을 그릴 때 그 위치들에 반투명으로 먼저 그린 뒤 탄을 그린다.
    HHI, HLO = (X_HIST + 0x8000) >> 16 & 0xFFFF, ((X_HIST & 0xFFFF) ^ 0x8000) - 0x8000
    RK_UPDATE = 0x800981F8
    RK_RESIDUE_MAX = 6               # 동시 구체 수 제한 (+0x98 < 6). test9 피드백: 4 -> 6
    #   (낙봉파 중 제로는 다른 탄을 쓰지 않음. 작은 구체 포함 이펙트 슬롯은 64칸 중 최대 약 30칸)
    RES_FIRST_TICK, RES_NEXT_TICK = [struct.unpack('<I', n)[0] & 0xFFFF for nm in
                                     ('plasma_residue_first_tick', 'plasma_residue_next_tick')
                                     for nm2, a, o, n in CODE_PATCHES if nm2 == nm]  # 잔존 플라즈마 재타격 간격(패치값)
    RK_ORB = 23                      # 제로 전용 잔존 구체 탄 ID (원본에서 탄으로 생성되지 않음, 적중 동작·대미지는 따로 설정)
    ORB_LIFE = 0x5A                  # 수명 90프레임 (원래 잔존 플라즈마와 같음)
    ORB_TICK = 5                     # v1.3 피드백: 원본 잔존 플라즈마처럼 5프레임마다 재타격 (90프레임 동안 최대 18타, 1타 대미지 1)
    # ---------------- 제로 잔존 구체(ID 23) 그래픽 = 사이버 피콕 피격 구체 원본 (tools/data/peacock_orb.bin)
    #   (test7까지는 X 플라즈마 잔존 구체 4,060B. 낙봉파 출처인 피콕의 구체로 바꾸며 약 1.8KB로 줄임)
    #   보스 스테이지 밖에서는 그래픽이 없으므로 텍스처·팔레트를 제로가 쓰지 않는 VRAM 빈자리
    #   (세이브 스테이트 12개 모두 0: 페이지 5 y 96줄 조각 0x560~0x56E, 팔레트 (32,488)·(48,488))에 올리고
    #   프레임 표·애니 표는 확장 영역에 둔다. 객체 +0 = 0x01(재배치 끔) → +0x40 = 0x560 + 조각 번호 0~11 그대로
    pdat = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'peacock_orb.bin'), 'rb').read()
    ORB_TILE_OFS, ORB_CLUT = 0x560, (488 << 6) | (32 >> 4)
    rects = struct.pack('<8h', 320, 96, 60, 16, 32, 488, 32, 1)
    orb_at = xpc[0]
    ORB_RECTS, ORB_ANIM = orb_at, orb_at + 16
    # 애니 표(3개) + 애니 [지속, 이벤트, 진행, 프레임]: 0 = 원작 순환(짙은 파랑 1f → 흰색 2f → 하늘색 2f 반복),
    #   1 = 소멸(하늘색 3f → 짙은 파랑 3f → 진행값 0에서 정리), 2 = 작은 구체(원작 애니 30: 짙은 파랑 2f → 하늘색 1f → 흰색 1f 반복)
    #   작은 구체는 원작 이펙트 ID 49 서브 4 처리가 애니 30을 고르므로 +0x30 = (2번 칸 주소 - 30*4)
    anim = struct.pack('<III', ORB_ANIM + 12, ORB_ANIM + 24, ORB_ANIM + 36) + \
        bytes([1, 0, 1, 0, 2, 0, 1, 1, 2, 0, 0xFE, 2]) + bytes([3, 0, 1, 2, 3, 0, 1, 0, 0x60, 0, 0, 0]) + \
        bytes([2, 0, 1, 3, 1, 0, 1, 4, 1, 0, 0xFE, 5])
    ORB_SMALL_ANIM = ORB_ANIM + 8 - 30 * 4
    ORB_TEX = ORB_ANIM + len(anim)
    ORB_CLUTDATA, ORB_SET = ORB_TEX + 1920, ORB_TEX + 1920 + 64
    orb_blob = rects + anim + pdat
    out.append(('rakuhouha_orb_data', XCODE + (orb_at - XRUN), bytes(len(orb_blob)), orb_blob))
    xpc[0] = (orb_at + len(orb_blob) + 3) & ~3
    assert xpc[0] <= XRUN_END - 8     # 끝 8B = 카운터 2개(alc, bz_saber)

    def hl(v):
        return (v + 0x8000) >> 16 & 0xFFFF, ((v & 0xFFFF) ^ 0x8000) - 0x8000

    rk_upd = xcave('rakuhouha_trail_update', [
        'addiu sp, sp, -0x20',
        'sw ra, 0x18(sp)',
        'sw s0, 0x14(sp)',
        'sw s1, 0x10(sp)',
        'move s0, a0',
        'lui t0, 0x8014',
        'addiu t0, t0, 0x7d8',       # 탄 배열
        'subu t0, s0, t0',
        f'lui s1, {HHI:#x}',
        f'addiu s1, s1, {HLO:#x}',
        'lb v0, 4(s0)',
        'addu s1, s1, t0',           # s1 = 이 탄의 기록
        'bnez v0, call',
        'nop',
        'sw zero, 0(s1)',            # 첫 프레임: 틱 0, 개수 0
        'sb zero, 16(s1)',           # 잔존 플라즈마 예약 없음
        'call:',
        f'jal {RK_UPDATE:#x}',
        'move a0, s0',
        # 잔존 플라즈마: 적중 래퍼가 예약(+16 = 1, +20/+24 = 적중 위치)했으면 생성 (원본 0x80092BB0과 같은 방식)
        'lbu v0, 16(s1)',
        'nop',
        'beqz v0, nosp',
        'nop',
        'sb zero, 16(s1)',
        'lui v0, 0x8014',
        'lb v0, 0x1a40(v0)',         # 활성 탄 수 (플레이어 +0x98)
        'nop',
        f'slti v0, v0, {RK_RESIDUE_MAX}',
        'beqz v0, nosp',
        'nop',
    ] + [x for i, (dst, src) in enumerate(((ORB_RECTS, ORB_TEX), (ORB_RECTS + 8, ORB_CLUTDATA)))
         for x in (f'lui a0, {hl(dst)[0]:#x}', f'addiu a0, a0, {hl(dst)[1]:#x}', f'lui a1, {hl(src)[0]:#x}',
                   'jal 0x800ea6ac',  # LoadImage: 피콕 구체 텍스처 + 팔레트 2개를 VRAM 빈자리로
                   f'addiu a1, a1, {hl(src)[1]:#x}')] + [
        'jal 0x8002ac60',            # 탄 슬롯 할당
        'nop',
        'beqz v0, nosp',
        'move a0, v0',
        'li t0, 0x01',               # 0x20 비트 끔: 조각 번호 = 페이지·칸 그대로 (그리기 함수 0x80024580)
        'sb t0, 0(a0)',
        f'li t0, {RK_ORB}',
        'sb t0, 1(a0)',              # 제로 전용 잔존 구체 (탄 ID 23: 원본에서 생성되지 않는 번호)
        'li t0, 1',
        'sb zero, 2(a0)',
        'sb t0, 3(a0)',
        'sb t0, 4(a0)',              # 초기화 완료 상태 (업데이트는 rakuhouha_orb_update)
        'li t0, 4',
        'sb t0, 0x16(a0)',           # 그리기 층 4 = 원작 피콕 구체(0x800A63DC). 작은 구체(층 3)가 앞에 그려짐
        'sb zero, 5(a0)',
        'sb zero, 0x15(a0)',
        'lui t0, 0x8014',
        'lbu t0, 0x19bc(t0)',        # 플레이어 +0x14
        'nop',
        'sb t0, 0x14(a0)',
        'lw t0, 20(s1)',
        'lw t1, 24(s1)',
        'sw t0, 8(a0)',
        'sw t1, 0xc(a0)',
        'sw zero, 0x20(a0)',
        'sw zero, 0x24(a0)',
        # 원래 잔존 플라즈마(0x80092A94)와 같은 판정 박스·히트 그룹·수명·재타격
        'lui t0, 0x8011',
        'addiu t0, t0, -0x77a4',     # 판정 박스 0x8010885C
        'sw t0, 0x50(a0)',
        'li t0, 2',
        'sb t0, 0x64(a0)',
        f'li t0, {ORB_LIFE}',
        'sb t0, 0x8c(a0)',
        f'li t0, {ORB_TICK - 1}',
        'sb t0, 0x8d(a0)',
        # 그래픽: 피콕 구체 프레임 표·애니 표(확장 영역)
        f'lui t0, {hl(ORB_SET)[0]:#x}',
        f'addiu t0, t0, {hl(ORB_SET)[1]:#x}',
        'sw t0, 0x3c(a0)',
        f'lui t0, {hl(ORB_ANIM)[0]:#x}',
        f'addiu t0, t0, {hl(ORB_ANIM)[1]:#x}',
        'sw t0, 0x30(a0)',
        f'li t0, {ORB_TILE_OFS:#x}',
        'sh t0, 0x40(a0)',
        f'li t0, {ORB_CLUT:#x}',
        'sh t0, 0x42(a0)',
        'jal 0x80015d94',            # 애니 0 (원작 피콕 구체 순환), 리프 함수
        'li a1, 0',
        'lui at, 0x8014',
        'lbu t0, 0x1a40(at)',
        'nop',
        'addiu t0, t0, 1',
        'sb t0, 0x1a40(at)',
        'nosp:',
        'lb v0, 0(s0)',
        'nop',
        'beqz v0, out',              # 탄이 사라짐
        'nop',
        'lbu v1, 0(s1)',
        'nop',
        'bnez v1, tick',
        'addiu v1, v1, -1',
        'lw v0, 8(s1)',              # 위치 밀기: 2 <- 1 <- 0 <- 현재
        'nop',
        'sw v0, 12(s1)',
        'lw v0, 4(s1)',
        'nop',
        'sw v0, 8(s1)',
        'lhu v0, 0xa(s0)',
        'nop',
        'sh v0, 4(s1)',
        'lhu v0, 0xe(s0)',
        'nop',
        'sh v0, 6(s1)',
        'lbu v0, 1(s1)',
        'nop',
        'sltiu t0, v0, 3',
        'addu v0, v0, t0',
        'sb v0, 1(s1)',
        'addiu v1, zero, 3',         # 대시 잔상과 같은 4프레임 간격
        'tick:',
        'sb v1, 0(s1)',
        'out:',
        'lw ra, 0x18(sp)',
        'lw s0, 0x14(sp)',
        'lw s1, 0x10(sp)',
        'jr ra',
        'addiu sp, sp, 0x20',
    ])
    ptr_patch('rakuhouha_trail_update_ptr', 0x800F2740 + Z_RAKUHOUHA * 4, RK_UPDATE, rk_upd)

    DRAW = 0x80024388
    rk_draw = xcave('rakuhouha_trail_draw', [
        'lbu t0, 1(a0)',
        'nop',
        f'addiu t0, t0, -{Z_RAKUHOUHA}',
        f'bnez t0, {DRAW:#x}',       # 낙봉파가 아니면 원래 그리기
        'nop',
        'lb t0, 4(a0)',
        'nop',
        f'beqz t0, {DRAW:#x}',       # 아직 첫 업데이트 전 (기록 초기화 전)
        'nop',
        'addiu sp, sp, -0x28',
        'sw ra, 0x24(sp)',
        'sw s0, 0x20(sp)',
        'sw s1, 0x1c(sp)',
        'sw s2, 0x18(sp)',
        'move s0, a0',
        'lui t0, 0x8014',
        'addiu t0, t0, 0x7d8',
        'subu t0, s0, t0',
        f'lui s1, {HHI:#x}',
        f'addiu s1, s1, {HLO:#x}',
        'addu s1, s1, t0',
        'lhu v0, 0xa(s0)',           # 원래 위치·플래그 저장
        'lhu v1, 0xe(s0)',
        'sh v0, 0x10(sp)',
        'sh v1, 0x12(sp)',
        'lbu v0, 0(s0)',
        'lbu s2, 1(s1)',             # 기록 개수
        'sb v0, 0x14(sp)',
        'ori v0, v0, 0x10',          # 반투명
        'sb v0, 0(s0)',
        'loop:',
        'beqz s2, done',
        'addiu s2, s2, -1',
        'sll t0, s2, 2',             # 오래된 것부터
        'addu t0, t0, s1',
        'lhu v0, 4(t0)',
        'lhu v1, 6(t0)',
        'sh v0, 0xa(s0)',
        'sh v1, 0xe(s0)',
        f'jal {DRAW:#x}',
        'move a0, s0',
        'j loop',
        'nop',
        'done:',
        'lhu v0, 0x10(sp)',
        'lhu v1, 0x12(sp)',
        'lbu t0, 0x14(sp)',
        'sh v0, 0xa(s0)',
        'sh v1, 0xe(s0)',
        'sb t0, 0(s0)',
        'move a0, s0',
        'lw ra, 0x24(sp)',
        'lw s0, 0x20(sp)',
        'lw s1, 0x1c(sp)',
        'lw s2, 0x18(sp)',
        f'j {DRAW:#x}',              # 탄 본체
        'addiu sp, sp, 0x28',
    ])
    #   탄 배열 그리기 루프의 호출 (0x80024024 jal 0x80024388, 지연 슬롯 move a0, s0 그대로)
    out.append(('rakuhouha_trail_draw_call', 0x80024024, w32(0x0C0090E2), asm(0x80024024, [f'jal {rk_draw:#x}'])))

    # ---------------- v1.3 낙봉파 관통 후 살아남은 적에게 잔존 플라즈마(ID 21)
    #   피격 함수 반환값: -1 처치, 0x7E 같은 히트 그룹, 0x7F 가드, 무기 ID + 1 = 대미지 후 생존.
    #   적중 래퍼(0x8002DE2C 호출)를 한 겹 더 감싸 낙봉파 탄의 반환값이 37(생존) 또는 -1(처치)이면 탄 기록에 생성 예약,
    #   생성은 다음 탄 업데이트에서 (판정 루프 도중 탄을 만들지 않음 — 원본 플라즈마도 같은 방식).
    hook_i = [i for i, p in enumerate(out) if p[0] == 'lw_damage_hook'][0]
    lw_wrap = 0x80000000 | (struct.unpack('<I', out[hook_i][3])[0] & 0x3FFFFFF) << 2
    # ---------------- v1.3 제로 약점 순환 재정의 (적중 래퍼에서 처리)
    #   원작 보스 코드는 피격 반환값(공격 ID + 1)으로 약점 모션을 고른다:
    #     슬래시 비스트(적 54, 0x8006BF20 부근): 6·15 (그라운드 헌터) / 사이버 피콕(적 64, 0x8007D994): 4 (소울 바디)·36 (용염인)
    #     마그마 드라군(적 65, 0x8007FE0C): 8·17 (더블 사이클론)
    #   (1) 슬래시 비스트 <- 비연각: 공중 대시(상태 0x0D) 동안 보이지 않는 탄 ID 37(원작 미사용)을 제로 몸 전체+아래쪽에 붙인다.
    #       ID 37 대미지 표: 슬래시 비스트 5, 다른 모든 적 통과(플래그 2). 맞히면 제로 무적 30프레임(+0x61).
    #       비연각 뒤 공중 베기(27·28, 공원참 34, 플레이어 +0x86 == 3)도 대미지 5. 둘 다 반환값 15 -> 약점 모션.
    #   (2) 사이버 피콕 <- 공원참: 대미지 표 공원참 4. 공원참 생존 반환값 35 -> 36 (원래 용염인의 약점 모션),
    #       용염인은 일반 4로 내리고 반환값 36 -> 35 (모션 없음, 원작 일반 피격 처리).
    #   (3) 마그마 드라군 <- 천공패: 천공패 보유(+0xB9 & 0x40) 시 지상 3타(ID 26)가 대미지 4, 반환값 17 -> 약점 모션.
    #   대미지 5·4는 적중 계산 순간에만 적 대미지 표 포인터(+0x58)를 그 값 칸으로 돌렸다가 되돌린다
    #   (피격 직후 무적 표일 땐 손대지 않음). 적중 불꽃·소리는 제로 자신의 공격 그대로.
    SB_ID, PK_ID, MG_ID, SB_SHOT = 54, 64, 65, 37
    SB_TABLE, MG_TABLE = BOSSES['Slash Beast'][0], BOSSES['Magma Dragoon'][0]
    sb_at = xpc[0]
    SB_BOX, SB_WEAK5, SB_WEAK4, SB_PTR = sb_at, sb_at + 4, sb_at + 6, sb_at + 8
    sb_blob = struct.pack('<bbBB', -12, -16, 24, 48) + bytes([0, 5, 0, 4]) + bytes(4)
    out.append(('sbeast_data', XCODE + (sb_at - XRUN), bytes(len(sb_blob)), sb_blob))
    xpc[0] = sb_at + len(sb_blob)
    # ---------------- v1.3 보스 약점 캔슬 제한·가속 (난이도 상향)
    #   패턴 캔슬(약점 모션 진입) 순간부터 5초(300프레임, 프레임 카운터 0x80141CB8) 동안:
    #     (a) 다시 약점 모션 불가: 적중 반환값이 그 보스의 약점값이면 일반 피격값(엑스 1, 제로 28)으로 바꾼다 (대미지는 그대로).
    #     (b) 보스 본체 가속: 프레임 카운터 % RAGE_DIV == 0인 프레임에 보스 갱신을 한 번 더 (탄은 그대로).
    #         test16~24: 5 (1.2배), test25: 3 (1.33배, 1.2배는 체감이 약하다는 피드백)
    #         이때 피격 무적 카운트가 1 줄었으면 되돌린다 (무적 시간은 원판 길이).
    #   캔슬 감지 = 갱신 전 (+4 = 1, 약점 상태 아님) -> 갱신 후 약점 상태. 웹 스파이더는 거미줄(적 탄 0x17) 끊김이 캔슬.
    #   웹 스파이더: 거미줄 대미지 표에 질풍아 추가, 질풍아로 본체를 맞혀도 거미줄 끊김 (원작처럼 분노(+0x88)·
    #   피격 직후(+0x95)에는 안 됨).
    FRAME, PCHAR, THREAD_TBL, SETANIM = 0x80141CB8, 0x801419AA, 0x80109168, 0x80015D94
    assert orig(0x8007D6D8, 8) == asm(0x8007D6D8, ['lui v0, 0x8014', f'lw v0, {FRAME & 0xFFFF:#x}(v0)'])
    RAGE_WIN = 300
    RAGE_DIV = 3
    br_at = xpc[0]
    BR_END, BR_WEAK, BR_PAR = br_at, br_at + 4, br_at + 4 + 32
    weak = [(54, 6, 15, 0), (65, 8, 17, 0), (64, 4, 36, 0), (57, 5, 14, 36), (56, 3, 12, 34),
            (61, 2, 11, 33), (60, 7, 16, 37), (0, 0, 0, 0)]
    # 가속 대상: (적 ID, 원래 처리, 약점 +4, 약점 +5 (0xFF = 무관), 피격 무적 카운트 오프셋)
    SPEED = [(43, 0x8006320C, 0xFE, 0xFE, 0x8A), (54, 0x8006BB5C, 1, 10, 0x80), (56, 0x800721B4, 3, 0xFF, 0x8A),
             (57, 0x800721F0, 1, 10, 0x94), (60, 0x80075078, 1, 11, 0x93), (61, 0x80078788, 1, 2, 0x84),
             (64, 0x8007DC74, 1, 5, 0x92), (65, 0x8008069C, 1, 13, 0x8A)]
    br_blob = bytes(4) + b''.join(bytes(e) for e in weak) + b''.join(bytes([w4, w5, io, 0]) for _, _, w4, w5, io in SPEED)
    out.append(('boss_rage_data', XCODE + (br_at - XRUN), bytes(len(br_blob)), br_blob))
    xpc[0] = (br_at + len(br_blob) + 3) & ~3
    WIN_START = [f'lui t0, {FRAME >> 16:#x}', f'lw t0, {FRAME & 0xFFFF:#x}(t0)', 'nop', f'addiu t0, t0, {RAGE_WIN}',
                 f'lui t1, {hl(BR_END)[0]:#x}', f'sw t0, {hl(BR_END)[1]:#x}(t1)']
    # ---------------- v1.3 라이징 파이어(ID 4)·더블 사이클론(ID 7) 일반탄 약한 추적 (2차 확장 영역)
    #   발사 순간 1회 조준(소울 바디 차지 분신처럼 스냅샷). 대상 = 적 배열(0x8013BFB0, 0x9C x 48) 중 살아 있는(+0x5C > 0)
    #   판정 박스(+0x54) 있는 적, 조준점 = 판정 박스 중심, 우선순위 = |dx| + |dy| 최소.
    #   라이징 파이어: 위쪽 수직 ±30° 안(|dx|·7 <= |dy|·4, tan 29.7°)의 적만. 세로 속도 7 그대로, 가로 = 7·dx/|dy|. 없으면 수직.
    #   더블 사이클론: 각 탄의 진행 방향(+0x20 부호) 쪽 적만. 속력 |vx| 그대로 v = d·|vx| / max(|dx|,|dy|). 없으면 원래대로.
    #   (test20의 적중 시 정지는 test21에서 제거: 조준 후 원래 움직임 그대로 관통)
    hm_find = xcave2('homing_find', [     # a0 = 탄 -> v0 찾음, t8 = dx, t9 = dy (화면 아래 +). +0x20 = 0이면 위쪽 원뿔, 아니면 같은 쪽
        'lui t0, 0x8014',
        'addiu t0, t0, -0x4050',
        'addiu t1, t0, 0x1d40',
        'lui t2, 0x7f',
        'move v0, zero',
        'lh t4, 0xa(a0)',
        'lh t5, 0xe(a0)',
        'lw t7, 0x20(a0)',
        'hloop:',
        'lbu v1, 0(t0)',
        'lw a3, 0x54(t0)',
        'beqz v1, hnext',
        'andi v1, v1, 4',
        'bnez v1, hnext',
        'lb v1, 0x5c(t0)',
        'beqz a3, hnext',
        'nop',
        'blez v1, hnext',
        'nop',
        'lb a2, 0(a3)',
        'lbu v1, 2(a3)',
        'nop',
        'srl v1, v1, 1',
        'addu a2, a2, v1',
        'lbu v1, 0x15(t0)',
        'nop',
        'andi v1, v1, 0x40',
        'beqz v1, hnf',
        'nop',
        'subu a2, zero, a2',
        'hnf:',
        'lh v1, 0xa(t0)',
        'nop',
        'addu a2, a2, v1',
        'subu a2, a2, t4',           # dx
        'lb t6, 1(a3)',
        'lbu v1, 3(a3)',
        'nop',
        'srl v1, v1, 1',
        'addu t6, t6, v1',
        'lh v1, 0xe(t0)',
        'nop',
        'addu t6, t6, v1',
        'subu t6, t6, t5',           # dy
        'bgez a2, hp1',
        'move t3, a2',
        'subu t3, zero, a2',
        'hp1:',
        'bgez t6, hp2',
        'move a3, t6',
        'subu a3, zero, t6',
        'hp2:',
        'bnez t7, hside',
        'nop',
        'bgez t6, hnext',            # 원뿔: 위쪽만
        'sll v1, t3, 3',
        'subu v1, v1, t3',           # |dx|·7
        'sll a1, a3, 2',             # |dy|·4
        'slt a1, a1, v1',
        'bnez a1, hnext',
        'nop',
        'j hscore',
        'nop',
        'hside:',
        'beqz a2, hnext',
        'xor v1, a2, t7',
        'bltz v1, hnext',            # 반대쪽
        'nop',
        'hscore:',
        'addu v1, t3, a3',
        'slt a1, v1, t2',
        'beqz a1, hnext',
        'nop',
        'move t2, v1',
        'li v0, 1',
        'move t8, a2',
        'move t9, t6',
        'hnext:',
        'addiu t0, t0, 0x9c',
        'sltu v1, t0, t1',
        'bnez v1, hloop',
        'nop',
        'jr ra',
        'nop',
    ])
    rf_aim = xcave('rising_fire_aim', [   # 0x800953E0 발사 초기화 끝: 조준 후 원래 0x800954A8로
        'addiu sp, sp, -0x18',
        'sw ra, 0x10(sp)',
        'sw s0, 0x14(sp)',
        f'jal {hm_find:#x}',
        'move s0, a0',
        'beqz v0, rfo',
        'subu t9, zero, t9',         # |dy| (> 0)
        'sll v1, t8, 16',
        'sll a1, v1, 3',
        'subu v1, a1, v1',           # dx · 7.0 (16.16)
        'div v1, t9',
        'mflo v1',
        'nop',
        'nop',
        'sw v1, 0x20(s0)',
        'rfo:',
        'move a0, s0',
        'lw ra, 0x10(sp)',
        'lw s0, 0x14(sp)',
        'j 0x800954a8',
        'addiu sp, sp, 0x18',
    ])
    dc_aim = xcave('double_cyclone_aim', [   # 0x80097058 발사 초기화 끝: 조준 후 원래 0x80097354로
        'addiu sp, sp, -0x18',
        'sw ra, 0x10(sp)',
        'sw s0, 0x14(sp)',
        f'jal {hm_find:#x}',
        'move s0, a0',
        'beqz v0, dco',
        'lw v1, 0x20(s0)',
        'nop',
        'bgez v1, ds1',
        'nop',
        'subu v1, zero, v1',         # 속력 |vx|
        'ds1:',
        'bgez t8, ds2',
        'move a1, t8',
        'subu a1, zero, t8',
        'ds2:',
        'bgez t9, ds3',
        'move a2, t9',
        'subu a2, zero, t9',
        'ds3:',
        'slt a3, a2, a1',
        'beqz a3, ds4',
        'nop',
        'move a2, a1',               # max(|dx|,|dy|)
        'ds4:',
        'mult t8, v1',
        'mflo a1',
        'nop',
        'nop',
        'div a1, a2',
        'mflo a1',
        'nop',
        'nop',
        'mult t9, v1',
        'mflo a3',
        'sw a1, 0x20(s0)',
        'nop',
        'div a3, a2',
        'mflo a3',
        'nop',
        'nop',
        'subu a3, zero, a3',         # +0x24 양수 = 위
        'sw a3, 0x24(s0)',
        'dco:',
        'move a0, s0',
        'lw ra, 0x10(sp)',
        'lw s0, 0x14(sp)',
        'j 0x80097354',
        'addiu sp, sp, 0x18',
    ])
    # ---------------- v1.3 차지 에이밍 레이저(ID 15) 자동 조준 (수동 우선)
    #   원작: 각도 칸 +0x8C (0 = 위 ... 8 = 정면 ... 16 = 아래, 방향 무관), 입력(+0x7C & 4 = 위 / & 8 = 아래)으로 매 프레임 1칸(11.25°).
    #   변경: 위/아래 입력이 있으면 원작 그대로. 입력이 없으면 총구(플레이어 + 전방 28, 위 10) 기준 전방 반원
    #   (전방 거리 >= -8) 반경 ALC_R(체비셰프) 안의 가장 가까운 적 판정 박스 중심 쪽 칸으로 매 프레임 1칸씩 돌린다. 적이 없으면 그대로.
    #   칸 = 8 ± (|dy| / 전방 거리 의 각도가 넘은 경계 수), 경계 = tan(5.625° + 11.25°·k) x 1024.
    ALC_R = 112                      # test22: 레이저 길이(총구에서 104px) + 여유. test21의 200은 닿지 않는 적까지 조준
    alc_tbl_at = x2pc[0]
    alc_tbl = struct.pack('<8H', 101, 311, 547, 840, 1248, 1916, 3376, 10397)
    out.append(('alc_aim_data', XCODE2 + (alc_tbl_at - XRUN2), bytes(len(alc_tbl)), alc_tbl))
    x2pc[0] = alc_tbl_at + len(alc_tbl)
    alc_aim = xcave2('alc_auto_aim', [    # 0x80096C18에서 점프. a0 = 레이저, a1 = 플레이어, a3 = 레이저 + 0x8C. 끝나면 0x80096C70
        'lhu v0, 0x7c(a1)',
        'nop',
        'andi t0, v0, 0xc',
        'beqz t0, aauto',
        'lbu v1, 0(a3)',
        'andi t0, v0, 4',            # 수동 (원작과 같음): 위
        'beqz t0, am1',
        'nop',
        'beqz v1, am1',
        'nop',
        'addiu v1, v1, -1',
        'sb v1, 0(a3)',
        'am1:',
        'andi t0, v0, 8',            # 아래
        'beqz t0, aback',
        'li t0, 0x10',
        'beq v1, t0, aback',
        'addiu v1, v1, 1',
        'j aback',
        'sb v1, 0(a3)',
        'aauto:',
        'lh t4, 0xa(a1)',
        'lh t5, 0xe(a1)',
        'lbu t7, 0x15(a1)',          # 0 = 왼쪽
        'addiu t5, t5, -10',
        'bnez t7, ar',
        'addiu t4, t4, 28',
        'addiu t4, t4, -56',
        'ar:',
        'lui t0, 0x8014',
        'addiu t0, t0, -0x4050',
        'addiu t1, t0, 0x1d40',
        f'li t2, {ALC_R + 1}',
        'li t3, -1',                 # 목표 칸 (-1 = 없음)
        'aloop:',
        'lbu v0, 0(t0)',
        'lw a2, 0x54(t0)',
        'beqz v0, anext',
        'andi v0, v0, 4',
        'bnez v0, anext',
        'lb v0, 0x5c(t0)',
        'beqz a2, anext',
        'nop',
        'blez v0, anext',
        'nop',
        'lb t6, 0(a2)',              # 판정 박스 중심 x
        'lbu v0, 2(a2)',
        'nop',
        'srl v0, v0, 1',
        'addu t6, t6, v0',
        'lbu v0, 0x15(t0)',
        'nop',
        'andi v0, v0, 0x40',
        'beqz v0, anf',
        'nop',
        'subu t6, zero, t6',
        'anf:',
        'lh v0, 0xa(t0)',
        'nop',
        'addu t6, t6, v0',
        'subu t6, t6, t4',           # dx
        'bnez t7, afw',
        'nop',
        'subu t6, zero, t6',         # 전방 거리
        'afw:',
        'slti v0, t6, -8',
        'bnez v0, anext',
        'lb t8, 1(a2)',              # 판정 박스 중심 y
        'lbu v0, 3(a2)',
        'nop',
        'srl v0, v0, 1',
        'addu t8, t8, v0',
        'lh v0, 0xe(t0)',
        'nop',
        'addu t8, t8, v0',
        'subu t8, t8, t5',           # dy (아래 +)
        'move t9, t6',
        'bgez t9, aa1',
        'nop',
        'subu t9, zero, t9',
        'aa1:',
        'move v1, t8',
        'bgez v1, aa2',
        'nop',
        'subu v1, zero, v1',
        'aa2:',
        'slt v0, t9, v1',
        'beqz v0, aa3',
        'nop',
        'move t9, v1',               # 거리 = max
        'aa3:',
        'slt v0, t9, t2',
        'beqz v0, anext',
        'nop',
        'move t2, t9',               # 더 가까운 적: 목표 칸 계산 -> t3
        'move v1, t8',
        'bgez v1, ab1',
        'nop',
        'subu v1, zero, v1',
        'ab1:',
        'sll v1, v1, 10',            # |dy| x 1024
        'move a2, t6',
        'bgez a2, ab2',
        'nop',
        'move a2, zero',             # 전방 거리 (음수면 0 -> 수직)
        'ab2:',
        f'lui t9, {hl(alc_tbl_at)[0]:#x}',
        f'addiu t9, t9, {hl(alc_tbl_at)[1]:#x}',
        'move v0, zero',
        'akl:',
        'lhu t6, 0(t9)',
        'nop',
        'mult t6, a2',
        'mflo t6',
        'nop',
        'nop',
        'slt t6, t6, v1',
        'addu v0, v0, t6',
        'addiu t9, t9, 2',
        f'lui t6, {hl(alc_tbl_at + 16)[0]:#x}',
        f'addiu t6, t6, {hl(alc_tbl_at + 16)[1]:#x}',
        'bne t9, t6, akl',
        'nop',
        'li t3, 8',
        'bltz t8, aup',              # 레이저 각도 칸: 0 = 위, 16 = 아래 (위치 갱신 y += vy·104, +0x24 양수 = 아래)
        'nop',
        'j anext',
        'addu t3, t3, v0',
        'aup:',
        'subu t3, t3, v0',
        'anext:',
        'addiu t0, t0, 0x9c',
        'sltu v0, t0, t1',
        'bnez v0, aloop',
        'nop',
        'bltz t3, aback',            # 적 없음
        'nop',
        'lbu v1, 0(a3)',
        'nop',
        'beq v1, t3, aback',
        'nop',
        'slt v0, v1, t3',
        'beqz v0, adn',
        'nop',
        'addiu v1, v1, 1',
        'j aback',
        'sb v1, 0(a3)',
        'adn:',
        'addiu v1, v1, -1',
        'j aback',
        'sb v1, 0(a3)',
        'aback:',
        'j 0x80096c70',
        'nop',
    ])
    #   test22: 판정이 레이저 끝 객체에만 있던 것을 레이저 전체(총구 -> 끝 104px 선분, 반폭 ALC_BW)로.
    #   적 피격 루틴(0x8002DD58)의 겹침 검사 호출(0x8002DE1C, 0x8002BDAC)을 ID 15일 때만 선분 검사로 바꾼다.
    #   선분 위에서 적 판정 박스 중심에 가장 가까운 점 Q가 박스(+ 반폭) 안이면 적중, Q를 적중 불꽃 위치로 기록.
    ALC_BW = 6
    seg = xcave2('alc_beam_overlap', [     # a0 = 탄, a1 = 적, a2/a3 = 적중 x/y 기록 위치
        'lbu t0, 1(a0)',
        'li t1, 15',
        'beq t0, t1, sg',
        'nop',
        'j 0x8002bdac',
        'nop',
        'sg:',
        'lb t0, 0x61(a1)',
        'lw t1, 0x50(a0)',
        'bnez t0, s0r',
        'lw t2, 0x54(a1)',
        'beqz t1, s0r',
        'nop',
        'beqz t2, s0r',
        'nop',
        'lb t3, 0(t2)',              # 적 박스: x, y = 왼쪽 위 오프셋, 폭, 높이 (좌우 반전 시 x = -x - 폭)
        'lbu t4, 2(t2)',
        'lbu t0, 0x15(a1)',
        'lh t5, 0xa(a1)',
        'andi t0, t0, 0x40',
        'beqz t0, sn',
        'srl t6, t4, 1',
        'subu t3, zero, t3',
        'subu t3, t3, t4',
        'sn:',
        'addu t3, t3, t5',
        'addu t3, t3, t6',           # 중심 x
        'lb t5, 1(t2)',
        'lbu t7, 3(t2)',
        'lh t0, 0xe(a1)',
        'srl t8, t7, 1',
        'addu t5, t5, t0',
        'addu t5, t5, t8',           # 중심 y
        f'addiu t6, t6, {ALC_BW}',
        f'addiu t8, t8, {ALC_BW}',
        'lw t0, 0x20(a0)',           # 방향 단위 벡터 (16.16, y 아래 +)
        'lw t1, 0x24(a0)',
        'lh t2, 0xa(a0)',            # 끝
        'lh t4, 0xe(a0)',
        'li t7, 104',
        'mult t0, t7',
        'mflo t9',
        'sra t9, t9, 16',
        'subu t2, t2, t9',           # 총구 x
        'mult t1, t7',
        'mflo t9',
        'sra t9, t9, 16',
        'subu t4, t4, t9',           # 총구 y
        'subu t9, t3, t2',
        'mult t9, t0',
        'mflo t9',
        'subu t7, t5, t4',
        'nop',
        'mult t7, t1',
        'mflo t7',
        'addu t9, t9, t7',
        'sra t9, t9, 16',            # 투영 길이 (px)
        'bgez t9, c1',
        'nop',
        'move t9, zero',
        'c1:',
        'slti t7, t9, 105',
        'bnez t7, c2',
        'nop',
        'li t9, 104',
        'c2:',
        'mult t9, t0',
        'mflo t7',
        'sra t7, t7, 16',
        'addu t2, t2, t7',           # Q x
        'mult t9, t1',
        'mflo t7',
        'sra t7, t7, 16',
        'addu t4, t4, t7',           # Q y
        'subu t7, t2, t3',
        'bgez t7, d1',
        'nop',
        'subu t7, zero, t7',
        'd1:',
        'slt t7, t6, t7',
        'bnez t7, s0r',
        'subu t7, t4, t5',
        'bgez t7, d2',
        'nop',
        'subu t7, zero, t7',
        'd2:',
        'slt t7, t8, t7',
        'bnez t7, s0r',
        'nop',
        'sh t2, 0(a2)',
        'sh t4, 0(a3)',
        'jr ra',
        'li v0, 1',
        's0r:',
        'jr ra',
        'move v0, zero',
    ])
    assert orig(0x8002DE1C, 4) == asm(0x8002DE1C, ['jal 0x8002bdac'])
    out.append(('alc_beam_overlap_hook', 0x8002DE1C, orig(0x8002DE1C, 4), asm(0x8002DE1C, [f'jal {seg:#x}'])))
    assert orig(0x80096C18, 8) == asm(0x80096C18, ['lbu v1, 0x8c(a0)', 'nop'])
    out.append(('alc_auto_aim_hook', 0x80096C18, orig(0x80096C18, 8), asm(0x80096C18, [f'j {alc_aim:#x}', 'nop'])))
    # ---------------- v1.3 에이밍 레이저(일반) 록온 중 무기 전환 허용
    #   원작 무기 전환(0x80036FA4)은 특수탄 수(+0x99)가 0이 아니면 막는다. 일반 에이밍 레이저는 록온하면 표식 탄
    #   (ID 6, 변형 0~2)을 만들어 +0x99에 센다 → 발사 전에도 전환 불가. 변경: 살아 있는 특수탄이 전부 '아직 발사 안 한'
    #   록온 표식(ID 6, 변형 < 3, 상태 +4 < 2)이면 전환 허용. 전환되면 표식은 원작 처리(무기 != 6 -> 상태 3)로 스스로 지워지며 +0x99도 줄인다.
    wsw = xcave2('al_lock_weapon_switch', [   # s0 = 플레이어 -> v0 != 0 이면 전환 막음
        'lb v0, 0x99(s0)',
        'nop',
        'beqz v0, wout',
        'move t1, zero',
        'lui t2, 0x8014',
        'addiu t2, t2, 0x7d8',       # 플레이어 탄 배열 16 x 0x9C
        'addiu t3, t2, 0x9c0',
        'wloop:',
        'lb t4, 0(t2)',
        'lbu t5, 1(t2)',
        'beqz t4, wnext',
        'li t6, 6',
        'bne t5, t6, wnext',
        'lbu t5, 2(t2)',
        'lbu t4, 4(t2)',
        'sltiu t6, t5, 3',
        'beqz t6, wnext',
        'sltiu t6, t4, 2',
        'beqz t6, wnext',
        'nop',
        'addiu t1, t1, 1',
        'wnext:',
        'addiu t2, t2, 0x9c',
        'bne t2, t3, wloop',
        'nop',
        'xor v0, v0, t1',            # 전부 미발사 표식이면 0
        'wout:',
        'jr ra',
        'nop',
    ])
    assert orig(0x80036FD4, 16) == asm(0x80036FD4, ['lb v0, 0x99(s0)', 'nop', 'bnez v0, 0x80037144', 'nop'])
    out.append(('al_lock_weapon_switch_hook', 0x80036FD4, orig(0x80036FD4, 16),
                asm(0x80036FD4, [f'jal {wsw:#x}', 'nop', 'bnez v0, 0x80037144', 'nop'])))
    # ---------------- v1.3 스톡샷 파츠 오토차지 (엑스 + 암 파츠 스톡(+0xB8 == 1) + 버스터(+0x93 == 0)일 때만)
    #   1) 차지 진행(0x80038250): 원래 발사 버튼(+0x7C & 0x10)을 누르는 동안만 → 오토차지 중엔 항상 누른 것으로.
    #   2) 발사 판정(0x800381AC): 새로 누름(+0x80 & 0x10/0x20)은 그대로, '버튼 뗌' 발사 두 경로는 오토차지 중 끈다
    #      (안 끄면 차지가 쌓이자마자 저절로 발사). → 누르는 순간 쌓인 차지(스톡)로 발사, 발사 후 다시 자동 차지.
    ac_hold = xcave('stock_autocharge_hold', [   # s0 = 플레이어 -> v0 = 입력(+0x7C), 오토차지면 0x10 추가
        'lhu v0, 0x7c(s0)',
        'lb t0, 2(s0)',
        'lbu t1, 0xb8(s0)',
        'bnez t0, ao',
        'lb t0, 0x93(s0)',
        'addiu t1, t1, -1',
        'or t0, t0, t1',
        'bnez t0, ao',
        'nop',
        'ori v0, v0, 0x10',
        'ao:',
        'jr ra',
        'nop',
    ])
    assert orig(0x80038260, 4) == asm(0x80038260, ['lhu v0, 0x7c(s0)'])
    out.append(('stock_autocharge_hold_hook', 0x80038260, orig(0x80038260, 8),
                asm(0x80038260, [f'jal {ac_hold:#x}', 'nop'])))
    ac_trig = xcave2('stock_autocharge_trigger', [   # 0x800381CC에서 점프 (a0 = 플레이어, 새로 누름 검사 뒤)
        'lb t0, 2(a0)',
        'lbu t1, 0xb8(a0)',
        'bnez t0, xn',
        'lb t0, 0x93(a0)',
        'addiu t1, t1, -1',
        'or t0, t0, t1',
        'bnez t0, xn',
        'nop',
        'jr ra',                     # 오토차지: 뗌 발사 없음
        'move v0, zero',
        'xn:',
        'lui v1, 0x10',              # 원래 명령 2개
        'j 0x800381d4',
        'lw a1, 0x7c(a0)',
    ])
    assert orig(0x800381CC, 8) == asm(0x800381CC, ['lui v1, 0x10', 'lw a1, 0x7c(a0)'])
    out.append(('stock_autocharge_trigger_hook', 0x800381CC, orig(0x800381CC, 8),
                asm(0x800381CC, [f'j {ac_trig:#x}', 'nop'])))
    for nm, a, old_fn, fn in (('rising_fire_aim_hook', 0x800953E0, 0x800954A8, rf_aim),
                              ('double_cyclone_aim_hook', 0x80097058, 0x80097354, dc_aim)):
        assert orig(a, 4) == asm(a, [f'jal {old_fn:#x}'])
        out.append((nm, a, orig(a, 4), asm(a, [f'jal {fn:#x}'])))
    br_gate = xcave('boss_rage_gate', [   # a0 = 적, a1 = 탄, a2 = 적중 반환값 -> v0
        'addiu sp, sp, -0x20',
        'sw ra, 0x18(sp)',
        'sw s0, 0x14(sp)',
        'sw s1, 0x10(sp)',
        'sw a2, 0x1c(sp)',
        'move s0, a0',
        'move s1, a1',
        'blez a2, gout',
        'move v0, a2',
        f'lui t2, {FRAME >> 16:#x}',
        f'lw t2, {FRAME & 0xFFFF:#x}(t2)',
        f'lui t1, {hl(BR_END)[0]:#x}',
        f'lw t1, {hl(BR_END)[1]:#x}(t1)',
        'lbu t0, 1(s0)',             # 적 ID
        'subu t7, t1, t2',           # > 0 = 제한 중
        'li t1, 0x17',
        'bne t0, t1, gboss',
        'nop',
        'lw t2, 0x58(s0)',
        f'lui t3, {hl(THREAD_TBL)[0]:#x}',
        f'addiu t3, t3, {hl(THREAD_TBL)[1]:#x}',
        'bne t2, t3, gboss',
        'nop',
        'blez t7, thr',              # 거미줄: 제한 중이면 안 끊김 (0), 아니면 캔슬 시작
        'nop',
        'j gout',
        'move v0, zero',
        'thr:',
        *WIN_START,
        'j gout',
        'lw v0, 0x1c(sp)',
        'gboss:',
        f'lui t3, {hl(BR_WEAK)[0]:#x}',
        f'addiu t3, t3, {hl(BR_WEAK)[1]:#x}',
        'gloop:',
        'lbu t4, 0(t3)',
        'nop',
        'beqz t4, gspd',
        'nop',
        'bne t4, t0, gnext',
        'nop',
        'lbu t5, 1(t3)',
        'lbu t6, 2(t3)',
        'lbu t4, 3(t3)',
        'beq a2, t5, gweak',
        'nop',
        'beq a2, t6, gweak',
        'nop',
        'bne a2, t4, gout',
        'nop',
        'gweak:',
        'blez t7, gout',
        'nop',
        'lui t0, 0x8014',
        f'lbu t0, {PCHAR & 0xFFFF:#x}(t0)',
        'nop',
        'beqz t0, gout',
        'li v0, 1',                  # 엑스: 버스터 피격값
        'j gout',
        'li v0, 28',                 # 제로: 공중 베기 피격값 (모든 보스에서 일반 피격)
        'gnext:',
        'j gloop',
        'addiu t3, t3, 4',
        'gspd:',                     # 웹 스파이더(43) 본체 + 질풍아(29) -> 거미줄 끊기
        'li t1, 43',
        'bne t0, t1, gout',
        'nop',
        'lbu t1, 1(s1)',
        'li t2, 29',
        'bne t1, t2, gout',
        'nop',
        'bgtz t7, gout',
        'nop',
        'lhu t1, 0x88(s0)',
        'lbu t2, 0x95(s0)',
        'nop',
        'or t1, t1, t2',
        'bnez t1, gout',
        'nop',
        'lw a0, 0x80(s0)',           # 거미줄
        'nop',
        'beqz a0, gout',
        'nop',
        'lb t1, 0(a0)',
        'lbu t2, 1(a0)',
        'lb t3, 5(a0)',
        'beqz t1, gout',
        'li t4, 0x17',
        'bne t2, t4, gout',
        'nop',
        'bnez t3, gout',
        'li t1, 1',
        'sb t1, 5(a0)',              # 거미줄 끊김 (원작 0x8009DF00과 같음)
        'li t2, 0x1e',
        'sb t2, 0x61(a0)',
        'sb t1, 5(s0)',              # 스파이더 낙하
        'sb zero, 6(s0)',
        *WIN_START,
        f'jal {SETANIM:#x}',
        'li a1, 0x14',
        'lw v0, 0x1c(sp)',
        'gout:',
        'lw ra, 0x18(sp)',
        'lw s0, 0x14(sp)',
        'lw s1, 0x10(sp)',
        'jr ra',
        'addiu sp, sp, 0x20',
    ])
    br_common = xcave('boss_rage_speed', [    # a0 = 보스, t9 = 원래 처리, t8 = SPEED 번호
        'addiu sp, sp, -0x28',
        'sw ra, 0x20(sp)',
        'sw s0, 0x1c(sp)',
        'sw s1, 0x18(sp)',
        'sw s2, 0x14(sp)',
        'sw s3, 0x10(sp)',
        'move s0, a0',
        'move s1, t9',
        f'lui t0, {hl(BR_PAR)[0]:#x}',
        f'addiu t0, t0, {hl(BR_PAR)[1]:#x}',
        'sll t8, t8, 2',
        'addu s2, t0, t8',
        'lbu t0, 4(s0)',
        'lbu t1, 5(s0)',
        'sll t0, t0, 8',
        'or s3, t0, t1',             # 갱신 전 상태
        'jalr s1',
        'move a0, s0',
        'lb t0, 0(s0)',
        'nop',
        'beqz t0, sout',
        'nop',
        'lbu t0, 4(s0)',
        'lbu t2, 0(s2)',
        'lbu t1, 5(s0)',
        'bne t0, t2, nev',
        'lbu t3, 1(s2)',
        'li t4, 0xff',
        'beq t3, t4, any',
        'srl t5, s3, 8',
        'bne t1, t3, nev',
        'andi t6, s3, 0xff',
        'beq t6, t1, nev',           # 이미 약점 상태였음
        'nop',
        'any:',
        'li t4, 1',
        'bne t5, t4, nev',           # 갱신 전이 전투 상태(+4 = 1)일 때만
        'nop',
        *WIN_START,
        'nev:',
        f'lui t0, {FRAME >> 16:#x}',
        f'lw t0, {FRAME & 0xFFFF:#x}(t0)',
        f'lui t1, {hl(BR_END)[0]:#x}',
        f'lw t1, {hl(BR_END)[1]:#x}(t1)',
        f'li t2, {RAGE_DIV}',
        'subu t1, t1, t0',
        'blez t1, sout',
        'nop',
        'divu t0, t2',
        'mfhi t3',
        'nop',
        'nop',
        'bnez t3, sout',
        'lbu t0, 4(s0)',
        'li t1, 2',
        'beqz t0, sout',             # 등장·퇴장 상태는 그대로
        'nop',
        'beq t0, t1, sout',
        'lbu t0, 2(s2)',
        'nop',
        'addu t0, s0, t0',
        'lbu s3, 0(t0)',             # 피격 무적 카운트 (갱신 전)
        'jalr s1',
        'move a0, s0',
        'lb t0, 0(s0)',
        'nop',
        'beqz t0, sout',
        'lbu t0, 2(s2)',
        'nop',
        'addu t0, s0, t0',
        'lbu t1, 0(t0)',
        'beqz s3, sout',
        'addiu t2, s3, -1',
        'bne t1, t2, sout',
        'nop',
        'sb s3, 0(t0)',              # 추가 갱신으로 줄어든 무적 1프레임 복원
        'sout:',
        'lw ra, 0x20(sp)',
        'lw s0, 0x1c(sp)',
        'lw s1, 0x18(sp)',
        'lw s2, 0x14(sp)',
        'lw s3, 0x10(sp)',
        'jr ra',
        'addiu sp, sp, 0x28',
    ])
    # 거미줄 대미지 표(트윈 슬래셔 8·17만 판정 0/0, 나머지 통과): 질풍아(29)도 판정 -> 원작 거미줄 처리가 끊는다
    assert orig(THREAD_TBL + 2 * 8, 2) == b'\x00\x00' and orig(THREAD_TBL + 2 * 17, 2) == b'\x00\x00'
    out.append(('spider_web_shippuuga', THREAD_TBL + 2 * Z_SHIPPUUGA, orig(THREAD_TBL + 2 * Z_SHIPPUUGA, 2), b'\x00\x00'))
    for k, (eid, fn, _, _, _) in enumerate(SPEED):
        slot = 0x800F2608 + 4 * (eid + 1)   # 적 ID n의 처리 = 표[n + 1]
        stub = xcave(f'boss_rage_stub{eid}', [f'lui t9, {hl(fn)[0]:#x}', f'addiu t9, t9, {hl(fn)[1]:#x}',
                                              f'j {br_common:#x}', f'li t8, {k}'])
        ptr_patch(f'boss_rage_ptr{eid}', slot, fn, stub)
    rk_hit = xcave('rakuhouha_residue_hit', [
        'addiu sp, sp, -0x28',
        'sw ra, 0x20(sp)',
        'sw s0, 0x1c(sp)',
        'sw s1, 0x18(sp)',
        'sw s2, 0x14(sp)',
        'sw s3, 0x10(sp)',
        'move s0, a0',               # 적
        'move s1, a1',               # 탄
        'move s2, zero',             # 생존 시 바꿀 반환값 (0 = 그대로)
        'move s3, zero',             # 원래 대미지 표 포인터 (0 = 안 바꿈)
        'lbu t0, 1(s0)',             # 적 ID
        'lbu t2, 1(s1)',             # 탄 ID
        f'li t1, {SB_ID}',
        'beq t0, t1, sb',
        'nop',
        f'li t1, {PK_ID}',
        'beq t0, t1, pk',
        'nop',
        f'li t1, {MG_ID}',
        'bne t0, t1, call',
        'li t1, 26',
        'bne t2, t1, call',          # 마그마: 지상 3타만
        'lui t3, 0x8014',
        'lbu t3, 0x1a61(t3)',        # 플레이어 +0xB9 기술 비트
        'nop',
        'andi t3, t3, 0x40',         # 천공패
        'beqz t3, call',
        f'lui t1, {hl(MG_TABLE)[0]:#x}',
        f'addiu t1, t1, {hl(MG_TABLE)[1]:#x}',
        f'lui t4, {hl(SB_WEAK4)[0]:#x}',
        f'addiu t4, t4, {hl(SB_WEAK4)[1]:#x}',
        'j swchk',
        'li s2, 17',
        'pk:',
        'li t1, 34',
        'beq t2, t1, call',
        'li s2, 36',                 # 공원참 -> 원래 용염인 약점 모션
        'li t1, 35',
        'bne t2, t1, call',
        'move s2, zero',
        'j call',
        'li s2, 35',                 # 용염인 -> 모션 없음 (공원참 반환값)
        'sb:',
        f'li t1, {SB_SHOT}',
        'beq t2, t1, call',
        'li s2, 15',                 # 충돌 탄 (대미지는 표의 5)
        'move s2, zero',
        'addiu t3, t2, -27',
        'sltiu t3, t3, 2',
        'bnez t3, sbsl',
        'li t1, 34',
        'bne t2, t1, call',
        'nop',
        'sbsl:',
        'lui t0, 0x8014',
        'lbu t0, 0x1a2e(t0)',        # 플레이어 +0x86 (공중 행동 기록, 3 = 공중 대시)
        'li t1, 3',
        'bne t0, t1, call',
        'nop',
        'li s2, 15',
        f'lui t1, {hl(SB_TABLE)[0]:#x}',
        f'addiu t1, t1, {hl(SB_TABLE)[1]:#x}',
        f'lui t4, {hl(SB_WEAK5)[0]:#x}',
        f'addiu t4, t4, {hl(SB_WEAK5)[1]:#x}',
        'swchk:',                    # t1 = 평소 대미지 표, t4 = 대미지 칸
        'lw t0, 0x58(s0)',
        'nop',
        'bne t0, t1, nosw',          # 피격 직후 무적 표면 아무것도 바꾸지 않음
        'sll t3, t2, 1',
        'subu t4, t4, t3',
        'sw t4, 0x58(s0)',           # 이 탄 ID 칸 = 대미지 칸
        'j call',
        'move s3, t0',
        'nosw:',
        'move s2, zero',
        'call:',
        'move a0, s0',
        f'jal {lw_wrap:#x}',
        'move a1, s1',
        'beqz s3, norest',
        'nop',
        'sw s3, 0x58(s0)',
        'norest:',
        'lbu t2, 1(s1)',             # 탄 ID
        'sll t0, v0, 24',
        'sra t0, t0, 24',
        'beqz s2, gate',
        'addiu t1, t2, 1',
        'bne t0, t1, gate',
        'nop',
        'move v0, s2',               # 생존 반환값 교체 -> 원작 보스 코드의 약점 모션 선택
        'gate:',                     # 약점 캔슬 제한 (5초) / 웹 스파이더 거미줄
        'sw t0, 0x24(sp)',
        'move a0, s0',
        'move a1, s1',
        f'jal {br_gate:#x}',
        'move a2, v0',
        'lw t0, 0x24(sp)',
        'lbu t2, 1(s1)',
        'beqz s2, rk',
        'nop',
        'nosurv:',
        f'li t1, {SB_SHOT}',
        'bne t2, t1, out',           # 제로 무적은 충돌 탄만
        f'li t1, {SB_SHOT + 1}',
        'beq t0, t1, inv',           # 원래 반환값 기준 (캔슬 제한으로 바뀌어도 무적)
        'li t1, -1',
        'bne t0, t1, out',
        'nop',
        'inv:',
        'lui t3, 0x8014',
        'lb t4, 0x1a09(t3)',         # 플레이어 +0x61 무적 프레임
        'nop',
        'slti t5, t4, 30',
        'beqz t5, out',
        'li t4, 30',
        'j out',
        'sb t4, 0x1a09(t3)',
        'rk:',
        f'addiu t2, t2, -{Z_RAKUHOUHA}',
        'bnez t2, out',              # 낙봉파 탄만
        f'li t1, {Z_RAKUHOUHA + 1}',
        'beq t0, t1, rsv',           # 대미지 후 생존
        'li t1, -1',
        'bne t0, t1, out',           # v1.3 피드백: 처치(-1)여도 생성
        'nop',
        'rsv:',
        'lui t0, 0x8014',
        'addiu t0, t0, 0x7d8',
        'subu t0, s1, t0',
        f'lui t1, {HHI:#x}',
        f'addiu t1, t1, {HLO:#x}',
        'addu t1, t1, t0',
        'li t2, 1',
        'sb t2, 16(t1)',
        'lw t2, 8(s0)',              # 생성 위치 = 적 위치 (판정 박스 중심 근처)
        'lw t3, 0xc(s0)',
        'sw t2, 20(t1)',
        'sw t3, 24(t1)',
        'out:',
        'lw ra, 0x20(sp)',
        'lw s0, 0x1c(sp)',
        'lw s1, 0x18(sp)',
        'lw s2, 0x14(sp)',
        'lw s3, 0x10(sp)',
        'jr ra',
        'addiu sp, sp, 0x28',
    ])
    # 공중 대시 상태(0x0D, 상태표 0x800F8ACC) 래퍼: 원래 처리 후 아직 제로가 공중 대시면 충돌 탄(ID 37)을 보장
    SB_DASH_FN = 0x800324BC
    sb_dash = xcave('sbeast_dash_state', [
        'addiu sp, sp, -0x18',
        'sw ra, 0x10(sp)',
        'sw s0, 0x14(sp)',
        'move s0, a0',
        f'jal {SB_DASH_FN:#x}',
        'nop',
        'lbu t0, 5(s0)',
        'lbu t1, 2(s0)',             # 캐릭터 (엑스 공중 대시 제외)
        'addiu t0, t0, -0x0d',
        'bnez t0, dout',
        'li t2, 1',
        'bne t1, t2, dout',
        f'lui t2, {hl(SB_PTR)[0]:#x}',
        f'lw v0, {hl(SB_PTR)[1]:#x}(t2)',
        'nop',
        'beqz v0, spawn',
        'nop',
        'lb t0, 0(v0)',
        'lbu t1, 1(v0)',
        'beqz t0, spawn',
        f'li t3, {SB_SHOT}',
        'beq t1, t3, dout',          # 이미 있음
        'nop',
        'spawn:',
        'jal 0x8002ac60',            # 탄 슬롯 할당
        'nop',
        'beqz v0, dout',
        'li t0, 1',
        'sb t0, 0(v0)',
        f'li t1, {SB_SHOT}',
        'sb t1, 1(v0)',
        'sb zero, 2(v0)',
        'sb zero, 3(v0)',            # 그리지 않음
        'sb t0, 4(v0)',
        'sb zero, 5(v0)',
        'sb zero, 0x15(v0)',
        'lw t0, 8(s0)',
        'lw t1, 0xc(s0)',
        'sw t0, 8(v0)',
        'sw t1, 0xc(v0)',
        f'lui t0, {hl(SB_BOX)[0]:#x}',
        f'addiu t0, t0, {hl(SB_BOX)[1]:#x}',
        'sw t0, 0x50(v0)',
        f'li t0, {SB_SHOT}',
        'sb t0, 0x64(v0)',           # 고유 히트 그룹: 닿아 있는 동안 한 번만 판정
        f'lui t2, {hl(SB_PTR)[0]:#x}',
        f'sw v0, {hl(SB_PTR)[1]:#x}(t2)',
        'dout:',
        'lw ra, 0x10(sp)',
        'lw s0, 0x14(sp)',
        'jr ra',
        'addiu sp, sp, 0x18',
    ])
    ptr_patch('sbeast_dash_state_ptr', 0x800F8ACC + 0x0D * 4, SB_DASH_FN, sb_dash)
    # 충돌 탄(ID 37) 업데이트: 제로가 공중 대시가 아니면 삭제, 맞으면 제로 위치 추종
    sb_shot = xcave('sbeast_shot_update', [
        'addiu sp, sp, -0x18',
        'sw ra, 0x10(sp)',
        'lui t0, 0x8014',
        'lbu t1, 0x19ad(t0)',        # 플레이어 +5 상태
        'li t2, 0x0d',
        'bne t1, t2, sdel',
        'nop',
        'lw t1, 0x19b0(t0)',         # 플레이어 위치
        'lw t2, 0x19b4(t0)',
        'sw t1, 8(a0)',
        'j sout',
        'sw t2, 0xc(a0)',
        'sdel:',
        'jal 0x8002b190',            # 삭제
        'nop',
        'sout:',
        'lw ra, 0x10(sp)',
        'nop',
        'jr ra',
        'addiu sp, sp, 0x18',
    ])
    ptr_patch('sbeast_shot_update_ptr', 0x800F2740 + SB_SHOT * 4, 0x80092304, sb_shot)
    n_, a_, o_, _ = out[hook_i]
    out[hook_i] = (n_, a_, o_, asm(a_, [f'jal {rk_hit:#x}']))

    # ---------------- v1.3 약점 피격 후 고정 패턴 제거 (난이도 상향: 패턴 캔슬은 유지, 복귀만 평소 패턴 선택으로)
    #   원작은 약점 모션이 끝나면 보스마다 정해진 패턴으로 직행 -> 약점을 맞힐 때마다 같은 패턴 반복.
    #   피콕·아울은 원래 평소 패턴 종료와 같은 경로(허브)로 복귀, 스파이더는 약점 모션 없음 -> 그대로.
    def op(name, a, old_line, new_line):
        o_, n_ = asm(a, [old_line]), asm(a, [new_line])
        assert orig(a, 4) == o_, f'{name} 원본 불일치 {a:#x}'
        out.append((name, a, o_, n_))
    # 슬래시 비스트(서브 10 약점 모션 끝, 0x8006E660): 벽 왕복 돌진(서브 6, +0x86 = 1 약점 모션 봉인) 대신
    #   패턴 선택(서브 3: 패턴 순서표 +0x90 + 랜덤)으로. 봉인 플래그는 끈다.
    op('sbeast_weak_exit', 0x8006E6A8, 'addiu v0, zero, 6', 'addiu v0, zero, 3')
    op('sbeast_weak_exit_seal', 0x8006E6B8, 'sb v0, 0x86(s0)', 'sb zero, 0x86(s0)')
    # 마그마 드라군(서브 13 끝, 0x8007FCD4): 벽 끝 이동(서브 9 -> 5) 대신 패턴 선택(서브 3: HP 구간별 랜덤)으로.
    op('magma_weak_exit', 0x8007FD00, 'addiu v0, zero, 9', 'addiu v0, zero, 3')
    # test31: 스톰 아울 약점 반응(상태 0xB, 에이밍 레이저 반환값 7·16) 경직 시간 2배.
    #   서브 1 착지(피격 자세 애니 9) -> 30f 대기(서브 2) -> 애니 3 30f(서브 3) -> 10f(서브 4) -> 95f(서브 5) -> 이륙.
    #   '피격 시 약간 경직' = 착지 직후 피격 자세 대기(서브 2, 30f)만 2배로 (뒤쪽 대기값은 원본 그대로).
    op('owl_weak_stun', 0x80077BAC, 'addiu v1, zero, 0x1e', 'addiu v1, zero, 0x3c')
    # 프로스트 월러스(서브 10 끝): 패턴 순서표(+0x88)를 고정 순서 [4, 11] / [9, 11]로 덮어쓰던 것을
    #   그 순서표의 끝(0xFF)으로 -> 패턴 선택(서브 3)이 바로 새 랜덤 순서표(0x80074308)를 고른다.
    WAL_SEQ = 0x80100FB4
    assert orig(WAL_SEQ, 8) == bytes([4, 0x0B, 0xFF, 0, 9, 0x0B, 0xFF, 0])
    for nm, a, seq in (('walrus_weak_seq_hi', 0x80074170, WAL_SEQ), ('walrus_weak_seq_lo', 0x80074180, WAL_SEQ + 4)):
        o_ = asm(a, [f'lui v0, {hl(seq)[0]:#x}', f'addiu v0, v0, {hl(seq)[1]:#x}'])   # lui 쌍째 (판별 재배치용)
        assert orig(a, 8) == o_, nm
        out.append((nm, a, o_, asm(a, [f'lui v0, {hl(seq + 2)[0]:#x}', f'addiu v0, v0, {hl(seq + 2)[1]:#x}'])))
    # 젯 스팅레이(얼림 상태 끝, 0x80071CBC): 하던 패턴 순서표(+0x84)의 다음 항목(대개 가오리 발사)을 잇던 것을
    #   순서표 포인터 0으로 -> 허브(서브 2)가 새 랜덤 순서표(0x8007043C)를 고른다. (+7은 얼림 1단계에서 이미 0)
    op('stingray_thaw_seq', 0x80071CEC, 'sb zero, 7(a0)', 'sw zero, 0x84(a0)')
    # 스플릿 머쉬룸(서브 2 감전 모션 끝, 0x8007981C): 항상 반대쪽 벽 점프(서브 7) -> 소울 바디였던 것을
    #   50%는 그대로, 50%는 평소 패턴 선택(0x8007B718: HP 25 이상 서브 5, 미만 서브 6)으로.
    mush = xcave('mushroom_weak_exit', [
        'addiu sp, sp, -0x18',
        'sw ra, 0x10(sp)',
        'jal 0x8002b790',            # 랜덤
        'nop',
        'andi v0, v0, 1',
        'beqz v0, wall',
        'nop',
        'jal 0x8007b718',            # 평소 패턴 선택 (애니·서브 설정 포함)
        'move a0, s0',
        'j mout',
        'nop',
        'wall:',
        'li v0, 7',
        'sb v0, 5(s0)',
        'sb zero, 6(s0)',
        'mout:',
        'lw ra, 0x10(sp)',
        'nop',
        'jr ra',
        'addiu sp, sp, 0x18',
    ])
    out.append(('mushroom_weak_exit_hook', 0x80079824, orig(0x80079824, 12),
                asm(0x80079824, [f'jal {mush:#x}', 'nop', 'nop'])))
    #   제로 잔존 구체(ID 23) 업데이트: 수명·재타격(히트 그룹 증가)은 원래 잔존 플라즈마(0x80092C58)와 같고,
    #   끝나면 원래 정리 상태(0x800927E0)처럼 활성 탄 수를 줄이고 삭제.
    #   작은 구체(원작 0x800A666C 이식): 이펙트 슬롯(0x8002AEA4)에 이펙트 ID 49 서브 4를 만들고,
    #   위치 = 구체 중심 + 가로·세로 각각 무작위(0x8002B790) ±(0 또는 16). 동작(20프레임 제자리 깜빡임 후 정리)은 원작 처리 그대로.
    orb_spark = xcave('rakuhouha_orb_spark', [
        'addiu sp, sp, -0x20',
        'sw ra, 0x1c(sp)',
        'sw s0, 0x18(sp)',
        'sw s1, 0x14(sp)',
        'sw s2, 0x10(sp)',
        'move s0, a0',
        'jal 0x8002aea4',            # 이펙트 슬롯 할당
        'nop',
        'beqz v0, send',
        'move s1, v0',
        'li t0, 0x01',               # 재배치 끔 (원작 0x41)
        'sb t0, 0(s1)',
        'li t0, 49',
        'sb t0, 1(s1)',
        'li t0, 4',
        'sb t0, 2(s1)',
        'sb zero, 4(s1)',            # 상태 0 = 초기화 (수명 20, 애니 30)
        'sb zero, 0x15(s1)',
        'lbu t0, 0x14(s0)',
        'lbu t1, 0x16(s0)',
        'sb t0, 0x14(s1)',
        'sb t1, 0x16(s1)',
        'lw t0, 8(s0)',
        'lw t1, 0xc(s0)',
        'sw t0, 8(s1)',
        'sw t1, 0xc(s1)',
        'lw t0, 0x3c(s0)',
        'lhu t1, 0x40(s0)',
        'sw t0, 0x3c(s1)',
        'sh t1, 0x40(s1)',
        'lhu t0, 0x42(s0)',
        f'lui t1, {hl(ORB_SMALL_ANIM)[0]:#x}',
        f'addiu t1, t1, {hl(ORB_SMALL_ANIM)[1]:#x}',
        'sh t0, 0x42(s1)',
        'sw t1, 0x30(s1)',
        'sw s0, 0x50(s1)',
    ] + [x for k, (o_, nm) in enumerate(((0xa, 'x'), (0xe, 'y'))) for x in (
        'jal 0x8002b790',            # 난수
        'nop',
        'andi s2, v0, 0x10',
        'jal 0x8002b790',
        'nop',
        'andi v0, v0, 1',
        f'lhu t0, {o_:#x}(s1)',
        f'beqz v0, {nm}m',
        'nop',
        f'j {nm}s',
        'addu t0, t0, s2',
        f'{nm}m:',
        'subu t0, t0, s2',
        f'{nm}s:',
        f'sh t0, {o_:#x}(s1)')] + [
        'send:',
        'lw ra, 0x1c(sp)',
        'lw s0, 0x18(sp)',
        'lw s1, 0x14(sp)',
        'lw s2, 0x10(sp)',
        'jr ra',
        'addiu sp, sp, 0x20',
    ])
    orb_upd = xcave('rakuhouha_orb_update', [
        'addiu sp, sp, -0x18',
        'sw ra, 0x10(sp)',
        'sw s0, 0x14(sp)',
        'move s0, a0',
        'jal 0x80015dfc',            # 애니 진행
        'nop',
        'lbu v0, 5(s0)',
        'nop',
        'bnez v0, fade',
        'nop',
        'lbu v0, 0x8c(s0)',
        'nop',
        'bnez v0, alive',
        'addiu v0, v0, -1',
        'move a0, s0',               # 수명 끝: 소멸 애니 1, 판정 끔
        'jal 0x80015d94',
        'li a1, 1',
        'sw zero, 0x50(s0)',
        'li v0, 1',
        'j vis',
        'sb v0, 5(s0)',
        'fade:',
        'lb v0, 0x46(s0)',           # 소멸 애니 끝(마지막 프레임 진행값 0)이면 정리
        'nop',
        'bnez v0, vis',
        'nop',
        'lui at, 0x8014',
        'lbu t0, 0x1a40(at)',
        'nop',
        'addiu t0, t0, -1',
        'sb t0, 0x1a40(at)',
        'jal 0x8002b190',            # 삭제
        'move a0, s0',
        'j oend',
        'nop',
        'alive:',
        'sb v0, 0x8c(s0)',
        'sltiu t0, v0, 30',          # 원작처럼 처음 60프레임 동안 4프레임마다 작은 구체 (15개)
        'bnez t0, nospark',
        'andi t0, v0, 3',
        'bnez t0, nospark',
        'nop',
        f'jal {orb_spark:#x}',
        'move a0, s0',
        'nospark:',
        'lbu v1, 0x8d(s0)',
        'nop',
        'bnez v1, otick',
        'addiu v1, v1, -1',
        'lbu t0, 0x64(s0)',          # 재타격: 히트 그룹 변경
        'nop',
        'addiu t0, t0, 1',
        'sb t0, 0x64(s0)',
        f'li v1, {ORB_TICK - 1}',
        'otick:',
        'sb v1, 0x8d(s0)',
        'vis:',
        'move a0, s0',
        'li a1, 0x2a',
        'jal 0x8002b36c',            # 화면 안이면 그리기 플래그(+3)
        'li a2, 0x22',
        'oend:',
        'lw ra, 0x10(sp)',
        'lw s0, 0x14(sp)',
        'jr ra',
        'addiu sp, sp, 0x18',
    ])
    ptr_patch('rakuhouha_orb_update_ptr', 0x800F2740 + RK_ORB * 4, 0x80092304, orb_upd)

    # ---------------- 부팅 로더 (v1.3: 확장 영역 맨 앞으로 이동, 확장 코드 복사 추가)
    #   실행 파일 진입점(헤더 pc0)을 로더로 바꾼다. 로더는 보관 영역이 지워지기 전에 실행되어
    #   보관 영역 0·1·2 -> RUN, 확장 코드 -> XRUN 복사, FlushCache(BIOS A0:44), 원래 진입점으로 점프.
    end = pc[0]
    xsegs = [(XCODE, XRUN, xpc[0] - XRUN)] + ([(XCODE2, XRUN2, x2pc[0] - XRUN2)] if x2pc[0] > XRUN2 else [])
    loader = make_loader(SEGS + xsegs, end, XSRC, EXE_ENTRY, XLOADER_N)
    out.append(('boot_loader', XSRC, bytes(len(loader)), loader))
    # 헤더 pc0 (파일 오프셋 0x10) = 주소 EXE_BASE - EXE_HDR + 0x10 로 표현
    out.append(('boot_entry', EXE_BASE - EXE_HDR + 0x10, w32(EXE_ENTRY), w32(XSRC)))
    return out


def make_loader(segs, end, loader_at, entry, limit=LOADER_SIZE):
    """보관 영역 -> RUN 복사, FlushCache, 원래 진입점으로 점프하는 부팅 로더 (판별 이식에서도 사용).
    end는 RUN 구간(0x8000E000 이상)에만 적용, 확장 영역(XRUN) 구간은 seg_n 전체를 복사."""
    from asm import asm

    def hilo(v):
        return (v + 0x8000) >> 16 & 0xFFFF, ((v & 0xFFFF) ^ 0x8000) - 0x8000
    lines = []
    for src, dst, seg_n in segs:
        n = min(seg_n, end - dst) if dst >= 0x8000E000 else seg_n
        if n <= 0:
            continue
        sh, sl = hilo(src)
        dh, dl = hilo(dst)
        lab = f'copy{len(lines)}'
        lines += [f'lui t0, {sh:#x}', f'addiu t0, t0, {sl:#x}', f'lui t1, {dh:#x}', f'addiu t1, t1, {dl:#x}',
                  f'li t2, {(n + 3) // 4:#x}', f'{lab}:', 'lw t3, 0(t0)', 'addiu t0, t0, 4', 'addiu t2, t2, -1',
                  'sw t3, 0(t1)', f'bnez t2, {lab}', 'addiu t1, t1, 4']
        if seg_n == CAVE0_N and src == segs[0][0]:
            # 영역 0은 게임이 지우지 않는 정적 데이터 → 복사 직후 원래대로 0으로 되돌림 (t0 = 영역 끝)
            lines += [f'li t2, {(n + 3) // 4:#x}', f'{lab}z:', 'addiu t0, t0, -4', 'addiu t2, t2, -1',
                      f'bnez t2, {lab}z', 'sw zero, 0(t0)']
    lines += ['li t1, 0x44',            # FlushCache
              'jal 0x800000a0', 'nop', f'j {entry:#x}', 'nop']
    loader = asm(loader_at, lines)
    assert len(loader) <= limit
    return loader


def all_patches(exe):
    out = [(name, a, o, n) for name, a, o, n in CODE_PATCHES]
    out += asm_patches(exe)
    out += [('damage_tables', a, o, n) for a, o, n in damage_table_patches(exe)]
    return out
