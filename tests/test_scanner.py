import os
import threading
import datetime
import pytest
from pathlib import Path
from app.core.exif_reader import DateSource, ShotDate
from app.core.scanner import (
    FileStamp, PhotoRecord, ScanCancelled, diff_listing, effective_dates, list_files, read_records, scan,
)

EXTS = frozenset({".jpg", ".png"})


def _touch(path: Path, content: bytes = b"x") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return path


def _rec(path: Path, date: datetime.date | None, source: DateSource = DateSource.EXIF) -> PhotoRecord:
    return PhotoRecord(path, ShotDate(date, source), FileStamp(1, 1))


def test_list_files_is_recursive_and_filters_extensions(tmp_path: Path) -> None:
    a = _touch(tmp_path / "a.JPG")
    b = _touch(tmp_path / "sub" / "deep" / "b.png")
    _touch(tmp_path / "c.txt")
    _touch(tmp_path / "d.mov")
    assert set(list_files(tmp_path, EXTS)) == {a, b}


def test_list_files_missing_folder_is_empty(tmp_path: Path) -> None:
    assert list_files(tmp_path / "nope", EXTS) == {}


def test_scan_reads_dates_and_never_modifies_source(tmp_path: Path) -> None:
    _touch(tmp_path / "20260115_a.jpg", b"aaa")
    _touch(tmp_path / "sub" / "b.jpg", b"bbb")
    before = {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in tmp_path.rglob("*") if p.is_file()}
    records = scan(tmp_path, EXTS)
    after = {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in tmp_path.rglob("*") if p.is_file()}
    assert before == after
    by_name = {r.path.name: r for r in records}
    assert by_name["20260115_a.jpg"].own == ShotDate(datetime.date(2026, 1, 15), DateSource.FILENAME)
    assert by_name["b.jpg"].own.source == DateSource.CTIME
    assert by_name["b.jpg"].stamp.size == 3


def test_scan_reports_progress_and_can_cancel(tmp_path: Path) -> None:
    for i in range(3):
        _touch(tmp_path / f"{i}.jpg")
    calls: list[tuple[int, int]] = []
    scan(tmp_path, EXTS, progress_cb=lambda n, t: calls.append((n, t)))
    assert calls == [(1, 3), (2, 3), (3, 3)]

    cancel = threading.Event()
    cancel.set()
    with pytest.raises(ScanCancelled):
        scan(tmp_path, EXTS, cancel=cancel)


def test_unreadable_file_does_not_stop_scan(tmp_path: Path) -> None:
    good = _touch(tmp_path / "20260101_ok.jpg")
    gone = tmp_path / "vanished.jpg"
    records = read_records([gone, good], {})
    by_path = {r.path: r for r in records}
    assert by_path[gone].own.source in (DateSource.NONE, DateSource.FILENAME, DateSource.CTIME)
    assert by_path[good].own.date == datetime.date(2026, 1, 1)


def test_diff_listing_classifies_changes() -> None:
    p = Path("x")
    prev = {p / "keep": FileStamp(1, 1), p / "gone": FileStamp(2, 2), p / "edit": FileStamp(3, 3)}
    cur = {p / "keep": FileStamp(1, 1), p / "edit": FileStamp(3, 4), p / "new": FileStamp(9, 9)}
    diff = diff_listing(prev, cur)
    assert diff.added == [p / "new"]
    assert diff.removed == [p / "gone"]
    assert diff.modified == [p / "edit"]
    assert diff.changed
    assert not diff_listing(prev, prev).changed


def test_list_files_detects_added_and_removed_files(tmp_path: Path) -> None:
    keep = _touch(tmp_path / "keep.jpg")
    drop = _touch(tmp_path / "drop.jpg")
    first = list_files(tmp_path, EXTS)
    drop.unlink()
    new = _touch(tmp_path / "new.jpg")
    diff = diff_listing(first, list_files(tmp_path, EXTS))
    assert diff.added == [new] and diff.removed == [drop] and diff.modified == []
    assert keep in list_files(tmp_path, EXTS)


def test_list_files_detects_modification(tmp_path: Path) -> None:
    f = _touch(tmp_path / "a.jpg", b"1")
    first = list_files(tmp_path, EXTS)
    f.write_bytes(b"22")
    os.utime(f, ns=(f.stat().st_atime_ns, f.stat().st_mtime_ns + 5_000_000_000))
    assert diff_listing(first, list_files(tmp_path, EXTS)).modified == [f]


D1, D2, D20 = datetime.date(2026, 1, 1), datetime.date(2026, 1, 3), datetime.date(2026, 1, 20)


def test_duplicate_follows_original_date_and_source(tmp_path: Path) -> None:
    orig, copy = tmp_path / "a.jpg", tmp_path / "a(1).jpg"
    recs = [_rec(orig, D1, DateSource.EXIF), _rec(copy, D2, DateSource.CTIME)]
    eff = effective_dates(recs, True, 7)
    assert eff[copy] == ShotDate(D1, DateSource.EXIF)
    assert eff[orig] == ShotDate(D1, DateSource.EXIF)


def test_duplicate_over_tolerance_or_reversed_stays_independent(tmp_path: Path) -> None:
    orig, far, early = tmp_path / "a.jpg", tmp_path / "a(1).jpg", tmp_path / "a(2).jpg"
    recs = [_rec(orig, D2), _rec(far, D20), _rec(early, D1)]
    eff = effective_dates(recs, True, 7)
    assert eff[far].date == D20
    assert eff[early].date == D1   # 사본이 원본보다 오래됨


def test_duplicate_requires_original_in_same_folder(tmp_path: Path) -> None:
    orig = tmp_path / "x" / "a.jpg"
    copy = tmp_path / "y" / "a(1).jpg"
    eff = effective_dates([_rec(orig, D1), _rec(copy, D2)], True, 7)
    assert eff[copy].date == D2


def test_grouping_off_keeps_own_dates(tmp_path: Path) -> None:
    orig, copy = tmp_path / "a.jpg", tmp_path / "a(1).jpg"
    eff = effective_dates([_rec(orig, D1), _rec(copy, D2)], False, 7)
    assert eff[copy].date == D2
