import datetime
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from tkcalendar import DateEntry
from app.core.calendar_parser import parse_ics
from app.core.import_candidates import ImportCandidate, ImportStatus, build_candidates
from app.core.plan import Schedule
from app.i18n import t
from app.core.date_utils import parse_flexible_date
from app.ui.dialog_base import ModalDialog

_CHECKED = "☑"
_UNCHECKED = "☐"


class _PeriodDialog(ModalDialog):
    # 가져올 기간 선택
    def __init__(self, parent: tk.Misc, default_start: datetime.date, default_end: datetime.date) -> None:
        super().__init__(parent, t("dlg_import_period"))
        self.result: tuple[datetime.date, datetime.date] | None = None
        body = tk.Frame(self, padx=14, pady=12)
        body.pack()
        self._start_var = tk.StringVar(value=default_start.isoformat())
        self._end_var = tk.StringVar(value=default_end.isoformat())
        tk.Label(body, text=t("dlg_start")).grid(row=0, column=0, sticky="w", pady=3)
        DateEntry(body, textvariable=self._start_var, width=12, date_pattern="yyyy-mm-dd").grid(row=0, column=1, pady=3)
        tk.Label(body, text=t("dlg_end")).grid(row=1, column=0, sticky="w", pady=3)
        DateEntry(body, textvariable=self._end_var, width=12, date_pattern="yyyy-mm-dd").grid(row=1, column=1, pady=3)
        self._err = tk.Label(body, foreground="#b45309")
        self._err.grid(row=2, column=0, columnspan=2)
        btns = tk.Frame(body)
        btns.grid(row=3, column=0, columnspan=2, sticky="e", pady=(8, 0))
        self._ok = ttk.Button(btns, text=t("dlg_ok"), command=self._on_ok)
        self._ok.pack(side="left", padx=4)
        ttk.Button(btns, text=t("dlg_cancel"), command=self.destroy).pack(side="left")
        self._start_var.trace_add("write", lambda *_: self._validate())
        self._end_var.trace_add("write", lambda *_: self._validate())
        self.bind("<Return>", lambda e: self._on_ok())
        self._validate()
        self.show()

    def _range(self) -> tuple[datetime.date | None, datetime.date | None]:
        return parse_flexible_date(self._start_var.get()), parse_flexible_date(self._end_var.get())

    def _validate(self) -> None:
        start, end = self._range()
        if start is None or end is None:
            msg = t("dlg_date_invalid")
        elif start > end:
            msg = t("dlg_range_invalid")
        else:
            msg = ""
        self._err.config(text=msg)
        self._ok.config(state="disabled" if msg else "normal")

    def _on_ok(self) -> None:
        start, end = self._range()
        if start is not None and end is not None and start <= end:
            self.result = (start, end)
            self.destroy()


class _SelectDialog(ModalDialog):
    # 가져올 이벤트를 체크박스로 선택 (기본 전체 선택)
    def __init__(self, parent: tk.Misc, candidates: list[ImportCandidate]) -> None:
        super().__init__(parent, t("dlg_import_choose"))
        self.result: list[Schedule] | None = None
        self._candidates = candidates
        self._checked = [True] * len(candidates)

        body = tk.Frame(self, padx=12, pady=10)
        body.pack(fill="both", expand=True)
        top = tk.Frame(body)
        top.pack(fill="x", pady=(0, 6))
        ttk.Button(top, text=t("dlg_import_select_all"), command=lambda: self._set_all(True)).pack(side="left", padx=(0, 4))
        ttk.Button(top, text=t("dlg_import_clear_all"), command=lambda: self._set_all(False)).pack(side="left")
        self._count_var = tk.StringVar()
        tk.Label(top, textvariable=self._count_var).pack(side="right")

        cols = ("chk", "start", "end", "name", "status")
        self._tree = ttk.Treeview(body, columns=cols, show="headings", height=14, selectmode="browse")
        for col, text, width in (("chk", "", 34), ("start", t("dlg_start"), 90), ("end", t("dlg_end"), 90), ("name", t("dlg_name"), 260), ("status", "", 80)):
            self._tree.heading(col, text=text)
            self._tree.column(col, width=width, anchor="center" if col != "name" else "w", stretch=(col == "name"))
        scroll = ttk.Scrollbar(body, orient="vertical", command=self._tree.yview)
        self._tree.configure(yscrollcommand=scroll.set)
        self._tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="left", fill="y")

        for i, c in enumerate(candidates):
            status = t("dlg_import_overwrite") if c.status == ImportStatus.OVERWRITE else t("dlg_import_new")
            self._tree.insert("", "end", iid=str(i), values=(_CHECKED, c.schedule.start.isoformat(), c.schedule.end.isoformat(), c.schedule.name, status))
        self._tree.bind("<Button-1>", self._on_click)
        self._tree.bind("<space>", self._on_space)

        btns = tk.Frame(self, padx=12, pady=8)
        btns.pack(fill="x")
        ttk.Button(btns, text=t("dlg_cancel"), command=self.destroy).pack(side="right")
        self._ok = ttk.Button(btns, text=t("dlg_import_btn"), command=self._on_ok)
        self._ok.pack(side="right", padx=4)
        self._refresh_count()
        self.show()

    def _toggle(self, index: int) -> None:
        self._checked[index] = not self._checked[index]
        self._tree.set(str(index), "chk", _CHECKED if self._checked[index] else _UNCHECKED)
        self._refresh_count()

    def _on_click(self, event: tk.Event) -> None:  # type: ignore[type-arg]
        row = self._tree.identify_row(event.y)
        if row and self._tree.identify_region(event.x, event.y) == "cell":
            self._tree.selection_set(row)
            self._toggle(int(row))

    def _on_space(self, event: tk.Event) -> str:  # type: ignore[type-arg]
        for row in self._tree.selection():
            self._toggle(int(row))
        return "break"

    def _set_all(self, checked: bool) -> None:
        for i in range(len(self._checked)):
            self._checked[i] = checked
            self._tree.set(str(i), "chk", _CHECKED if checked else _UNCHECKED)
        self._refresh_count()

    def _refresh_count(self) -> None:
        n = sum(self._checked)
        self._count_var.set(t("dlg_import_count").format(n=n, m=len(self._checked)))
        self._ok.config(state="normal" if n else "disabled")

    def _on_ok(self) -> None:
        self.result = [c.schedule for c, on in zip(self._candidates, self._checked) if on]
        self.destroy()


def run_import_flow(parent: tk.Misc, existing: tuple[Schedule, ...], default_start: datetime.date, default_end: datetime.date, sep_text: str, sep_block: str):
    # 기간 선택 → ICS 파일 선택 → 이벤트 체크 선택. 가져올 일정 목록(없으면 None)을 반환함
    period = _PeriodDialog(parent, default_start, default_end).result
    if period is None:
        return None
    path = filedialog.askopenfilename(parent=parent, filetypes=[("ICS files", "*.ics")])
    if not path:
        return None
    try:
        events = parse_ics(Path(path), period[0], period[1], sep_text, sep_block, merge_contained=False)
    except Exception as exc:
        messagebox.showerror(t("dlg_import_title"), t("dlg_import_error").format(err=exc), parent=parent)
        return None
    if not events:
        messagebox.showinfo(t("dlg_import_title"), t("dlg_import_none"), parent=parent)
        return None
    return _SelectDialog(parent, build_candidates(events, existing)).result
