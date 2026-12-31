import datetime
import os
import tkinter as tk
import webbrowser
from dataclasses import replace
from pathlib import Path
from tkinter import messagebox, ttk
from typing import Callable
from app.config import AppConfig
from app.core.change_watch import ChangeWatcher
from app.core.editor_session import ChangeCheck, EditorSession, SourceUnavailable
from app.core.exif_reader import DateSource
from app.core.organizer import ExecuteOptions, PlanHeader
from app.core.plan import ExecutionPlan, FolderKind, FolderNode, Schedule, events_applicable, new_schedule_id, default_month_name, overlap_warnings, parse_date_folder_id, Granularity
from app.core.thumbnails import THUMB_LARGE, THUMB_SMALL, ThumbCache, ThumbnailLoader
from app.i18n import t
from app.settings_store import FMT_OPTS_BY_LEVEL, fit_formats
from app.ui.drag_drop import DragController
from app.ui.execute_dialog import ask_execute
from app.ui.file_table import FileTable
from app.ui.folder_tree import FolderTree
from app.ui.icons import icon_button, icon_radio
from app.ui.import_dialog import run_import_flow
from app.ui.photo_view import PhotoRow, PhotoViewBase
from app.ui.schedule_list import ScheduleList
from app.ui.language_button import language_button
from app.ui.settings_bar import SettingsBar
from app.ui.thumb_grid import ThumbGrid
from app.ui.theme import GAP
from app.ui.tooltip import Tooltip

_SOURCE_KEYS = {DateSource.EXIF: "source_exif", DateSource.FILENAME: "source_filename", DateSource.CTIME: "source_ctime", DateSource.MTIME: "source_mtime", DateSource.NONE: "source_none"}
_INFO_BG = "#e8f1ff"
_LINK_FG = "#0b5cad"
_HELP_URL = "https://support.google.com/calendar/answer/37111?hl={lang}"
_FMT_WIDTHS = (10, 7, 4)   # 레벨별 형식 목록의 가장 긴 값에 맞춘 폭 (상단 바를 한 줄에 담기 위함)
_VIEW_MODES = (("details", "editor_view_details"), ("small", "editor_view_small"), ("large", "editor_view_large"))   # (모드, 아이콘 이름 겸 툴팁 키)


class EditorScreen(tk.Frame):
    # 가상 분류 편집 화면. 모델 변경은 모두 EditorSession을 거치고, 화면은 _refresh()로 모델에서 다시 그림
    def __init__(self, parent: tk.Widget, config: AppConfig, session: EditorSession, on_execute: Callable[[ExecutionPlan, PlanHeader, ExecuteOptions], None], on_back: Callable[[], None], on_language: Callable[[str], None]) -> None:
        super().__init__(parent)
        self._on_language = on_language
        self._config = config
        self._session = session
        self._on_execute = on_execute
        self._on_back = on_back
        self._toplevel = parent.winfo_toplevel()
        self._selected_ids: list[str] = []   # 폴더 트리·일정 목록에서 함께 선택된 항목 (여러 개 가능)
        self._syncing = False
        self._counts = [0, 0, 0]
        self._executing = False
        self._view_mode = "large"
        self._views: dict[str, PhotoViewBase] = {}
        self._cache = ThumbCache()
        self._loader = ThumbnailLoader(self._cache, THUMB_LARGE, lambda fn: self._post(fn), self._on_thumb_ready)
        self._build_ui()
        self._drag = DragController(self._toplevel, self._folder_tree.tree, self._can_drop, self._on_drop, self._folder_tree.expand, self._folder_tree.set_drag_over)
        self._bind_keys()
        self._sync_controls()
        self._refresh()
        self._watcher = ChangeWatcher(self._toplevel, session.detect_changes, self._on_check_result)
        self._watcher.start()

    @property
    def session(self) -> EditorSession:
        return self._session

    def _post(self, fn: Callable[[], None]) -> None:
        # 백그라운드 스레드 → UI 스레드 (기존 화면과 같은 after 방식, 창이 닫힌 뒤에는 무시)
        try:
            self._toplevel.after(0, fn)
        except RuntimeError:
            pass

    # ─── UI 빌드 ───────────────────────────────────────────────

    def _build_ui(self) -> None:
        self.columnconfigure(0, weight=1)
        self.rowconfigure(4, weight=1)
        self._build_settings_block()
        ttk.Separator(self, orient="horizontal").grid(row=1, column=0, sticky="ew")
        self._build_banner()
        self._build_toolbar()

        paned = tk.PanedWindow(self, orient=tk.HORIZONTAL, sashwidth=4)
        paned.grid(row=4, column=0, sticky="nsew", padx=8, pady=(0, 4))
        left = tk.PanedWindow(paned, orient=tk.VERTICAL, sashwidth=4)
        paned.add(left, minsize=420)
        self._schedule_list = ScheduleList(left, self._on_schedules_selected, self._add_schedule, self._update_schedule, self._delete_schedules, self._paste_schedules)
        left.add(self._schedule_list, minsize=120)
        self._folder_tree = FolderTree(left, self._on_folder_selected, self._rename_folder, self._folder_name, lambda: self._session.model.state.settings.sep_block)
        left.add(self._folder_tree, minsize=160)
        self._folder_tree.tree.bind("<Delete>", lambda e: self._delete_schedules(self._selected_ids))
        self._build_action_buttons()
        self._schedule_list.on_month = self._add_month

        right = tk.Frame(paned)
        paned.add(right, minsize=300)
        self._build_preview(right)
        self._build_status_bar()

    def _build_settings_block(self) -> None:
        # 1블록: 이전 단계 / 레벨·날짜 형식 / 폴더명 구분자 / 캘린더 가져오기·언어. 너비가 모자라면 구분자만 둘째 줄로 내림
        block = ttk.Frame(self, padding=(10, 8))
        block.grid(row=0, column=0, sticky="ew")
        block.columnconfigure(1, weight=1)
        left = ttk.Frame(block)
        left.grid(row=0, column=0, sticky="ns")
        right = ttk.Frame(block)
        right.grid(row=0, column=2, sticky="ns")
        self._settings_bar = SettingsBar(block, lambda: self._session.model.state.settings, self._apply_settings)
        self._top_parts = (block, left, right)
        block.bind("<Configure>", lambda e: self._place_settings_bar())
        back = tk.Button(left, text=t("editor_back"), command=self._on_back_click, relief="flat", borderwidth=0, pady=0, cursor="hand2", foreground=_LINK_FG, activeforeground=_LINK_FG, font=("TkDefaultFont", 10, "bold"))
        back.pack(side="left", padx=(0, 14))

        tk.Label(left, text=t("editor_level")).pack(side="left", padx=(0, 4))
        self._level_var = tk.IntVar()
        for v in (1, 2, 3):
            ttk.Radiobutton(left, text=str(v), variable=self._level_var, value=v, command=self._on_level_change).pack(side="left", padx=2)
        self._fmt_vars = [tk.StringVar(), tk.StringVar(), tk.StringVar()]
        self._fmt_combos: list[ttk.Combobox] = []
        for i, var in enumerate(self._fmt_vars):
            combo = ttk.Combobox(left, textvariable=var, state="readonly", width=_FMT_WIDTHS[i])
            combo.bind("<<ComboboxSelected>>", lambda e: self._on_fmt_change())
            combo.pack(side="left", padx=(6 if i == 0 else 2, 0))
            self._fmt_combos.append(combo)

        language_button(right, self._config.language, self._on_language).pack(side="right", padx=(6, 0))
        help_btn = ttk.Button(right, text="?", width=2, command=self._open_import_help)
        help_btn.pack(side="right")
        Tooltip(help_btn, t("editor_import_help"))
        ttk.Button(right, text=t("editor_import"), command=self._import_calendar).pack(side="right", padx=(0, 4))
        self._settings_row2: bool | None = None
        block.update_idletasks()
        self._place_settings_bar()

    def _place_settings_bar(self) -> None:
        # 한 줄에 다 들어가면 날짜 형식 옆에, 아니면 둘째 줄에 둠 (필요 너비 기준이라 배치가 바뀌어도 되돌아가며 흔들리지 않음)
        block, left, right = self._top_parts
        need = left.winfo_reqwidth() + self._settings_bar.winfo_reqwidth() + right.winfo_reqwidth() + 24
        # 아직 화면에 붙기 전(너비 1)에는 창 너비로 판단해 처음부터 올바른 줄에 놓음 (그렇지 않으면 첫 화면이 잠깐 어그러져 보임)
        width = block.winfo_width() if block.winfo_ismapped() else self.master.winfo_width() - 20
        row2 = width < need
        if row2 == self._settings_row2:
            return
        self._settings_row2 = row2
        if row2:
            self._settings_bar.grid(row=1, column=0, columnspan=3, rowspan=1, sticky="w", padx=0, pady=(6, 0))
        else:
            self._settings_bar.grid(row=0, column=1, columnspan=1, rowspan=1, sticky="w", padx=(10, 0), pady=0)

    def _build_toolbar(self) -> None:
        # 2블록 상단: 편집 도구 (되돌리기/다시 실행은 아이콘만)
        bar = ttk.Frame(self, padding=(10, 6, 10, 2))
        bar.grid(row=3, column=0, sticky="ew")
        self._undo_btn = icon_button(bar, "undo", t("editor_undo"), self._undo)
        self._undo_btn.pack(side="left", padx=(0, GAP))
        self._redo_btn = icon_button(bar, "redo", t("editor_redo"), self._redo)
        self._redo_btn.pack(side="left")

    def _build_banner(self) -> None:
        self._banner = tk.Frame(self, background=_INFO_BG)
        self._banner_text = tk.StringVar()
        tk.Label(self._banner, textvariable=self._banner_text, background=_INFO_BG, anchor="w", justify="left").pack(side="left", padx=8, pady=3)
        ttk.Button(self._banner, text=t("editor_changed_ok"), command=self._dismiss_banner).pack(side="right", padx=6, pady=2)

    def _build_preview(self, parent: tk.Widget) -> None:
        parent.rowconfigure(1, weight=1)
        parent.columnconfigure(0, weight=1)
        head = tk.Frame(parent)
        head.grid(row=0, column=0, sticky="ew")
        self._preview_title = tk.Label(head, text=t("editor_preview"), anchor="w", font=("TkDefaultFont", 9, "bold"))
        self._preview_title.pack(side="left", padx=4)
        self._view_var = tk.StringVar(value="large")
        for mode, key in reversed(_VIEW_MODES):   # 아이콘을 눌러 바로 고름 (오른쪽부터 채워 자세히/작게/크게 순서로 보임)
            icon_radio(head, mode, t(key), self._view_var, mode, self._on_view_mode_change).pack(side="right", padx=GAP // 2)
        self._view_holder = tk.Frame(parent)
        self._view_holder.grid(row=1, column=0, sticky="nsew")
        self._view_holder.rowconfigure(0, weight=1)
        self._view_holder.columnconfigure(0, weight=1)

    def _build_status_bar(self) -> None:
        bar = tk.Frame(self)
        bar.grid(row=5, column=0, sticky="ew", padx=8, pady=(0, 6))
        bar.columnconfigure(0, weight=1)
        self._status_var = tk.StringVar()
        tk.Label(bar, textvariable=self._status_var, anchor="w").grid(row=0, column=0, sticky="w")
        # 실행 버튼은 우측 하단에 고정
        self._run_btn = ttk.Button(bar, text=t("editor_execute"), command=self._on_run_click)
        self._run_btn.grid(row=0, column=1, sticky="e")

    def _bind_keys(self) -> None:
        self._key_ids = [(seq, self._toplevel.bind(seq, fn, add="+")) for seq, fn in (
            ("<Control-z>", lambda e: self._undo()),
            ("<Control-y>", lambda e: self._redo()),
            ("<Control-Z>", lambda e: self._redo()),
        )]

    def destroy(self) -> None:
        self._watcher.stop()
        self._drag.cancel()
        self._loader.shutdown()
        for seq, fid in self._key_ids:
            self._toplevel.unbind(seq, fid)
        super().destroy()

    # ─── 모델 → 화면 ───────────────────────────────────────────

    def _sync_controls(self) -> None:
        # 모델의 레벨/형식을 상단 바 컨트롤에 반영 (되돌리기 후에도 호출)
        settings = self._session.model.state.settings
        self._settings_bar.refresh()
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
        self._folder_tree.refresh(root, model.new_paths, self._selected_ids)
        self._selected_ids = [i for i in self._selected_ids if self._folder_tree.node(i) is not None]
        selected = [i for i in self._selected_ids if self._schedule(i)]
        self._schedule_list.refresh(state.schedules, overlap_warnings(state.schedules), not events_applicable(state.settings), selected)
        editable = {s.id for s in state.schedules}
        if events_applicable(state.settings):   # 일정으로 바뀌지 않은 하루 단위 날짜 폴더도 더블클릭해 이름을 붙일 수 있음
            editable |= {i for i in self._folder_tree.node_ids() if (p := parse_date_folder_id(i)) is not None and p[1] == Granularity.DAY}
        self._folder_tree.set_editable(editable)
        self._render_preview()
        self._update_actions()
        self._undo_btn.config(state="normal" if self._session.can_undo else "disabled")
        self._redo_btn.config(state="normal" if self._session.can_redo else "disabled")
        self._update_status()

    # ─── 우측 사진 영역 (자세히 / 작게 / 크게) ──────────────────

    def _view(self) -> PhotoViewBase:
        # 작게/크게는 같은 그리드를 칸 크기만 바꿔 씀
        key = "details" if self._view_mode == "details" else "grid"
        view = self._views.get(key)
        if view is None:
            view = FileTable(self._view_holder, self) if key == "details" else ThumbGrid(self._view_holder, self, self._loader)
            view.grid(row=0, column=0, sticky="nsew")
            self._views[key] = view
        return view

    def _on_view_mode_change(self) -> None:
        mode = self._view_var.get()
        if mode == self._view_mode:
            return
        carried = self._view().selection()
        for view in self._views.values():
            view.grid_remove()
        self._view_mode = mode
        view = self._view()
        view.grid()
        if mode in ("small", "large"):
            assert isinstance(view, ThumbGrid)
            view.set_size(THUMB_SMALL if mode == "small" else THUMB_LARGE)
        self._render_preview()
        view.select_paths(carried)

    def _photo_rows(self, nodes: list[FolderNode]) -> list[PhotoRow]:
        # 여러 폴더를 선택하면 사진을 합쳐 보여줌 (상위·하위 폴더를 함께 골라도 한 번만 나옴)
        model = self._session.model
        owner: dict[Path, str] = {}
        for node in nodes:
            owner.update(_leaf_labels(node))
        rows = []
        for path in sorted(owner, key=lambda p: p.name.lower()):
            shot = model.dates[path]
            stamp = model.photos[path].stamp
            rows.append(PhotoRow(path, shot.date.isoformat() if shot.date else "-", t(_SOURCE_KEYS[shot.source]), owner.get(path, ""), path in model.new_paths, (stamp.mtime_ns, stamp.size)))
        return rows

    def _render_preview(self) -> None:
        nodes = [n for n in (self._folder_tree.node(i) for i in self._selected_ids) if n is not None]
        rows = self._photo_rows(nodes)
        self._preview_title.config(text=f"{t('editor_preview')} ({len(rows)})")
        self._view().set_rows(rows)

    def _on_thumb_ready(self, key: object) -> None:
        view = self._views.get("grid")
        if isinstance(view, ThumbGrid):
            view.on_thumbnail_ready(key)

    # PhotoViewHost 구현 (사진 보기 위젯이 부모에 알리는 이벤트)
    def on_selection_changed(self) -> None:
        pass

    def open_file(self, path: Path) -> None:
        # 큰 미리보기 패널이 없으므로 더블클릭/Enter로 기본 보기 프로그램에서 열어 봄 (읽기만 함)
        try:
            os.startfile(path)  # type: ignore[attr-defined]
        except (OSError, AttributeError):
            pass

    def show_context_menu(self, x_root: int, y_root: int) -> None:
        view = self._view()
        menu = tk.Menu(self, tearoff=False)
        menu.add_command(label=t("editor_select_all"), command=view.select_all)
        menu.add_separator()
        menu.add_command(label=t("editor_selected_n").format(n=len(view.selection())), state="disabled")
        menu.tk_popup(x_root, y_root)

    def drag_start(self, paths: list[Path], source: tk.Widget) -> None:
        self._drag.start(paths, source)

    def drag_move(self, x_root: int, y_root: int) -> None:
        self._drag.move(x_root, y_root)

    def drag_finish(self, x_root: int, y_root: int) -> None:
        self._drag.finish(x_root, y_root)

    def _can_drop(self, folder_id: str) -> bool:
        node = self._folder_tree.node(folder_id)
        return node is not None and node.droppable

    def _on_drop(self, paths: list[Path], folder_id: str) -> None:
        assigned = self._session.model.assign()
        if all(assigned.get(p) == folder_id for p in paths):
            return   # 이미 그 폴더에 있는 사진만 놓았다면 변경하지 않음
        self._session.move_photos(paths, folder_id)
        self._refresh()   # 선택된 폴더는 그대로 두고 건수와 목록만 다시 그림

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
    def _on_schedules_selected(self, ids: list[str]) -> None:
        if set(ids) == {i for i in self._selected_ids if self._schedule(i)}:
            return
        self._selected_ids = list(ids)
        self._folder_tree.select(ids)
        self._render_preview()
        self._update_actions()

    def _on_folder_selected(self, ids: list[str]) -> None:
        if set(ids) == set(self._selected_ids):
            return
        self._selected_ids = list(ids)
        self._schedule_list.select(ids)
        self._render_preview()
        self._update_actions()

    # ─── 일정 추가/수정/삭제/붙여넣기 ───────────────────────────

    def _schedule(self, schedule_id: str | None) -> Schedule | None:
        return next((s for s in self._session.model.state.schedules if s.id == schedule_id), None)

    def _default_range(self) -> tuple[datetime.date, datetime.date]:
        # 선택한 사진이 있으면 그 사진들의 최소~최대 촬영일, 없으면 오늘
        dates = [self._session.model.dates[p].date for p in self._view().selection() if p in self._session.model.dates]
        dates = [d for d in dates if d is not None]
        if dates:
            return min(dates), max(dates)
        today = datetime.date.today()
        return today, today

    def _add_schedule(self) -> None:
        start, end = self._default_range()
        schedule = Schedule(new_schedule_id(), FolderKind.EVENT, "", start, end)
        self._session.add_schedule(schedule)
        self._select_and_refresh(schedule.id)
        self._schedule_list.begin_edit(schedule.id, "name")   # 이름부터 바로 입력

    def _update_schedule(self, schedule: Schedule) -> None:
        self._session.update_schedule(schedule)
        self._select_and_refresh(self._selected_ids or [schedule.id])

    def _delete_schedules(self, ids: list[str]) -> None:
        ids = [i for i in ids if self._schedule(i) is not None]
        if not ids:
            return
        self._session.delete_schedules(ids)
        self._select_and_refresh([i for i in self._selected_ids if i not in ids])

    def _paste_schedules(self, items: list[Schedule], skipped: int) -> None:
        if items:
            self._session.import_schedules(items)
            self._select_and_refresh(items[-1].id)
        if skipped:
            messagebox.showinfo(t("editor_paste"), t("editor_paste_skipped").format(n=skipped), parent=self)

    def _select_and_refresh(self, folder_ids: str | list[str] | None) -> None:
        self._selected_ids = [folder_ids] if isinstance(folder_ids, str) else list(folder_ids or [])
        self._refresh()

    # ─── 추가 / 복제 / 삭제 / 월 폴더 버튼 (우클릭 메뉴는 쓰지 않음) ──

    def _build_action_buttons(self) -> None:
        lst, tree = self._schedule_list.toolbar, self._folder_tree.toolbar
        self._action_btns: dict[str, list[ttk.Button]] = {"clone": [], "delete": []}
        specs = (
            (lst, (("folder_plus", self._add_all_months), ("add", self._add_schedule), ("clone", lambda: self._clone_schedules(self._schedule_list.selected_ids())), ("delete", lambda: self._delete_schedules(self._schedule_list.selected_ids())))),
            (tree, (("add", self._add_schedule), ("clone", lambda: self._clone_schedules(self._selected_ids)), ("delete", lambda: self._delete_schedules(self._selected_ids)))),
        )
        for bar, items in specs:
            for name, cmd in items:
                btn = icon_button(bar, name, t(f"editor_{'bulk' if name == 'folder_plus' else name}"), cmd)
                btn.pack(side="left", padx=GAP // 2)
                if name in self._action_btns:
                    self._action_btns[name].append(btn)

    def _update_actions(self) -> None:
        # 선택한 대상이 일정일 때만 편집/복제/삭제를 켬 (목록은 다중 선택 기준)
        has_list = bool(self._schedule_list.selected_ids())
        is_schedule = any(self._schedule(i) is not None for i in self._selected_ids)
        for name, buttons in self._action_btns.items():
            for i, btn in enumerate(buttons):
                if name == "month":
                    continue
                on = has_list if (i == 0 and name != "edit") else is_schedule   # 목록 쪽 버튼은 목록 선택, 트리 쪽은 선택한 폴더 기준
                btn.state(["!disabled"] if on else ["disabled"])

    def _clone_schedules(self, ids: list[str | None]) -> None:
        # 이름과 기간을 그대로 복제함 (월 폴더는 같은 달이 겹치므로 복제하지 않음)
        sources = [s for s in (self._schedule(i) for i in ids) if s is not None and s.kind == FolderKind.EVENT]
        if not sources:
            return
        clones = [replace(s, id=new_schedule_id()) for s in sources]
        self._session.import_schedules(clones)
        self._select_and_refresh(clones[-1].id)

    def _add_all_months(self) -> None:
        # 사진이 있는 모든 달의 월 폴더를 한 번에 만듦 (이미 있는 달은 건너뜀, 되돌리기 1단계)
        have = {s.month for s in self._session.model.state.schedules if s.kind == FolderKind.MONTH}
        items = [Schedule(f"month:{m.year:04d}-{m.month:02d}", FolderKind.MONTH, default_month_name(m), month=m) for m in self._session.model.photo_months() if m not in have]
        if not items:
            messagebox.showinfo(t("editor_add_all_months"), t("editor_no_new_months"), parent=self)
            return
        self._session.import_schedules(items)
        self._select_and_refresh(items[0].id)

    def _add_month(self, month: datetime.date) -> None:
        # 달력 팝업에서 보고 있던 달의 월 폴더를 새로 만듦 (이미 있으면 안내만 함)
        month = month.replace(day=1)
        if any(s.kind == FolderKind.MONTH and s.month == month for s in self._session.model.state.schedules):
            messagebox.showinfo(t("editor_add_month"), t("editor_month_exists").format(month=month.strftime("%Y-%m")), parent=self)
            return
        created = Schedule(f"month:{month.year:04d}-{month.month:02d}", FolderKind.MONTH, default_month_name(month), month=month)
        self._session.add_schedule(created)
        self._select_and_refresh(created.id)

    def _folder_name(self, folder_id: str) -> str:
        schedule = self._schedule(folder_id)
        return schedule.name if schedule is not None else ""

    def _rename_folder(self, folder_id: str, name: str) -> None:
        # 트리에서 더블클릭해 바꾼 이름 반영. 일정이 아직 없는 하루 단위 날짜 폴더는 이름을 넣으면 그 날짜의 일정으로 추가됨
        schedule = self._schedule(folder_id)
        if schedule is not None:
            self._update_schedule(replace(schedule, name=name))
            return
        parsed = parse_date_folder_id(folder_id)
        if parsed is None or parsed[1] != Granularity.DAY or not name:
            return
        created = Schedule(f"day:{parsed[0].isoformat()}", FolderKind.EVENT, name, parsed[0], parsed[0])
        self._session.add_schedule(created)
        self._select_and_refresh(created.id)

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

    def _typing(self) -> bool:
        # 입력창에서 글자를 편집 중이면 앱 단위 되돌리기 단축키는 무시함
        return isinstance(self._toplevel.focus_get(), (tk.Entry, ttk.Entry))

    def _undo(self) -> None:
        if not self._typing() and self._session.undo():
            self._sync_controls()
            self._refresh()

    def _redo(self) -> None:
        if not self._typing() and self._session.redo():
            self._sync_controls()
            self._refresh()

    # ─── 캘린더 Import ─────────────────────────────────────────

    def _open_import_help(self) -> None:
        webbrowser.open(_HELP_URL.format(lang="ko" if self._config.language == "ko" else "en"))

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
        session = self._session
        picked = ask_execute(self, session.source_dir, str(session.target_dir) if str(session.target_dir) != "." else "", session.options, session.summary())
        if picked is None or (picked[1].delete_source and not messagebox.askyesno(t("confirm_delete_title"), t("confirm_delete_msg"), parent=self)):
            self._finish_execute_check()
            return
        self._watcher.stop()
        plan, header, options = session.to_execution(*picked)
        self._on_execute(plan, header, options)

    def confirm_leave(self) -> bool:
        # 편집 내용이 있으면 폐기 확인 (설정으로 / 창 닫기 공통)
        if not self._session.dirty:
            return True
        return messagebox.askyesno(t("editor_discard_title"), t("editor_discard_msg"), parent=self)

    def _on_back_click(self) -> None:
        # 돌아가면 스캔 결과와 편집 내용이 사라지고 다음 실행 때 다시 스캔하므로 항상 확인함
        if messagebox.askyesno(t("editor_back_title"), t("editor_back_msg"), parent=self):
            self._on_back()


def _leaf_labels(node: FolderNode) -> dict[Path, str]:
    # 사진 → 실제 배치된 폴더 이름 (하위 포함 보기에서 어느 폴더인지 구분하기 위함)
    result: dict[Path, str] = {}
    for p in node.photos:
        result[p] = node.label
    for child in node.children:
        result.update(_leaf_labels(child))
    return result
