import threading
import tkinter as tk
from pathlib import Path
from tkinter import font as tkfont, ttk
from typing import Callable
from app.config import AppConfig
from app.core.editor_session import EditorSession
from app.core.scan_tree import ScanTree, format_line, label_of
from app.core.scanner import ScanCancelled, list_files, read_records
from app.i18n import t


_CONSOLE_BG = "#ffffff"
_CONSOLE_FG = "#222222"
_CONSOLE_DONE = "#1a7f37"
_CONSOLE_CURRENT = "#c25b00"
_MIN_COLUMN_CHARS = 24   # 이름이 모두 짧아도 막대 열이 너무 붙지 않게 하는 최소 폭
_NAME_COLUMN_CHARS = 40   # 이름이 이보다 길면 막대를 다음 줄로 내림
_CONSOLE_FONT = ("Consolas", 10)
_TICK_MS = 100


class ScanScreen(tk.Frame):
    # 소스 폴더를 읽기만 하는 스캔 단계 (타겟에는 아무것도 만들지 않음)
    # on_done(session): 스캔 완료, on_back(message): 취소/실패/결과 없음 (message가 있으면 안내 표시)
    def __init__(self, parent: tk.Widget, config: AppConfig, on_done: Callable[[EditorSession], None], on_back: Callable[[str | None], None]) -> None:
        super().__init__(parent)
        self._config = config
        self._on_done = on_done
        self._on_back = on_back
        self._toplevel = parent.winfo_toplevel()
        self._cancel = threading.Event()
        self._read_count = 0
        self._build_ui()
        threading.Thread(target=self._worker, daemon=True).start()

    def _build_ui(self) -> None:
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)
        # 위: 소스 폴더 구조와 폴더별 진행 (콘솔 형태)
        console = tk.Frame(self, highlightthickness=1, highlightbackground="#7a7a7a", background=_CONSOLE_BG)
        console.grid(row=0, column=0, sticky="nsew", padx=16, pady=(16, 10))
        console.rowconfigure(0, weight=1)
        console.columnconfigure(0, weight=1)
        self._text = tk.Text(console, font=_CONSOLE_FONT, background=_CONSOLE_BG, foreground=_CONSOLE_FG, wrap="char", relief="flat", borderwidth=0, padx=10, pady=8, cursor="arrow", takefocus=0, state="disabled")
        self._text.grid(row=0, column=0, sticky="nsew")
        yscroll = ttk.Scrollbar(console, orient="vertical", command=self._text.yview)
        yscroll.grid(row=0, column=1, sticky="ns")
        self._text.configure(yscrollcommand=yscroll.set)
        self._text.tag_configure("done", foreground=_CONSOLE_DONE)
        self._text.tag_configure("current", foreground=_CONSOLE_CURRENT)
        self._write_all([t("scan_listing")])

        # 아래: 진행 현황 안내와 게이지
        foot = tk.Frame(self)
        foot.grid(row=1, column=0, sticky="ew", padx=16, pady=(0, 16))
        foot.columnconfigure(0, weight=1)
        self._status_var = tk.StringVar(value=t("scan_listing"))
        tk.Label(foot, textvariable=self._status_var, anchor="w").grid(row=0, column=0, sticky="ew", pady=(0, 6))
        self._progress = ttk.Progressbar(foot, orient="horizontal", mode="indeterminate")
        self._progress.grid(row=1, column=0, sticky="ew")
        self._progress.start(12)
        self._cancel_btn = ttk.Button(foot, text=t("scan_cancel"), command=self._on_cancel)
        self._cancel_btn.grid(row=0, column=1, rowspan=2, padx=(12, 0))

    def _write_all(self, rows: list[str]) -> None:
        self._text.configure(state="normal")
        self._text.delete("1.0", "end")
        self._text.insert("1.0", "\n".join(rows))
        self._text.configure(state="disabled")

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
            paths = sorted(listing)
            self._post(self._show_tree, paths)
            records = read_records(paths, listing, self._progress_cb, self._cancel, self._config.date_basis)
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
            self._toplevel.after(0, self._deliver, fn, args)
        except RuntimeError:
            pass

    def _deliver(self, fn: Callable, args: tuple) -> None:
        if self.winfo_exists():
            fn(*args)

    def _show_tree(self, paths: list[Path]) -> None:
        # 목록 조회가 끝나면 폴더 구조를 그리고 파일별 진행 단계로 넘어감
        self._paths = paths
        self._tree = ScanTree(Path(self._config.source_dir), paths)
        font = tkfont.Font(font=_CONSOLE_FONT)
        gap = font.measure("   ")
        widths = [font.measure(label_of(line)) for line in self._tree.lines]
        limit = font.measure("0") * _NAME_COLUMN_CHARS
        self._wrapped = [w > limit for w in widths]
        column = max((w for w, wrapped in zip(widths, self._wrapped) if not wrapped), default=0) + gap
        column = max(column, font.measure("0") * _MIN_COLUMN_CHARS)
        self._text.configure(tabs=(column,))
        self._starts: list[int] = []   # 폴더별 시작 줄 (이름이 긴 폴더는 2줄을 씀)
        row = 1
        for wrapped in self._wrapped:
            self._starts.append(row)
            row += 2 if wrapped else 1
        self._applied = 0
        self._current_line: int | None = None
        self._write_all([format_line(line, self._wrapped[i]) for i, line in enumerate(self._tree.lines)])
        self._progress.stop()
        self._progress.config(mode="determinate", maximum=len(paths), value=0)
        self._tick()

    def _progress_cb(self, current: int, total: int) -> None:
        # 워커 스레드에서는 읽은 개수만 기록하고 화면 갱신은 주기적으로 한꺼번에 함
        self._read_count = current

    def _tick(self) -> None:
        if not self.winfo_exists():
            return
        count = self._read_count
        dirty: set[int] = set()
        for path in self._paths[self._applied:count]:
            dirty.update(self._tree.advance(path))
        if count > self._applied:
            last = self._tree.line_of(self._paths[count - 1])
            if self._current_line is not None:
                dirty.add(self._current_line)
            self._current_line = last
            if last is not None:
                dirty.add(last)
            self._applied = count
            self._redraw(dirty)
            self._progress["value"] = count
            self._status_var.set(t("scan_status").format(current=f"{count:,}", total=f"{len(self._paths):,}"))
        self.after(_TICK_MS, self._tick)

    def _redraw(self, dirty: set[int]) -> None:
        self._text.configure(state="normal")
        for idx in sorted(dirty):
            line = self._tree.lines[idx]
            tag = "done" if line.finished else ("current" if idx == self._current_line else "")
            start = f"{self._starts[idx]}.0"
            end = f"{self._starts[idx] + int(self._wrapped[idx])}.end"
            self._text.delete(start, end)
            self._text.insert(start, format_line(line, self._wrapped[idx]), tag)
        self._text.configure(state="disabled")
        if self._current_line is not None:
            self._text.see(f"{self._starts[self._current_line]}.0")
