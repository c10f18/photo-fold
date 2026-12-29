import datetime
from dataclasses import dataclass
from pathlib import Path
from icalendar import Calendar, Event


@dataclass
class ParsedEvent:
    start_date: str   # YYYY-MM-DD
    end_date: str     # YYYY-MM-DD
    folder_name: str


def _to_date(val: datetime.date | datetime.datetime) -> datetime.date:
    # datetime → date 변환
    if isinstance(val, datetime.datetime):
        return val.date()
    return val


_FORBIDDEN = frozenset('\\/:*?"<>|')


def _strip_forbidden(name: str) -> str:
    # 폴더명 사용 불가 문자 제거
    return "".join(c for c in name if c not in _FORBIDDEN)


def _apply_sep_text(name: str, sep_text: str) -> str:
    # 폴더명 내 공백을 sep_text로 치환
    if sep_text == "":
        return name
    return name.replace(" ", sep_text)


def parse_ics(
    path: Path,
    filter_start: datetime.date | None,
    filter_end: datetime.date | None,
    sep_text: str,
    sep_block: str = "_",
    merge_contained: bool = True,
) -> list[ParsedEvent]:
    # ICS 파일 파싱 → ParsedEvent 목록 반환 (merge_contained=False면 포함 관계 이벤트도 각각 별도 반환)
    with open(path, "rb") as f:
        cal = Calendar.from_ical(f.read())

    raw: list[tuple[datetime.date, datetime.date, str]] = []
    for component in cal.walk():
        if not isinstance(component, Event):
            continue
        dtstart_raw = component.get("DTSTART")
        if dtstart_raw is None:
            continue
        start = _to_date(dtstart_raw.dt)
        dtend_raw = component.get("DTEND")
        if dtend_raw is None:
            end = start
        else:
            # ICS DTEND는 종료 다음날이므로 -1일
            end = _to_date(dtend_raw.dt) - datetime.timedelta(days=1)
        if end < start:
            end = start
        summary = str(component.get("SUMMARY", ""))
        folder_name = _strip_forbidden(_apply_sep_text(summary, sep_text))

        # 기간 필터 적용 (경계 inclusive)
        if filter_start and end < filter_start:
            continue
        if filter_end and start > filter_end:
            continue

        raw.append((start, end, folder_name))

    # 포함 관계 이벤트 병합: A ⊇ B 이면 A 기간 유지, 폴더명 합성
    merged = _merge_contained(raw, sep_block) if merge_contained else sorted(raw, key=lambda e: (e[0], e[1]))

    return [ParsedEvent(
        start_date=s.strftime("%Y-%m-%d"),
        end_date=e.strftime("%Y-%m-%d"),
        folder_name=name,
    ) for s, e, name in merged]


def _merge_contained(
    events: list[tuple[datetime.date, datetime.date, str]],
    sep_block: str,
) -> list[tuple[datetime.date, datetime.date, str]]:
    # 포함 관계 이벤트 병합 (범위 넓은 순 정렬로 컨테이너 이벤트 먼저 처리)
    sorted_events = sorted(events, key=lambda e: (-(e[1] - e[0]).days, e[0]))
    absorbed: set[int] = set()
    result: list[tuple[datetime.date, datetime.date, str]] = []
    n = len(sorted_events)
    for i in range(n):
        if i in absorbed:
            continue
        a_start, a_end, a_name = sorted_events[i]
        combined_name = a_name
        for j in range(n):
            if i == j or j in absorbed:
                continue
            b_start, b_end, b_name = sorted_events[j]
            # A가 B를 완전히 포함하는지 확인
            if a_start <= b_start and b_end <= a_end:
                combined_name = combined_name + sep_block + b_name
                absorbed.add(j)
        result.append((a_start, a_end, combined_name))
    return result
