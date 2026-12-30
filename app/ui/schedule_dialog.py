import datetime
import tkinter as tk
from tkinter import ttk
from tkcalendar import DateEntry
from app.core.date_utils import normalize_date
from app.core.plan import FolderKind, Schedule, new_schedule_id
from app.i18n import t

_FORBIDDEN = set('\\/:*?"<>|')


def _to_date(text: str) -> datetime.date | None:
    # 직접 입력(yyyymmdd, yymmdd 등)도 정규화해서 해석함
    iso = normalize_date(text)
    return datetime.date.fromisoformat(iso) if iso else None


class _ModalDialog(tk.Toplevel):
    # 부모 위에 뜨는 모달 대화상자 공통 처리
    def __init__(self, parent: tk.Misc, title: str) -> None:
        super().__init__(parent)
        self.title(title)
        self.transient(parent.winfo_toplevel())
        self.resizable(False, False)
        self.bind("<Escape>", lambda e: self.destroy())

    def show(self) -> None:
        self.update_idletasks()
        top = self.master.winfo_toplevel()
        x = top.winfo_rootx() + (top.winfo_width() - self.winfo_width()) // 2
        y = top.winfo_rooty() + (top.winfo_height() - self.winfo_height()) // 3
        self.geometry(f"+{max(x, 0)}+{max(y, 0)}")
        self.grab_set()
        self.wait_window()


class ScheduleDialog(_ModalDialog):
    # 일정(이벤트) 추가/편집. 월 폴더는 이름만 수정함
    def __init__(self, parent: tk.Misc, schedule: Schedule | None, default_start: datetime.date, default_end: datetime.date) -> None:
        is_month = schedule is not None and schedule.kind == FolderKind.MONTH
        title = t("dlg_month_edit") if is_month else t("dlg_schedule_edit") if schedule else t("dlg_schedule_add")
        super().__init__(parent, title)
        self.result: Schedule | None = None
        self._schedule = schedule
        self._is_month = is_month

        start = schedule.start if schedule and schedule.start else default_start
        end = schedule.end if schedule and schedule.end else default_end
        body = tk.Frame(self, padx=14, pady=12)
        body.pack(fill="both")

        self._start_var = tk.StringVar(value=start.isoformat())
        self._end_var = tk.StringVar(value=end.isoformat())
        self._name_var = tk.StringVar(value=schedule.name if schedule else "")
        row = 0
        if not is_month:
            tk.Label(body, text=t("dlg_start")).grid(row=row, column=0, sticky="w", pady=3)
            DateEntry(body, textvariable=self._start_var, width=12, date_pattern="yyyy-mm-dd").grid(row=row, column=1, sticky="w", pady=3)
            row += 1
            tk.Label(body, text=t("dlg_end")).grid(row=row, column=0, sticky="w", pady=3)
            DateEntry(body, textvariable=self._end_var, width=12, date_pattern="yyyy-mm-dd").grid(row=row, column=1, sticky="w", pady=3)
            row += 1
        tk.Label(body, text=t("dlg_name")).grid(row=row, column=0, sticky="w", pady=3)
        self._name_entry = ttk.Entry(body, textvariable=self._name_var, width=30)
        self._name_entry.grid(row=row, column=1, sticky="w", pady=3)
        row += 1
        self._err = tk.Label(body, foreground="#b45309", anchor="w")
        self._err.grid(row=row, column=0, columnspan=2, sticky="w")
        row += 1
        btns = tk.Frame(body)
        btns.grid(row=row, column=0, columnspan=2, sticky="e", pady=(8, 0))
        self._ok = ttk.Button(btns, text=t("dlg_ok"), command=self._on_ok)
        self._ok.pack(side="left", padx=4)
        ttk.Button(btns, text=t("dlg_cancel"), command=self.destroy).pack(side="left")

        # 이름의 금지 문자는 입력/붙여넣기 모두 제거함
        self._name_var.trace_add("write", self._strip_forbidden)
        self._start_var.trace_add("write", lambda *_: self._validate())
        self._end_var.trace_add("write", lambda *_: self._validate())
        self.bind("<Return>", lambda e: self._on_ok())
        self._name_entry.focus_set()
        self._validate()
        self.show()

    def _strip_forbidden(self, *_: object) -> None:
        value = self._name_var.get()
        cleaned = "".join(c for c in value if c not in _FORBIDDEN)
        if cleaned != value:
            self._name_var.set(cleaned)

    def _dates(self) -> tuple[datetime.date | None, datetime.date | None]:
        start = _to_date(self._start_var.get())
        end_text = self._end_var.get().strip()
        end = _to_date(end_text) if end_text else start   # 종료일 미입력 시 시작일과 동일
        return start, end

    def _validate(self) -> None:
        if self._is_month:
            self._ok.config(state="normal")
            return
        start, end = self._dates()
        if start is None or end is None:
            self._err.config(text=t("dlg_date_invalid"))
            self._ok.config(state="disabled")
        elif start > end:
            self._err.config(text=t("dlg_range_invalid"))
            self._ok.config(state="disabled")
        else:
            self._err.config(text="")
            self._ok.config(state="normal")

    def _on_ok(self) -> None:
        if str(self._ok.cget("state")) == "disabled":
            return
        name = self._name_var.get().strip()
        if self._is_month and self._schedule is not None:
            self.result = Schedule(self._schedule.id, FolderKind.MONTH, name, month=self._schedule.month)
        else:
            start, end = self._dates()
            sid = self._schedule.id if self._schedule else new_schedule_id()
            self.result = Schedule(sid, FolderKind.EVENT, name, start, end)
        self.destroy()


def ask_schedule(parent: tk.Misc, schedule: Schedule | None, default_start: datetime.date, default_end: datetime.date) -> Schedule | None:
    dialog = ScheduleDialog(parent, schedule, default_start, default_end)
    return dialog.result
