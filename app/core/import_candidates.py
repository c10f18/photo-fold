import datetime
from dataclasses import dataclass, replace
from enum import Enum
from app.core.calendar_parser import ParsedEvent
from app.core.plan import FolderKind, Schedule, new_schedule_id


class ImportStatus(str, Enum):
    NEW = "new"              # 새 일정으로 추가
    OVERWRITE = "overwrite"  # 기간이 같은 기존 일정의 이름을 교체


@dataclass(frozen=True)
class ImportCandidate:
    schedule: Schedule       # 덮어쓰기면 기존 일정의 ID를 그대로 가짐
    status: ImportStatus


def build_candidates(events: list[ParsedEvent], existing: tuple[Schedule, ...]) -> list[ImportCandidate]:
    # ICS 이벤트를 가져오기 후보로 변환 (시작일 순 정렬, 기간이 같은 기존 일정이 있으면 덮어쓰기)
    by_range: dict[tuple[datetime.date, datetime.date], Schedule] = {}
    for s in existing:
        if s.kind == FolderKind.EVENT and s.start and s.end:
            by_range.setdefault((s.start, s.end), s)

    result: list[ImportCandidate] = []
    for ev in events:
        start = datetime.date.fromisoformat(ev.start_date)
        end = datetime.date.fromisoformat(ev.end_date)
        match = by_range.get((start, end))
        if match is not None:
            result.append(ImportCandidate(replace(match, name=ev.folder_name), ImportStatus.OVERWRITE))
        else:
            result.append(ImportCandidate(Schedule(new_schedule_id(), FolderKind.EVENT, ev.folder_name, start, end), ImportStatus.NEW))
    return sorted(result, key=lambda c: (c.schedule.start, c.schedule.end))
