import datetime
from app.core.date_utils import parse_flexible_date
from app.core.plan import FolderKind, Schedule
from app.core.schedule_text import parse_schedule_text, schedules_to_text

D = datetime.date


def test_flexible_date_accepts_many_formats() -> None:
    for text in ("20260105", "260105", "2026-01-05", "2026.1.5", "26-1-5", "2026/01/05", "1/5/2026", "2026년 1월 5일", " 2026 1 5 "):
        assert parse_flexible_date(text) == D(2026, 1, 5), text


def test_flexible_date_without_year_needs_default_year() -> None:
    assert parse_flexible_date("1/5") is None
    assert parse_flexible_date("0105") is None
    assert parse_flexible_date("1/5", 2026) == D(2026, 1, 5)
    assert parse_flexible_date("0105", 2026) == D(2026, 1, 5)


def test_flexible_date_rejects_invalid() -> None:
    for text in ("", "abc", "2026-13-01", "2026-02-30", "12345"):
        assert parse_flexible_date(text, 2026) is None, text


def test_copy_then_paste_round_trips_events_and_skips_month_rows() -> None:
    rows = [Schedule("a", FolderKind.EVENT, "일본여행", D(2026, 1, 1), D(2026, 1, 4)),
            Schedule("m", FolderKind.MONTH, "1월 일상", month=D(2026, 1, 1)),
            Schedule("b", FolderKind.EVENT, "하루", D(2026, 2, 3), D(2026, 2, 3))]
    text = schedules_to_text(rows)
    assert text.count("\n") == 1
    parsed, skipped = parse_schedule_text(text)
    assert skipped == 0
    assert [(s.name, s.start, s.end) for s in parsed] == [("일본여행", D(2026, 1, 1), D(2026, 1, 4)), ("하루", D(2026, 2, 3), D(2026, 2, 3))]
    assert len({s.id for s in parsed} | {"a", "b"}) == 4   # 붙여넣기는 새 ID를 받음


def test_paste_accepts_excel_variants_and_counts_skipped_lines() -> None:
    text = "2026.1.1\t2026.1.4\t일본/여행\r\n2026-02-05\t당일치기\r\n\r\n메모만 있는 줄\r\n3/1\t3/3\t봄"
    parsed, skipped = parse_schedule_text(text, default_year=2026)
    assert skipped == 1
    assert [(s.name, s.start, s.end) for s in parsed] == [("일본여행", D(2026, 1, 1), D(2026, 1, 4)), ("당일치기", D(2026, 2, 5), D(2026, 2, 5)), ("봄", D(2026, 3, 1), D(2026, 3, 3))]


def test_paste_skips_reversed_range() -> None:
    parsed, skipped = parse_schedule_text("2026-01-05\t2026-01-01\t거꾸로")
    assert parsed == [] and skipped == 1
