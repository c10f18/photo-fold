import tkinter as tk
from tkinter import ttk, scrolledtext
import threading
from typing import Callable
from app.core.organizer import OrganizerResult
from app.i18n import t


class ProgressScreen(tk.Frame):
    # run_fn(progress_cb, log_cb): 실행할 작업 (백그라운드 스레드에서 호출됨)
    def __init__(self, parent: tk.Widget, run_fn: Callable[[Callable[[int, int], None], Callable[[str, bool], None]], OrganizerResult], on_complete: Callable[[OrganizerResult], None]) -> None:
        super().__init__(parent)
        self._run_fn = run_fn
        self._on_complete = on_complete
        self._toplevel = parent.winfo_toplevel()
        self._build_ui()
        self._start_worker()

    def _build_ui(self) -> None:
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        # 진행 상태 텍스트
        self._status_var = tk.StringVar(value="")
        status_lbl = tk.Label(self, textvariable=self._status_var, anchor="w")
        status_lbl.grid(row=0, column=0, sticky="ew", padx=12, pady=(12, 2))

        # 진행률 게이지
        self._progress = ttk.Progressbar(self, orient="horizontal", mode="determinate")
        self._progress.grid(row=1, column=0, sticky="ew", padx=12, pady=(0, 6))

        # 실시간 로그 영역
        self._log = scrolledtext.ScrolledText(self, state="disabled", wrap="none", font=("Courier", 9))
        self._log.grid(row=2, column=0, sticky="nsew", padx=12, pady=(0, 12))
        self._log.tag_configure("error", foreground="red")

    def _start_worker(self) -> None:
        # 백그라운드 스레드에서 작업 실행
        worker = threading.Thread(target=self._worker, daemon=True)
        worker.start()

    def _worker(self) -> None:
        result = self._run_fn(self._progress_cb, self._log_cb)
        self._toplevel.after(0, self._on_done, result)

    def _progress_cb(self, current: int, total: int) -> None:
        # 스레드 → UI 진행률 콜백 (after로 메인 스레드에서 실행)
        self._toplevel.after(0, self._update_progress, current, total)

    def _log_cb(self, msg: str, is_error: bool) -> None:
        # 스레드 → UI 로그 콜백 (after로 메인 스레드에서 실행)
        self._toplevel.after(0, self._append_log, msg, is_error)

    def _update_progress(self, current: int, total: int) -> None:
        pct = (current / total * 100) if total > 0 else 0
        self._status_var.set(t("progress_status").format(current=f"{current:,}", total=f"{total:,}", pct=pct))
        self._progress["maximum"] = total
        self._progress["value"] = current

    def _append_log(self, msg: str, is_error: bool) -> None:
        self._log.config(state="normal")
        tag = "error" if is_error else ""
        self._log.insert("end", msg + "\n", tag)
        self._log.see("end")
        self._log.config(state="disabled")

    def _on_done(self, result: OrganizerResult) -> None:
        # 완료 시 완료 화면으로 전환
        self._on_complete(result)
