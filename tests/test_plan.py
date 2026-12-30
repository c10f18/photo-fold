import datetime
from pathlib import Path
from app.core.exif_reader import DateSource, ShotDate
from app.core.plan import (
    FolderKind, PlanModel, PlanSettings, Schedule, UNCLASSIFIED_ID, ensure_month_schedules, overlap_warnings,
)
from app.core.scanner import FileStamp, PhotoRecord, ScanDiff

D = datetime.date
ROOT = Path("src")
DAY = PlanSettings(1, ("yymmdd", "", ""), "_", "-", "미분류")
MONTH = PlanSettings(1, ("yymm", "", ""), "_", "-", "미분류")
EN = PlanSettings(1, ("yymmdd", "", ""), "_", "-", "Unclassified")


def rec(name: str, date: datetime.date | None, source: DateSource = DateSource.EXIF) -> PhotoRecord:
    return PhotoRecord(ROOT / name, ShotDate(date, source), FileStamp(1, 1))


def event(sid: str, start: datetime.date, end: datetime.date, name: str = "여행") -> Schedule:
    return Schedule(sid, FolderKind.EVENT, name, start, end)


def folder_of(model: PlanModel, name: str) -> str:
    return model.assign()[ROOT / name]


def parts_of(model: PlanModel, name: str) -> tuple[str, ...]:
    path = ROOT / name
    return next(n.parts for n in _leaves(model.build_tree()) if path in n.photos)


def _leaves(node):
    yield node
    for c in node.children:
        yield from _leaves(c)


def test_auto_classification_event_date_and_unclassified() -> None:
    m = PlanModel([rec("in.jpg", D(2026, 1, 2)), rec("out.jpg", D(2026, 1, 10)), rec("guess.jpg", D(2026, 1, 2), DateSource.CTIME)], DAY)
    m.add_schedule(event("e1", D(2026, 1, 1), D(2026, 1, 4)))
    assert folder_of(m, "in.jpg") == "e1"
    assert folder_of(m, "out.jpg") == "date:2026-01-10"
    assert folder_of(m, "guess.jpg") == UNCLASSIFIED_ID


def test_narrower_overlapping_event_wins_and_first_on_tie() -> None:
    m = PlanModel([rec("a.jpg", D(2026, 1, 2)), rec("b.jpg", D(2026, 1, 3))], DAY)
    m.add_schedule(event("wide", D(2026, 1, 1), D(2026, 1, 5)))
    m.add_schedule(event("narrow", D(2026, 1, 2), D(2026, 1, 2)))
    assert folder_of(m, "a.jpg") == "narrow"
    assert folder_of(m, "b.jpg") == "wide"
    m2 = PlanModel([rec("a.jpg", D(2026, 1, 2))], DAY)
    m2.add_schedule(event("first", D(2026, 1, 1), D(2026, 1, 3)))
    m2.add_schedule(event("second", D(2026, 1, 2), D(2026, 1, 4)))
    assert folder_of(m2, "a.jpg") == "first"


def test_overlap_warnings_and_execution_not_blocked(tmp_path: Path) -> None:
    m = PlanModel([rec("a.jpg", D(2026, 1, 2))], DAY)
    m.add_schedule(event("x", D(2026, 1, 1), D(2026, 1, 3)))
    m.add_schedule(event("y", D(2026, 1, 3), D(2026, 1, 6)))
    m.add_schedule(event("z", D(2026, 2, 1), D(2026, 2, 2)))
    warn = overlap_warnings(m.state.schedules)
    assert warn == {"x": ["y"], "y": ["x"]}
    assert len(m.to_execution_plan(tmp_path).items) == 1


def test_manual_override_beats_auto_rules() -> None:
    m = PlanModel([rec("a.jpg", D(2026, 1, 2)), rec("g.jpg", D(2026, 1, 2), DateSource.CTIME)], DAY)
    m.add_schedule(event("e1", D(2026, 1, 1), D(2026, 1, 4)))
    m.add_schedule(event("e2", D(2026, 3, 1), D(2026, 3, 2)))
    m.move_photos([ROOT / "a.jpg", ROOT / "g.jpg"], "e2")
    assert folder_of(m, "a.jpg") == folder_of(m, "g.jpg") == "e2"
    m.move_photos([ROOT / "a.jpg"], UNCLASSIFIED_ID)
    assert folder_of(m, "a.jpg") == UNCLASSIFIED_ID


def test_override_survives_schedule_rename_and_redate_but_auto_follows_range() -> None:
    m = PlanModel([rec("auto.jpg", D(2026, 1, 2)), rec("manual.jpg", D(2026, 5, 5))], DAY)
    m.add_schedule(event("e1", D(2026, 1, 1), D(2026, 1, 4)))
    m.move_photos([ROOT / "manual.jpg"], "e1")
    m.update_schedule(event("e1", D(2026, 1, 10), D(2026, 1, 12), "새이름"))
    assert folder_of(m, "manual.jpg") == "e1"
    assert folder_of(m, "auto.jpg") == "date:2026-01-02"
    m.update_schedule(event("e1", D(2026, 1, 1), D(2026, 1, 3), "새이름"))
    assert folder_of(m, "auto.jpg") == "e1"


def test_delete_schedule_clears_its_overrides_and_falls_back_to_auto() -> None:
    m = PlanModel([rec("a.jpg", D(2026, 5, 5))], DAY)
    m.add_schedule(event("e1", D(2026, 1, 1), D(2026, 1, 4)))
    m.move_photos([ROOT / "a.jpg"], "e1")
    m.delete_schedule("e1")
    assert folder_of(m, "a.jpg") == "date:2026-05-05"
    assert ROOT / "a.jpg" not in m.state.overrides


def test_month_folders_created_empty_for_months_with_photos_only() -> None:
    m = PlanModel([rec("a.jpg", D(2026, 9, 3)), rec("b.jpg", D(2026, 9, 20)), rec("c.jpg", D(2026, 11, 1)), rec("g.jpg", D(2026, 2, 1), DateSource.CTIME)], DAY)
    months = [s for s in m.state.schedules if s.kind == FolderKind.MONTH]
    assert [(s.month, s.name) for s in months] == [(D(2026, 9, 1), "9월 일상"), (D(2026, 11, 1), "11월 일상")]
    tree_nodes = {n.id: n for n in _leaves(m.build_tree())}
    assert tree_nodes["month:2026-09"].parts == ("260900_9월 일상",)
    assert tree_nodes["month:2026-09"].photos == []     # 자동으로 채우지 않음
    assert folder_of(m, "a.jpg") == "date:2026-09-03"


def test_month_folder_not_recreated_after_deletion_and_new_month_added() -> None:
    m = PlanModel([rec("a.jpg", D(2026, 9, 3))], DAY)
    m.delete_schedule("month:2026-09")
    m.apply_diff(ScanDiff([ROOT / "b.jpg", ROOT / "c.jpg"], [], []), [rec("b.jpg", D(2026, 9, 5)), rec("c.jpg", D(2026, 10, 5))])
    ids = [s.id for s in m.state.schedules if s.kind == FolderKind.MONTH]
    assert ids == ["month:2026-10"]


def test_event_and_month_folders_not_applied_without_day_format() -> None:
    m = PlanModel([rec("a.jpg", D(2026, 1, 2))], MONTH)
    m.add_schedule(event("e1", D(2026, 1, 1), D(2026, 1, 4)))
    assert folder_of(m, "a.jpg") == "date:2026-01"
    ids = {n.id for n in _leaves(m.build_tree())}
    assert "e1" not in ids and "month:2026-01" not in ids


def test_tree_paths_with_levels_and_event_parent_from_start_date() -> None:
    s3 = PlanSettings(3, ("yy", "mm", "yymmdd"), "_", "-", "미분류")
    m = PlanModel([rec("a.jpg", D(2025, 12, 31)), rec("b.jpg", D(2026, 1, 1)), rec("c.jpg", D(2026, 3, 9))], s3)
    m.add_schedule(event("e1", D(2025, 12, 30), D(2026, 1, 2), "연말"))
    assert parts_of(m, "a.jpg") == parts_of(m, "b.jpg") == ("25", "12", "251230-260102_연말")
    assert parts_of(m, "c.jpg") == ("26", "03", "260309")


def test_unclassified_folder_name_follows_language_setting() -> None:
    m = PlanModel([rec("g.jpg", D(2026, 1, 2), DateSource.NONE)], EN)
    assert parts_of(m, "g.jpg") == ("Unclassified",)


def test_date_override_keeps_granularity_through_format_round_trip() -> None:
    m = PlanModel([rec("a.jpg", D(2026, 9, 3)), rec("b.jpg", D(2026, 9, 14))], DAY)
    m.move_photos([ROOT / "a.jpg"], "date:2026-09-14")
    assert folder_of(m, "a.jpg") == "date:2026-09-14"
    m.set_settings(MONTH)
    assert folder_of(m, "a.jpg") == "date:2026-09"
    m.set_settings(DAY)
    assert folder_of(m, "a.jpg") == "date:2026-09-14"


def test_coarse_date_override_is_ignored_in_finer_format_and_revives() -> None:
    m = PlanModel([rec("a.jpg", D(2026, 9, 3)), rec("b.jpg", D(2026, 11, 20))], MONTH)
    m.move_photos([ROOT / "a.jpg"], "date:2026-11")
    assert folder_of(m, "a.jpg") == "date:2026-11"
    m.set_settings(DAY)
    assert folder_of(m, "a.jpg") == "date:2026-09-03"     # 자동 분류로 일시 복귀
    m.set_settings(MONTH)
    assert folder_of(m, "a.jpg") == "date:2026-11"        # 수동 지정이 되살아남


def test_dropping_onto_same_folder_keeps_finer_override() -> None:
    m = PlanModel([rec("a.jpg", D(2026, 9, 3)), rec("b.jpg", D(2026, 9, 14))], DAY)
    m.move_photos([ROOT / "a.jpg"], "date:2026-09-14")
    m.set_settings(MONTH)
    m.move_photos([ROOT / "a.jpg"], "date:2026-09")
    assert m.state.overrides[ROOT / "a.jpg"] == "date:2026-09-14"


def test_event_override_pauses_without_day_format_and_revives() -> None:
    m = PlanModel([rec("a.jpg", D(2026, 5, 5))], DAY)
    m.add_schedule(event("e1", D(2026, 1, 1), D(2026, 1, 4)))
    m.move_photos([ROOT / "a.jpg"], "e1")
    m.set_settings(MONTH)
    assert folder_of(m, "a.jpg") == "date:2026-05"
    m.set_settings(DAY)
    assert folder_of(m, "a.jpg") == "e1"


def test_apply_diff_keeps_work_and_marks_new_files() -> None:
    m = PlanModel([rec("keep.jpg", D(2026, 1, 2)), rec("gone.jpg", D(2026, 1, 3))], DAY)
    m.add_schedule(event("e1", D(2026, 1, 1), D(2026, 1, 4)))
    m.move_photos([ROOT / "gone.jpg", ROOT / "keep.jpg"], UNCLASSIFIED_ID)
    before = m.state.schedules
    new = rec("new.jpg", D(2026, 1, 2))
    m.apply_diff(ScanDiff([new.path], [ROOT / "gone.jpg"], []), [new])
    assert ROOT / "gone.jpg" not in m.photos and ROOT / "gone.jpg" not in m.state.overrides
    assert folder_of(m, "keep.jpg") == UNCLASSIFIED_ID
    assert folder_of(m, "new.jpg") == "e1"
    assert m.new_paths == {new.path}
    assert [s for s in m.state.schedules if s.kind == FolderKind.EVENT] == [s for s in before if s.kind == FolderKind.EVENT]


def test_modified_photo_is_redated_but_keeps_override() -> None:
    m = PlanModel([rec("a.jpg", D(2026, 1, 2)), rec("t.jpg", D(2026, 1, 2))], DAY)
    m.move_photos([ROOT / "t.jpg"], UNCLASSIFIED_ID)
    m.apply_diff(ScanDiff([], [], [ROOT / "a.jpg", ROOT / "t.jpg"]), [rec("a.jpg", D(2026, 2, 9)), rec("t.jpg", D(2026, 2, 9))])
    assert folder_of(m, "a.jpg") == "date:2026-02-09"
    assert folder_of(m, "t.jpg") == UNCLASSIFIED_ID
    assert m.new_paths == set()


def test_snapshot_restore_roundtrip_with_history_semantics() -> None:
    m = PlanModel([rec("a.jpg", D(2026, 1, 2))], DAY)
    before = m.snapshot()
    m.add_schedule(event("e1", D(2026, 1, 1), D(2026, 1, 4)))
    m.move_photos([ROOT / "a.jpg"], UNCLASSIFIED_ID)
    after = m.snapshot()
    m.restore(before)
    assert folder_of(m, "a.jpg") == "date:2026-01-02" and not m.state.overrides
    m.restore(after)
    assert folder_of(m, "a.jpg") == UNCLASSIFIED_ID


def test_execution_plan_gives_each_photo_one_destination_and_lists_empty_folders(tmp_path: Path) -> None:
    m = PlanModel([rec("a.jpg", D(2026, 1, 2)), rec("g.jpg", D(2026, 1, 2), DateSource.CTIME)], DAY)
    m.add_schedule(event("e1", D(2026, 1, 1), D(2026, 1, 4), "일본"))
    plan = m.to_execution_plan(tmp_path)
    dest = {i.src: i.dest_dir for i in plan.items}
    assert dest == {ROOT / "a.jpg": tmp_path / "260101-260104_일본", ROOT / "g.jpg": tmp_path / "미분류"}
    assert len(plan.items) == len({i.src for i in plan.items}) == 2
    empties = [parts for parts, photos in plan.folders if not photos]
    assert ("260100_1월 일상",) in empties


def test_ensure_month_schedules_is_idempotent() -> None:
    m = PlanModel([rec("a.jpg", D(2026, 9, 3))], DAY)
    again = ensure_month_schedules(m.state, [D(2026, 9, 3)])
    assert again == m.state


def test_day_schedules_are_created_per_photo_date_with_same_folder_name() -> None:
    plain = PlanModel([rec("a.jpg", D(2026, 9, 3)), rec("b.jpg", D(2026, 9, 3)), rec("c.jpg", D(2026, 9, 5))], DAY)
    auto = PlanModel([rec("a.jpg", D(2026, 9, 3)), rec("b.jpg", D(2026, 9, 3)), rec("c.jpg", D(2026, 9, 5))], DAY, auto_day_folders=True)
    days = [s for s in auto.state.schedules if s.id.startswith("day:")]
    assert [s.start for s in days] == [D(2026, 9, 3), D(2026, 9, 5)] and all(s.name == "" and s.start == s.end for s in days)
    # 자동 생성된 하루 일정은 날짜 폴더와 같은 경로로 배치됨
    assert all(parts_of(auto, n) == parts_of(plain, n) for n in ("a.jpg", "b.jpg", "c.jpg"))


def test_named_event_wins_over_day_placeholder_and_no_overlap_warning() -> None:
    m = PlanModel([rec("a.jpg", D(2026, 9, 3))], DAY, auto_day_folders=True)
    trip = event("t", D(2026, 9, 1), D(2026, 9, 5))
    m.add_schedule(trip)
    assert folder_of(m, "a.jpg") == "t"
    assert overlap_warnings(m.state.schedules) == {}


def test_naming_a_day_placeholder_renames_folder_and_deleted_day_is_not_recreated() -> None:
    m = PlanModel([rec("a.jpg", D(2026, 9, 3))], DAY, auto_day_folders=True)
    day = next(s for s in m.state.schedules if s.id.startswith("day:"))
    m.update_schedule(Schedule(day.id, FolderKind.EVENT, "생일", day.start, day.end))
    assert parts_of(m, "a.jpg") == ("260903_생일",)
    m.delete_schedule(day.id)
    m._ensure_months()
    assert not any(s.id.startswith("day:") for s in m.state.schedules)
    assert folder_of(m, "a.jpg").startswith("date:")   # 지운 뒤에는 자동 날짜 폴더로 돌아감


def test_month_folder_prefix_follows_level_and_sorts_before_days() -> None:
    recs = [rec("a.jpg", D(2026, 9, 3)), rec("b.jpg", D(2026, 10, 3))]
    for settings, expected in ((DAY, ("260900_9월 일상",)), (PlanSettings(2, ("yyyy", "mmdd", ""), "_", "-", "미분류"), ("2026", "0900_9월 일상")), (PlanSettings(3, ("yyyy", "mm", "dd"), "_", "-", "미분류"), ("2026", "09", "00_9월 일상"))):
        m = PlanModel(recs, settings, auto_month_folders=False)
        m.add_schedule(Schedule("m9", FolderKind.MONTH, "9월 일상", month=D(2026, 9, 1)))
        parts = {n.id: n.parts for n in _leaves(m.build_tree())}
        assert parts["m9"] == expected
        siblings = [c.label for n in _leaves(m.build_tree()) if "m9" in [x.id for x in n.children] for c in n.children]
        assert siblings[0] == expected[-1]   # 월 폴더가 그 달의 일 폴더보다 위에 정렬됨


def test_month_folders_are_not_auto_created_but_photo_months_listed() -> None:
    m = PlanModel([rec("a.jpg", D(2026, 9, 3)), rec("b.jpg", D(2026, 10, 3)), rec("c.jpg", D(2026, 10, 9), DateSource.CTIME)], DAY, auto_month_folders=False)
    assert m.state.schedules == ()
    assert m.photo_months() == [D(2026, 9, 1), D(2026, 10, 1)]
