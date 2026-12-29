import sys
import tkinter as tk
from pathlib import Path
from app.config import AppConfig
from app.settings_store import SETTINGS_FILENAME, SepState, load_settings, save_settings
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

        # 마지막 설정 복원 (settings.json은 logs와 같은 기준 경로)
        self._settings_path = base / SETTINGS_FILENAME
        self._config = AppConfig()
        self._seps: dict[str, SepState] = load_settings(self._settings_path, self._config)
        i18n.set_language(self._config.language)
        self._step1: Step1Screen | None = None
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self._current: tk.Frame | None = None
        self.show_step1()

    def _set_icon(self) -> None:
        # frozen 시 _MEIPASS(번들 압축 해제 경로), 개발 시 소스 루트 기준
        if getattr(sys, "frozen", False):
            base = Path(sys._MEIPASS)
        else:
            base = Path(__file__).parent
        assets = base / "assets"
        try:
            for ico_name in ("favicon.ico", "icon.ico"):
                ico = assets / ico_name
                if ico.exists():
                    self.root.iconbitmap(str(ico))
                    return
            for png_name in ("icon_512.png", "icon.png"):
                png = assets / png_name
                if png.exists():
                    img = tk.PhotoImage(file=str(png))
                    self.root.iconphoto(True, img)
                    return
        except Exception:
            pass

    def _save_settings(self) -> None:
        # 설정 화면이 떠 있으면 위젯 상태를 먼저 동기화한 뒤 저장함
        if self._step1 is not None and self._current is self._step1:
            self._step1.sync_config()
            self._seps = self._step1.get_sep_states()
        save_settings(self._settings_path, self._config, self._seps)

    def _on_close(self) -> None:
        try:
            self._save_settings()
        except Exception:
            pass
        self.root.destroy()

    def _clear_screen(self) -> None:
        if self._current:
            self._current.destroy()
            self._current = None

    def show_step1(self) -> None:
        self._clear_screen()
        screen = Step1Screen(self.root, self._config, self.show_progress, self._seps)
        screen.grid(row=0, column=0, sticky="nsew")
        self._current = screen
        self._step1 = screen

    def show_progress(self, config: AppConfig) -> None:
        self._config = config
        self._save_settings()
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
