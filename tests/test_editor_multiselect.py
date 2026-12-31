import datetime
import tkinter as tk
from pathlib import Path
import pytest
from app.config import AppConfig
from app.core.editor_session import EditorSession
from app.core.plan import FolderKind, Schedule, new_schedule_id
from app.core.scanner import list_files, read_records
from app.ui.editor_screen import EditorScreen
from app.ui.execute_dialog import ExecuteDialog
from app.ui.theme import apply_theme

D = datetime.date


@pytest.fixture
def screen(tmp_path: Path):
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("화면을 쓸 수 없음")
    apply_theme(root)
    src = tmp_path / "src"
    src.mkdir()
    for name in ("20240801_a.jpg", "20240901_b.jpg", "20241001_c.jpg", "20241101_d.jpg"):
        (src / name).write_bytes(b"x")
    config = AppConfig(source_dir=str(src), target_dir=str(tmp_path / "out"), selected_exts=[".jpg"])
    listing = list_files(src, frozenset(config.selected_exts))
    session = EditorSession.from_config(config, listing, read_records(sorted(listing), listing))
    root.geometry("1200x860")
    root.rowconfigure(0, weight=1)
    root.columnconfigure(0, weight=1)
    scr = EditorScreen(root, config, session, lambda *a: None, lambda: None, lambda lang: None)
    scr.grid(row=0, column=0, sticky="nsew")
    root.update()
    yield scr
    root.destroy()


def _add_events(scr: EditorScreen) -> list[str]:
    ids = []
    for month in (8, 9, 10):
        sch = Schedule(new_schedule_id(), FolderKind.EVENT, f"e{month}", D(2024, month, 1), D(2024, month, 2))
        scr._session.add_schedule(sch)
        ids.append(sch.id)
    scr._refresh()
    scr.update()
    return ids


def test_multiple_folders_selected_in_tree_are_deleted_together(screen: EditorScreen) -> None:
    ids = _add_events(screen)
    screen._folder_tree.tree.selection_set(ids[:2])
    screen.update()
    screen.update()
    screen._delete_schedules(screen._selected_ids)
    remaining = {s.id for s in screen._session.model.state.schedules}
    assert ids[0] not in remaining and ids[1] not in remaining and ids[2] in remaining
    assert not any(screen._folder_tree.node(i) for i in ids[:2])


def test_list_multi_selection_is_mirrored_in_folder_tree(screen: EditorScreen) -> None:
    ids = _add_events(screen)
    screen._schedule_list._tree.selection_set(ids[:2])
    screen.update()
    screen.update()
    assert sorted(screen._folder_tree.selected_ids()) == sorted(ids[:2])


def test_deleting_from_list_updates_folder_tree(screen: EditorScreen) -> None:
    ids = _add_events(screen)
    screen._schedule_list._tree.selection_set(ids[:2])
    screen.update()
    screen._delete_schedules(screen._schedule_list.selected_ids())
    screen.update()
    assert [screen._folder_tree.node(i) is None for i in ids] == [True, True, False]


def test_screen_resolves_its_toplevel_window(screen: EditorScreen) -> None:
    # 화면이 Tk 내부 메서드를 가리면 실행 확인 창 같은 모달이 열리지 못함
    assert screen.winfo_toplevel() is screen.master
    assert screen.winfo_children()


def test_execute_dialog_opens_over_editor(screen: EditorScreen) -> None:
    dialog = ExecuteDialog(screen, screen.session.source_dir, "", screen.session.options, screen.session.summary())
    screen.update()
    assert dialog.winfo_exists()
    dialog.destroy()
