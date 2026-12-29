import datetime
from pathlib import Path
from app.core.calendar_parser import parse_ics


FIXTURES = Path(__file__).parent / "fixtures"


def test_basic_parse() -> None:
    # 기본 파싱: 이벤트 수 확인 (병합 후 최소 2개)
    events = parse_ics(FIXTURES / "sample.ics", None, None, "_")
    assert len(events) >= 2


def test_filter_range() -> None:
    # 필터 범위 내 이벤트만 반환 (오사카여행 1/10~ 제외)
    events = parse_ics(FIXTURES / "sample.ics", datetime.date(2026, 1, 1), datetime.date(2026, 1, 9), "_")
    for e in events:
        assert e.start_date <= "2026-01-09"


def test_filter_boundary_inclusive() -> None:
    # 경계 날짜 inclusive 포함
    events = parse_ics(FIXTURES / "sample.ics", datetime.date(2026, 1, 10), datetime.date(2026, 1, 15), "_")
    names = [e.folder_name for e in events]
    assert any("오사카여행" in n for n in names)


def test_no_filter_returns_all() -> None:
    # 필터 미설정 시 전체 이벤트 반환
    events = parse_ics(FIXTURES / "sample.ics", None, None, "_")
    # 병합 후 일본여행+도쿄관광, 오사카여행 최소 2개
    assert len(events) >= 2


def test_merge_contained() -> None:
    # 일본여행(1/1~1/4) 안에 도쿄관광(1/2~1/3) 포함 → 병합된 단일 행
    events = parse_ics(FIXTURES / "sample.ics", None, None, "_")
    merged = [e for e in events if "일본여행" in e.folder_name and "도쿄관광" in e.folder_name]
    assert len(merged) == 1


def test_sep_text() -> None:
    # sep_text "-" 적용: 폴더명 내 공백 없음
    events = parse_ics(FIXTURES / "sample.ics", None, None, "-")
    for e in events:
        assert " " not in e.folder_name


def test_start_end_dates() -> None:
    # 일본여행: DTEND 20260105(익일) → end_date는 2026-01-04
    events = parse_ics(FIXTURES / "sample.ics", None, None, "_")
    japan = [e for e in events if "일본여행" in e.folder_name]
    assert len(japan) == 1
    assert japan[0].start_date == "2026-01-01"
    assert japan[0].end_date == "2026-01-04"


def test_no_merge_keeps_contained_events_separate() -> None:
    # 병합 해제 시 포함 관계 이벤트(일본여행 ⊇ 도쿄관광)가 각각 별도 항목으로 반환됨
    events = parse_ics(FIXTURES / "sample.ics", None, None, "_", merge_contained=False)
    names = {e.folder_name: (e.start_date, e.end_date) for e in events}
    assert names["일본여행"] == ("2026-01-01", "2026-01-04")
    assert names["도쿄관광"] == ("2026-01-02", "2026-01-03")
    assert len(events) == 3
