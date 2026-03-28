# STEP 5 PLAN - 완료 화면 구현

## 상태: [✅ 완료]

---

## 파일: app/ui/complete_screen.py

```python
import os
import tkinter as tk
from tkinter import ttk
from pathlib import Path
from app.core.organizer import OrganizerResult
from app.i18n import t


def _fmt_elapsed(seconds: float) -> str:
    # 초 → HH:MM:SS 변환
    secs = int(seconds)
    h, rem = divmod(secs, 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{s:02d}"


class CompleteScreen(tk.Frame):
    def __init__(self, parent: tk.Widget, result: OrganizerResult) -> None:
        super().__init__(parent)
        self._result = result
        self._build_ui()

    def _build_ui(self) -> None:
        self.columnconfigure(0, weight=1)

        # 완료 메시지
        tk.Label(self, text=t("complete_msg"), font=("", 14, "bold")).grid(
            row=0, column=0, pady=(24, 16))

        # 통계 프레임
        stats_frame = tk.Frame(self)
        stats_frame.grid(row=1, column=0, pady=8)

        log_name = Path(self._result.log_path).name
        stats = [
            (t("stat_total"), f"{self._result.total:,}"),
            (t("stat_success"), f"{self._result.success:,}"),
            (t("stat_error"), f"{self._result.error:,}"),
            (t("stat_elapsed"), _fmt_elapsed(self._result.elapsed)),
            (t("stat_logfile"), log_name),
        ]
        for r, (lbl, val) in enumerate(stats):
            tk.Label(stats_frame, text=lbl, anchor="e", width=16).grid(row=r, column=0, sticky="e", padx=(0, 8))
            tk.Label(stats_frame, text=val, anchor="w").grid(row=r, column=1, sticky="w")

        # 버튼
        btn_frame = tk.Frame(self)
        btn_frame.grid(row=2, column=0, pady=16)

        ttk.Button(btn_frame, text=t("btn_open_log"), command=self._open_log_dir).grid(
            row=0, column=0, padx=8)
        ttk.Button(btn_frame, text=t("btn_close"), command=self._close_app).grid(
            row=0, column=1, padx=8)

    def _open_log_dir(self) -> None:
        log_dir = str(Path(self._result.log_path).parent)
        os.startfile(log_dir)

    def _close_app(self) -> None:
        self.winfo_toplevel().destroy()
```

---

## 완료 체크리스트

- [✅] app/ui/complete_screen.py
- [✅] import 테스트 통과
- [✅] pytest tests/ 회귀 없음 (41 passed)
