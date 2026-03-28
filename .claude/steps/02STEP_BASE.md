# STEP 2 BASE - 핵심 로직 구현

## 목표
사진 정리의 핵심 비즈니스 로직을 구현함. UI 없이 순수 Python 로직으로 구성.

---

## 1. app/core/date_utils.py

날짜 문자열을 `YYYY-MM-DD` 형식으로 정규화하는 함수.

### `normalize_date(value: str) -> str | None`

입력 패턴별 처리:

| 입력 | 출력 |
|------|------|
| `"20260101"` (8자리) | `"2026-01-01"` |
| `"260101"` (6자리) | `"2026-01-01"` |
| `"2026/01/01"` | `"2026-01-01"` |
| `"2026-01-01"` | `"2026-01-01"` |
| `"26-01-01"` | `"2026-01-01"` |
| `"26/01/01"` | `"2026-01-01"` |
| `"abcdefgh"` | `None` |
| `"20261301"` (불가 날짜) | `None` |

처리 순서:
1. 구분자(`-`, `/`) 제거 후 숫자 추출
2. 8자리 → `YYYY-MM-DD`
3. 6자리 → `20YY-MM-DD`
4. `datetime.date`로 유효성 검증 후 실패 시 `None` 반환

### `format_date_component(date: datetime.date, fmt: str) -> str`

날짜에서 지정 형식 문자열 추출:

| fmt | 결과 예 (2026-01-05) |
|-----|---------------------|
| `"yyyy"` | `"2026"` |
| `"yy"` | `"26"` |
| `"yyyymm"` | `"202601"` |
| `"yymm"` | `"2601"` |
| `"yyyy-mm"` | `"2026-01"` |
| `"yy-mm"` | `"26-01"` |
| `"yymmdd"` | `"260105"` |
| `"yyyymmdd"` | `"20260105"` |
| `"yy-mm-dd"` | `"26-01-05"` |
| `"yyyy-mm-dd"` | `"2026-01-05"` |
| `"mm.dd.yy"` | `"01.05.26"` |
| `"mm"` | `"01"` |
| `"m"` | `"1"` |
| `"mmdd"` | `"0105"` |
| `"mm-dd"` | `"01-05"` |
| `"dd"` | `"05"` |
| `"d"` | `"5"` |

---

## 2. app/core/exif_reader.py

사진 파일에서 촬영일을 추출함.

### 지원 확장자

`.jpg .jpeg .png .heic .heif .tif .tiff .raw .cr2 .nef .arw .dng .raf .orf .rw2`

### `get_shoot_date(file_path: Path) -> datetime.date | None`

추출 우선순위:
1. EXIF `DateTimeOriginal` (tag 0x9003)
2. EXIF `DateTimeDigitized` (tag 0x9004)
3. EXIF `DateTime` (tag 0x0132)
4. 파일명에서 날짜 패턴 파싱 (`YYYYMMDD`, `YYYY-MM-DD` 등)
5. 실패 시 `None`

구현:
- `Pillow`의 `Image.open()` + `._getexif()` 사용
- EXIF 날짜 형식: `"YYYY:MM:DD HH:MM:SS"` → `datetime.date` 변환
- EXIF 파싱 실패 시 파일명 파싱으로 폴백
- 파일 읽기/파싱 오류는 `None` 반환 (예외 전파 안 함)

---

## 3. app/core/duplicate_handler.py

파일명에서 `(숫자)` suffix를 제거해 원본 파일명을 추출함.

### `get_base_name(filename: str) -> str`

- `a(1).jpg` → `a.jpg`
- `IMG_1234(2).JPG` → `IMG_1234.JPG`
- `a.jpg` → `a.jpg`
- `(album)(1).jpg` → `(album).jpg`
- 패턴: 확장자 앞 `\(\d+\)` 제거 (가장 마지막 것만)

### `resolve_shoot_date(file_path: Path, all_files: dict[str, Path], get_date_fn: Callable[[Path], datetime.date | None]) -> datetime.date | None`

- `get_base_name(file_path.name)` 으로 원본명 계산
- `all_files`에서 원본 파일 존재 여부 확인
- 원본 존재 시 원본 파일의 `get_date_fn` 결과 반환
- 원본 없으면 자신의 `get_date_fn` 결과 반환

---

## 4. app/core/calendar_parser.py

ICS 파일을 파싱해 폴더 목록 항목으로 변환함.

### `parse_ics(path: Path, filter_start: datetime.date | None, filter_end: datetime.date | None, sep_text: str) -> list[ParsedEvent]`

1. `icalendar.Calendar.from_ical()` 로 파싱
2. `VEVENT` 컴포넌트에서 `SUMMARY`, `DTSTART`, `DTEND` 추출
3. `DTEND`가 없으면 `DTSTART` 당일로 처리
4. ICS DTEND는 종료일 다음날이므로 -1일 처리: `dtend - timedelta(days=1)`
5. `filter_start`/`filter_end` 설정 시 해당 기간 내 이벤트만 포함 (경계 inclusive)
6. `sep_text` 적용: SUMMARY 내 공백을 `sep_text`로 치환 (sep_text가 빈 문자열이면 그대로)
7. 포함 관계 이벤트 병합:
   - A 범위 안에 B가 완전히 포함될 때 (A.start <= B.start and B.end <= A.end)
   - 기간은 A 사용, 폴더명은 `A이름{sep_block}B이름` (sep_block은 기본 `_`)
8. 부분 겹침은 그대로 두 이벤트 반환 (UI에서 중복 경고 처리)

### `ParsedEvent` dataclass

```python
@dataclass
class ParsedEvent:
    start_date: str  # YYYY-MM-DD
    end_date: str    # YYYY-MM-DD
    folder_name: str
```

---

## 5. app/core/organizer.py

전체 정리 로직. 스캔 → 분류 → 이동/복사.

### `OrganizerResult` dataclass

```python
@dataclass
class OrganizerResult:
    total: int
    success: int
    error: int
    elapsed: float  # 초
    log_path: str
```

### `run_organize(config: AppConfig, progress_cb: Callable[[int, int], None], log_cb: Callable[[str, bool], None]) -> OrganizerResult`

파라미터:
- `progress_cb(current, total)`: 진행률 콜백
- `log_cb(message, is_error)`: 로그 콜백

처리 흐름:
1. `logs/` 디렉토리 생성 (없으면)
2. `YYYYMMDD_HHmmss.log` 파일 생성
3. 소스 폴더 재귀 스캔 (지원 확장자만)
4. `group_duplicates=True`이면 `all_files` dict 구성
5. 각 파일 촬영일 결정 (`duplicate_handler.resolve_shoot_date` 또는 `exif_reader.get_shoot_date`)
6. 촬영일로 타겟 경로 결정:
   - 폴더 목록에서 해당 날짜를 포함하는 이벤트 폴더 탐색
   - 없으면 날짜 형식 기준 폴더 구성
   - 촬영일 없으면 `unknown` 폴더
7. 타겟 경로에 동일 파일명 존재 시 `name_1.ext`, `name_2.ext` 등으로 rename
8. `delete_source=True`이면 `shutil.move()`, 아니면 `shutil.copy2()`
9. 개별 오류는 로그에 기록 후 계속 진행

### `build_target_path(shoot_date: datetime.date | None, config: AppConfig) -> Path`

- `shoot_date` 없으면 `target_dir / "unknown"` 반환
- 이벤트 폴더 탐색: `config.folder_entries` 순서대로 날짜 범위 체크
  - 범위 내이면 레벨별 부모 폴더 + 이벤트 폴더명으로 경로 구성
- 이벤트 없으면 레벨별 날짜 폴더 구성

### `make_unique_path(target_dir: Path, filename: str) -> Path`

동일 파일명 충돌 시 `stem_1.ext`, `stem_2.ext` ... 형식으로 유니크 경로 반환.
