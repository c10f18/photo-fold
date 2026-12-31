import threading
from dataclasses import dataclass
from pathlib import Path
from app.config import AppConfig
from app.core.exif_reader import DATE_BASIS_SHOT
from app.core.history import History
from app.core.organizer import ExecuteOptions, PlanHeader, schedule_from_entry
from app.core.plan import ExecutionPlan, FolderNode, ModelState, PlanModel, PlanSettings, Schedule, UNCLASSIFIED_ID
from app.i18n import t
from app.core.scanner import FileStamp, PhotoRecord, ScanDiff, diff_listing, list_files, read_records


class SourceUnavailable(Exception):
    # 소스 폴더에 접근할 수 없음 (삭제/드라이브 분리)
    pass


@dataclass
class ChangeCheck:
    # 소스 폴더 재확인 결과 (모델에는 아직 반영되지 않음)
    diff: ScanDiff
    listing: dict[Path, FileStamp]
    records: list[PhotoRecord]   # 추가/수정된 파일의 촬영일 판정 결과


class EditorSession:
    # 편집 화면 한 판의 상태: 가상 분류 모델 + 되돌리기 기록 + 마지막 소스 목록
    def __init__(
        self,
        source_dir: Path,
        target_dir: Path,
        exts: frozenset[str],
        listing: dict[Path, FileStamp],
        records: list[PhotoRecord],
        settings: PlanSettings,
        options: ExecuteOptions,
        schedules: tuple[Schedule, ...] = (),
        date_basis: str = DATE_BASIS_SHOT,
    ) -> None:
        self.date_basis = date_basis
        self.source_dir = source_dir
        self.target_dir = target_dir
        self.exts = exts
        self.listing = listing
        self.options = options
        self.model = PlanModel(records, settings, auto_month_folders=False, auto_day_folders=True)
        for schedule in schedules:
            self.model.add_schedule(schedule)
        self.history: History[ModelState] = History()

    @classmethod
    def from_config(cls, config: AppConfig, listing: dict[Path, FileStamp], records: list[PhotoRecord]) -> "EditorSession":
        # 설정 화면의 값을 초기값으로 편집 세션 구성 (설정 화면의 폴더 목록은 초기 일정이 됨)
        fmts = (config.date_fmt_l1, config.date_fmt_l2, config.date_fmt_l3)
        settings = PlanSettings(config.folder_level, fmts, config.sep_block, config.sep_range, t("folder_unclassified"))
        options = ExecuteOptions(config.delete_source, config.overwrite_duplicates, config.keep_empty_folders)
        schedules = tuple(sch for sch in (schedule_from_entry(e) for e in config.folder_entries) if sch is not None)
        exts = frozenset(e.lower() for e in config.selected_exts)
        return cls(Path(config.source_dir), Path(config.target_dir), exts, listing, records, settings, options, schedules, config.date_basis)

    # --- 변경 (모두 되돌리기 1단계로 기록) ---
    def _commit(self, mutate) -> None:
        before = self.model.snapshot()
        mutate()
        self.history.push(before)

    def add_schedule(self, schedule: Schedule) -> None:
        self._commit(lambda: self.model.add_schedule(schedule))

    def update_schedule(self, schedule: Schedule) -> None:
        self._commit(lambda: self.model.update_schedule(schedule))

    def delete_schedule(self, schedule_id: str) -> None:
        self._commit(lambda: self.model.delete_schedule(schedule_id))

    def delete_schedules(self, schedule_ids: list[str]) -> None:
        # 여러 행 삭제를 되돌리기 1단계로 처리
        def apply() -> None:
            for sid in schedule_ids:
                self.model.delete_schedule(sid)
        if schedule_ids:
            self._commit(apply)

    def move_photos(self, paths: list[Path], target_id: str) -> None:
        self._commit(lambda: self.model.move_photos(paths, target_id))

    def set_settings(self, settings: PlanSettings) -> None:
        if settings != self.model.state.settings:
            self._commit(lambda: self.model.set_settings(settings))

    def import_schedules(self, items: list[Schedule]) -> None:
        # 가져오기 한 번을 되돌리기 1단계로 처리 (기존 ID와 같으면 덮어쓰기)
        def apply() -> None:
            existing = {s.id for s in self.model.state.schedules}
            for item in items:
                if item.id in existing:
                    self.model.update_schedule(item)
                else:
                    self.model.add_schedule(item)
        self._commit(apply)

    # --- 되돌리기 ---
    @property
    def can_undo(self) -> bool:
        return self.history.can_undo

    @property
    def can_redo(self) -> bool:
        return self.history.can_redo

    @property
    def dirty(self) -> bool:
        # 편집 내용을 버리고 나갈 때 확인이 필요한지 (되돌릴 수 있는 변경이 있으면 true)
        return self.history.can_undo

    def undo(self) -> bool:
        state = self.history.undo(self.model.snapshot())
        if state is None:
            return False
        self.model.restore(state)
        return True

    def redo(self) -> bool:
        state = self.history.redo(self.model.snapshot())
        if state is None:
            return False
        self.model.restore(state)
        return True

    # --- 소스 폴더 변경 감지 ---
    def detect_changes(self, cancel: threading.Event | None = None) -> ChangeCheck | None:
        # 백그라운드 스레드용: 목록만 비교하고 추가/수정 파일만 촬영일을 판정함 (모델은 건드리지 않음)
        if not self.source_dir.is_dir():
            raise SourceUnavailable(str(self.source_dir))
        listing = list_files(self.source_dir, self.exts)
        diff = diff_listing(self.listing, listing)
        if not diff.changed:
            return None
        records = read_records(diff.added + diff.modified, listing, cancel=cancel, basis=self.date_basis)
        return ChangeCheck(diff, listing, records)

    def apply_changes(self, check: ChangeCheck) -> None:
        # UI 스레드용: 감지 결과를 모델에 반영 (되돌리기 기록에는 남기지 않음)
        self.model.apply_diff(check.diff, check.records)
        self.listing = check.listing

    # --- 실행 ---
    def summary(self) -> tuple[int, int, int]:
        # 실행 확인용 요약: (사진 수, 사진이 들어갈 폴더 수, 미분류 사진 수)
        folders = 0
        unclassified = 0

        def walk(node: FolderNode) -> None:
            nonlocal folders, unclassified
            if node.droppable and node.photos:
                if node.id == UNCLASSIFIED_ID:
                    unclassified = len(node.photos)
                else:
                    folders += 1
            for child in node.children:
                walk(child)

        walk(self.model.build_tree())
        return len(self.model.photos), folders, unclassified

    def to_execution(self, target_dir: Path | None = None, options: ExecuteOptions | None = None) -> tuple[ExecutionPlan, PlanHeader, ExecuteOptions]:
        # 실행 직전에 고른 타겟 폴더/옵션이 있으면 세션에 반영함
        if target_dir is not None:
            self.target_dir = target_dir
        if options is not None:
            self.options = options
        settings = self.model.state.settings
        mode = "이동" if self.options.delete_source else "복사"
        header = PlanHeader(self.source_dir, self.target_dir, settings.level, settings.date_fmts, settings.sep_block, settings.sep_range, mode)
        return self.model.to_execution_plan(self.target_dir), header, self.options
