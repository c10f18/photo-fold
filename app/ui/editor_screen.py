import datetime
import tkinter as tk
from dataclasses import replace
from pathlib import Path
from tkinter import messagebox, ttk
from typing import Callable
from app.config import AppConfig
from app.core.change_watch import ChangeWatcher
from app.core.editor_session import ChangeCheck, EditorSession, SourceUnavailable
from app.core.exif_reader import DateSource
from app.core.organizer import ExecuteOptions, PlanHeader
from app.core.plan import ExecutionPlan, FolderNode, Schedule, events_applicable, overlap_warnings
from app.i18n import t
from app.settings_store import FMT_OPTS_BY_LEVEL, fit_formats
from app.ui.folder_tree import FolderTree
from app.ui.import_dialog import run_import_flow
from app.ui.schedule_dialog import ask_schedule
from app.ui.schedule_list import ScheduleList

_SOURCE_KEYS = {DateSource.EXIF: "source_exif", DateSource.FILENAME: "source_filename", DateSource.CTIME: "source_ctime", DateSource.NONE: "source_none"}
_NEW_FG = "#d00000"
_INFO_BG = "#e8f1ff"


class EditorScreen(tk.Frame):
    # 가상 분류 편집 화면. 모델 변경은 모두 EditorSession을 거치고, 화면은 _refresh()로 모델에서 다시 그림
    def __init__(self, parent: tk.Widget, config: AppConfig, session: EditorSession, on_execute: Callable[[ExecutionPlan, PlanHeader, ExecuteOptions], None], on_back: Callable[[], None]) -> None:
        super().__init__(parent)
        self._config = config
        self._session = session
        self._on_execute = on_execute
        self._on_back = on_back
        self._root = parent.winfo_toplevel()
        self._selected_id: str | None = None
        self._syncing = False
        self._counts = [0, 0, 0]
        self._executing = False
        self._build_ui()
        self._bind_keys()
        self._sync_controls()
        self._refresh()
        self._watcher = ChangeWatcher(self._root, session.detect_changes, self._on_check_result)
        self._watcher.start()

    # ─── UI 빌드 ───────────────────────────────────────────────

    def _build_ui(self) -> None:
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)
        self._build_top_bar()
        self._build_banner()

        paned = tk.PanedWindow(self, orient=tk.HORIZONTAL, sashwidth=4)
        paned.grid(row=2, column=0, sticky="nsew", padx=8, pady=4)
        left = tk.PanedWindow(paned, orient=tk.VERTICAL, sashwidth=4)
        paned.add(left, minsize=420)
        self._schedule_list = ScheduleList(left, self._on_schedule_selected, self._add_schedule, self._edit_schedule, self._delete_schedule)
        left.add(self._schedule_list, minsize=120)
        self._folder_tree = FolderTree(left, self._on_folder_selected)
        left.add(self._folder_tree, minsize=160)
        self._folder_tree.tree.bind("<Button-3>", self._on_tree_right_click)
        self._folder_tree.tree.bind("<Delete>", lambda e: self._delete_schedule(self._selected_id))

        right = tk.Frame(paned)
        paned.add(right, minsize=300)
        self._build_preview(right)
        self._build_status_bar()

    def _build_top_bar(self) -> None:
        bar = tk.Frame(self)
        bar.grid(row=0, column=0, sticky="ew", padx=8, pady=(6, 2))
        ttk.Button(bar, text=t("editor_back"), command=self._on_back_click).pack(side="left", padx=(0, 8))
        self._undo_btn = ttk.Button(bar, text=t("editor_undo"), command=self._undo)
        self._undo_btn.pack(side="left", padx=2)
        self._redo_btn = ttk.Button(bar, text=t("editor_redo"), command=self._redo)
        self._redo_btn.pack(side="left", padx=2)

        tk.Label(bar, text=t("editor_level")).pack(side="left", padx=(16, 4))
        self._level_var = tk.IntVar()
        for v in (1, 2, 3):
            ttk.Radiobutton(bar, text=str(v), variable=self._level_var, value=v, command=self._on_level_change).pack(side="left", padx=2)
        self._fmt_vars = [tk.StringVar(), tk.StringVar(), tk.StringVar()]
        self._fmt_combos: list[ttk.Combobox] = []
        for i, var in enumerate(self._fmt_vars):
            combo = ttk.Combobox(bar, textvariable=var, state="readonly", width=10)
            combo.bind("<<ComboboxSelected>>", lambda e: self._on_fmt_change())
            combo.pack(side="left", padx=(6 if i == 0 else 2, 0))
            self._fmt_combos.append(combo)
        ttk.Button(bar, text=t("editor_import"), command=self._import_calendar).pack(side="right")

    def _build_banner(self) -> None:
        self._banner = tk.Frame(self, background=_INFO_BG)
        self._banner_text = tk.StringVar()
        tk.Label(self._banner, textvariable=self._banner_text, background=_INFO_BG, anchor="w", justify="left").pack(side="left", padx=8, pady=3)
        ttk.Button(self._banner, text=t("editor_changed_ok"), command=self._dismiss_banner).pack(side="right", padx=6, pady=2)

    def _build_preview(self, parent: tk.Widget) -> None:
        parent.rowconfigure(1, weight=1)
        parent.columnconfigure(0, weight=1)
        tk.Label(parent, text=t("editor_preview"), anchor="w", font=("TkDefaultFont", 9, "bold")).grid(row=0, column=0, sticky="w", padx=4)
        cols = ("file", "date", "source", "folder")
        self._preview = ttk.Treeview(parent, columns=cols, show="headings", selectmode="extended")
        for col, key, width in (("file", "editor_col_file", 200), ("date", "editor_col_date", 90), ("source", "editor_col_source", 110), ("folder", "editor_col_folder", 160)):
            self._preview.heading(col, text=t(key))
            self._preview.column(col, width=width, anchor="w", stretch=(col == "file"))
        self._preview.tag_configure("new", foreground=_NEW_FG)
        scroll = ttk.Scrollbar(parent, orient="vertical", command=self._preview.yview)
        self._preview.configure(yscrollcommand=scroll.set)
        self._preview.grid(row=1, column=0, sticky="nsew")
        scroll.grid(row=1, column=1, sticky="ns")

    def _build_status_bar(self) -> None:
        bar = tk.Frame(self)
        bar.grid(row=3, column=0, sticky="ew", padx=8, pady=(0, 6))
        bar.columnconfigure(0, weight=1)
        self._status_var = tk.StringVar()
        tk.Label(bar, textvariable=self._status_var, anchor="w").grid(row=0, column=0, sticky="w")
        # 실행 버튼은 우측 하단에 고정
        self._run_btn = ttk.Button(bar, text=t("editor_execute"), command=self._on_run_click)
        self._run_btn.grid(row=0, column=1, sticky="e")

    def _bind_keys(self) -> None:
        self._key_ids = [(seq, self._root.bind(seq, fn, add="+")) for seq, fn in (
            ("<Control-z>", lambda e: self._undo()),
            ("<Control-y>", lambda e: self._redo()),
            ("<Control-Z>", lambda e: self._redo()),
        )]

    def destroy(self) -> None:
        self._watcher.stop()
        for seq, fid in self._key_ids:
            self._root.unbind(seq, fid)
        super().destroy()

    # ─── 모델 → 화면 ───────────────────────────────────────────

    def _sync_controls(self) -> None:
        # 모델의 레벨/형식을 상단 바 컨트롤에 반영 (되돌리기 후에도 호출)
        settings = self._session.model.state.settings
        self._syncing = True
        self._level_var.set(settings.level)
        opts = FMT_OPTS_BY_LEVEL[settings.level]
        for i, combo in enumerate(self._fmt_combos):
            if opts[i]:
                combo["values"] = opts[i]
                self._fmt_vars[i].set(settings.date_fmts[i])
                combo.state(["!disabled"])
            else:
                self._fmt_vars[i].set("")
                combo["values"] = []
                combo.state(["disabled"])
        self._syncing = False

    def _refresh(self) -> None:
        model = self._session.model
        state = model.state
        root = model.build_tree()
        self._folder_tree.refresh(root, model.new_paths, self._selected_id)
        if self._selected_id and self._folder_tree.node(self._selected_id) is None:
            self._selected_id = None
        self._schedule_list.refresh(state.schedules, overlap_warnings(state.schedules), not events_applicable(state.settings), self._selected_id)
        self._render_preview()
        self._undo_btn.config(state="normal" if self._session.can_undo else "disabled")
        self._redo_btn.config(state="normal" if self._session.can_redo else "disabled")
        self._update_status()

    def _render_preview(self) -> None:
        self._preview.delete(*self._preview.get_children())
        node = self._folder_tree.node(self._selected_id) if self._selected_id else None
        if node is None:
            return
        model = self._session.model
        owner = _leaf_labels(node)
        for path in sorted(node.all_photos(), key=lambda p: p.name.lower()):
            shot = model.dates[path]
            is_new = path in model.new_paths
            name = ("● " if is_new else "") + path.name
            date = shot.date.isoformat() if shot.date else "-"
            self._preview.insert("", "end", iid=str(path), values=(name, date, t(_SOURCE_KEYS[shot.source]), owner.get(path, "")), tags=("new",) if is_new else ())

    def _update_status(self) -> None:
        model = self._session.model
        count = len(model.photos)
        last = self._watcher.last_checked if hasattr(self, "_watcher") else None
        if last is None:
            text = t("editor_status_never").format(count=count)
        else:
            text = t("editor_status").format(time=datetime.datetime.fromtimestamp(last).strftime("%H:%M:%S"), count=count)
        paused = model.paused_override_count()
        if paused:
            text = t("editor_paused").format(n=paused) + " · " + text
        self._status_var.set(text)

    # ─── 선택 동기화 ───────────────────────────────────────────

    # TreeviewSelect는 비동기로 전달되어 두 뷰가 서로를 다시 호출하므로, 이미 선택된 ID면 무시해 되돌아오는 호출을 끊음
    def _on_schedule_selected(self, schedule_id: str) -> None:
        if schedule_id == self._selected_id:
            return
        self._selected_id = schedule_id
        self._folder_tree.select(schedule_id)
        self._render_preview()

    def _on_folder_selected(self, folder_id: str) -> None:
        if folder_id == self._selected_id:
            return
        self._selected_id = folder_id
        self._schedule_list.select(folder_id)
        self._render_preview()

    def _select_and_refresh(self, folder_id: str | None) -> None:
        self._selected_id = folder_id
        self._refresh()

    # ─── 일정 추가/편집/삭제 ────────────────────────────────────

    def _schedule(self, schedule_id: str | None) -> Schedule | None:
        return next((s for s in self._session.model.state.schedules if s.id == schedule_id), None)

    def _default_range(self) -> tuple[datetime.date, datetime.date]:
        # 선택한 사진이 있으면 그 사진들의 최소~최대 촬영일, 없으면 오늘
        dates = [self._session.model.dates[Path(i)].date for i in self._preview.selection()]
        dates = [d for d in dates if d is not None]
        if dates:
            return min(dates), max(dates)
        today = datetime.date.today()
        return today, today

    def _add_schedule(self) -> None:
        start, end = self._default_range()
        schedule = ask_schedule(self, None, start, end)
        if schedule is not None:
            self._session.add_schedule(schedule)
            self._select_and_refresh(schedule.id)

    def _edit_schedule(self, schedule_id: str | None) -> None:
        schedule = self._schedule(schedule_id)
        if schedule is None:
            return
        today = datetime.date.today()
        updated = ask_schedule(self, schedule, today, today)
        if updated is not None and updated != schedule:
            self._session.update_schedule(updated)
            self._select_and_refresh(updated.id)

    def _delete_schedule(self, schedule_id: str | None) -> None:
        if self._schedule(schedule_id) is None:
            return
        self._session.delete_schedule(schedule_id)
        self._select_and_refresh(None if self._selected_id == schedule_id else self._selected_id)

    # ─── 폴더 트리 우클릭 메뉴 ──────────────────────────────────

    def _on_tree_right_click(self, event: tk.Event) -> None:  # type: ignore[type-arg]
        tree = self._folder_tree.tree
        row = tree.identify_row(event.y)
        if row:
            tree.selection_set(row)
        node = self._folder_tree.node(row) if row else None
        is_schedule = self._schedule(row) is not None
        menu = tk.Menu(self, tearoff=False)
        menu.add_command(label=t("editor_add"), command=self._add_schedule)
        menu.add_command(label=t("editor_edit"), command=lambda: self._edit_schedule(row), state="normal" if is_schedule else "disabled")
        menu.add_command(label=t("editor_delete"), command=lambda: self._delete_schedule(row), state="normal" if is_schedule else "disabled")
        menu.add_separator()
        movable = node is not None and node.droppable and bool(self._preview.selection())
        menu.add_command(label=t("editor_move_here"), command=lambda: self._move_selected_to(row), state="normal" if movable else "disabled")
        menu.tk_popup(event.x_root, event.y_root)

    def _move_selected_to(self, folder_id: str) -> None:
        paths = [Path(i) for i in self._preview.selection()]
        if paths:
            self._session.move_photos(paths, folder_id)
            self._refresh()

    # ─── 레벨/형식, 되돌리기 ───────────────────────────────────

    def _on_level_change(self) -> None:
        if self._syncing:
            return
        settings = self._session.model.state.settings
        level = self._level_var.get()
        self._apply_settings(replace(settings, level=level, date_fmts=fit_formats(level, settings.date_fmts)))

    def _on_fmt_change(self) -> None:
        if self._syncing:
            return
        settings = self._session.model.state.settings
        fmts = tuple(v.get() for v in self._fmt_vars)
        self._apply_settings(replace(settings, date_fmts=fmts))  # type: ignore[arg-type]

    def _apply_settings(self, settings) -> None:
        self._session.set_settings(settings)
        self._sync_controls()
        self._refresh()

    def _undo(self) -> None:
        if self._session.undo():
            self._sync_controls()
            self._refresh()

    def _redo(self) -> None:
        if self._session.redo():
            self._sync_controls()
            self._refresh()

    # ─── 캘린더 Import ─────────────────────────────────────────

    def _import_calendar(self) -> None:
        model = self._session.model
        dates = [s.date for s in model.dates.values() if s.date is not None and s.source not in (DateSource.CTIME, DateSource.NONE)]
        today = datetime.date.today()
        start, end = (min(dates), max(dates)) if dates else (today, today)
        items = run_import_flow(self, model.state.schedules, start, end, self._config.sep_text, model.state.settings.sep_block)
        if items:
            self._session.import_schedules(items)
            self._refresh()

    # ─── 변경 감지 ─────────────────────────────────────────────

    def _on_check_result(self, result: ChangeCheck | None, error: Exception | None, tag: str) -> None:
        executing = tag == "execute"
        if error is not None:
            if isinstance(error, SourceUnavailable) or isinstance(error, OSError):
                self._show_banner(t("editor_source_missing"))
            self._finish_execute_check()
            return
        if result is not None:
            self._session.apply_changes(result)
            self._counts[0] += len(result.diff.added)
            self._counts[1] += len(result.diff.removed)
            self._counts[2] += len(result.diff.modified)
            text = t("editor_changed").format(added=self._counts[0], removed=self._counts[1], modified=self._counts[2])
            if executing:
                text += "\n" + t("editor_execute_changed")
            self._show_banner(text)
            self._refresh()
        else:
            self._update_status()
        if executing and result is None:
            self._start_execute()
        elif executing:
            self._finish_execute_check()

    def _show_banner(self, text: str) -> None:
        self._banner_text.set(text)
        self._banner.grid(row=1, column=0, sticky="ew", padx=8, pady=2)

    def _dismiss_banner(self) -> None:
        # 배너만 닫음 (빨간 점은 유지, 누적 건수는 새로 시작)
        self._banner.grid_remove()
        self._counts = [0, 0, 0]

    # ─── 실행 / 나가기 ─────────────────────────────────────────

    def _on_run_click(self) -> None:
        # 최종 변경 확인을 먼저 하고, 변경이 없을 때만 실행 (변경이 있으면 반영만 하고 사용자가 다시 누름)
        if self._executing:
            return
        self._executing = True
        self._run_btn.config(state="disabled")
        self._watcher.check_now("execute")

    def _finish_execute_check(self) -> None:
        self._executing = False
        self._run_btn.config(state="normal")

    def _start_execute(self) -> None:
        if self._session.options.delete_source and not messagebox.askyesno(t("confirm_delete_title"), t("confirm_delete_msg"), parent=self):
            self._finish_execute_check()
            return
        self._watcher.stop()
        plan, header, options = self._session.to_execution()
        self._on_execute(plan, header, options)

    def confirm_leave(self) -> bool:
        # 편집 내용이 있으면 폐기 확인 (설정으로 / 창 닫기 공통)
        if not self._session.dirty:
            return True
        return messagebox.askyesno(t("editor_discard_title"), t("editor_discard_msg"), parent=self)

    def _on_back_click(self) -> None:
        if self.confirm_leave():
            self._on_back()


def _leaf_labels(node: FolderNode) -> dict[Path, str]:
    # 사진 → 실제 배치된 폴더 이름 (하위 포함 보기에서 어느 폴더인지 구분하기 위함)
    result: dict[Path, str] = {}
    for p in node.photos:
        result[p] = node.label
    for child in node.children:
        result.update(_leaf_labels(child))
    return result
