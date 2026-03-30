# PhotoFold

<!-- 로고/스크린샷 이미지를 여기에 넣으세요 -->
<!-- ![PhotoFold](assets/screenshot.png) -->

> 대량의 사진·동영상 파일을 **촬영일 기준**으로 날짜별 폴더에 자동 정리하는 Windows 데스크탑 앱

---

## 목적

수백~수천 장의 사진이 한 폴더에 뒤섞여 있을 때, EXIF 메타데이터에 기록된 촬영일을 읽어 지정한 날짜 폴더 구조로 자동 정리합니다.
ICS 캘린더와 연동해 특정 기간을 하나의 이벤트 폴더로 묶는 기능도 지원하며,
처리 결과는 타임스탬프 로그 파일에 자동 저장됩니다.

---

## 주요 기능

| 기능 | 설명 |
|------|------|
| 📅 날짜별 자동 정리 | EXIF → 파일명 날짜 → 파일 생성일(st_ctime) 순으로 촬영일 판단 |
| 🗂 다단계 폴더 구조 | 연/월/일 단위로 1~3 레벨 폴더 계층 구성 |
| 📆 이벤트 폴더 | 캘린더 ICS 연동 또는 수동 지정으로 특정 기간을 단일 폴더로 그루핑 |
| 🔤 구분자 설정 | 블록·범위·텍스트 구분자 선택 (언더스코어, 하이픈, 점, 직접입력 등) |
| 🖼 처리 형식 선택 | 확장자 체크박스로 대상 파일 형식 선택 (사진 + 동영상 지원) |
| 🔄 중복 파일 처리 | 덮어쓰기 또는 `_1`, `_2` suffix 자동 부여 선택 가능 |
| 🧹 빈 폴더 정리 | 작업 후 사진 없는 빈 폴더 자동 삭제 (옵션) |
| 🌐 다국어 지원 | 한국어 / English 전환 (재시작 불필요) |
| 📋 실행 로그 | `logs/YYYYMMDD_HHmmss.log` 자동 저장 |

---

## 스크린샷

<!-- 스크린샷을 assets/ 폴더에 넣은 뒤 아래 주석을 해제하세요 -->
<!--
![설정 화면](assets/screenshot_main.png)
![진행 화면](assets/screenshot_progress.png)
-->

---

## 지원 파일 형식

**사진 (기본 체크)**
`.jpg` `.jpeg` `.png`

**동영상 (기본 체크)**
`.mp4`

**추가 선택 가능**
`.heic` `.heif` `.tif` `.tiff` `.raw` `.cr2` `.nef` `.arw` `.dng` `.raf` `.orf` `.rw2` `.mov` `.avi` `.mkv` `.m4v`

---

## 사용 방법

### 설치 및 실행

1. [**Releases**](../../releases/latest) 페이지에서 `PhotoFold.exe` 다운로드
2. 다운로드한 `PhotoFold.exe`를 원하는 위치에 저장
3. `PhotoFold.exe` 더블 클릭으로 바로 실행 (별도 설치 불필요)

> Windows 10 / 11 (64bit) 환경에서 동작합니다.
> 처음 실행 시 Windows Defender 경고가 뜰 수 있습니다. [추가 정보 → 실행] 을 클릭해 실행하세요.

### 단계별 사용 흐름

1. **소스 폴더** 지정 — 정리할 사진/동영상이 있는 폴더 선택 (재귀 스캔)
2. **타겟 폴더** 지정 — 정리된 파일이 저장될 대상 폴더 선택
3. **처리 파일 형식** 선택 — 정리 대상 확장자 체크
4. **구분자 설정** — 블록 / 범위 / 텍스트 구분자 선택
5. **폴더 목록** 작성 *(선택)* — 날짜 범위 + 폴더명으로 이벤트 폴더 정의
   - 직접 입력 또는 [캘린더 Import]로 `.ics` 파일에서 가져오기
6. **폴더 레벨** 설정 — 연/월/일 단위의 폴더 깊이 선택 (1~3 레벨)
7. 우측 **미리보기 패널**에서 생성될 폴더 구조 확인
8. **[실행]** 클릭

### 폴더 구조 예시

**1 레벨 (yymmdd)**
```
타겟/
├── 260101-260104_일본여행/
│   ├── IMG_0001.jpg
│   └── IMG_0002.jpg
├── 260110/
│   └── IMG_0050.jpg
└── 260115/
    └── VID_0010.mp4
```

**3 레벨 (yy / mm / dd)**
```
타겟/
└── 26/
    └── 01/
        ├── 01/
        └── 10/
```

---

## 빌드 (exe)

```bash
pyinstaller build.spec
```

생성된 `dist/PhotoFold.exe`를 배포합니다.

---

## 프로젝트 구조

```
photofold/
├── main.py                     # 진입점 · AppController
├── app/
│   ├── config.py               # AppConfig 데이터 모델
│   ├── core/
│   │   ├── date_utils.py       # 날짜 파싱 · 정규화
│   │   ├── exif_reader.py      # EXIF 촬영일 추출
│   │   ├── organizer.py        # 파일 정리 핵심 로직
│   │   ├── calendar_parser.py  # ICS 캘린더 파싱
│   │   └── duplicate_handler.py # 중복 파일명 처리
│   ├── ui/
│   │   ├── step1_screen.py     # 설정 화면
│   │   ├── progress_screen.py  # 진행 화면
│   │   └── complete_screen.py  # 완료 화면
│   └── i18n/
│       ├── ko.json             # 한국어
│       └── en.json             # English
├── assets/                     # 아이콘 · 이미지 리소스
├── tests/                      # pytest 단위 테스트 + 통합 테스트
│   ├── conftest.py             # 세션 픽스처 (testData 자동 생성)
│   ├── generate_testdata.py    # 통합 테스트용 더미 파일 100개 생성
│   ├── test_organizer_integration.py  # organizer 통합 테스트
│   ├── fixtures/               # 테스트용 샘플 파일
│   └── testData/               # 자동 생성 (gitignore)
├── logs/                       # 실행 로그 (자동 생성)
├── SPEC.md                     # 상세 명세서
└── requirements.txt
```

---

## 기술 스택

| 항목 | 내용 |
|------|------|
| 언어 | Python 3.11+ |
| GUI | tkinter + ttk |
| EXIF 파싱 | Pillow (PIL) |
| ICS 파싱 | icalendar |
| 패키징 | PyInstaller (onefile) |
| 테스트 | pytest |

---

## 테스트

### 전체 실행

```bash
pytest tests/
```

`conftest.py`가 테스트 세션 시작 시 `tests/testData/`에 더미 파일 100개를 자동 생성합니다.

### 통합 테스트

실제 organizer를 실행해 파일이 올바른 폴더로 분류되는지 검증합니다.

```bash
pytest tests/test_organizer_integration.py -v
```

| 테스트 | 검증 내용 |
|--------|----------|
| `test_full_with_events` | 100개 전체 파일 예상 폴더 일치 |
| `test_no_group_duplicates` | 중복 그루핑 OFF 시 각자 날짜 폴더 |
| `test_tolerance_boundary` | tolerance 경계값(7일) 동작 |
| `test_ctime_fallback` | EXIF/파일명 날짜 없는 파일 → `st_ctime` 폴더 |
| `test_event_range_coverage` | 이벤트 범위 내/외 분류 |
| `test_reverse_dup_independent` | 역순 중복 독립 분류 |
| `test_no_events` | 이벤트 미설정 시 순수 날짜 폴더 |
| `test_result_counts` | total=100 / success=100 / error=0 |

### 테스트 데이터 수동 재생성

```bash
python tests/generate_testdata.py
```

---

## 명세서

상세 설계 및 동작 규격은 [SPEC.md](SPEC.md)를 참고하세요.

---

## 이미지 · 아이콘 추가 방법

| 파일 | 위치 | 용도 |
|------|------|------|
| `icon.png` | `assets/icon.png` | 앱 창 아이콘 (32×32 이상 PNG) |
| `icon.ico` | `assets/icon.ico` | Windows 타이틀바 · 태스크바 아이콘 |
| 스크린샷 등 | `assets/*.png` | README 이미지 삽입 |

**앱 아이콘 적용**: `assets/icon.png` 또는 `assets/icon.ico`를 넣으면 `main.py`가 자동으로 감지하여 창 아이콘으로 설정합니다.

**README 이미지 삽입**:
```markdown
![설명](assets/screenshot_main.png)
```
