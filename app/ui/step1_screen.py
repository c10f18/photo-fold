import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
import datetime
from pathlib import Path
from tkcalendar import DateEntry
import app.i18n as i18n
from app.i18n import t
from app.config import AppConfig, FolderEntry
from app.core.date_utils import normalize_date, format_date_component
from app.core.calendar_parser import parse_ics
from app.core.organizer import build_target_path
from app.core.ext_groups import EXT_GROUPS, DEFAULT_EXTS, apply_group, is_group_selected
from app.settings_store import SepState, default_seps, SEP_BLOCK_KEYS, SEP_RANGE_KEYS, SEP_TEXT_KEYS, FMT_L1_OPTS, FMT_L1_L2_OPTS, FMT_L1_L3_OPTS, FMT_L2_L2_OPTS, FMT_L2_L3_OPTS, FMT_L3_L3_OPTS


# 금지 문자 셋
_FORBIDDEN = set('\\/:*?"<>|')

# 미리보기용 샘플 날짜
_SAMPLE_DATES = [datetime.date(2026, 1, 1), datetime.date(2026, 1, 15), datetime.date(2026, 2, 5), datetime.date(2026, 2, 20), datetime.date(2026, 3, 10), datetime.date(2026, 4, 8)]
_SAMPLE_ENTRIES = [
    FolderEntry("2026-01-01", "2026-01-04", "Sample_Folder_Name"),
    FolderEntry("2026-02-05", "2026-02-05", ""),
    FolderEntry("2026-02-20", "2026-02-20", ""),
    FolderEntry("2026-03-10", "2026-03-10", ""),
    FolderEntry("2026-04-08", "2026-04-08", ""),
    FolderEntry("2026-05-01", "2026-05-01", ""),
]


class _Tooltip:
    # 마우스 오버 툴팁 위젯
    def __init__(self, widget: tk.Widget, get_text_fn: "Callable[[], str]") -> None:
        self._widget = widget
        self._get_text = get_text_fn
        self._tip: tk.Toplevel | None = None
        widget.bind("<Enter>", self._show)
        widget.bind("<Leave>", self._hide)

    def _show(self, event: tk.Event) -> None:  # type: ignore[type-arg]
        if self._tip:
            return
        x = self._widget.winfo_rootx() + 20
        y = self._widget.winfo_rooty() + self._widget.winfo_height()
        self._tip = tk.Toplevel(self._widget)
        self._tip.wm_overrideredirect(True)
        self._tip.wm_geometry(f"+{x}+{y}")
        tk.Label(self._tip, text=self._get_text(), background="#ffffe0", relief="solid", borderwidth=1).pack()

    def _hide(self, event: tk.Event) -> None:  # type: ignore[type-arg]
        if self._tip:
            self._tip.destroy()
            self._tip = None


class Step1Screen(tk.Frame):
    def __init__(self, parent: tk.Widget, config: AppConfig, on_run: "Callable[[AppConfig], None]", seps: "dict[str, SepState] | None" = None) -> None:
        super().__init__(parent)
        self._config = config
        self._on_run = on_run
        # 복원된 구분자 콤보 선택 상태 (없으면 config 값에서 유추)
        self._init_seps = seps if seps else default_seps(config)
        self._edit_entry: ttk.Entry | None = None
        self._sort_col: str | None = None
        self._sort_dir: int = 0  # 0=없음, 1=오름차순, -1=내림차순

        # 위젯 참조 저장용 딕셔너리 (i18n 갱신용)
        self._labels: dict[str, tk.Widget] = {}

        self._build_ui()
        self._apply_restored_exts()
        self._refresh_texts()
        self._validate()
        self._refresh_preview()

    # ─── UI 빌드 ───────────────────────────────────────────────

    def _build_ui(self) -> None:
        self.rowconfigure(3, weight=1)
        self.columnconfigure(0, weight=1)

        self._build_top_bar()
        self._build_delete_warning()
        self._build_ext_section()

        # 좌우 분할 PanedWindow
        paned = tk.PanedWindow(self, orient=tk.HORIZONTAL, sashwidth=4)
        paned.grid(row=3, column=0, sticky="nsew", padx=20, pady=4)

        # 좌측 컨테이너 (스크롤 가능)
        left_container = tk.Frame(paned)
        self._left_container = left_container
        left_container.rowconfigure(0, weight=1)
        left_container.columnconfigure(0, weight=1)
        paned.add(left_container, minsize=546)

        left_canvas = tk.Canvas(left_container, borderwidth=0)
        left_scroll = ttk.Scrollbar(left_container, orient="vertical", command=left_canvas.yview)
        self._left_frame = tk.Frame(left_canvas)

        self._left_frame.bind("<Configure>", lambda e: left_canvas.configure(scrollregion=left_canvas.bbox("all")))
        win_id = left_canvas.create_window((0, 0), window=self._left_frame, anchor="nw")
        left_canvas.configure(yscrollcommand=left_scroll.set)
        left_canvas.bind("<Configure>", lambda e: left_canvas.itemconfig(win_id, width=e.width))
        left_canvas.bind("<MouseWheel>", lambda e: left_canvas.yview_scroll(int(-1 * (e.delta / 120)), "units"))

        left_canvas.grid(row=0, column=0, sticky="nsew")
        left_scroll.grid(row=0, column=1, sticky="ns")

        self._build_path_section()
        self._build_separator_section()
        self._build_folder_table()
        self._build_dup_option()
        self._build_level_section()
        self._build_run_button()

        # 우측 미리보기
        right_frame = tk.Frame(paned)
        paned.add(right_frame, minsize=100)
        self._build_preview_panel(right_frame)

    def _build_top_bar(self) -> None:
        bar = tk.Frame(self)
        bar.grid(row=0, column=0, sticky="ew", padx=8, pady=(4, 0))
        bar.columnconfigure(0, weight=1)

        title_lbl = tk.Label(bar, text="PhotoFold", font=("TkDefaultFont", 18, "bold"))
        title_lbl.grid(row=0, column=0, sticky="w")

        self._lang_var = tk.StringVar(value=t("lang_ko") if self._config.language == "ko" else t("lang_en"))
        lang_combo = ttk.Combobox(bar, textvariable=self._lang_var, state="readonly", width=10)
        lang_combo["values"] = [t("lang_ko"), t("lang_en")]
        lang_combo.grid(row=0, column=1, sticky="e")
        lang_combo.bind("<<ComboboxSelected>>", self._on_lang_change)
        self._lang_combo = lang_combo

    def _build_delete_warning(self) -> None:
        frame = tk.LabelFrame(self, relief="solid", borderwidth=2, foreground="red")
        frame.grid(row=1, column=0, sticky="ew", padx=8, pady=4)
        self._labels["warning_delete_title"] = frame
        frame.config(text=t("warning_delete_title"))

        self._delete_var = tk.BooleanVar(value=False)
        cb = ttk.Checkbutton(frame, variable=self._delete_var, command=self._validate)
        cb.grid(row=0, column=0, sticky="w", padx=4, pady=2)
        self._labels["warning_delete_check"] = cb
        cb.config(text=t("warning_delete_check"))

        desc = tk.Label(frame, foreground="red")
        desc.grid(row=0, column=1, sticky="w", padx=(0, 8))
        self._labels["warning_delete_desc"] = desc
        desc.config(text=t("warning_delete_desc"))

        self._overwrite_var = tk.BooleanVar(value=self._config.overwrite_duplicates)
        overwrite_cb = ttk.Checkbutton(frame, variable=self._overwrite_var, command=self._on_overwrite_change)
        overwrite_cb.grid(row=1, column=0, sticky="w", padx=4, pady=(0, 4))
        self._labels["overwrite_duplicates"] = overwrite_cb

        overwrite_desc = tk.Label(frame, foreground="red")
        overwrite_desc.grid(row=1, column=1, sticky="w", padx=(0, 8))
        self._labels["overwrite_duplicates_desc"] = overwrite_desc
        overwrite_desc.config(text=t("overwrite_duplicates_desc"))

    def _build_ext_section(self) -> None:
        frame = tk.LabelFrame(self)
        frame.grid(row=2, column=0, sticky="ew", padx=8, pady=(0, 4))
        self._labels["label_ext_filter"] = frame
        frame.config(text=t("label_ext_filter"))

        inner = tk.Frame(frame)
        inner.pack(fill="x", padx=4, pady=2)
        inner.columnconfigure(2, weight=1)

        # 전체 선택/해제 버튼 (그룹 줄 우측에 세로 배치해 높이 절약)
        btn_bar = tk.Frame(inner)
        btn_bar.grid(row=0, column=2, rowspan=len(EXT_GROUPS), sticky="ne")
        select_all_btn = ttk.Button(btn_bar, command=lambda: self._set_all_exts(True))
        select_all_btn.pack(side="top", fill="x", pady=(0, 2))
        self._labels["btn_ext_select_all"] = select_all_btn
        clear_all_btn = ttk.Button(btn_bar, command=lambda: self._set_all_exts(False))
        clear_all_btn.pack(side="top", fill="x")
        self._labels["btn_ext_clear_all"] = clear_all_btn

        # 그룹별 한 줄: 그룹 체크박스 + 개별 확장자 체크박스
        self._ext_vars: dict[str, tk.BooleanVar] = {}
        self._ext_group_vars: dict[str, tk.BooleanVar] = {}
        for row, (group, exts) in enumerate(EXT_GROUPS.items()):
            group_var = tk.BooleanVar(value=False)
            self._ext_group_vars[group] = group_var
            group_cb = ttk.Checkbutton(inner, variable=group_var, command=lambda g=group: self._on_ext_group_change(g))
            group_cb.grid(row=row, column=0, sticky="w", padx=(0, 8))
            self._labels[f"ext_group_{group}"] = group_cb

            exts_frame = tk.Frame(inner)
            exts_frame.grid(row=row, column=1, sticky="w")
            for ext in exts:
                var = tk.BooleanVar(value=ext in DEFAULT_EXTS)
                self._ext_vars[ext] = var
                cb = ttk.Checkbutton(exts_frame, text=ext, variable=var, command=self._on_ext_change)
                cb.pack(side="left", padx=2)

        self._sync_ext_group_vars()

    def _build_path_section(self) -> None:
        f = self._left_frame
        row = 0

        self._source_var = tk.StringVar(value=self._config.source_dir)
        self._target_var = tk.StringVar(value=self._config.target_dir)

        # 라벨 + 입력창 + 찾아보기를 한 줄에 배치해 높이 절약
        for key, var in [("label_source", self._source_var), ("label_target", self._target_var)]:
            row_f = tk.Frame(f)
            row_f.grid(row=row, column=0, sticky="ew", padx=(8, 4), pady=(4, 0))
            lbl = tk.Label(row_f, width=13, anchor="w")
            lbl.pack(side="left")
            self._labels[key] = lbl
            entry = ttk.Entry(row_f, textvariable=var, width=40)
            entry.pack(side="left", fill="x", expand=True)
            var.trace_add("write", lambda *_: self._validate())
            btn_key = f"btn_browse_{key}"
            btn = ttk.Button(f, command=lambda v=var: self._browse(v))
            btn.grid(row=row, column=1, padx=(0, 8), pady=(4, 0))
            self._labels[btn_key] = btn
            row += 1

        f.columnconfigure(0, weight=1)

    def _build_separator_section(self) -> None:
        f = self._left_frame
        row = 4

        # 구분자 설정 영역
        sep_frame = tk.LabelFrame(f, padx=6, pady=4)
        sep_frame.grid(row=row, column=0, columnspan=2, sticky="ew", padx=8, pady=4)
        sep_frame.columnconfigure(1, weight=1)
        self._labels["sep_frame"] = sep_frame

        init = self._init_seps
        self._sep_block_var = tk.StringVar(value=self._sep_display(init["sep_block"].choice))
        self._sep_range_var = tk.StringVar(value=self._sep_display(init["sep_range"].choice))
        self._sep_text_var = tk.StringVar(value=self._sep_display(init["sep_text"].choice))
        self._sep_block_custom_var = tk.StringVar(value=init["sep_block"].custom)
        self._sep_range_custom_var = tk.StringVar(value=init["sep_range"].custom)
        self._sep_text_custom_var = tk.StringVar(value=init["sep_text"].custom)

        configs = [
            ("label_sep_block", SEP_BLOCK_KEYS, self._sep_block_var, self._sep_block_custom_var),
            ("label_sep_range", SEP_RANGE_KEYS, self._sep_range_var, self._sep_range_custom_var),
            ("label_sep_text", SEP_TEXT_KEYS, self._sep_text_var, self._sep_text_custom_var),
        ]

        self._sep_combos: list[ttk.Combobox] = []
        self._sep_custom_entries: list[ttk.Entry] = []
        self._sep_forbidden_labels: list[tk.Label] = []

        for r, (lbl_key, keys, str_var, custom_var) in enumerate(configs):
            lbl = tk.Label(sep_frame)
            lbl.grid(row=r, column=0, sticky="w", pady=2)
            self._labels[lbl_key] = lbl

            combo = ttk.Combobox(sep_frame, textvariable=str_var, state="readonly", width=18)
            combo.grid(row=r, column=1, sticky="w", padx=4)
            self._sep_combos.append(combo)

            custom_entry = ttk.Entry(sep_frame, textvariable=custom_var, width=8)
            custom_entry.grid(row=r, column=2, padx=2)
            if str_var.get() not in (t("sep_custom"), "sep_custom"):
                custom_entry.grid_remove()
            self._sep_custom_entries.append(custom_entry)
            # 금지 문자 차단
            custom_entry.bind("<KeyPress>", self._filter_forbidden_key)
            custom_var.trace_add("write", lambda *_: self._on_sep_change())

            forbidden_lbl = tk.Label(sep_frame, foreground="gray", font=("", 8))
            forbidden_lbl.grid(row=r, column=3, padx=4)
            if r < len(configs) - 1:
                forbidden_lbl.grid_remove()  # 마지막 줄에만 표시
            self._sep_forbidden_labels.append(forbidden_lbl)

            combo.bind("<<ComboboxSelected>>", lambda e, cv=custom_entry, sv=str_var: self._on_sep_combo_change(cv, sv))
            str_var.trace_add("write", lambda *_: self._on_sep_change())

    def _build_folder_table(self) -> None:
        f = self._left_frame
        row = 5

        table_outer = tk.LabelFrame(f, padx=4, pady=4)
        table_outer.grid(row=row, column=0, columnspan=2, sticky="ew", padx=8, pady=4)
        table_outer.columnconfigure(0, weight=1)
        self._labels["label_folder_list"] = table_outer

        # 상단 버튼 바
        btn_bar = tk.Frame(table_outer)
        btn_bar.grid(row=0, column=0, sticky="ew")
        btn_bar.columnconfigure(4, weight=1)  # 캘린더 버튼 이후 공간

        self._import_start_var = tk.StringVar()
        self._import_end_var = tk.StringVar()

        range_lbl = tk.Label(btn_bar)
        range_lbl.grid(row=0, column=0, padx=(0, 4))
        self._labels["label_import_range"] = range_lbl

        self._import_start_entry = DateEntry(btn_bar, textvariable=self._import_start_var, width=10, date_pattern="yyyy-mm-dd")
        self._import_start_entry.grid(row=0, column=1)
        self._import_start_entry.delete(0, "end")

        tk.Label(btn_bar, text="~").grid(row=0, column=2, padx=2)

        self._import_end_entry = DateEntry(btn_bar, textvariable=self._import_end_var, width=10, date_pattern="yyyy-mm-dd")
        self._import_end_entry.grid(row=0, column=3)
        self._import_end_entry.delete(0, "end")

        # DateEntry FocusOut 시 자동 채움 방지를 위해 StringVar trace 대신 명시적 선택 이벤트 사용
        self._import_start_set = False
        self._import_end_set = False
        self._import_start_entry.bind("<<DateEntrySelected>>", lambda _: self._on_date_selected("start"))
        self._import_end_entry.bind("<<DateEntrySelected>>", lambda _: self._on_date_selected("end"))

        self._cal_btn = ttk.Button(btn_bar, command=self._on_import_calendar, state="disabled")
        self._cal_btn.grid(row=0, column=4, sticky="w", padx=4)
        self._labels["btn_calendar_import"] = self._cal_btn
        _Tooltip(self._cal_btn, lambda: t("tooltip_calendar_import"))

        # Treeview
        cols = ("start", "tilde", "end", "folder")
        self._tree = ttk.Treeview(table_outer, columns=cols, show="headings", height=5)
        self._tree.grid(row=1, column=0, sticky="ew")
        self._tree.tag_configure("single", foreground="black")
        self._tree.tag_configure("range", foreground="#003399")
        self._tree.tag_configure("dup", background="#ffcccc")

        vsb = ttk.Scrollbar(table_outer, orient="vertical", command=self._tree.yview)
        vsb.grid(row=1, column=1, sticky="ns")
        self._tree.configure(yscrollcommand=vsb.set)

        self._tree.bind("<Double-1>", self._on_tree_double_click)

        # 컬럼 헤더 클릭 → 정렬
        for col in ("start", "end", "folder"):
            self._tree.heading(col, command=lambda c=col: self._on_heading_click(c))

        # 하단 버튼 바
        bottom_bar = tk.Frame(table_outer)
        bottom_bar.grid(row=2, column=0, sticky="ew")
        bottom_bar.columnconfigure(1, weight=1)  # dup_warn_lbl 영역

        # 사진 없는 폴더 유지 체크박스 (좌측)
        self._keep_empty_var = tk.BooleanVar(value=self._config.keep_empty_folders)
        keep_cb = ttk.Checkbutton(bottom_bar, variable=self._keep_empty_var, command=self._on_keep_empty_change)
        keep_cb.grid(row=0, column=0, sticky="w", padx=(0, 4), pady=2)
        self._labels["keep_empty_folders"] = keep_cb

        add_btn = ttk.Button(bottom_bar, width=3, command=self._add_row)
        add_btn.grid(row=0, column=2, padx=(0, 2), pady=2)
        self._labels["btn_add_row"] = add_btn

        del_btn = ttk.Button(bottom_bar, width=3, command=self._del_row)
        del_btn.grid(row=0, column=3, padx=(0, 2), pady=2)
        self._labels["btn_del_row"] = del_btn

        self._load_entries_to_tree()

    def _build_dup_option(self) -> None:
        f = self._left_frame
        row_frame = tk.Frame(f)
        row_frame.grid(row=6, column=0, columnspan=2, sticky="w", padx=8, pady=4)

        self._dup_var = tk.BooleanVar(value=self._config.group_duplicates)
        cb = ttk.Checkbutton(row_frame, variable=self._dup_var, command=self._on_dup_change)
        cb.pack(side="left")
        self._labels["dup_option_label"] = cb

        # 날짜 허용 범위 입력 (스핀박스, 1~999일)
        self._dup_tolerance_var = tk.StringVar(value=str(self._config.dup_date_tolerance))
        self._dup_tolerance_entry = ttk.Spinbox(row_frame, from_=1, to=999, textvariable=self._dup_tolerance_var, width=4, command=self._on_tolerance_change)
        self._dup_tolerance_entry.pack(side="left", padx=(8, 2))
        self._dup_tolerance_var.trace_add("write", lambda *_: self._on_tolerance_change())

        self._dup_tolerance_lbl = tk.Label(row_frame)
        self._dup_tolerance_lbl.pack(side="left")
        self._labels["dup_tolerance_days"] = self._dup_tolerance_lbl

        self._update_tolerance_state()

    def _build_level_section(self) -> None:
        f = self._left_frame
        level_outer = tk.LabelFrame(f, padx=6, pady=4)
        level_outer.grid(row=7, column=0, columnspan=2, sticky="ew", padx=8, pady=4)
        self._labels["label_folder_level"] = level_outer

        self._level_var = tk.IntVar(value=self._config.folder_level)

        radio_frame = tk.Frame(level_outer)
        radio_frame.grid(row=0, column=0, sticky="w")
        for v in (1, 2, 3):
            rb = ttk.Radiobutton(radio_frame, text=str(v), variable=self._level_var, value=v, command=self._on_level_change)
            rb.grid(row=0, column=v - 1, padx=4)

        # 날짜 형식 콤보박스 프레임 (레벨별 동적 표시)
        fmt_frame = tk.Frame(level_outer)
        fmt_frame.grid(row=1, column=0, sticky="ew")

        self._fmt_l1_var = tk.StringVar(value=self._config.date_fmt_l1)
        self._fmt_l2_var = tk.StringVar(value=self._config.date_fmt_l2)
        self._fmt_l3_var = tk.StringVar(value=self._config.date_fmt_l3)

        self._fmt_l1_lbl = tk.Label(fmt_frame)
        self._fmt_l1_lbl.grid(row=0, column=0, sticky="w", pady=2)
        self._labels["label_date_fmt_l1"] = self._fmt_l1_lbl
        self._fmt_l1_combo = ttk.Combobox(fmt_frame, textvariable=self._fmt_l1_var, state="readonly", width=14)
        self._fmt_l1_combo.grid(row=0, column=1, padx=4)
        self._fmt_l1_combo.bind("<<ComboboxSelected>>", lambda e: self._on_fmt_change())
        self._fmt_l1_var.trace_add("write", lambda *_: self._validate())

        self._fmt_l2_lbl = tk.Label(fmt_frame)
        self._fmt_l2_lbl.grid(row=1, column=0, sticky="w", pady=2)
        self._labels["label_date_fmt_l2"] = self._fmt_l2_lbl
        self._fmt_l2_combo = ttk.Combobox(fmt_frame, textvariable=self._fmt_l2_var, state="readonly", width=14)
        self._fmt_l2_combo.grid(row=1, column=1, padx=4)
        self._fmt_l2_combo.bind("<<ComboboxSelected>>", lambda e: self._on_fmt_change())
        self._fmt_l2_var.trace_add("write", lambda *_: self._validate())

        self._fmt_l3_lbl = tk.Label(fmt_frame)
        self._fmt_l3_lbl.grid(row=2, column=0, sticky="w", pady=2)
        self._labels["label_date_fmt_l3"] = self._fmt_l3_lbl
        self._fmt_l3_combo = ttk.Combobox(fmt_frame, textvariable=self._fmt_l3_var, state="readonly", width=14)
        self._fmt_l3_combo.grid(row=2, column=1, padx=4)
        self._fmt_l3_combo.bind("<<ComboboxSelected>>", lambda e: self._on_fmt_change())
        self._fmt_l3_var.trace_add("write", lambda *_: self._validate())

        self._on_level_change()

    def _build_run_button(self) -> None:
        # 스크롤 영역 밖(좌측 패널 하단)에 고정해 항상 보이게 함
        btn_frame = tk.Frame(self._left_container)
        btn_frame.grid(row=1, column=0, columnspan=2, sticky="ew", padx=8, pady=4)
        btn_frame.columnconfigure(0, weight=1)

        self._run_err_lbl = tk.Label(btn_frame, foreground="red", anchor="e")
        self._run_err_lbl.grid(row=0, column=0, sticky="e", padx=(0, 8))

        self._run_btn = ttk.Button(btn_frame, command=self._on_run_click)
        self._run_btn.grid(row=0, column=1, sticky="e")
        self._labels["btn_run"] = self._run_btn

    def _build_preview_panel(self, parent: tk.Widget) -> None:
        parent.rowconfigure(1, weight=1)
        parent.columnconfigure(0, weight=1)

        preview_lbl = tk.Label(parent, text="미리보기", anchor="w")
        preview_lbl.grid(row=0, column=0, sticky="w", padx=4, pady=(4, 0))
        self._labels["preview_lbl"] = preview_lbl

        self._preview_text = scrolledtext.ScrolledText(parent, state="disabled", width=30, wrap="none", font=("Courier", 9))
        self._preview_text.grid(row=1, column=0, sticky="nsew", padx=4, pady=4)

    # ─── i18n 갱신 ──────────────────────────────────────────────

    def _refresh_texts(self) -> None:
        # 언어 콤보박스 값 갱신
        self._lang_combo["values"] = [t("lang_ko"), t("lang_en")]
        self._lang_var.set(t("lang_ko") if self._config.language == "ko" else t("lang_en"))

        # LabelFrame/Label/Button 텍스트 갱신
        text_map = {
            "warning_delete_title": "warning_delete_title",
            "warning_delete_check": "warning_delete_check",
            "warning_delete_desc": "warning_delete_desc",
            "overwrite_duplicates": "overwrite_duplicates",
            "overwrite_duplicates_desc": "overwrite_duplicates_desc",
            "label_source": "label_source",
            "label_target": "label_target",
            "btn_browse_label_source": "btn_browse",
            "btn_browse_label_target": "btn_browse",
            "label_folder_list": "label_folder_list",
            "label_import_range": "label_import_range",
            "btn_calendar_import": "btn_calendar_import",
            "btn_add_row": "btn_add_row",
            "btn_del_row": "btn_del_row",
            "dup_option_label": "dup_option_label",
            "dup_tolerance_days": "dup_tolerance_days",
            "keep_empty_folders": "keep_empty_folders",
            "label_ext_filter": "label_ext_filter",
            "btn_ext_select_all": "btn_ext_select_all",
            "btn_ext_clear_all": "btn_ext_clear_all",
            "ext_group_photo": "ext_group_photo",
            "ext_group_raw": "ext_group_raw",
            "ext_group_video": "ext_group_video",
            "label_folder_level": "label_folder_level",
            "label_date_fmt_l1": "label_date_fmt_l1",
            "label_date_fmt_l2": "label_date_fmt_l2",
            "label_date_fmt_l3": "label_date_fmt_l3",
            "btn_run": "btn_run",
        }
        for widget_key, i18n_key in text_map.items():
            w = self._labels.get(widget_key)
            if w:
                w.config(text=t(i18n_key))

        # 구분자 관련
        if hasattr(self, "_labels") and "label_sep_block" in self._labels:
            self._labels["label_sep_block"].config(text=t("label_sep_block"))
            self._labels["label_sep_range"].config(text=t("label_sep_range"))
            self._labels["label_sep_text"].config(text=t("label_sep_text"))

        if hasattr(self, "sep_frame") or "sep_frame" in self._labels:
            pass

        # 구분자 콤보박스 옵션 갱신
        if hasattr(self, "_sep_combos"):
            block_vals = [k if k not in ("sep_none", "sep_custom") else t(k) for k in SEP_BLOCK_KEYS]
            range_vals = [k if k not in ("sep_none", "sep_custom") else t(k) for k in SEP_RANGE_KEYS]
            text_vals = [k if k not in ("sep_none", "sep_custom") else t(k) for k in SEP_TEXT_KEYS]
            for combo, vals in zip(self._sep_combos, [block_vals, range_vals, text_vals]):
                combo["values"] = vals

        # 금지 문자 라벨
        if hasattr(self, "_sep_forbidden_labels") and self._sep_forbidden_labels:
            self._sep_forbidden_labels[-1].config(text=t("label_forbidden_chars"))

        # Treeview 컬럼 헤더 (정렬 인디케이터 포함)
        if hasattr(self, "_tree"):
            self._apply_sort()
            self._tree.heading("tilde", text=t("col_tilde"))
            self._tree.column("start", width=100)
            self._tree.column("tilde", width=20, anchor="center")
            self._tree.column("end", width=100)
            self._tree.column("folder", width=180)

    # ─── 이벤트 핸들러 ──────────────────────────────────────────

    def _on_lang_change(self, event: tk.Event) -> None:  # type: ignore[type-arg]
        val = self._lang_var.get()
        lang = "ko" if val == t("lang_ko") else "en"
        # 이미 같은 언어면 무시
        if lang == self._config.language:
            # 언어가 바뀐 후라면 재확인
            new_lang = "ko" if val == "한국어" else "en"
            lang = new_lang
        self._config.language = lang
        i18n.set_language(lang)
        self._refresh_texts()

    def _browse(self, var: tk.StringVar) -> None:
        path = filedialog.askdirectory()
        if path:
            var.set(path)

    def _filter_forbidden_key(self, event: tk.Event) -> str | None:  # type: ignore[type-arg]
        # 금지 문자 입력 차단
        if event.char in _FORBIDDEN:
            return "break"
        return None

    def _on_sep_combo_change(self, custom_entry: ttk.Entry, str_var: tk.StringVar) -> None:
        val = str_var.get()
        if val in (t("sep_custom"), "sep_custom"):
            custom_entry.grid()
        else:
            custom_entry.grid_remove()
        self._on_sep_change()

    def _on_sep_change(self) -> None:
        self._update_config_seps()
        self._refresh_preview()

    def _update_config_seps(self) -> None:
        def resolve(var: tk.StringVar, custom_var: tk.StringVar, key: str) -> str:
            v = var.get()
            custom_txt = t("sep_custom")
            none_txt = t("sep_none")
            if v in (custom_txt, "sep_custom"):
                return custom_var.get()
            if v in (none_txt, "sep_none"):
                return ""
            return v
        self._config.sep_block = resolve(self._sep_block_var, self._sep_block_custom_var, "sep_block")
        self._config.sep_range = resolve(self._sep_range_var, self._sep_range_custom_var, "sep_range")
        self._config.sep_text = resolve(self._sep_text_var, self._sep_text_custom_var, "sep_text")

    def _on_level_change(self) -> None:
        level = self._level_var.get()
        self._config.folder_level = level

        # 레벨에 따라 콤보박스 옵션 변경
        if level == 1:
            self._fmt_l1_combo["values"] = FMT_L1_OPTS
            self._fmt_l2_combo.grid_remove()
            self._fmt_l2_lbl.grid_remove()
            self._fmt_l3_combo.grid_remove()
            self._fmt_l3_lbl.grid_remove()
        elif level == 2:
            self._fmt_l1_combo["values"] = FMT_L1_L2_OPTS
            self._fmt_l2_combo["values"] = FMT_L2_L2_OPTS
            self._fmt_l2_combo.grid()
            self._fmt_l2_lbl.grid()
            self._fmt_l3_combo.grid_remove()
            self._fmt_l3_lbl.grid_remove()
        else:
            self._fmt_l1_combo["values"] = FMT_L1_L3_OPTS
            self._fmt_l2_combo["values"] = FMT_L2_L3_OPTS
            self._fmt_l3_combo["values"] = FMT_L3_L3_OPTS
            self._fmt_l2_combo.grid()
            self._fmt_l2_lbl.grid()
            self._fmt_l3_combo.grid()
            self._fmt_l3_lbl.grid()

        # 현재 값이 새 목록에 없으면 초기화
        cur_opts_l1 = list(self._fmt_l1_combo["values"])
        if self._fmt_l1_var.get() not in cur_opts_l1:
            self._fmt_l1_var.set(cur_opts_l1[0] if cur_opts_l1 else "")
        if level >= 2:
            cur_opts_l2 = list(self._fmt_l2_combo["values"])
            if self._fmt_l2_var.get() not in cur_opts_l2:
                self._fmt_l2_var.set(cur_opts_l2[0] if cur_opts_l2 else "")
        if level >= 3:
            cur_opts_l3 = list(self._fmt_l3_combo["values"])
            if self._fmt_l3_var.get() not in cur_opts_l3:
                self._fmt_l3_var.set(cur_opts_l3[0] if cur_opts_l3 else "")

        # 포맷 config 동기화 후 미리보기 갱신 (동기화 누락 시 레벨 변경이 반영 안됨)
        self._config.date_fmt_l1 = self._fmt_l1_var.get()
        self._config.date_fmt_l2 = self._fmt_l2_var.get()
        self._config.date_fmt_l3 = self._fmt_l3_var.get()

        self._validate()
        self._refresh_preview()

    def _on_fmt_change(self) -> None:
        self._config.date_fmt_l1 = self._fmt_l1_var.get()
        self._config.date_fmt_l2 = self._fmt_l2_var.get()
        self._config.date_fmt_l3 = self._fmt_l3_var.get()
        self._validate()
        self._refresh_preview()

    def _on_dup_change(self) -> None:
        self._config.group_duplicates = self._dup_var.get()
        self._update_tolerance_state()

    def _on_tolerance_change(self) -> None:
        val = self._dup_tolerance_var.get()
        if val.isdigit() and int(val) >= 1:
            self._config.dup_date_tolerance = int(val)

    def _update_tolerance_state(self) -> None:
        # 중복 그루핑 체크박스 상태에 따라 tolerance 입력 활성화 여부 제어
        state = "normal" if self._dup_var.get() else "disabled"
        self._dup_tolerance_entry.configure(state=state)
        self._dup_tolerance_lbl.configure(state=state)

    def _on_overwrite_change(self) -> None:
        self._config.overwrite_duplicates = self._overwrite_var.get()

    def _on_keep_empty_change(self) -> None:
        self._config.keep_empty_folders = self._keep_empty_var.get()

    def _on_ext_change(self) -> None:
        self._config.selected_exts = [ext for ext, var in self._ext_vars.items() if var.get()]
        self._sync_ext_group_vars()

    def _on_ext_group_change(self, group: str) -> None:
        # 그룹 체크 상태에 맞춰 소속 확장자 전체 선택/해제
        selected = {ext for ext, var in self._ext_vars.items() if var.get()}
        selected = apply_group(group, selected, self._ext_group_vars[group].get())
        for ext, var in self._ext_vars.items():
            var.set(ext in selected)
        self._on_ext_change()

    def _set_all_exts(self, checked: bool) -> None:
        for var in self._ext_vars.values():
            var.set(checked)
        self._on_ext_change()

    def _sync_ext_group_vars(self) -> None:
        # 개별 확장자 상태에 맞춰 그룹 체크 갱신 (일부만 선택이면 해제 표시)
        selected = {ext for ext, var in self._ext_vars.items() if var.get()}
        for group, var in self._ext_group_vars.items():
            var.set(is_group_selected(group, selected))

    # ─── 컬럼 정렬 ──────────────────────────────────────────────

    def _on_heading_click(self, col: str) -> None:
        # 같은 컬럼: 오름차순 → 내림차순 → 해제 순환
        if self._sort_col == col:
            if self._sort_dir == 1:
                self._sort_dir = -1
            elif self._sort_dir == -1:
                self._sort_dir = 0
                self._sort_col = None
            else:
                self._sort_dir = 1
        else:
            self._sort_col = col
            self._sort_dir = 1
        self._apply_sort()

    def _apply_sort(self) -> None:
        # 헤더 텍스트 + 정렬 인디케이터 갱신
        indicators = {1: " ↑", -1: " ↓", 0: ""}
        for col, key in (("start", "col_start"), ("end", "col_end"), ("folder", "col_folder")):
            suffix = indicators[self._sort_dir] if col == self._sort_col else ""
            self._tree.heading(col, text=t(key) + suffix, command=lambda c=col: self._on_heading_click(c))
        # 정렬 해제 상태면 순서 변경 없음
        if self._sort_dir == 0 or self._sort_col is None:
            return
        rows = [(self._tree.set(rid, self._sort_col), rid) for rid in self._tree.get_children()]
        rows.sort(key=lambda x: x[0], reverse=(self._sort_dir == -1))
        for i, (_, rid) in enumerate(rows):
            self._tree.move(rid, "", i)

    # ─── 폴더 목록 테이블 ────────────────────────────────────────

    def _load_entries_to_tree(self) -> None:
        for entry in self._config.folder_entries:
            self._insert_row(entry.start_date, entry.end_date, entry.folder_name)

    def _insert_row(self, start: str, end: str, folder: str) -> None:
        tag = "single" if (not end or start == end) else "range"
        self._tree.insert("", "end", values=(start, "~", end, folder), tags=(tag,))
        self._check_dup_dates()
        self._sync_entries_from_tree()
        self._refresh_preview()

    def _add_row(self) -> None:
        today = datetime.date.today().strftime("%Y-%m-%d")
        self._insert_row(today, today, "")

    def _del_row(self) -> None:
        sel = self._tree.selection()
        for row_id in sel:
            self._tree.delete(row_id)
        self._check_dup_dates()
        self._sync_entries_from_tree()
        self._validate()
        self._refresh_preview()

    def _on_tree_double_click(self, event: tk.Event) -> None:  # type: ignore[type-arg]
        row_id = self._tree.identify_row(event.y)
        col = self._tree.identify_column(event.x)
        if not row_id or col == "#2":
            return
        self._open_cell_editor(row_id, col)

    def _open_cell_editor(self, row_id: str, col: str) -> None:
        # 이미 편집 중인 Entry 제거
        if self._edit_entry:
            self._edit_entry.destroy()
            self._edit_entry = None

        bbox = self._tree.bbox(row_id, col)
        if not bbox:
            return
        x, y, w, h = bbox

        col_idx = int(col.replace("#", "")) - 1
        col_names = ("start", "tilde", "end", "folder")
        col_name = col_names[col_idx]
        cur_val = self._tree.set(row_id, col_name)

        entry = ttk.Entry(self._tree)
        entry.place(x=x, y=y, width=w, height=h)
        entry.insert(0, cur_val)
        entry.select_range(0, "end")
        entry.focus_set()
        self._edit_entry = entry

        if col_name in ("start", "end"):
            entry.bind("<KeyPress>", self._filter_date_key)
        elif col_name == "folder":
            entry.bind("<KeyPress>", self._filter_forbidden_key)
            entry.bind("<<Paste>>", lambda e: self._on_folder_paste(entry))

        entry.bind("<Return>", lambda e: self._commit_edit(entry, row_id, col_name, cur_val))
        entry.bind("<Escape>", lambda e: self._cancel_edit(entry))
        entry.bind("<FocusOut>", lambda e: self._commit_edit(entry, row_id, col_name, cur_val))

    def _on_folder_paste(self, entry: ttk.Entry) -> str:
        # 붙여넣기 시 금지 문자 제거 후 삽입
        try:
            clipboard = entry.clipboard_get()
            cleaned = "".join(c for c in clipboard if c not in _FORBIDDEN)
            try:
                start = entry.index("sel.first")
                end = entry.index("sel.last")
                entry.delete(start, end)
            except tk.TclError:
                pass
            entry.insert(entry.index("insert"), cleaned)
        except tk.TclError:
            pass
        return "break"

    def _filter_date_key(self, event: tk.Event) -> str | None:  # type: ignore[type-arg]
        # 날짜 셀 허용 문자: 숫자, -, /, ~
        if event.keysym in ("BackSpace", "Delete", "Left", "Right", "Home", "End", "Tab", "Return", "Escape"):
            return None
        if event.char and event.char not in "0123456789-/~":
            return "break"
        return None

    def _commit_edit(self, entry: ttk.Entry, row_id: str, col_name: str, prev_val: str) -> None:
        new_val = entry.get()
        entry.destroy()
        self._edit_entry = None

        if col_name in ("start", "end"):
            normalized = normalize_date(new_val)
            if normalized is None:
                messagebox.showwarning("", t("invalid_date_restore"))
                return
            new_val = normalized

        self._tree.set(row_id, col_name, new_val)

        # 단일 날짜 행 색상 갱신
        start = self._tree.set(row_id, "start")
        end = self._tree.set(row_id, "end")
        if not end or start == end:
            self._tree.item(row_id, tags=("single",))
        else:
            self._tree.item(row_id, tags=("range",))

        self._check_dup_dates()
        self._sync_entries_from_tree()
        self._validate()
        self._refresh_preview()

    def _cancel_edit(self, entry: ttk.Entry) -> None:
        entry.destroy()
        self._edit_entry = None

    def _check_dup_dates(self) -> bool:
        # 날짜 범위 중복 감지
        rows = [(rid, self._tree.set(rid, "start"), self._tree.set(rid, "end"))
                for rid in self._tree.get_children()]
        date_ranges: list[tuple[str, datetime.date, datetime.date]] = []
        for rid, s, e in rows:
            ns = normalize_date(s)
            ne = normalize_date(e) if e else ns
            if ns and ne:
                date_ranges.append((rid, datetime.date.fromisoformat(ns), datetime.date.fromisoformat(ne)))

        dup_ids: set[str] = set()
        for i, (rid_a, sa, ea) in enumerate(date_ranges):
            for j, (rid_b, sb, eb) in enumerate(date_ranges):
                if i >= j:
                    continue
                # 겹침 확인
                if sa <= eb and sb <= ea:
                    dup_ids.add(rid_a)
                    dup_ids.add(rid_b)

        # 태그 적용
        for rid in self._tree.get_children():
            start = self._tree.set(rid, "start")
            end = self._tree.set(rid, "end")
            is_single = not end or start == end
            if rid in dup_ids:
                self._tree.item(rid, tags=("dup",))
            elif is_single:
                self._tree.item(rid, tags=("single",))
            else:
                self._tree.item(rid, tags=("range",))

        has_dup = len(dup_ids) > 0
        return has_dup

    def _sync_entries_from_tree(self) -> None:
        # Treeview → config.folder_entries 동기화
        entries: list[FolderEntry] = []
        for rid in self._tree.get_children():
            s = self._tree.set(rid, "start")
            e = self._tree.set(rid, "end")
            name = self._tree.set(rid, "folder")
            entries.append(FolderEntry(s, e, name))
        self._config.folder_entries = entries

    # ─── 캘린더 가져오기 ─────────────────────────────────────────

    def _on_date_selected(self, which: str) -> None:
        # <<DateEntrySelected>> 이벤트 — 사용자가 명시적으로 날짜 선택한 경우만 처리
        if which == "start":
            self._import_start_set = True
        else:
            self._import_end_set = True
        self._validate_import_btn()

    def _validate_import_btn(self) -> None:
        s = self._import_start_var.get().strip()
        e = self._import_end_var.get().strip()
        start_ok = self._import_start_set and bool(normalize_date(s))
        end_ok = self._import_end_set and bool(normalize_date(e))
        state = "normal" if (start_ok and end_ok) else "disabled"
        self._cal_btn.config(state=state)

    def _on_import_calendar(self) -> None:
        path = filedialog.askopenfilename(filetypes=[("ICS files", "*.ics")])
        if not path:
            return

        # 기존 목록이 있을 때만 덮어쓰기 확인
        if self._tree.get_children() and not messagebox.askyesno(t("confirm_import_title"), t("confirm_import_msg")):
            return

        s_str = normalize_date(self._import_start_var.get())
        e_str = normalize_date(self._import_end_var.get())
        filter_start = datetime.date.fromisoformat(s_str) if s_str else None
        filter_end = datetime.date.fromisoformat(e_str) if e_str else None

        events = parse_ics(Path(path), filter_start, filter_end, self._config.sep_text, self._config.sep_block)

        # 기존 행과 기간 비교: 같으면 폴더명 덮어쓰기, 다르면 신규 추가
        existing: dict[tuple[str, str], str] = {}
        for rid in self._tree.get_children():
            s = self._tree.set(rid, "start")
            e = self._tree.set(rid, "end")
            existing[(s, e)] = rid

        for ev in events:
            key = (ev.start_date, ev.end_date)
            if key in existing:
                self._tree.set(existing[key], "folder", ev.folder_name)
            else:
                self._insert_row(ev.start_date, ev.end_date, ev.folder_name)

        self._check_dup_dates()
        self._sync_entries_from_tree()
        self._validate()
        self._refresh_preview()

    # ─── 유효성 검사 ──────────────────────────────────────────────

    def _validate(self) -> None:
        has_dup = self._check_dup_dates()
        source_ok = bool(self._source_var.get().strip())
        target_ok = bool(self._target_var.get().strip())
        level = self._level_var.get() if hasattr(self, "_level_var") else 1
        fmt_ok = bool(self._fmt_l1_var.get()) if hasattr(self, "_fmt_l1_var") else False
        if level >= 2:
            fmt_ok = fmt_ok and bool(self._fmt_l2_var.get())
        if level >= 3:
            fmt_ok = fmt_ok and bool(self._fmt_l3_var.get())

        can_run = source_ok and target_ok and fmt_ok and not has_dup
        if hasattr(self, "_run_btn"):
            self._run_btn.config(state="normal" if can_run else "disabled")

        # 에러 메시지 표시
        if hasattr(self, "_run_err_lbl"):
            if has_dup:
                self._run_err_lbl.config(text=t("error_dup_dates"))
            else:
                self._run_err_lbl.config(text="")

    # ─── 미리보기 ────────────────────────────────────────────────

    def _refresh_preview(self) -> None:
        if not hasattr(self, "_preview_text"):
            return
        entries = self._config.folder_entries if self._config.folder_entries else _SAMPLE_ENTRIES
        lines = self._build_preview_lines(entries)
        self._preview_text.config(state="normal")
        self._preview_text.delete("1.0", "end")
        self._preview_text.insert("1.0", "\n".join(lines))
        self._preview_text.config(state="disabled")

    def _build_preview_lines(self, entries: list[FolderEntry]) -> list[str]:
        # 샘플 날짜 + 이벤트 기반 폴더 구조 생성
        sample_dates = list(_SAMPLE_DATES)
        for e in entries:
            ns = normalize_date(e.start_date)
            if ns:
                sample_dates.append(datetime.date.fromisoformat(ns))

        temp_config = AppConfig(
            source_dir="src",
            target_dir="타겟",
            folder_level=self._config.folder_level,
            date_fmt_l1=self._config.date_fmt_l1,
            date_fmt_l2=self._config.date_fmt_l2,
            date_fmt_l3=self._config.date_fmt_l3,
            sep_block=self._config.sep_block,
            sep_range=self._config.sep_range,
            sep_text=self._config.sep_text,
            folder_entries=entries,
        )

        # dict 기반 트리 구조 구축 (부모 폴더 중복 방지)
        tree: dict = {}
        for d in sample_dates:
            p = build_target_path(d, temp_config)
            parts = str(p).replace("\\", "/").replace("타겟/", "").split("/")
            node = tree
            for part in parts:
                if part:
                    if part not in node:
                        node[part] = {}
                    node = node[part]

        lines = ["타겟/"]

        def render(node: dict, depth: int) -> None:
            for name in sorted(node):
                indent = "  " * depth
                lines.append(f"{indent}├── {name}/")
                render(node[name], depth + 1)

        render(tree, 1)
        return lines

    # ─── 실행 ────────────────────────────────────────────────────

    def _sep_display(self, choice: str) -> str:
        # 구분자 선택 키 → 콤보박스 표시값 (없음/직접입력은 현재 언어 문자열)
        return t(choice) if choice in ("sep_none", "sep_custom") else choice

    def _apply_restored_exts(self) -> None:
        # 복원된 확장자 선택을 체크박스 변수에만 반영 (확장자 위젯 구성은 건드리지 않음)
        for ext, var in self._ext_vars.items():
            var.set(ext in self._config.selected_exts)
        self._sync_ext_group_vars()

    def get_sep_states(self) -> dict[str, SepState]:
        # 구분자 콤보 선택 상태 + 직접입력 값 (설정 저장용)
        def to_state(var: tk.StringVar, custom_var: tk.StringVar) -> SepState:
            v = var.get()
            if v in (t("sep_none"), "sep_none"):
                return SepState("sep_none")
            if v in (t("sep_custom"), "sep_custom"):
                return SepState("sep_custom", custom_var.get())
            return SepState(v)
        return {
            "sep_block": to_state(self._sep_block_var, self._sep_block_custom_var),
            "sep_range": to_state(self._sep_range_var, self._sep_range_custom_var),
            "sep_text": to_state(self._sep_text_var, self._sep_text_custom_var),
        }

    def sync_config(self) -> None:
        # 위젯 상태 → config 최종 동기화
        self._sync_entries_from_tree()
        self._config.source_dir = self._source_var.get().strip()
        self._config.target_dir = self._target_var.get().strip()
        self._config.delete_source = self._delete_var.get()
        self._config.date_fmt_l1 = self._fmt_l1_var.get()
        self._config.date_fmt_l2 = self._fmt_l2_var.get()
        self._config.date_fmt_l3 = self._fmt_l3_var.get()
        self._config.folder_level = self._level_var.get()
        self._update_config_seps()

    def _on_run_click(self) -> None:
        self.sync_config()

        if self._config.delete_source:
            if not messagebox.askyesno(t("confirm_delete_title"), t("confirm_delete_msg")):
                return

        self._on_run(self._config)


# Callable 타입 힌트용 import
from typing import Callable  # noqa: E402
