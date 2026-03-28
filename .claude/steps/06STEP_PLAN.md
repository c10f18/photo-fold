# STEP 6 PLAN - 메인 앱 통합

## 상태: [✅ 완료]

---

## 파일: main.py

```python
import sys
import tkinter as tk
from pathlib import Path
from app.config import AppConfig
from app.core.organizer import OrganizerResult
from app.ui.step1_screen import Step1Screen
from app.ui.progress_screen import ProgressScreen
from app.ui.complete_screen import CompleteScreen
import app.i18n as i18n


class AppController:
    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.title("PhotoFold")
        self.root.geometry("900x650")
        self.root.minsize(700, 500)
        self.root.rowconfigure(0, weight=1)
        self.root.columnconfigure(0, weight=1)

        # logs/ 디렉토리 초기화
        base = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).parent
        (base / "logs").mkdir(exist_ok=True)

        self._config = AppConfig()
        self._current: tk.Frame | None = None
        self.show_step1()

    def _clear_screen(self) -> None:
        if self._current:
            self._current.destroy()
            self._current = None

    def show_step1(self) -> None:
        self._clear_screen()
        screen = Step1Screen(self.root, self._config, self.show_progress)
        screen.grid(row=0, column=0, sticky="nsew")
        self._current = screen

    def show_progress(self, config: AppConfig) -> None:
        self._config = config
        self._clear_screen()
        screen = ProgressScreen(self.root, self._config, self.show_complete)
        screen.grid(row=0, column=0, sticky="nsew")
        self._current = screen

    def show_complete(self, result: OrganizerResult) -> None:
        self._clear_screen()
        screen = CompleteScreen(self.root, result)
        screen.grid(row=0, column=0, sticky="nsew")
        self._current = screen


if __name__ == "__main__":
    controller = AppController()
    controller.root.mainloop()
```

---

## 완료 체크리스트

- [✅] main.py
- [✅] python -c 구문 검사 통과
- [✅] pytest tests/ 회귀 없음 (41 passed)
