import datetime
from pathlib import Path
from app.core.exif_reader import DateSource, ShotDate
from app.core.organizer import ExecuteOptions, PlanHeader, execute_plan, format_plan_log
from app.core.plan import FolderKind, PlanModel, PlanSettings, Schedule, UNCLASSIFIED_ID
from app.core.scanner import FileStamp, PhotoRecord

D = datetime.date
SETTINGS = PlanSettings(1, ("yymmdd", "", ""), "_", "-", "미분류")
HEADER_FMTS = ("yymmdd", "", "")


def make_photo(root: Path, rel: str, date: datetime.date | None, source: DateSource = DateSource.EXIF, content: bytes = b"x") -> PhotoRecord:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return PhotoRecord(path, ShotDate(date, source), FileStamp(len(content), 1))


def header(src: Path, dst: Path, mode: str = "복사") -> PlanHeader:
    return PlanHeader(src, dst, 1, HEADER_FMTS, "_", "-", mode)


def options(delete: bool = False, overwrite: bool = True, keep_empty: bool = False) -> ExecuteOptions:
    return ExecuteOptions(delete, overwrite, keep_empty)


def run(model: PlanModel, src: Path, dst: Path, opts: ExecuteOptions, log_dir: Path, mode: str = "복사"):
    logs: list[tuple[str, bool]] = []
    result = execute_plan(model.to_execution_plan(dst), header(src, dst, mode), opts, lambda *_: None, lambda m, e: logs.append((m, e)), log_dir)
    return result, logs


def test_copy_places_files_by_plan_and_leaves_source_untouched(tmp_path: Path) -> None:
    src, dst = tmp_path / "src", tmp_path / "dst"
    recs = [make_photo(src, "a.jpg", D(2026, 1, 2)), make_photo(src, "g.jpg", D(2026, 1, 2), DateSource.CTIME)]
    model = PlanModel(recs, SETTINGS, auto_month_folders=False)
    model.add_schedule(Schedule("e1", FolderKind.EVENT, "일본", D(2026, 1, 1), D(2026, 1, 4)))
    result, _ = run(model, src, dst, options(), tmp_path / "logs")
    assert (dst / "260101-260104_일본" / "a.jpg").exists()
    assert (dst / "미분류" / "g.jpg").exists()
    assert (src / "a.jpg").exists() and (src / "g.jpg").exists()
    assert (result.total, result.success, result.error) == (2, 2, 0)


def test_move_mode_removes_source(tmp_path: Path) -> None:
    src, dst = tmp_path / "src", tmp_path / "dst"
    model = PlanModel([make_photo(src, "a.jpg", D(2026, 1, 2))], SETTINGS, auto_month_folders=False)
    run(model, src, dst, options(delete=True), tmp_path / "logs", "이동")
    assert (dst / "260102" / "a.jpg").exists()
    assert not (src / "a.jpg").exists()


def test_manual_override_decides_destination(tmp_path: Path) -> None:
    src, dst = tmp_path / "src", tmp_path / "dst"
    rec = make_photo(src, "a.jpg", D(2026, 1, 2))
    model = PlanModel([rec], SETTINGS, auto_month_folders=False)
    model.move_photos([rec.path], UNCLASSIFIED_ID)
    run(model, src, dst, options(), tmp_path / "logs")
    assert (dst / "미분류" / "a.jpg").exists() and not (dst / "260102").exists()


def test_plan_log_is_written_before_any_file_is_processed(tmp_path: Path) -> None:
    src, dst = tmp_path / "src", tmp_path / "dst"
    recs = [make_photo(src, "a.jpg", D(2026, 1, 2)), make_photo(src, "b.jpg", D(2026, 1, 3)), make_photo(src, "g.jpg", None, DateSource.NONE)]
    model = PlanModel(recs, SETTINGS, auto_month_folders=False)
    result, ui_logs = run(model, src, dst, options(), tmp_path / "logs")
    lines = Path(result.log_path).read_text(encoding="utf-8").splitlines()
    plan_end = lines.index("[PLAN] 끝")
    first_done = next(i for i, l in enumerate(lines) if "→" in l)
    assert plan_end < first_done
    listed = [l.strip().removeprefix("[PLAN]").strip() for l in lines[:plan_end] if l.startswith("[PLAN]   ")]
    assert sorted(listed) == sorted(str(r.path) for r in recs)
    assert any("폴더 미분류 (1개)" in l for l in lines[:plan_end])
    # 화면 로그에는 상세 목록 없이 요약만 전달됨
    assert not any(str(recs[0].path) in m and m.startswith("[PLAN]") for m, _ in ui_logs)


def test_format_plan_log_lists_every_folder_with_counts(tmp_path: Path) -> None:
    src = tmp_path / "src"
    model = PlanModel([make_photo(src, "a.jpg", D(2026, 1, 2))], SETTINGS)
    lines = format_plan_log(model.to_execution_plan(tmp_path / "dst"), header(src, tmp_path / "dst"))
    assert lines[0].startswith("[PLAN] 시작") and lines[-1] == "[PLAN] 끝"
    assert any("(0개)" in l for l in lines)       # 기본 월 폴더도 계획에 기록됨
    assert any("260102 (1개)" in l for l in lines)


def test_overwrite_applies_only_to_preexisting_target_files(tmp_path: Path) -> None:
    src, dst = tmp_path / "src", tmp_path / "dst"
    recs = [make_photo(src, "x/IMG_1.jpg", D(2026, 1, 2), content=b"first"), make_photo(src, "y/IMG_1.jpg", D(2026, 1, 2), content=b"second")]
    (dst / "260102").mkdir(parents=True)
    (dst / "260102" / "IMG_1.jpg").write_bytes(b"old")
    model = PlanModel(recs, SETTINGS, auto_month_folders=False)
    result, _ = run(model, src, dst, options(overwrite=True), tmp_path / "logs")
    contents = sorted(p.read_bytes() for p in (dst / "260102").iterdir())
    # 기존 파일은 덮어쓰고, 같은 실행의 두 번째 파일은 덮어쓰지 않고 suffix로 보존
    assert contents == [b"first", b"second"]
    assert result.success == 2


def test_no_overwrite_keeps_existing_and_renames(tmp_path: Path) -> None:
    src, dst = tmp_path / "src", tmp_path / "dst"
    model = PlanModel([make_photo(src, "a.jpg", D(2026, 1, 2), content=b"new")], SETTINGS, auto_month_folders=False)
    (dst / "260102").mkdir(parents=True)
    (dst / "260102" / "a.jpg").write_bytes(b"old")
    run(model, src, dst, options(overwrite=False), tmp_path / "logs")
    assert (dst / "260102" / "a.jpg").read_bytes() == b"old"
    assert (dst / "260102" / "a_1.jpg").read_bytes() == b"new"


def test_error_on_one_file_does_not_stop_the_rest(tmp_path: Path) -> None:
    src, dst = tmp_path / "src", tmp_path / "dst"
    recs = [make_photo(src, "a.jpg", D(2026, 1, 2)), make_photo(src, "b.jpg", D(2026, 1, 3))]
    model = PlanModel(recs, SETTINGS, auto_month_folders=False)
    recs[0].path.unlink()
    result, logs = run(model, src, dst, options(), tmp_path / "logs")
    assert (result.total, result.success, result.error) == (2, 1, 1)
    assert (dst / "260103" / "b.jpg").exists()
    assert any(is_err and "a.jpg" in m for m, is_err in logs)


def test_keep_empty_folders_creates_only_planned_empty_folders(tmp_path: Path) -> None:
    src, dst = tmp_path / "src", tmp_path / "dst"
    (dst / "preexisting_empty").mkdir(parents=True)
    model = PlanModel([make_photo(src, "a.jpg", D(2026, 1, 2))], SETTINGS)
    run(model, src, dst, options(keep_empty=False), tmp_path / "logs")
    assert not (dst / "260100_1월 일상").exists()
    assert (dst / "preexisting_empty").exists()       # 기존 폴더는 건드리지 않음
    run(model, src, dst, options(keep_empty=True), tmp_path / "logs2")
    assert (dst / "260100_1월 일상").is_dir()
    assert not (dst / "미분류").exists()      # 사진 없는 미분류 폴더는 만들지 않음


def test_progress_reports_each_file(tmp_path: Path) -> None:
    src, dst = tmp_path / "src", tmp_path / "dst"
    recs = [make_photo(src, f"{i}.jpg", D(2026, 1, 1 + i)) for i in range(3)]
    model = PlanModel(recs, SETTINGS, auto_month_folders=False)
    calls: list[tuple[int, int]] = []
    execute_plan(model.to_execution_plan(dst), header(src, dst), options(), lambda n, t: calls.append((n, t)), lambda *_: None, tmp_path / "logs")
    assert calls == [(1, 3), (2, 3), (3, 3)]
