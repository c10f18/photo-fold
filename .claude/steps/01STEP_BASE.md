# STEP 1 BASE - 프로젝트 초기 세팅

## 목표
소스 코드 없는 상태에서 프로젝트 골격을 구성함. 설정 모델, 국제화 시스템, 디렉토리 구조를 완성함.

---

## 1. 디렉토리 구조 생성

```
app/
  __init__.py
  config.py
  core/
    __init__.py
  ui/
    __init__.py
  i18n/
    __init__.py
    ko.json
    en.json
logs/              # gitkeep
tests/
  __init__.py
  fixtures/
    .gitkeep
```

---

## 2. app/config.py

`AppConfig` dataclass 정의. 모든 UI 옵션 상태를 담는 단일 설정 객체.

### 필드 목록

| 필드명 | 타입 | 기본값 | 설명 |
|--------|------|--------|------|
| `source_dir` | `str` | `""` | 소스 폴더 경로 |
| `target_dir` | `str` | `""` | 타겟 폴더 경로 |
| `delete_source` | `bool` | `False` | 원본 파일 삭제 여부 |
| `sep_block` | `str` | `"_"` | 블록 구분자 |
| `sep_range` | `str` | `"-"` | 날짜 범위 구분자 |
| `sep_text` | `str` | `"_"` | 텍스트 구분자 (공백 대체) |
| `folder_level` | `int` | `1` | 폴더 레벨 (1/2/3) |
| `date_fmt_l1` | `str` | `"yymmdd"` | 1레벨 날짜 형식 |
| `date_fmt_l2` | `str` | `""` | 2레벨 날짜 형식 (레벨 2/3용) |
| `date_fmt_l3` | `str` | `""` | 3레벨 날짜 형식 (레벨 3용) |
| `group_duplicates` | `bool` | `True` | 중복 파일명 동일 촬영일 처리 |
| `language` | `str` | `"ko"` | 언어 코드 (ko/en) |
| `folder_entries` | `list[FolderEntry]` | `field(default_factory=list)` | 폴더 목록 항목 |

### FolderEntry dataclass

| 필드명 | 타입 | 설명 |
|--------|------|------|
| `start_date` | `str` | 시작일 (YYYY-MM-DD) |
| `end_date` | `str` | 종료일 (YYYY-MM-DD) |
| `folder_name` | `str` | 폴더명 |

---

## 3. app/i18n/__init__.py

`t(key)` 함수 구현.

- 모듈 레벨 `_lang: str = "ko"` 변수
- `_strings: dict[str, dict[str, str]]` - 언어별 문자열 캐시
- `set_language(lang: str)` - 언어 변경 후 문자열 리로드
- `t(key: str) -> str` - 현재 언어 문자열 반환, 없으면 key 그대로 반환
- JSON 파일은 패키지 설치 경로 기준으로 로드 (`Path(__file__).parent / f"{lang}.json"`)

---

## 4. app/i18n/ko.json

UI 전체 문자열 한국어 키-값. 주요 키:

```
warning_delete_title, warning_delete_label, warning_delete_check,
label_source, label_target, btn_browse,
label_sep_block, label_sep_range, label_sep_text,
sep_underscore, sep_hyphen, sep_dot, sep_space, sep_none, sep_custom,
label_folder_list, btn_import_calendar, btn_add_row, btn_del_row,
col_start, col_tilde, col_end, col_folder,
label_import_range, btn_calendar_import,
tooltip_calendar_import,
confirm_import_title, confirm_import_msg, btn_yes, btn_no,
label_dup_option, dup_option_label,
label_folder_level, level_1, level_2, level_3,
label_date_fmt_l1, label_date_fmt_l2, label_date_fmt_l3,
btn_run,
error_dup_dates,
progress_title, progress_status, progress_label,
complete_title, complete_msg,
stat_total, stat_success, stat_error, stat_elapsed, stat_logfile,
btn_open_log, btn_close,
lang_ko, lang_en,
confirm_delete_title, confirm_delete_msg,
log_moved, log_copied, log_error,
label_forbidden_chars,
invalid_date_restore
```

---

## 5. app/i18n/en.json

동일 키에 영어 값.

---

## 주의사항

- `FolderEntry`와 `AppConfig` 모두 `@dataclass`로 정의
- `app/i18n/__init__.py`에서 PyInstaller 환경 대비: `sys._MEIPASS` 경로 우선 탐색
- `logs/` 디렉토리는 `.gitkeep`으로 git에 포함
