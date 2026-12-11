록맨 X4 밸런스 패치 v1.01 (xdelta) — Rockman X4 Lite 2.0

판별 패치 파일 (각자 해당 판의 원본 BIN에만 적용된다)

[한글판] 록맨 X4 한글 정식 발매판 (SLPS-00902) BIN (원판, 이전 밸런스 패치 미적용)
  원본 BIN  MD5 8b2b7fc38fd33e8f4b6d5626fc73f0af  (616,160,496 바이트, MODE2/2352 단일 트랙)
  Rockman X4 Balance v1.01.xdelta   최신판 (v1.0 + 슬래시 비스트 비연각 충돌 대미지 2, 스톰 아울 약점 피격 경직 2배·차지 에이밍 레이저 틱 2)
                                   적용 결과 MD5 51e78085699719c07e9a6834c13227a7
  Rockman X4 Balance v1.0.xdelta    이전판
                                   적용 결과 MD5 f35c4fc225769a7e17a80a0908ce5600

[북미판] Mega Man X4 (USA) (SLUS-00561) BIN
  원본 BIN  MD5 1c425b49bb25c45b3964b2d565dd0ec0  (592,217,136 바이트, MODE2/2352 단일 트랙)
  Mega Man X4 Balance v1.01 (USA).xdelta  최신판 (한글판 패치를 북미판 주소로 이식)
                                          적용 결과 MD5 3285468108d7e239b8eb8aa0139e6a73
  Mega Man X4 Balance v1.0 (USA).xdelta   이전판, 적용 결과 MD5 94926dcaa57b7e845c8eae83a3f08fbb

[일본판] Rockman X4 (Japan) (SLPS-00902) BIN
  원본 BIN  MD5 9ed90d2fc98d6d9b41947ea927300586  (593,722,416 바이트, MODE2/2352 단일 트랙)
  Rockman X4 Balance v1.01 (Japan).xdelta 최신판 (실행 파일이 한글판과 같아 그대로 적용)
                                          적용 결과 MD5 75eba9aee8c66d00c839fe0b18107e01
  Rockman X4 Balance v1.0 (Japan).xdelta  이전판, 적용 결과 MD5 c6327aeea15f369027531f3dbdc6a148

적용 방법
  - Delta Patcher 등 xdelta GUI: 원본 BIN + 해당 판 .xdelta 파일 선택 후 적용
  - 명령줄: xdelta3 -d -s "원본.bin" "Rockman X4 Balance v1.01.xdelta" "Rockman X4 (Balance v1.01).bin"
  - 결과 BIN에 맞는 .cue 파일 예:
      FILE "Rockman X4 (Balance v1.01).bin" BINARY
        TRACK 01 MODE2/2352
          INDEX 01 00:00:00

주의
  - 이 패치는 실행 파일 크기가 커져(빈 더미 파일 ZNULL.DAT 일부 사용) 다른 빌드의 세이브 스테이트와 호환되지 않는다.
    메모리 카드 세이브는 그대로 쓸 수 있다.

변경 내용은 CHANGES_ko.md / CHANGES_en.md / CHANGES_ja.md 참고. 원본 BIN이 다르면(다른 덤프·다른 판) 적용되지 않는다.
v1.0과 v1.01은 원판 BIN 기준이며 서로 겹쳐 적용하지 않는다.
프로젝트명: Rockman X4 Rebalance (이미 배포한 v1.0·v1.01 표기는 Lite 2.0 유지). 공개 버전은 1.0(최초 배포), 1.01, 1.02… 순서이며 0.x는 낙봉파 적용 전후의 비공개 개발 빌드다.
개발 중 이전 빌드(예전 내부 번호 v1.0~v1.3 = 공개 0.x)의 xdelta는 dev_archive/ 폴더에 보관했다 (배포 대상 아님).

[북미판 언덥 모드용 — 비공개 시험, v1.02 test33 기준]
  원본 BIN  Mega Man X4 (USA) [Undub v1.13 + Retranslation].bin  MD5 bafc89e8f24339e85b66443d6959a993
  Rockman X4 Rebalance v1.02 (USA Undub).xdelta  (20,883 바이트)
                                   적용 결과 MD5 0883354273222d909f114d3fd0243d4b
  모드 이미지에만 적용된다. 북미 원판용 xdelta와 서로 바꿔 쓸 수 없다.
