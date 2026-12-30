import threading
import tkinter as tk
from pathlib import Path
from tkinter import ttk
from typing import Callable
from app.config import AppConfig
from app.core.editor_session import EditorSession
from app.core.scanner import ScanCancelled, list_files, read_records
from app.i18n import t


class ScanScreen(tk.Frame):
    # 소스 폴더를 읽기만 하는 스캔 단계 (타겟에는 아무것도 만들지 않음)
    # on_done(session): 스캔 완료, on_back(message): 취소/실패/결과 없음 (message가 있으면 안내 표시)
    def __init__(self, parent: tk.Widget, config: AppConfig, on_done: Callable[[EditorSession], None], on_back: Callable[[str | None], None]) -> None:
        super().__init__(parent)
        self._config = config
        self._on_done = on_done
        self._on_back = on_back
        self._root = parent.winfo_toplevel()
        self._cancel = threading.Event()
        self._build_ui()
        threading.Thread(target=self._worker, daemon=True).start()

    def _build_ui(self) -> None:
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)
        box = tk.Frame(self)
        box.grid(row=0, column=0)

        self._status_var = tk.StringVar(value=t("scan_listing"))
        tk.Label(box, textvariable=self._status_var).grid(row=0, column=0, pady=(0, 8))
        self._progress = ttk.Progressbar(box, orient="horizontal", mode="indeterminate", length=420)
        self._progress.grid(row=1, column=0, pady=(0, 12))
        self._progress.start(12)
        self._cancel_btn = ttk.Button(box, text=t("scan_cancel"), command=self._on_cancel)
        self._cancel_btn.grid(row=2, column=0)

    def _on_cancel(self) -> None:
        self._cancel.set()
        self._cancel_btn.config(state="disabled")

    def _worker(self) -> None:
        try:
            exts = frozenset(e.lower() for e in self._config.selected_exts)
            listing = list_files(Path(self._config.source_dir), exts)
            if not listing:
                self._post(self._on_back, t("scan_empty"))
                return
            records = read_records(sorted(listing), listing, self._progress_cb, self._cancel)
            session = EditorSession.from_config(self._config, listing, records)
        except ScanCancelled:
            self._post(self._on_back, None)
            return
        except Exception as exc:
            self._post(self._on_back, t("scan_failed").format(err=exc))
            return
        self._post(self._on_done, session)

    def _post(self, fn: Callable, *args: object) -> None:
        # 스레드 → UI 스레드 (기존 진행 화면과 같은 after 방식)
        try:
            self._root.after(0, self._deliver, fn, args)
        except RuntimeError:
            pass

    def _deliver(self, fn: Callable, args: tuple) -> None:
        if self.winfo_exists():
            fn(*args)

    def _progress_cb(self, current: int, total: int) -> None:
        self._post(self._update_progress, current, total)

    def _update_progress(self, current: int, total: int) -> None:
        if str(self._progress.cget("mode")) != "determinate":
            self._progress.stop()
            self._progress.config(mode="determinate")
        self._progress["maximum"] = total
        self._progress["value"] = current
        self._status_var.set(t("scan_status").format(current=f"{current:,}", total=f"{total:,}"))
