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
        self.root.geometry("1020x770")
        self.root.minsize(1020, 770)
        self._set_icon()
        self.root.rowconfigure(0, weight=1)
        self.root.columnconfigure(0, weight=1)

        # logs/ 디렉토리 초기화 (exe 위치 기준)
        base = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).parent
        (base / "logs").mkdir(exist_ok=True)

        self._config = AppConfig()
        self._current: tk.Frame | None = None
        self.show_step1()

    def _set_icon(self) -> None:
        # assets/icon.ico 또는 assets/icon.png 존재 시 창 아이콘 설정
        base = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).parent
        ico = base / "assets" / "icon.ico"
        png = base / "assets" / "icon.png"
        try:
            if ico.exists():
                self.root.iconbitmap(str(ico))
            elif png.exists():
                img = tk.PhotoImage(file=str(png))
                self.root.iconphoto(True, img)
        except Exception:
            pass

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
