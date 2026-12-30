import datetime
from app.core.date_utils import parse_flexible_date
from app.core.plan import FolderKind, Schedule, new_schedule_id

_FORBIDDEN = frozenset('\\/:*?"<>|')


def schedules_to_text(schedules: list[Schedule]) -> str:
    # 일정 행을 탭 구분 텍스트로 변환 (시작일, 종료일, 이름). 엑셀/텍스트 편집기에 그대로 붙여넣을 수 있음. 월 폴더는 제외
    lines = [f"{s.start.isoformat()}\t{s.end.isoformat()}\t{s.name}" for s in schedules if s.kind == FolderKind.EVENT and s.start and s.end]
    return "\n".join(lines)


def parse_schedule_text(text: str, default_year: int | None = None) -> tuple[list[Schedule], int]:
    # 탭 구분 텍스트(엑셀 복사 포함)를 일정으로 변환. (일정 목록, 해석하지 못해 건너뛴 줄 수) 반환
    # 허용 형태: `시작일\t종료일\t이름`, `시작일\t이름`, `날짜` (종료일이 없으면 시작일과 같음)
    schedules: list[Schedule] = []
    skipped = 0
    for raw in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if not raw.strip():
            continue
        fields = [f.strip() for f in raw.split("\t")]
        start = parse_flexible_date(fields[0], default_year)
        if start is None:
            skipped += 1
            continue
        end = start
        name = ""
        rest = fields[1:]
        if rest:
            second = parse_flexible_date(rest[0], default_year) if rest[0] else None
            if second is not None:
                end = second
                name = " ".join(f for f in rest[1:] if f)
            elif rest[0] == "" and len(rest) > 1:
                name = " ".join(f for f in rest[1:] if f)   # 종료일 칸이 빈 경우
            else:
                name = " ".join(f for f in rest if f)
        if end < start:
            skipped += 1
            continue
        name = "".join(c for c in name if c not in _FORBIDDEN)
        schedules.append(Schedule(new_schedule_id(), FolderKind.EVENT, name, start, end))
    return schedules, skipped
