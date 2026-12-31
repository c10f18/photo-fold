from pathlib import Path
from app.core.scan_tree import ScanTree, format_line, gauge

ROOT = Path("/src")
FILES = [ROOT / "a.jpg", ROOT / "2026" / "1.jpg", ROOT / "2026" / "2.jpg", ROOT / "2026" / "trip" / "3.jpg", ROOT / "old" / "4.jpg"]


def test_only_folders_with_files_are_listed_in_tree_order() -> None:
    tree = ScanTree(ROOT, FILES)
    assert [l.name for l in tree.lines][1:] == ["2026", "trip", "old"]
    assert [l.total for l in tree.lines] == [5, 3, 1, 1]
    assert tree.lines[2].prefix.endswith("└─ ") and tree.lines[1].prefix.endswith("├─ ")


def test_advance_counts_up_through_parent_folders() -> None:
    tree = ScanTree(ROOT, FILES)
    changed = tree.advance(ROOT / "2026" / "trip" / "3.jpg")
    assert changed == [2, 1, 0]
    assert [l.done for l in tree.lines] == [1, 1, 1, 0]
    assert tree.line_of(ROOT / "old" / "4.jpg") == 3


def test_finished_only_when_all_files_read() -> None:
    tree = ScanTree(ROOT, FILES)
    for f in FILES[1:3]:
        tree.advance(f)
    assert not tree.lines[1].finished
    tree.advance(FILES[3])
    assert tree.lines[1].finished and not tree.lines[0].finished


def test_empty_listing_has_no_lines() -> None:
    assert ScanTree(ROOT, []).lines == []


def test_gauge_is_full_only_when_done() -> None:
    assert gauge(0, 10) == "[" + "-" * 20 + "]"
    assert "-" in gauge(9, 10) and gauge(10, 10) == "[" + "#" * 20 + "]"


def test_formatted_line_splits_name_and_progress_by_tab() -> None:
    tree = ScanTree(ROOT, FILES)
    tree.advance(FILES[1])
    name, progress = format_line(tree.lines[1]).split("\t")
    assert name.endswith("2026") and progress.rstrip().endswith("1/3")
    assert format_line(tree.lines[1]).count("\t") == 1


def test_long_folder_name_puts_progress_on_next_line_in_same_column() -> None:
    tree = ScanTree(ROOT, [ROOT / ("x" * 100) / "1.jpg"])
    name_row, progress_row = format_line(tree.lines[1], wrap=True).split("\n")
    assert name_row.endswith("x" * 100) and "\t" not in name_row
    assert progress_row.startswith("\t[")


def test_root_shows_folder_name_not_system_path() -> None:
    tree = ScanTree(Path("/data/photos/src"), [Path("/data/photos/src/a.jpg")])
    assert tree.lines[0].name == "src"
