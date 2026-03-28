# STEP 1 PLAN - 프로젝트 초기 세팅

## 상태: [✅ 완료]

---

## 생성 파일 목록

| 파일 | 내용 |
|------|------|
| `app/__init__.py` | 빈 파일 |
| `app/config.py` | AppConfig, FolderEntry dataclass |
| `app/core/__init__.py` | 빈 파일 |
| `app/ui/__init__.py` | 빈 파일 |
| `app/i18n/__init__.py` | t(), set_language() 구현 |
| `app/i18n/ko.json` | 한국어 문자열 전체 |
| `app/i18n/en.json` | 영어 문자열 전체 |
| `logs/.gitkeep` | 디렉토리 유지용 |
| `tests/__init__.py` | 빈 파일 |
| `tests/fixtures/.gitkeep` | 디렉토리 유지용 |

---

## app/config.py 구현 계획

```python
from dataclasses import dataclass, field

@dataclass
class FolderEntry:
    start_date: str
    end_date: str
    folder_name: str

@dataclass
class AppConfig:
    source_dir: str = ""
    target_dir: str = ""
    delete_source: bool = False
    sep_block: str = "_"
    sep_range: str = "-"
    sep_text: str = "_"
    folder_level: int = 1
    date_fmt_l1: str = "yymmdd"
    date_fmt_l2: str = ""
    date_fmt_l3: str = ""
    group_duplicates: bool = True
    language: str = "ko"
    folder_entries: list[FolderEntry] = field(default_factory=list)
```

---

## app/i18n/__init__.py 구현 계획

```python
import json, sys
from pathlib import Path

_lang: str = "ko"
_strings: dict[str, str] = {}

def _load(lang: str) -> dict[str, str]:
    base = Path(sys._MEIPASS) if hasattr(sys, "_MEIPASS") else Path(__file__).parent
    path = base / f"{lang}.json"
    with open(path, encoding="utf-8") as f:
        return json.load(f)

def set_language(lang: str) -> None:
    global _lang, _strings
    _lang = lang
    _strings = _load(lang)

def t(key: str) -> str:
    return _strings.get(key, key)

# 초기 로드
set_language(_lang)
```

---

## i18n JSON 키 목록 (ko.json / en.json 공통)

### 경고/원본삭제
- `warning_delete_title`: "⚠️ 원본 파일 삭제 옵션" / "⚠️ Delete Source Option"
- `warning_delete_check`: "정리 완료 후 소스 폴더의 원본 파일 삭제" / "Delete source files after organizing"
- `warning_delete_desc`: "(체크 시 소스 파일이 영구 삭제됩니다. 복구 불가)" / "(Source files will be permanently deleted. Irreversible)"

### 경로 설정
- `label_source`: "소스 폴더" / "Source Folder"
- `label_target`: "타겟 폴더" / "Target Folder"
- `btn_browse`: "폴더 찾아보기" / "Browse"

### 구분자
- `label_sep_block`: "블록 구분자" / "Block Separator"
- `label_sep_range`: "날짜 범위 구분자" / "Date Range Separator"
- `label_sep_text`: "텍스트 구분자" / "Text Separator"
- `sep_underscore`: "_ (언더스코어)" / "_ (Underscore)"
- `sep_hyphen`: "- (하이픈)" / "- (Hyphen)"
- `sep_dot`: ". (점)" / ". (Dot)"
- `sep_space`: "  (공백)" / "  (Space)"
- `sep_none`: "없음" / "None"
- `sep_custom`: "직접입력" / "Custom"
- `label_forbidden_chars`: "사용 불가: \\ / : * ? \" < > |" / "Forbidden: \\ / : * ? \" < > |"

### 폴더 목록
- `label_folder_list`: "폴더 목록" / "Folder List"
- `col_start`: "시작일" / "Start"
- `col_tilde`: "~" / "~"
- `col_end`: "종료일" / "End"
- `col_folder`: "폴더명" / "Folder Name"
- `btn_add_row`: "+" / "+"
- `btn_del_row`: "-" / "-"
- `label_import_range`: "가져올 기간" / "Import Range"
- `btn_calendar_import`: "캘린더 정보 가져오기" / "Import from Calendar"
- `tooltip_calendar_import`: "캘린더에서 가져올 데이터의 기간을 선택하세요." / "Select a date range to import from calendar."

### 캘린더 가져오기 확인
- `confirm_import_title`: "확인" / "Confirm"
- `confirm_import_msg`: "가져올 경우 현재 목록에 기간이 동일한 항목은 폴더명이 덮어쓰기 됩니다.\n가져오시겠습니까?" / "Importing will overwrite folder names for matching date ranges.\nProceed?"
- `btn_yes`: "예" / "Yes"
- `btn_no`: "아니오" / "No"

### 중복 처리
- `dup_option_label`: "이름 중복 같은 촬영일로 처리" / "Group duplicates by original filename"

### 폴더 레벨
- `label_folder_level`: "폴더 레벨" / "Folder Level"
- `label_date_fmt_l1`: "1레벨 날짜 형식" / "Level 1 Date Format"
- `label_date_fmt_l2`: "2레벨 날짜 형식" / "Level 2 Date Format"
- `label_date_fmt_l3`: "3레벨 날짜 형식" / "Level 3 Date Format"

### 실행
- `btn_run`: "실행" / "Run"
- `error_dup_dates`: "생성 예정 폴더는 중복된 날짜가 없어야 합니다." / "Folder list must not have overlapping date ranges."

### 진행 화면
- `progress_title`: "진행 중" / "In Progress"
- `progress_status`: "처리 중: {current} / 총 {total}개   ({pct:.1f}%)" / "Processing: {current} / {total}   ({pct:.1f}%)"

### 완료 화면
- `complete_title`: "작업 완료" / "Complete"
- `complete_msg`: "✅ 작업이 완료되었습니다." / "✅ Operation completed."
- `stat_total`: "총 처리 파일:" / "Total files:"
- `stat_success`: "성공:" / "Success:"
- `stat_error`: "오류:" / "Errors:"
- `stat_elapsed`: "소요 시간:" / "Elapsed:"
- `stat_logfile`: "로그 파일:" / "Log file:"
- `btn_open_log`: "로그 저장 경로 열기" / "Open Log Folder"
- `btn_close`: "닫기" / "Close"

### 언어
- `lang_ko`: "한국어" / "한국어"
- `lang_en`: "English" / "English"

### 원본삭제 확인
- `confirm_delete_title`: "경고" / "Warning"
- `confirm_delete_msg`: "원본 파일이 영구 삭제됩니다. 계속하시겠습니까?" / "Source files will be permanently deleted. Continue?"

### 로그
- `log_moved`: "이동" / "Moved"
- `log_copied`: "복사" / "Copied"
- `log_error`: "오류" / "Error"
- `invalid_date_restore`: "유효하지 않은 날짜. 이전 값으로 복원됨." / "Invalid date. Restored to previous value."

---

## 완료 체크리스트

- [✅] 디렉토리 구조 생성
- [✅] app/config.py
- [✅] app/i18n/__init__.py
- [✅] app/i18n/ko.json
- [✅] app/i18n/en.json
- [✅] logs/.gitkeep
- [✅] tests/__init__.py, tests/fixtures/.gitkeep
