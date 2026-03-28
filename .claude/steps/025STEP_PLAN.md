# STEP 2.5 PLAN - 핵심 로직 단위 테스트

## 상태: [✅ 완료]

---

## 생성 파일 목록

| 파일 | 설명 |
|------|------|
| `tests/fixtures/sample.ics` | 테스트용 ICS 파일 |
| `tests/fixtures/create_fixtures.py` | 픽스처 JPEG 생성 스크립트 |
| `tests/test_date_utils.py` | normalize_date 테스트 |
| `tests/test_exif_reader.py` | get_shoot_date 테스트 |
| `tests/test_duplicate_handler.py` | get_base_name 테스트 |
| `tests/test_calendar_parser.py` | ICS 파싱 테스트 |

---

## 픽스처 생성 전략

`conftest.py` 또는 테스트 내 `@pytest.fixture`로 JPEG 파일 생성.
`tests/fixtures/` 폴더에 실제 파일로 저장해 재사용.

---

## test_date_utils.py 구조

```python
import pytest
from app.core.date_utils import normalize_date

@pytest.mark.parametrize("value,expected", [
    ("20260101", "2026-01-01"),
    ("260101", "2026-01-01"),
    ("2026/01/01", "2026-01-01"),
    ("2026-01-01", "2026-01-01"),
    ("26-01-01", "2026-01-01"),
    ("26/01/01", "2026-01-01"),
    ("abcdefgh", None),
    ("20261301", None),
    ("260132", None),
])
def test_normalize_date(value, expected):
    assert normalize_date(value) == expected
```

---

## test_exif_reader.py 구조

```python
from pathlib import Path
import pytest
from app.core.exif_reader import get_shoot_date
import datetime

FIXTURES = Path(__file__).parent / "fixtures"

def test_datetime_original():
    result = get_shoot_date(FIXTURES / "sample_with_exif.jpg")
    assert result == datetime.date(2026, 1, 15)

def test_fallback_to_digitized():
    result = get_shoot_date(FIXTURES / "sample_digitized.jpg")
    assert result == datetime.date(2026, 2, 20)

def test_filename_parse():
    result = get_shoot_date(FIXTURES / "20260115_photo.jpg")
    assert result == datetime.date(2026, 1, 15)

def test_no_date_returns_none():
    result = get_shoot_date(FIXTURES / "sample_no_exif.jpg")
    assert result is None
```

---

## test_duplicate_handler.py 구조

```python
import pytest
from app.core.duplicate_handler import get_base_name

@pytest.mark.parametrize("filename,expected", [
    ("a(1).jpg", "a.jpg"),
    ("IMG_1234(2).JPG", "IMG_1234.JPG"),
    ("a.jpg", "a.jpg"),
    ("(album)(1).jpg", "(album).jpg"),
])
def test_get_base_name(filename, expected):
    assert get_base_name(filename) == expected
```

---

## test_calendar_parser.py 구조

```python
import datetime
from pathlib import Path
from app.core.calendar_parser import parse_ics

FIXTURES = Path(__file__).parent / "fixtures"

def test_basic_parse():
    events = parse_ics(FIXTURES / "sample.ics", None, None, "_")
    assert len(events) >= 2

def test_filter_range():
    events = parse_ics(FIXTURES / "sample.ics",
                       datetime.date(2026, 1, 1), datetime.date(2026, 1, 9), "_")
    # 오사카여행(1/10~) 제외
    for e in events:
        assert e.start_date <= "2026-01-09"

def test_filter_boundary_inclusive():
    events = parse_ics(FIXTURES / "sample.ics",
                       datetime.date(2026, 1, 10), datetime.date(2026, 1, 15), "_")
    names = [e.folder_name for e in events]
    assert any("오사카여행" in n for n in names)

def test_no_filter_returns_all():
    events = parse_ics(FIXTURES / "sample.ics", None, None, "_")
    assert len(events) >= 2  # 병합 후 오사카 포함

def test_merge_contained():
    # 일본여행(1/1~1/4) 안에 도쿄관광(1/2~1/3) 포함 → 병합
    events = parse_ics(FIXTURES / "sample.ics", None, None, "_")
    merged = [e for e in events if "일본여행" in e.folder_name and "도쿄관광" in e.folder_name]
    assert len(merged) == 1

def test_sep_text():
    events = parse_ics(FIXTURES / "sample.ics", None, None, "-")
    for e in events:
        assert " " not in e.folder_name
```

---

## 완료 체크리스트

- [✅] tests/fixtures/sample.ics
- [✅] tests/fixtures/sample_with_exif.jpg (piexif로 생성)
- [✅] tests/fixtures/sample_digitized.jpg
- [✅] tests/fixtures/sample_no_exif.jpg
- [✅] tests/fixtures/20260115_photo.jpg
- [✅] tests/test_date_utils.py
- [✅] tests/test_exif_reader.py
- [✅] tests/test_duplicate_handler.py
- [✅] tests/test_calendar_parser.py
- [✅] pytest tests/ 전체 통과 (41 passed)
