import datetime
from pathlib import Path
import pytest
from app.core.calendar_parser import ParsedEvent
from app.core.editor_session import EditorSession, SourceUnavailable
from app.core.import_candidates import ImportStatus, build_candidates
from app.core.organizer import ExecuteOptions
from app.core.plan import FolderKind, PlanSettings, Schedule
from app.core.scanner import list_files

D = datetime.date
SETTINGS = PlanSettings(1, ("yymmdd", "", ""), "_", "-", "미분류")
OPTIONS = ExecuteOptions(False, True, False)
EXTS = frozenset({".jpg"})


def make_session(source: Path, target: Path | None = None) -> EditorSession:
    from app.core.scanner import scan
    listing = list_files(source, EXTS)
    records = scan(source, EXTS)
    return EditorSession(source, target or source.parent / "out", EXTS, listing, records, SETTINGS, OPTIONS)


def write(path: Path, content: bytes = b"x") -> Path:
    path.write_bytes(content)
    return path


def event(sid: str, start: datetime.date, end: datetime.date, name: str = "여행") -> Schedule:
    return Schedule(sid, FolderKind.EVENT, name, start, end)


def test_edits_are_undoable_and_redo_cleared_by_new_edit(tmp_path: Path) -> None:
    write(tmp_path / "a.jpg")
    s = make_session(tmp_path)
    assert not s.dirty
    s.add_schedule(event("e1", D(2026, 1, 1), D(2026, 1, 2)))
    s.update_schedule(event("e1", D(2026, 1, 1), D(2026, 1, 3), "수정"))
    assert s.dirty
    assert next(x for x in s.model.state.schedules if x.id == "e1").name == "수정"
    assert s.undo()
    assert next(x for x in s.model.state.schedules if x.id == "e1").name == "여행"
    assert s.redo()
    assert next(x for x in s.model.state.schedules if x.id == "e1").name == "수정"
    s.undo()
    s.delete_schedule("e1")   # 새 변경이 생기면 다시 실행 기록은 사라짐
    assert not s.can_redo
    assert s.undo()
    assert any(x.id == "e1" for x in s.model.state.schedules)


def test_settings_change_is_undoable_and_same_value_is_not_recorded(tmp_path: Path) -> None:
    write(tmp_path / "a.jpg")
    s = make_session(tmp_path)
    s.set_settings(SETTINGS)
    assert not s.dirty
    s.set_settings(PlanSettings(1, ("yymm", "", ""), "_", "-", "미분류"))
    assert s.model.state.settings.date_fmts[0] == "yymm"
    s.undo()
    assert s.model.state.settings.date_fmts[0] == "yymmdd"


def test_import_is_single_undo_step_and_overwrites_same_range(tmp_path: Path) -> None:
    write(tmp_path / "a.jpg")
    s = make_session(tmp_path)
    s.add_schedule(event("e1", D(2026, 1, 1), D(2026, 1, 2), "옛이름"))
    events = [ParsedEvent("2026-01-01", "2026-01-02", "새이름"), ParsedEvent("2026-02-01", "2026-02-03", "추가")]
    candidates = build_candidates(events, s.model.state.schedules)
    assert [c.status for c in candidates] == [ImportStatus.OVERWRITE, ImportStatus.NEW]
    s.import_schedules([c.schedule for c in candidates])
    names = {x.name for x in s.model.state.schedules if x.kind == FolderKind.EVENT}
    assert names == {"새이름", "추가"}
    s.undo()
    names = {x.name for x in s.model.state.schedules if x.kind == FolderKind.EVENT}
    assert names == {"옛이름"}


def test_candidates_sorted_by_start_date() -> None:
    events = [ParsedEvent("2026-03-01", "2026-03-01", "c"), ParsedEvent("2026-01-01", "2026-01-01", "a")]
    assert [c.schedule.name for c in build_candidates(events, ())] == ["a", "c"]


def test_detect_changes_reflects_added_removed_without_touching_history(tmp_path: Path) -> None:
    a = write(tmp_path / "a.jpg")
    write(tmp_path / "b.jpg")
    s = make_session(tmp_path)
    s.add_schedule(event("e1", D(2026, 1, 1), D(2026, 1, 2)))
    assert s.detect_changes() is None
    a.unlink()
    c = write(tmp_path / "c.jpg")
    check = s.detect_changes()
    assert check is not None
    assert check.diff.removed == [a] and check.diff.added == [c]
    s.apply_changes(check)
    assert set(s.model.photos) == {tmp_path / "b.jpg", c}
    assert c in s.model.new_paths
    assert any(x.id == "e1" for x in s.model.state.schedules)   # 일정은 유지
    assert s.undo() is True and s.undo() is False               # 감지 반영은 되돌리기 단계가 아님
    assert s.detect_changes() is None                           # 반영 후에는 차이가 없음


def test_missing_source_raises_instead_of_looking_like_mass_delete(tmp_path: Path) -> None:
    src = tmp_path / "src"
    src.mkdir()
    write(src / "a.jpg")
    s = make_session(src)
    (src / "a.jpg").unlink()
    src.rmdir()
    with pytest.raises(SourceUnavailable):
        s.detect_changes()
    assert len(s.model.photos) == 1


def test_to_execution_uses_current_settings_and_mode(tmp_path: Path) -> None:
    write(tmp_path / "a.jpg")
    s = make_session(tmp_path)
    plan, header, options = s.to_execution()
    assert header.level == 1 and header.mode == "복사" and header.target_dir == s.target_dir
    assert options is OPTIONS


def test_paused_override_count_when_format_gets_finer(tmp_path: Path) -> None:
    write(tmp_path / "a.jpg")
    s = make_session(tmp_path)
    s.set_settings(PlanSettings(1, ("yymm", "", ""), "_", "-", "미분류"))
    s.move_photos([tmp_path / "a.jpg"], "date:2026-09")
    assert s.model.paused_override_count() == 0
    s.set_settings(SETTINGS)
    assert s.model.paused_override_count() == 1


def test_from_config_seeds_settings_and_initial_schedules(tmp_path: Path) -> None:
    from app.config import AppConfig, FolderEntry
    write(tmp_path / "a.jpg")
    config = AppConfig(source_dir=str(tmp_path), target_dir=str(tmp_path / "out"), folder_level=2, date_fmt_l1="yyyy", date_fmt_l2="mmdd", selected_exts=[".jpg"],
                       folder_entries=[FolderEntry("2026-01-01", "2026-01-03", "여행"), FolderEntry("", "", "비어있음")])
    listing = list_files(tmp_path, EXTS)
    from app.core.scanner import scan
    s = EditorSession.from_config(config, listing, scan(tmp_path, EXTS))
    assert s.model.state.settings.level == 2 and s.model.state.settings.date_fmts[:2] == ("yyyy", "mmdd")
    events = [x for x in s.model.state.schedules if x.kind == FolderKind.EVENT]
    assert [(e.name, e.start, e.end) for e in events] == [("여행", D(2026, 1, 1), D(2026, 1, 3))]
    assert not s.dirty   # 초기 일정은 되돌리기 대상이 아님


def test_fit_formats_keeps_valid_and_fixes_invalid_per_level() -> None:
    from app.settings_store import fit_formats
    assert fit_formats(1, ("yymmdd", "mmdd", "dd")) == ("yymmdd", "", "")
    assert fit_formats(2, ("yymmdd", "", "")) == ("yyyy", "mm", "")       # 1레벨 형식은 2레벨 목록에 없어 첫 값으로
    assert fit_formats(2, ("yyyymm", "dd", "")) == ("yyyymm", "dd", "")   # 유효한 값은 유지
    assert fit_formats(3, ("yy", "m", "d")) == ("yy", "m", "d")


def test_delete_several_schedules_is_one_undo_step(tmp_path: Path) -> None:
    write(tmp_path / "a.jpg")
    s = make_session(tmp_path)
    s.add_schedule(event("e1", D(2026, 1, 1), D(2026, 1, 2)))
    s.add_schedule(event("e2", D(2026, 2, 1), D(2026, 2, 2)))
    s.delete_schedules(["e1", "e2"])
    assert not any(x.id in ("e1", "e2") for x in s.model.state.schedules)
    s.undo()
    assert {"e1", "e2"} <= {x.id for x in s.model.state.schedules}
    s.delete_schedules([])      # 대상이 없으면 되돌리기 기록을 만들지 않음
    assert s.undo() is True     # 직전 add_schedule 되돌리기만 남아 있음


def test_to_execution_applies_target_and_options_chosen_at_run_time(tmp_path: Path) -> None:
    write(tmp_path / "a.jpg")
    s = make_session(tmp_path)
    chosen = tmp_path.parent / "elsewhere"
    plan, header, options = s.to_execution(chosen, ExecuteOptions(True, False, True))
    assert header.target_dir == chosen and header.mode == "이동"
    assert options == ExecuteOptions(True, False, True) and s.target_dir == chosen
    assert all(chosen in item.dest_dir.parents or item.dest_dir == chosen for item in plan.items)


def test_summary_counts_photos_folders_and_unclassified(tmp_path: Path) -> None:
    write(tmp_path / "a.jpg")
    write(tmp_path / "b.jpg")
    s = make_session(tmp_path)
    photos, folders, unclassified = s.summary()
    assert photos == 2 and folders + unclassified >= 1 and unclassified <= photos
