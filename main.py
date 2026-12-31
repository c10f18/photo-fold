import sys
from dataclasses import replace
import tkinter as tk
from pathlib import Path
from tkinter import messagebox
from app.config import AppConfig
from app.settings_store import SETTINGS_FILENAME, SepState, default_seps, load_settings, save_settings
from app.core.editor_session import EditorSession
from app.core.organizer import ExecuteOptions, OrganizerResult, PlanHeader, execute_plan
from app.core.plan import ExecutionPlan
from app.core.paths import get_base_dir, get_data_dir
from app.ui.editor_screen import EditorScreen
from app.ui.scan_screen import ScanScreen
from app.ui.start_screen import StartScreen
from app.ui.progress_screen import ProgressScreen
from app.ui.complete_screen import CompleteScreen
from app.ui.theme import apply_theme
import app.i18n as i18n


class AppController:
    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.title("PhotoFold")
        apply_theme(self.root)
        self.root.geometry("1200x860")
        self.root.minsize(1100, 770)
        self._set_icon()
        self.root.rowconfigure(0, weight=1)
        self.root.columnconfigure(0, weight=1)

        # 마지막 설정 복원 (.photo_fold/settings.json, 없으면 v1.1.0 위치의 settings.json을 한 번 읽음)
        self._settings_path = get_data_dir() / SETTINGS_FILENAME
        self._config = AppConfig()
        self._seps: dict[str, SepState] = load_settings(self._settings_path, self._config, get_base_dir() / SETTINGS_FILENAME)
        i18n.set_language(self._config.language)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self._current: tk.Frame | None = None
        self.show_start()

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
        # 시작 화면이 떠 있으면 위젯 상태를 먼저 동기화한 뒤 저장함
        if isinstance(self._current, StartScreen):
            self._current.sync_config()
        save_settings(self._settings_path, self._config, self._seps)

    def _on_close(self) -> None:
        # 편집 화면에서 변경 내용이 있으면 폐기 확인
        if isinstance(self._current, EditorScreen) and not self._current.confirm_leave():
            return
        try:
            self._save_settings()
        except Exception:
            pass
        self.root.destroy()

    def _clear_screen(self) -> None:
        if self._current:
            self._current.destroy()
            self._current = None

    def show_start(self) -> None:
        self._clear_screen()
        screen = StartScreen(self.root, self._config, self.show_scan, self._change_language)
        screen.grid(row=0, column=0, sticky="nsew")
        self._current = screen

    def _change_language(self, lang: str) -> None:
        # 언어를 바꾸고 현재 화면을 새 언어로 다시 그림 (시작 화면 입력값과 편집 내용은 유지)
        if lang == self._config.language:
            return
        self._config.language = lang
        self._save_settings()
        i18n.set_language(lang)
        if isinstance(self._current, EditorScreen):
            session = self._current.session
            # 미분류 폴더 이름도 새 언어로 (되돌리기 기록에는 넣지 않음)
            session.model.set_settings(replace(session.model.state.settings, unclassified_name=i18n.t("folder_unclassified")))
            self.show_editor(session)
        else:
            self.show_start()

    def show_scan(self, config: AppConfig) -> None:
        self._config = config
        self._save_settings()
        self._clear_screen()
        screen = ScanScreen(self.root, self._config, self.show_editor, self._on_scan_back)
        screen.grid(row=0, column=0, sticky="nsew")
        self._current = screen

    def _on_scan_back(self, message: str | None) -> None:
        self.show_start()
        if message:
            messagebox.showinfo("PhotoFold", message, parent=self.root)

    def show_editor(self, session: EditorSession) -> None:
        self._clear_screen()
        on_execute = lambda plan, header, options: self.show_progress(session, plan, header, options)  # noqa: E731
        screen = EditorScreen(self.root, self._config, session, on_execute, self.show_start, self._change_language)
        screen.grid(row=0, column=0, sticky="nsew")
        self._current = screen

    def show_progress(self, session: EditorSession, plan: ExecutionPlan, header: PlanHeader, options: ExecuteOptions) -> None:
        # 편집 화면에서 바꾼 레벨/형식을 다음 실행의 초기값으로 저장함
        settings = session.model.state.settings
        self._config.folder_level = settings.level
        self._config.date_fmt_l1, self._config.date_fmt_l2, self._config.date_fmt_l3 = settings.date_fmts
        self._config.sep_block, self._config.sep_range = settings.sep_block, settings.sep_range
        self._seps = default_seps(self._config)
        # 실행 직전에 고른 타겟 폴더와 옵션도 다음 실행의 초기값으로 저장함 (원본 삭제는 저장하지 않음)
        self._config.target_dir = str(header.target_dir)
        self._config.overwrite_duplicates = options.overwrite_duplicates
        self._config.keep_empty_folders = options.keep_empty_folders
        self._save_settings()
        self._clear_screen()
        run_fn = lambda progress_cb, log_cb: execute_plan(plan, header, options, progress_cb, log_cb)  # noqa: E731
        screen = ProgressScreen(self.root, run_fn, self.show_complete)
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
