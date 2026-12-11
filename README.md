# Rockman X4 Rebalance

록맨 X4의 특수무기, 보스 약점, 제로의 기술 연계 등을 조정하는 밸런스 패치입니다. 한글 정식 발매판, 북미판, 일본판용 패치는 판별로 제공됩니다.

## 배포 패치 적용

본인이 준비한 원본 디스크 BIN의 판과 MD5를 [패치 안내](patch/README.txt)에서 확인하세요. xdelta 도구에서 해당 원본 BIN과 `patch/`의 일치하는 `.xdelta` 파일을 선택합니다. 언덥용 시험 패치는 안내에 명시된 언덥 버전이 필요합니다.

[한국어 변경 내역](patch/CHANGES_ko.md) · [English changelog](patch/CHANGES_en.md) · [日本語変更履歴](patch/CHANGES_ja.md)

## 소스 빌드

현재 소스를 빌드하려면 Python 3, 원본 BIN, 로컬에서 추출한 `tools/data/peacock_orb.bin`이 필요합니다.

1. DuckStation의 북미판 사이버 피콕 보스전에서 구체가 화면에 보이는 순간의 압축 해제 세이브 스테이트와 RAM 덤프를 준비합니다. [추출 스크립트](tools/extract_peacock_orb.py)에 입력 형식과 기준 주소가 설명되어 있습니다.
2. 저장소 루트에서 아래 명령을 실행합니다. 북미판 또는 언덥판을 빌드할 때는 한글판 원본 BIN에서 추출한 실행 파일도 `work/SLPS_009.02`에 준비합니다.

```powershell
python tools/extract_peacock_orb.py "<압축 해제 세이브 스테이트>" "<같은 순간 RAM 덤프>"
python tools/build.py "<원본 디스크.bin>" "build/rebalance.bin"
```

[진행 현황](진행현황.md) · [실기 테스트 목록](실기테스트목록.md) · [개발 버전 기록](history/README.md)
