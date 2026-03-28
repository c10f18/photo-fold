# STEP 4 PLAN - 진행 화면 구현

## 상태: [✅ 완료]

---

## 파일: app/ui/progress_screen.py

### 클래스 구현

```python
import tkinter as tk
from tkinter import ttk, scrolledtext
import threading
from typing import Callable
from app.config import AppConfig
from app.core.organizer import run_organize, OrganizerResult
from app.i18n import t


class ProgressScreen(tk.Frame):
    def __init__(self, parent, config: AppConfig, on_complete: Callable[[OrganizerResult], None]) -> None:
        super().__init__(parent)
        self._config = config
        self._on_complete = on_complete
        self._root = parent.winfo_toplevel()
        self._build_ui()
        self._start_worker()

    def _build_ui(self) -> None:
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        # 진행 상태 텍스트
        self._status_var = tk.StringVar(value="")
        status_lbl = tk.Label(self, textvariable=self._status_var, anchor="w")
        status_lbl.grid(row=0, column=0, sticky="ew", padx=12, pady=(12, 2))

        # Progressbar
        self._progress = ttk.Progressbar(self, orient="horizontal", mode="determinate")
        self._progress.grid(row=1, column=0, sticky="ew", padx=12, pady=(0, 6))

        # 로그 영역
        self._log = scrolledtext.ScrolledText(self, state="disabled", wrap="none", font=("Courier", 9))
        self._log.grid(row=2, column=0, sticky="nsew", padx=12, pady=(0, 12))
        self._log.tag_configure("error", foreground="red")

    def _start_worker(self) -> None:
        t_thread = threading.Thread(target=self._worker, daemon=True)
        t_thread.start()

    def _worker(self) -> None:
        result = run_organize(self._config, self._progress_cb, self._log_cb)
        self._root.after(0, self._on_done, result)

    def _progress_cb(self, current: int, total: int) -> None:
        self._root.after(0, self._update_progress, current, total)

    def _log_cb(self, msg: str, is_error: bool) -> None:
        self._root.after(0, self._append_log, msg, is_error)

    def _update_progress(self, current: int, total: int) -> None:
        pct = (current / total * 100) if total > 0 else 0
        self._status_var.set(t("progress_status").format(current=current, total=total, pct=pct))
        self._progress["maximum"] = total
        self._progress["value"] = current

    def _append_log(self, msg: str, is_error: bool) -> None:
        self._log.config(state="normal")
        tag = "error" if is_error else ""
        self._log.insert("end", msg + "\n", tag)
        self._log.see("end")
        self._log.config(state="disabled")

    def _on_done(self, result: OrganizerResult) -> None:
        self._on_complete(result)
```

---

## 완료 체크리스트

- [✅] app/ui/progress_screen.py
- [✅] import 테스트 통과
- [✅] pytest tests/ 회귀 없음 (41 passed)
