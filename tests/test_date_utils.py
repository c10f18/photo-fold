import pytest
from app.core.date_utils import normalize_date, format_date_component
import datetime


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
def test_normalize_date(value: str, expected: str | None) -> None:
    assert normalize_date(value) == expected


@pytest.mark.parametrize("fmt,expected", [
    ("yyyy", "2026"),
    ("yy", "26"),
    ("yyyymm", "202601"),
    ("yymm", "2601"),
    ("yyyy-mm", "2026-01"),
    ("yy-mm", "26-01"),
    ("yymmdd", "260105"),
    ("yyyymmdd", "20260105"),
    ("yy-mm-dd", "26-01-05"),
    ("yyyy-mm-dd", "2026-01-05"),
    ("mm.dd.yy", "01.05.26"),
    ("mm", "01"),
    ("m", "1"),
    ("mmdd", "0105"),
    ("mm-dd", "01-05"),
    ("dd", "05"),
    ("d", "5"),
])
def test_format_date_component(fmt: str, expected: str) -> None:
    d = datetime.date(2026, 1, 5)
    assert format_date_component(d, fmt) == expected
