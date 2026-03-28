# STEP 2 PLAN - 핵심 로직 구현

## 상태: [✅ 완료]

---

## 생성 파일 목록

| 파일 | 설명 |
|------|------|
| `app/core/date_utils.py` | 날짜 정규화 + 날짜 컴포넌트 포맷 |
| `app/core/exif_reader.py` | EXIF 촬영일 추출 |
| `app/core/duplicate_handler.py` | 중복 파일명 원본 추출 |
| `app/core/calendar_parser.py` | ICS 파싱 → ParsedEvent 목록 |
| `app/core/organizer.py` | 전체 정리 실행 로직 |

---

## date_utils.py 구현 계획

```python
import re
import datetime

def normalize_date(value: str) -> str | None:
    # 구분자 제거 후 숫자만 추출
    digits = re.sub(r"[-/]", "", value.strip())
    if not digits.isdigit():
        return None
    if len(digits) == 8:
        y, m, d = digits[:4], digits[4:6], digits[6:]
    elif len(digits) == 6:
        y, m, d = "20" + digits[:2], digits[2:4], digits[4:]
    else:
        return None
    try:
        datetime.date(int(y), int(m), int(d))
        return f"{y}-{m}-{d}"
    except ValueError:
        return None

def format_date_component(date: datetime.date, fmt: str) -> str:
    mapping = {
        "yyyy": f"{date.year:04d}",
        "yy": f"{date.year % 100:02d}",
        "yyyymm": f"{date.year:04d}{date.month:02d}",
        "yymm": f"{date.year % 100:02d}{date.month:02d}",
        "yyyy-mm": f"{date.year:04d}-{date.month:02d}",
        "yy-mm": f"{date.year % 100:02d}-{date.month:02d}",
        "yymmdd": f"{date.year % 100:02d}{date.month:02d}{date.day:02d}",
        "yyyymmdd": f"{date.year:04d}{date.month:02d}{date.day:02d}",
        "yy-mm-dd": f"{date.year % 100:02d}-{date.month:02d}-{date.day:02d}",
        "yyyy-mm-dd": f"{date.year:04d}-{date.month:02d}-{date.day:02d}",
        "mm.dd.yy": f"{date.month:02d}.{date.day:02d}.{date.year % 100:02d}",
        "mm": f"{date.month:02d}",
        "m": str(date.month),
        "mmdd": f"{date.month:02d}{date.day:02d}",
        "mm-dd": f"{date.month:02d}-{date.day:02d}",
        "dd": f"{date.day:02d}",
        "d": str(date.day),
    }
    return mapping.get(fmt, fmt)
```

---

## exif_reader.py 구현 계획

```python
import re
import datetime
from pathlib import Path
from PIL import Image

SUPPORTED_EXTS = {".jpg", ".jpeg", ".png", ".heic", ".heif", ".tif", ".tiff",
                  ".raw", ".cr2", ".nef", ".arw", ".dng", ".raf", ".orf", ".rw2"}

_EXIF_DATE_TAGS = (0x9003, 0x9004, 0x0132)
_DATE_PATTERNS = [
    re.compile(r"(\d{4})(\d{2})(\d{2})"),
    re.compile(r"(\d{4})[_\-](\d{2})[_\-](\d{2})"),
]

def _parse_exif_date(raw: str) -> datetime.date | None:
    # "YYYY:MM:DD HH:MM:SS" 형식 파싱
    try:
        return datetime.datetime.strptime(raw[:10], "%Y:%m:%d").date()
    except ValueError:
        return None

def _parse_from_filename(name: str) -> datetime.date | None:
    for pat in _DATE_PATTERNS:
        m = pat.search(name)
        if m:
            try:
                return datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
            except ValueError:
                continue
    return None

def get_shoot_date(file_path: Path) -> datetime.date | None:
    try:
        with Image.open(file_path) as img:
            exif = img._getexif()  # type: ignore[attr-defined]
            if exif:
                for tag in _EXIF_DATE_TAGS:
                    val = exif.get(tag)
                    if val:
                        d = _parse_exif_date(str(val))
                        if d:
                            return d
    except Exception:
        pass
    return _parse_from_filename(file_path.name)
```

---

## duplicate_handler.py 구현 계획

```python
import re
import datetime
from pathlib import Path
from typing import Callable

_SUFFIX_PAT = re.compile(r"\(\d+\)$")

def get_base_name(filename: str) -> str:
    p = Path(filename)
    stem = _SUFFIX_PAT.sub("", p.stem)
    return stem + p.suffix

def resolve_shoot_date(
    file_path: Path,
    all_files: dict[str, Path],
    get_date_fn: Callable[[Path], datetime.date | None],
) -> datetime.date | None:
    base = get_base_name(file_path.name)
    if base != file_path.name and base in all_files:
        return get_date_fn(all_files[base])
    return get_date_fn(file_path)
```

---

## calendar_parser.py 구현 계획

```python
import datetime
from dataclasses import dataclass
from pathlib import Path
from icalendar import Calendar

@dataclass
class ParsedEvent:
    start_date: str
    end_date: str
    folder_name: str

def parse_ics(
    path: Path,
    filter_start: datetime.date | None,
    filter_end: datetime.date | None,
    sep_text: str,
    sep_block: str = "_",
) -> list[ParsedEvent]:
    # ICS 파일 파싱 후 ParsedEvent 목록 반환
    # 포함 관계 이벤트 병합, 필터 적용
    ...
```

핵심 구현 포인트:
- `DTSTART`/`DTEND`가 `date` 타입과 `datetime` 타입 모두 처리
- DTEND ICS 규칙: 당일 이벤트는 익일이므로 `-1일`
- 포함 관계 병합: 이중 루프로 A ⊇ B 체크 후 병합 리스트 구성
- `sep_text`가 빈 문자열이면 공백 유지

---

## organizer.py 구현 계획

```python
import shutil, logging, time, datetime
from dataclasses import dataclass
from pathlib import Path
from typing import Callable
from app.config import AppConfig
from app.core.date_utils import normalize_date, format_date_component
from app.core.exif_reader import get_shoot_date, SUPPORTED_EXTS
from app.core.duplicate_handler import get_base_name, resolve_shoot_date

@dataclass
class OrganizerResult:
    total: int
    success: int
    error: int
    elapsed: float
    log_path: str

def run_organize(
    config: AppConfig,
    progress_cb: Callable[[int, int], None],
    log_cb: Callable[[str, bool], None],
) -> OrganizerResult:
    ...

def build_target_path(shoot_date: datetime.date | None, config: AppConfig) -> Path:
    ...

def make_unique_path(target_dir: Path, filename: str) -> Path:
    ...
```

---

## 완료 체크리스트

- [✅] app/core/date_utils.py
- [✅] app/core/exif_reader.py
- [✅] app/core/duplicate_handler.py
- [✅] app/core/calendar_parser.py
- [✅] app/core/organizer.py
- [✅] python -c import 테스트 통과
