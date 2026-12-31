import base64
import io
import sys
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, ttk
from typing import Callable
from PIL import Image
from app.config import AppConfig
from app.core.exif_reader import DATE_BASIS_MODIFIED, DATE_BASIS_SHOT
from app.core.ext_groups import ALL_EXTS, DEFAULT_EXTS, EXT_GROUPS, apply_group, format_exts, is_group_selected, parse_exts
from app.i18n import t
from app.ui.language_button import language_button
from app.ui.tooltip import HoverTip
from app.ui.theme import GAP, GAP_GROUP

_ERROR_FG = "#d32f2f"
_LINK = "#0b5cad"
_PRIMARY = "#0b6bcb"
_PRIMARY_DARK = "#0a5aa8"
_DISABLED_FG = "#8a929b"
_DISABLED_BG = "#cfd6de"
_PANEL = "#fafafa"
_PANEL_LINE = "#d6d6d6"
_BG = "#f0f0f0"
_BG_LINE = "#f0f0f0"
_LOGO_SIZE = 225
_TOOL_BTN_WIDTH = 11  # 고급 설정 버튼 3개의 글자 폭 (문자 수 기준)


def _load_logo(widget: tk.Misc) -> tk.PhotoImage | None:
    # 앱 아이콘(assets/icon_512.png)을 화면 배율에 맞춰 줄여 로고로 씀. 파일이 없으면 생략
    base = Path(sys._MEIPASS) if getattr(sys, "frozen", False) else Path(__file__).resolve().parents[2]
    path = base / "assets" / "icon_512.png"
    try:
        scale = max(1.0, float(widget.tk.call("tk", "scaling")) / 1.3333)
        size = round(_LOGO_SIZE * scale)
        buf = io.BytesIO()
        Image.open(path).convert("RGBA").resize((size, size), Image.LANCZOS).save(buf, "PNG")
        return tk.PhotoImage(master=widget, data=base64.b64encode(buf.getvalue()))
    except Exception:
        return None


def _reflow(frame: tk.Misc, boxes: list[ttk.Checkbutton], width: int) -> None:
    # 폭에 맞춰 체크박스를 줄바꿈해 배치 (그룹 이름은 왼쪽 고정)
    x = row = col = 0
    for box in boxes:
        w = box.winfo_reqwidth() + 8
        if col and x + w > width:
            row, col, x = row + 1, 0, 0
        box.grid(row=row, column=col, sticky="w", padx=(0, 8), pady=1)
        x += w
        col += 1


class StartScreen(tk.Frame):
    # 시작 화면: 소스 폴더와 확장자만 정하고 스캔함. 타겟·옵션은 편집 후 실행할 때 정함
    # on_run(config): 스캔 시작, on_language(lang): 언어 변경 (화면 다시 그림)
    def __init__(self, parent: tk.Widget, config: AppConfig, on_run: Callable[[AppConfig], None], on_language: Callable[[str], None]) -> None:
        super().__init__(parent)
        self._config = config
        self._on_run = on_run
        self._on_language = on_language
        self._syncing = False
        self._valid_exts: list[str] = list(config.selected_exts)
        self._source_var = tk.StringVar(value=config.source_dir)
        self._ext_var = tk.StringVar(value=format_exts(config.selected_exts, config.selected_exts, dot=False))
        self._build_ui()
        self._source_var.trace_add("write", lambda *_: self._validate())
        self._ext_var.trace_add("write", lambda *_: self._on_text_change())
        self._on_text_change()

    # ─── UI 빌드 ───────────────────────────────────────────────

    def _build_ui(self) -> None:
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, minsize=60)   # 고급 설정을 펼쳐도 로고 위치가 움직이지 않게 위쪽 여백을 고정함
        self.rowconfigure(3, weight=1)
        style = ttk.Style(self)
        style.configure("Adv.TCheckbutton", background=_PANEL)
        style.configure("Adv.TFrame", background=_PANEL)
        style.configure("Error.TEntry", foreground=_ERROR_FG)
        top = tk.Frame(self)
        top.grid(row=0, column=0, sticky="ew", padx=16, pady=(8, 0))
        language_button(top, self._config.language, self._on_language).pack(side="right")

        # 가운데 묶음: 로고 + 이름 + 입력 폼 (위쪽 여백을 고정해 약간 위쪽에 둠)
        center = tk.Frame(self)
        center.grid(row=2, column=0, sticky="n")
        self._logo = _load_logo(self)
        if self._logo is not None:
            tk.Label(center, image=self._logo).pack(pady=(0, 22))
        tk.Label(center, text="PhotoFold", font=("TkDefaultFont", 18, "bold")).pack(pady=(0, 18))
        body = tk.Frame(center)
        body.pack()
        body.columnconfigure(1, weight=1)
        self._build_source(body)
        self._build_exts(body)
        self._build_basis(body)
        self._build_advanced(body)

        foot = tk.Frame(self, highlightthickness=0)
        foot.grid(row=4, column=0, sticky="ew", padx=24, pady=(0, 16))
        tk.Frame(foot, height=1, background=_PANEL_LINE).pack(fill="x", pady=(0, 10))
        self._run_btn = tk.Button(foot, text=t("start_scan"), command=self._run, font=("TkDefaultFont", 11, "bold"), relief="flat", borderwidth=0, padx=24, pady=6, cursor="hand2", foreground="white", background=_PRIMARY, activebackground=_PRIMARY_DARK, activeforeground="white", disabledforeground=_DISABLED_FG)
        self._run_btn.pack(side="right")

    def _build_source(self, body: tk.Frame) -> None:
        tk.Label(body, text=t("label_source"), anchor="w", width=9).grid(row=0, column=0, sticky="w", pady=GAP)
        ttk.Entry(body, textvariable=self._source_var, width=70).grid(row=0, column=1, sticky="ew", padx=(0, GAP_GROUP), pady=GAP)
        ttk.Button(body, text=t("btn_browse"), command=self._browse).grid(row=0, column=2, pady=GAP)

    def _build_exts(self, body: tk.Frame) -> None:
        tk.Label(body, text=t("start_ext_label"), anchor="w", width=9).grid(row=2, column=0, sticky="w", pady=GAP)
        # 소스 폴더 입력칸과 같은 ttk 입력칸을 씀. 형식이 틀리면 글자를 빨갛게 하고 말풍선을 띄움
        self._ext_entry = ttk.Entry(body, textvariable=self._ext_var, width=70)
        self._ext_entry.grid(row=2, column=1, columnspan=2, sticky="ew", pady=GAP)
        # 형식 오류는 입력칸 아래에 말풍선으로 띄워 자리를 차지하지 않음
        self._error_tip = HoverTip(self)
        self._ext_entry.bind("<FocusOut>", lambda e: self._error_tip.hide(), add="+")
        self._ext_entry.bind("<FocusIn>", lambda e: self._show_ext_error(), add="+")
        self._ext_entry.bind("<Destroy>", lambda e: self._error_tip.hide(), add="+")

    def _build_basis(self, body: tk.Frame) -> None:
        # 분류 기준: 스캔 결과가 달라지므로 스캔 전에 정함
        tk.Label(body, text=t("start_basis_label"), anchor="w", width=9).grid(row=1, column=0, sticky="w", pady=GAP)
        self._basis_labels = {DATE_BASIS_SHOT: t("start_basis_shot"), DATE_BASIS_MODIFIED: t("start_basis_modified")}
        self._basis_var = tk.StringVar(value=self._config.date_basis if self._config.date_basis in self._basis_labels else DATE_BASIS_SHOT)
        radios = tk.Frame(body)
        radios.grid(row=1, column=1, columnspan=2, sticky="w", pady=GAP)
        for i, (key, label) in enumerate(self._basis_labels.items()):
            ttk.Radiobutton(radios, text=label, value=key, variable=self._basis_var).pack(side="left", padx=(0 if i == 0 else 16, 0))

    def _show_ext_error(self) -> None:
        # 형식이 틀린 채 입력칸에 포커스가 있을 때만 말풍선을 보임
        entry = self._ext_entry
        if parse_exts(self._ext_var.get()) is None and entry.winfo_viewable() and self.focus_get() is entry:
            self._error_tip.show(t("start_ext_error"), entry.winfo_rootx() - 12, entry.winfo_rooty() + entry.winfo_height() - 14, "#fdecea", _ERROR_FG)
        else:
            self._error_tip.hide()

    def _selected_basis(self) -> str:
        return self._basis_var.get()

    def _build_advanced(self, body: tk.Frame) -> None:
        # 입력창 아래로 펼쳐지는 패널: 머리줄(토글 + 전체 선택/해제) + 그룹별 체크박스
        self._adv = tk.Frame(body, highlightthickness=1, highlightbackground=_BG_LINE, background=_BG, padx=8, pady=4)
        self._adv.grid(row=3, column=0, columnspan=3, sticky="ew", pady=(4, 0))
        self._adv_open = False
        head = tk.Frame(self._adv, background=_BG)
        head.pack(fill="x")
        self._adv_head = head
        self._adv_btn = tk.Button(head, text="▸ " + t("start_advanced"), relief="flat", borderwidth=0, cursor="hand2", foreground=_LINK, activeforeground=_LINK, background=_BG, activebackground=_BG, command=self._toggle_advanced, anchor="w")
        self._adv_btn.pack(side="left")
        self._adv_tools = tk.Frame(head, background=_PANEL)
        ttk.Button(self._adv_tools, text=t("btn_ext_default"), style="Small.TButton", width=_TOOL_BTN_WIDTH, command=self._reset_default).pack(side="left", padx=(0, GAP))
        ttk.Button(self._adv_tools, text=t("btn_ext_select_all"), style="Small.TButton", width=_TOOL_BTN_WIDTH, command=lambda: self._set_all(True)).pack(side="left", padx=(0, GAP))
        ttk.Button(self._adv_tools, text=t("btn_ext_clear_all"), style="Small.TButton", width=_TOOL_BTN_WIDTH, command=lambda: self._set_all(False)).pack(side="left")
        self._adv_body = ttk.Frame(self._adv, style="Adv.TFrame")
        self._ext_vars: dict[str, tk.BooleanVar] = {}
        self._group_vars: dict[str, tk.BooleanVar] = {}
        for group, exts in EXT_GROUPS.items():
            row = ttk.Frame(self._adv_body, style="Adv.TFrame")
            row.pack(fill="x", pady=3)
            gvar = tk.BooleanVar()
            self._group_vars[group] = gvar
            ttk.Checkbutton(row, text=t(f"ext_group_{group}"), variable=gvar, style="Adv.TCheckbutton", width=7, command=lambda g=group: self._on_group(g)).pack(side="left", anchor="n")
            flow = ttk.Frame(row, style="Adv.TFrame")
            flow.pack(side="left", fill="x", expand=True)
            boxes = []
            for ext in exts:
                var = tk.BooleanVar()
                self._ext_vars[ext] = var
                boxes.append(ttk.Checkbutton(flow, text=ext, variable=var, style="Adv.TCheckbutton", command=self._on_check))
            flow.bind("<Configure>", lambda e, f=flow, b=boxes: _reflow(f, b, e.width))

    # ─── 입력 ↔ 체크박스 동기화 ────────────────────────────────

    def _toggle_advanced(self) -> None:
        self._adv_open = not self._adv_open
        self._adv_btn.config(text=("▾ " if self._adv_open else "▸ ") + t("start_advanced"))
        color = _PANEL if self._adv_open else _BG
        for w in (self._adv, self._adv_head, self._adv_btn):
            w.config(background=color)
        self._adv.config(highlightbackground=_PANEL_LINE if self._adv_open else _BG_LINE)
        if self._adv_open:
            self._adv_tools.pack(side="right")
            self._adv_body.pack(fill="x")
        else:
            self._adv_tools.pack_forget()
            self._adv_body.pack_forget()

    def _selected(self) -> set[str]:
        return {e for e, v in self._ext_vars.items() if v.get()}

    def _on_text_change(self) -> None:
        if self._syncing:
            return
        parsed = parse_exts(self._ext_var.get())
        if parsed is not None:
            self._valid_exts = parsed
        self._ext_entry.configure(style="TEntry" if parsed is not None else "Error.TEntry")
        self._show_ext_error()
        if parsed is not None:
            self._set_checks(set(parsed))
        self._validate()

    def _set_checks(self, selected: set[str]) -> None:
        for ext, var in self._ext_vars.items():
            var.set(ext in selected)
        for group, var in self._group_vars.items():
            var.set(is_group_selected(group, selected))

    def _write_text(self, selected: set[str]) -> None:
        # 체크박스 변경을 입력창에 반영 (목록에 없는 확장자는 입력된 순서대로 유지)
        self._syncing = True
        try:
            self._ext_var.set(format_exts(selected, self._valid_exts, dot=False))
        finally:
            self._syncing = False
        self._valid_exts = parse_exts(self._ext_var.get()) or []
        self._set_checks({e for e in self._valid_exts})
        self._ext_entry.configure(style="TEntry")
        self._show_ext_error()
        self._validate()

    def _keep_extra(self, selected: set[str]) -> set[str]:
        return selected | {e for e in self._valid_exts if e not in ALL_EXTS}

    def _on_check(self) -> None:
        self._write_text(self._keep_extra(self._selected()))

    def _on_group(self, group: str) -> None:
        self._write_text(self._keep_extra(apply_group(group, self._selected(), self._group_vars[group].get())))

    def _reset_default(self) -> None:
        self._write_text(set(DEFAULT_EXTS))

    def _set_all(self, checked: bool) -> None:
        self._write_text(self._keep_extra(set(ALL_EXTS)) if checked else {e for e in self._valid_exts if e not in ALL_EXTS})

    # ─── 검증 / 실행 ───────────────────────────────────────────

    def _browse(self) -> None:
        path = filedialog.askdirectory()
        if path:
            self._source_var.set(path)

    def _validate(self) -> None:
        source = self._source_var.get().strip()
        ok = bool(source) and Path(source).is_dir() and parse_exts(self._ext_var.get()) is not None
        self._run_btn.config(state="normal" if ok else "disabled", background=_PRIMARY if ok else _DISABLED_BG, cursor="hand2" if ok else "arrow")

    def sync_config(self) -> None:
        # 화면 값을 config에 반영 (확장자는 형식이 맞을 때만)
        self._config.source_dir = self._source_var.get().strip()
        self._config.date_basis = self._selected_basis()
        parsed = parse_exts(self._ext_var.get())
        if parsed is not None:
            self._config.selected_exts = parsed

    def _run(self) -> None:
        self.sync_config()
        self._on_run(self._config)
