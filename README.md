# PhotoFold

![PhotoFold](assets/screenshot_logo.png)

> 대량의 사진·동영상 파일을 **촬영일(또는 수정일) 기준**으로 날짜별 폴더에 정리하는 Windows 데스크탑 앱. 스캔한 뒤 폴더 구조를 화면에서 미리 편집하고, 마음에 들면 그때 실행합니다.

---

## 목차

- [다운로드](#다운로드)
- [목적](#목적)
- [주요 기능](#주요-기능)
- [화면 구성](#화면-구성)
- [지원 파일 형식](#지원-파일-형식)
- [사용 방법](#사용-방법)
- [빌드](#빌드-exe)
- [프로젝트 구조](#프로젝트-구조)
- [기술 스택](#기술-스택)
- [테스트](#테스트)
- [명세서](#명세서)

---

## 다운로드

<a href="https://github.com/c10f18/photo-fold/releases/latest/download/PhotoFold.exe">
  <img src="https://img.shields.io/badge/Download-PhotoFold.exe-blue?style=for-the-badge&logo=windows" alt="Download PhotoFold.exe"/>
</a>

> Windows 10 / 11 (64bit) · 별도 설치 불필요 · 더블 클릭으로 바로 실행
>
> 처음 실행 시 Windows Defender 경고가 뜰 수 있습니다. [추가 정보 → 실행] 을 클릭해 실행하세요.

---

## 목적

수백~수천 장의 사진이 한 폴더에 뒤섞여 있을 때, 촬영일을 읽어 날짜 폴더 구조로 정리합니다.
v2부터는 **스캔 → 가상 분류 편집 → 실행** 순서로 동작합니다. 실행하기 전에는 원본 파일을 건드리지 않으므로,
폴더 구조를 화면에서 충분히 확인하고 고친 뒤에 파일을 복사(또는 이동)할 수 있습니다.
ICS 캘린더와 연동해 특정 기간을 하나의 이벤트 폴더로 묶을 수 있고, 실행 결과는 로그 파일에 자동 저장됩니다.

---

## 주요 기능

| 기능 | 설명 |
|------|------|
| 🧪 가상 분류 편집 | 스캔 결과로 만든 폴더 구조를 화면에서 먼저 보고 고친 뒤 실행. 실행 전에는 파일을 건드리지 않음 |
| 📅 분류 기준 선택 | 스캔 전에 `촬영일` / `수정일` 중 선택 |
| 🔎 촬영일 판정 | EXIF → XMP → 동영상 메타데이터 → 파일명 순으로 판단. 날짜를 알 수 없는 파일은 `미분류` 폴더로 분류 |
| 🗂 다단계 폴더 구조 | 연/월/일 단위로 1~3 레벨 폴더 계층 구성, 날짜 형식과 구분자 설정 |
| 📆 이벤트 폴더 | 일정 목록에 기간과 이름을 적거나 캘린더(.ics)를 가져와 특정 기간을 단일 폴더로 그루핑 |
| 🖱 사진 보기와 드래그 | 폴더별 사진을 썸네일·목록으로 확인하고, 사진을 다른 폴더로 끌어서 옮김 |
| ↩ 되돌리기 / 다시 실행 | 편집 내용을 `Ctrl+Z` / `Ctrl+Y`로 되돌리고 다시 실행 |
| 🔔 변경 감지 | 스캔한 뒤 원본 폴더가 바뀌면(추가·삭제·수정) 알리고 편집 내용에 반영 |
| ✅ 실행 확인과 계획 로그 | 실행 전에 타겟 폴더와 옵션을 확인하고, 실행할 계획 전체를 로그에 기록 |
| 🔄 복사 / 이동 | 기본은 복사, 선택하면 정리 후 원본 삭제. 중복 파일명은 덮어쓰기 또는 `_1`, `_2` suffix |
| 🌐 다국어 지원 | 한국어 / English 전환 (재시작 불필요) |
| 📋 실행 로그 | `.photo_fold/logs/YYYYMMDD_HHmmss.log` 자동 저장 |

---

## 화면 구성

**시작 화면** — 소스 폴더, 분류 기준, 확장자를 정하고 스캔 시작

![시작 화면](assets/screenshot_start.png)

**편집 화면** — 스캔 결과로 만든 폴더 구조를 보고 일정·폴더·사진을 고침

![편집 화면](assets/screenshot_editor.png)

**실행 확인 창** — 타겟 폴더와 옵션을 정하고 실행

![실행 확인 창](assets/screenshot_execute.png)

**진행 화면** — 계획 로그와 처리 상황을 실시간으로 표시

![진행 화면](assets/screenshot_progress.png)

**완료 화면** — 처리 결과 요약과 로그 확인

![완료 화면](assets/screenshot_complete.png)

---

## 지원 파일 형식

**기본 선택**
`.jpg` `.jpeg` `.png` `.heic` `.mp4` `.mov`

**고급 설정에서 추가 선택 가능**
- 사진: `.heif` `.tif` `.tiff` `.webp` `.bmp` `.gif`
- RAW: `.raw` `.cr2` `.cr3` `.nef` `.nrw` `.arw` `.sr2` `.dng` `.raf` `.orf` `.rw2` `.srw` `.pef` `.rwl`
- 동영상: `.avi` `.mkv` `.m4v` `.3gp` `.wmv` `.mts` `.m2ts` `.mpg` `.webm`

고급 설정의 `기본값 복구` 버튼으로 기본 선택 상태로 되돌릴 수 있습니다.

---

## 사용 방법

### 단계별 사용 흐름

1. **시작 화면**: 정리할 **소스 폴더**를 지정하고, **분류 기준**(촬영일/수정일)과 **확장자**를 고른 뒤 `스캔 시작`
2. **스캔 화면**: 폴더를 재귀로 훑으며 날짜를 읽음 (취소하면 시작 화면으로 돌아감)
3. **편집 화면**: 가상으로 만든 폴더 구조를 확인하고 고침
   - 상단에서 폴더 **레벨**(1~3), 날짜 형식, 구분자 설정
   - **일정 목록**에 기간과 이름을 적어 이벤트 폴더 정의 (직접 입력 또는 `캘린더 Import (.ics)`)
   - 사진을 다른 폴더로 끌어서 옮기기, 잘못 고쳤으면 `Ctrl+Z`
4. **실행**: `실행`을 누르면 확인 창에서 **타겟 폴더**와 옵션(원본 삭제, 덮어쓰기, 빈 폴더 유지)을 정한 뒤 `시작`
5. **완료 화면**: 처리 결과를 확인하고 로그 폴더를 열 수 있음

> 날짜를 알 수 없는 사진은 타겟 폴더 바로 아래 `미분류` 폴더로 복사됩니다.

### 폴더 구조 예시

**1 레벨 (yymmdd)**
```
타겟/
├── 260314-260316_제주여행/
│   ├── IMG_0001.jpg
│   └── IMG_0002.jpg
├── 260328/
│   └── IMG_0030.jpg
└── 미분류/
    └── KakaoTalk_0057.jpg
```

**3 레벨 (yy / mm / yymmdd)**
```
타겟/
└── 26/
    └── 03/
        ├── 260314-260316_제주여행/
        └── 260328/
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
├── main.py                     # 진입점 · AppController (화면 전환)
├── app/
│   ├── config.py               # AppConfig 데이터 모델
│   ├── settings_store.py       # 설정 저장 · 복원
│   ├── core/
│   │   ├── plan.py             # PlanModel · 가상 분류 모델 (사진 · 일정 · 이동 기록)
│   │   ├── editor_session.py   # 편집 세션 (되돌리기 · 변경 감지 · 실행 계획 생성)
│   │   ├── scanner.py          # 파일 목록 · 날짜 읽기 (스캔)
│   │   ├── exif_reader.py      # 촬영일 판정 (EXIF · XMP · 파일명 · 수정일)
│   │   ├── video_meta.py       # 동영상 메타데이터 날짜
│   │   ├── change_watch.py     # 스캔 이후 변경 감지
│   │   ├── organizer.py        # 실행 (복사/이동 · 계획 로그)
│   │   ├── calendar_parser.py  # ICS 캘린더 파싱
│   │   ├── ext_groups.py       # 확장자 그룹 · 기본값
│   │   ├── thumbnails.py       # 썸네일 생성
│   │   └── date_utils.py       # 날짜 파싱 · 정규화
│   ├── ui/
│   │   ├── start_screen.py     # 시작 화면
│   │   ├── scan_screen.py      # 스캔 화면
│   │   ├── editor_screen.py    # 편집 화면 (일정 목록 · 폴더 트리 · 사진 보기)
│   │   ├── execute_dialog.py   # 실행 확인 창
│   │   ├── progress_screen.py  # 진행 화면
│   │   └── complete_screen.py  # 완료 화면
│   └── i18n/
│       ├── ko.json             # 한국어
│       └── en.json             # English
├── assets/                     # 아이콘 · 이미지 리소스
├── tests/                      # pytest 단위 테스트 + 통합 테스트
│   ├── conftest.py             # 세션 픽스처 (testData 자동 생성)
│   ├── generate_testdata.py    # 통합 테스트용 더미 파일 100개 생성
│   ├── fixtures/               # 테스트용 샘플 파일
│   └── testData/               # 자동 생성 (gitignore)
├── .photo_fold/                # 설정·실행 로그 (자동 생성)
├── SPEC.md                     # 상세 명세서
└── requirements.txt
```

---

## 기술 스택

| 항목 | 내용 |
|------|------|
| 언어 | Python 3.11+ |
| GUI | tkinter + ttk |
| 이미지·메타데이터 | Pillow (PIL), pillow-heif (HEIC) |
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

### 테스트 데이터 수동 재생성

```bash
python tests/generate_testdata.py
```

---

## 명세서

상세 설계 및 동작 규격은 [SPEC.md](SPEC.md)를 참고하세요.
