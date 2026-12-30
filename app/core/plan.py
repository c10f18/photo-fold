import datetime
import re
import uuid
from dataclasses import dataclass, field, replace
from enum import Enum, IntEnum
from pathlib import Path
from typing import Callable
from app.core.date_utils import format_date_component
from app.core.exif_reader import DateSource, ShotDate
from app.core.scanner import PhotoRecord, ScanDiff, effective_dates

UNCLASSIFIED_ID = "unclassified"
_DATE_PREFIX = "date:"
_UNPLACEABLE = (DateSource.CTIME, DateSource.NONE)


class FolderKind(str, Enum):
    EVENT = "event"
    MONTH = "month"


class Granularity(IntEnum):
    # 날짜 폴더가 구분하는 가장 세밀한 단위
    YEAR = 1
    MONTH = 2
    DAY = 3


@dataclass(frozen=True)
class Schedule:
    id: str
    kind: FolderKind
    name: str
    start: datetime.date | None = None   # EVENT 범위 시작
    end: datetime.date | None = None     # EVENT 범위 종료
    month: datetime.date | None = None   # MONTH 해당 월의 1일


@dataclass(frozen=True)
class PlanSettings:
    level: int
    date_fmts: tuple[str, str, str]
    sep_block: str
    sep_range: str
    unclassified_name: str


@dataclass(frozen=True)
class ModelState:
    # 되돌리기 스냅샷 단위 (사진 목록은 포함하지 않음)
    schedules: tuple[Schedule, ...]
    overrides: dict[Path, str]           # 사진 → 폴더 ID (일정 ID / date:... / unclassified)
    settings: PlanSettings
    seen_months: frozenset[datetime.date]
    seen_days: frozenset[datetime.date] = frozenset()   # 하루짜리 기본 일정을 이미 만든 날 (지운 날은 다시 만들지 않음)


@dataclass
class FolderNode:
    id: str
    label: str
    parts: tuple[str, ...]               # 타겟 기준 상대 경로
    droppable: bool = False
    photos: list[Path] = field(default_factory=list)
    children: list["FolderNode"] = field(default_factory=list)

    @property
    def count(self) -> int:
        return len(self.photos) + sum(c.count for c in self.children)

    def all_photos(self) -> list[Path]:
        return self.photos + [p for c in self.children for p in c.all_photos()]


@dataclass(frozen=True)
class PlanItem:
    src: Path
    dest_dir: Path
    folder_id: str


@dataclass
class ExecutionPlan:
    items: list[PlanItem]
    folders: list[tuple[tuple[str, ...], list[Path]]]   # (상대 경로, 사진 목록) 빈 폴더 포함


def format_granularity(settings: PlanSettings) -> Granularity:
    # 현재 레벨 구성에서 날짜 폴더가 구분하는 가장 세밀한 단위
    fmts = settings.date_fmts[:settings.level]
    if any("d" in f for f in fmts):
        return Granularity.DAY
    if any("m" in f for f in fmts):
        return Granularity.MONTH
    return Granularity.YEAR


def events_applicable(settings: PlanSettings) -> bool:
    # 일정/월 폴더는 최하위 형식에 일(day)이 있을 때만 적용
    return "d" in settings.date_fmts[settings.level - 1]


def date_folder_id(date: datetime.date, gran: Granularity) -> str:
    if gran == Granularity.DAY:
        return _DATE_PREFIX + date.isoformat()
    if gran == Granularity.MONTH:
        return _DATE_PREFIX + f"{date.year:04d}-{date.month:02d}"
    return _DATE_PREFIX + f"{date.year:04d}"


def parse_date_folder_id(folder_id: str) -> tuple[datetime.date, Granularity] | None:
    if not folder_id.startswith(_DATE_PREFIX):
        return None
    body = folder_id[len(_DATE_PREFIX):]
    try:
        if len(body) == 10:
            return datetime.date.fromisoformat(body), Granularity.DAY
        if len(body) == 7:
            return datetime.date(int(body[:4]), int(body[5:7]), 1), Granularity.MONTH
        if len(body) == 4:
            return datetime.date(int(body), 1, 1), Granularity.YEAR
    except ValueError:
        return None
    return None


def _natural_key(label: str) -> list[tuple[int, int, str]]:
    # 숫자 덩어리는 크기로 비교 (m/d 형식의 1, 2, 10 정렬용)
    return [(0, int(p), "") if p.isdigit() else (1, 0, p) for p in re.split(r"(\d+)", label) if p]


def new_schedule_id() -> str:
    return "ev:" + uuid.uuid4().hex[:8]


def _date_parts(date: datetime.date, settings: PlanSettings) -> tuple[str, ...]:
    return tuple(format_date_component(date, settings.date_fmts[i]) for i in range(settings.level))


def event_folder_name(schedule: Schedule, settings: PlanSettings) -> str:
    # 날짜범위(최하위 레벨 포맷) + sep_block + 이름
    fmt = settings.date_fmts[settings.level - 1]
    assert schedule.start is not None and schedule.end is not None
    prefix = format_date_component(schedule.start, fmt)
    if schedule.end != schedule.start:
        prefix += settings.sep_range + format_date_component(schedule.end, fmt)
    return f"{prefix}{settings.sep_block}{schedule.name}" if schedule.name else prefix


def month_folder_name(schedule: Schedule, settings: PlanSettings) -> str:
    # 접두어는 최하위 레벨 날짜 형식을 따르고 일 자리만 0으로 채움 (예: yymmdd → 260900, mmdd → 0900, dd → 00)
    assert schedule.month is not None
    fmt = settings.date_fmts[settings.level - 1]
    prefix = format_date_component(schedule.month, fmt, zero_day=True)
    return f"{prefix}{settings.sep_block}{schedule.name}" if schedule.name else prefix


def schedule_parts(schedule: Schedule, settings: PlanSettings) -> tuple[str, ...]:
    # 일정/월 폴더는 최하위 날짜 레벨을 대체하며, 상위 레벨은 시작일(월 폴더는 해당 월) 기준
    anchor = schedule.start if schedule.kind == FolderKind.EVENT else schedule.month
    assert anchor is not None
    parent = _date_parts(anchor, settings)[:settings.level - 1]
    name = event_folder_name(schedule, settings) if schedule.kind == FolderKind.EVENT else month_folder_name(schedule, settings)
    return parent + (name,)


def is_placeholder(schedule: Schedule) -> bool:
    # 이름 없는 하루짜리 일정 = 자동 분류가 만드는 날짜 폴더의 일정 목록 쪽 모습. 이름을 쓰면 일반 일정이 됨
    return schedule.kind == FolderKind.EVENT and not schedule.name and schedule.start is not None and schedule.start == schedule.end


def overlap_warnings(schedules: tuple[Schedule, ...]) -> dict[str, list[str]]:
    # 기간이 겹치는 일정 ID → 겹치는 상대 일정 ID 목록 (경고용, 실행을 막지 않음). 기본 하루 일정은 제외
    events = [s for s in schedules if s.kind == FolderKind.EVENT and s.start and s.end and not is_placeholder(s)]
    result: dict[str, list[str]] = {}
    for i, a in enumerate(events):
        for b in events[i + 1:]:
            if a.start <= b.end and b.start <= a.end:
                result.setdefault(a.id, []).append(b.id)
                result.setdefault(b.id, []).append(a.id)
    return result


def default_month_name(month: datetime.date) -> str:
    return f"{month.month}월 일상"


def ensure_month_schedules(
    state: ModelState,
    dates: list[datetime.date],
    name_fn: Callable[[datetime.date], str] = default_month_name,
) -> ModelState:
    # 아직 본 적 없는 달에 대해 월 폴더를 기본 생성 (사용자가 지운 월은 seen_months로 재생성 방지)
    months = sorted({d.replace(day=1) for d in dates} - state.seen_months)
    if not months:
        return state
    added = tuple(Schedule(f"month:{m.year:04d}-{m.month:02d}", FolderKind.MONTH, name_fn(m), month=m) for m in months)
    return replace(state, schedules=state.schedules + added, seen_months=state.seen_months | frozenset(months))


def ensure_day_schedules(state: ModelState, dates: list[datetime.date]) -> ModelState:
    # 사진이 있는 각 날짜마다 이름 없는 하루짜리 일정을 기본 생성 (일정 목록과 폴더 트리를 항상 같은 폴더로 맞추기 위함)
    days = sorted(set(dates) - state.seen_days)
    if not days:
        return state
    added = tuple(Schedule(f"day:{d.isoformat()}", FolderKind.EVENT, "", d, d) for d in days)
    return replace(state, schedules=state.schedules + added, seen_days=state.seen_days | frozenset(days))


class PlanModel:
    def __init__(self, records: list[PhotoRecord], settings: PlanSettings, group_duplicates: bool = True, tolerance_days: int = 7, auto_month_folders: bool = True, auto_day_folders: bool = False) -> None:
        self.photos: dict[Path, PhotoRecord] = {r.path: r for r in records}
        self.new_paths: set[Path] = set()
        self._group = group_duplicates
        self._tolerance = tolerance_days
        self._auto_month = auto_month_folders
        self._auto_day = auto_day_folders
        self.dates: dict[Path, ShotDate] = {}
        self.state = ModelState((), {}, settings, frozenset())
        self._refresh_dates()
        self._ensure_months()

    # --- 날짜/스냅샷 ---
    def _refresh_dates(self) -> None:
        self.dates = effective_dates(list(self.photos.values()), self._group, self._tolerance)

    def _ensure_months(self) -> None:
        if self._auto_month:
            self.state = ensure_month_schedules(self.state, self._known_dates())
        if self._auto_day:
            self.state = ensure_day_schedules(self.state, self._known_dates())

    def _known_dates(self) -> list[datetime.date]:
        return [s.date for s in self.dates.values() if s.date and s.source not in _UNPLACEABLE]

    def photo_months(self) -> list[datetime.date]:
        # 날짜를 믿을 수 있는 사진이 있는 달(1일) 목록
        return sorted({d.replace(day=1) for d in self._known_dates()})

    def snapshot(self) -> ModelState:
        return replace(self.state, overrides=dict(self.state.overrides))

    def restore(self, state: ModelState) -> None:
        self.state = replace(state, overrides=dict(state.overrides))

    # --- 일정 편집 ---
    def add_schedule(self, schedule: Schedule) -> None:
        self.state = replace(self.state, schedules=self.state.schedules + (schedule,))

    def update_schedule(self, schedule: Schedule) -> None:
        self.state = replace(self.state, schedules=tuple(schedule if s.id == schedule.id else s for s in self.state.schedules))

    def delete_schedule(self, schedule_id: str) -> None:
        overrides = {p: t for p, t in self.state.overrides.items() if t != schedule_id}
        self.state = replace(self.state, schedules=tuple(s for s in self.state.schedules if s.id != schedule_id), overrides=overrides)

    def set_settings(self, settings: PlanSettings) -> None:
        self.state = replace(self.state, settings=settings)

    # --- 사진 이동 (수동 지정) ---
    def move_photos(self, paths: list[Path], target_id: str) -> None:
        # 이미 같은 폴더에 수동 지정되어 있으면 유지해 더 세밀한 지정 정보를 잃지 않음
        overrides = dict(self.state.overrides)
        for path in paths:
            if path not in self.photos:
                continue
            current = overrides.get(path)
            if current is not None and self._resolve_override(current) == self._resolve_override(target_id):
                continue
            overrides[path] = target_id
        self.state = replace(self.state, overrides=overrides)

    def _resolve_override(self, target_id: str) -> str | None:
        # 수동 지정 대상이 현재 설정에서 유효하면 실제 폴더 ID, 아니면 None(일시 무시)
        settings = self.state.settings
        if target_id == UNCLASSIFIED_ID:
            return UNCLASSIFIED_ID
        parsed = parse_date_folder_id(target_id)
        if parsed is not None:
            date, stored = parsed
            current = format_granularity(settings)
            return date_folder_id(date, current) if stored >= current else None
        if events_applicable(settings) and any(s.id == target_id for s in self.state.schedules):
            return target_id
        return None

    def paused_override_count(self) -> int:
        # 현재 형식에서는 적용되지 않아 일시 무시 중인 수동 지정 건수 (상태바 안내용)
        return sum(1 for p, target in self.state.overrides.items() if p in self.photos and self._resolve_override(target) is None)

    # --- 스캔 이후 변경 반영 ---
    def apply_diff(self, diff: ScanDiff, records: list[PhotoRecord]) -> None:
        # 추가/수정된 파일의 레코드를 반영하고 삭제된 파일은 수동 지정과 함께 제거 (일정/레벨/수동 지정은 유지)
        for path in diff.removed:
            self.photos.pop(path, None)
            self.new_paths.discard(path)
        overrides = {p: t for p, t in self.state.overrides.items() if p not in set(diff.removed)}
        for rec in records:
            self.photos[rec.path] = rec
        self.new_paths.update(diff.added)
        self.state = replace(self.state, overrides=overrides)
        self._refresh_dates()
        self._ensure_months()

    # --- 분류 ---
    def assign(self) -> dict[Path, str]:
        # 사진 → 폴더 ID. 수동 지정 > 미분류(ctime/none) > 일정(좁은 범위 우선) > 날짜 폴더
        settings = self.state.settings
        gran = format_granularity(settings)
        events = []
        if events_applicable(settings):
            events = [(i, s) for i, s in enumerate(self.state.schedules) if s.kind == FolderKind.EVENT and s.start and s.end]
        result: dict[Path, str] = {}
        for path in self.photos:
            override = self.state.overrides.get(path)
            resolved = self._resolve_override(override) if override else None
            if resolved is not None:
                result[path] = resolved
                continue
            shot = self.dates[path]
            if shot.date is None or shot.source in _UNPLACEABLE:
                result[path] = UNCLASSIFIED_ID
                continue
            hits = [(is_placeholder(s), s.end - s.start, i, s) for i, s in events if s.start <= shot.date <= s.end]
            if hits:
                result[path] = min(hits, key=lambda h: h[:3])[3].id   # 이름 있는 일정이 우선, 그다음 좁은 범위, 같으면 위쪽 행
            else:
                result[path] = date_folder_id(shot.date, gran)
        return result

    def build_tree(self) -> FolderNode:
        settings = self.state.settings
        gran = format_granularity(settings)
        assigned = self.assign()
        root = FolderNode("root", "", ())
        dirs: dict[tuple[str, ...], FolderNode] = {(): root}

        def parent_of(parts: tuple[str, ...]) -> FolderNode:
            for i in range(1, len(parts)):
                key = parts[:i]
                if key not in dirs:
                    node = FolderNode("dir:" + "/".join(key), key[-1], key)
                    dirs[key[:-1]].children.append(node)
                    dirs[key] = node
            return dirs[parts[:-1]]

        leaves: dict[str, FolderNode] = {}

        def leaf(folder_id: str, parts: tuple[str, ...]) -> FolderNode:
            if folder_id not in leaves:
                node = FolderNode(folder_id, parts[-1], parts, droppable=True)
                parent_of(parts).children.append(node)
                leaves[folder_id] = node
            return leaves[folder_id]

        leaf(UNCLASSIFIED_ID, (settings.unclassified_name,))
        if events_applicable(settings):
            for s in self.state.schedules:
                leaf(s.id, schedule_parts(s, settings))
        for path, folder_id in assigned.items():
            if folder_id not in leaves:
                parsed = parse_date_folder_id(folder_id)
                assert parsed is not None
                leaf(folder_id, _date_parts(parsed[0], settings))
            leaves[folder_id].photos.append(path)

        def sort_children(node: FolderNode) -> None:
            node.children.sort(key=lambda n: _natural_key(n.label))
            for c in node.children:
                sort_children(c)
        sort_children(root)
        return root

    def to_execution_plan(self, target_dir: Path) -> ExecutionPlan:
        tree = self.build_tree()
        items: list[PlanItem] = []
        folders: list[tuple[tuple[str, ...], list[Path]]] = []

        def walk(node: FolderNode) -> None:
            # 미분류는 사진이 있을 때만 폴더로 취급 (일정/월 폴더와 달리 빈 폴더로 만들지 않음)
            if node.id != "root" and node.droppable and (node.photos or node.id != UNCLASSIFIED_ID):
                folders.append((node.parts, sorted(node.photos)))
                items.extend(PlanItem(p, target_dir.joinpath(*node.parts), node.id) for p in sorted(node.photos))
            for c in node.children:
                walk(c)

        walk(tree)
        return ExecutionPlan(items, folders)
