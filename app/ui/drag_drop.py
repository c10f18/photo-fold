import tkinter as tk
from pathlib import Path
from tkinter import ttk
from typing import Callable
from app.i18n import t

_EDGE = 24            # 트리 위/아래 가장자리 이 거리 안에서 자동 스크롤
_EXPAND_DELAY_MS = 700
_NO_CURSOR = "no"


class DragController:
    # 썸네일/표에서 폴더 트리로 끄는 동작을 처리함. 시작·이동·종료 호출은 끌기를 시작한 위젯의 이벤트에서 전달받음
    def __init__(
        self,
        root: tk.Misc,
        tree: ttk.Treeview,
        can_drop: Callable[[str], bool],
        on_drop: Callable[[list[Path], str], None],
        expand: Callable[[str], None],
        set_over: Callable[[str | None], None],
    ) -> None:
        self._root = root.winfo_toplevel()
        self._tree = tree
        self._can_drop = can_drop
        self._on_drop = on_drop
        self._expand = expand
        self._set_over = set_over
        self._paths: list[Path] = []
        self._source: tk.Widget | None = None
        self._ghost: tk.Toplevel | None = None
        self._esc_id: str | None = None
        self._last = (0, 0)
        self._scroll_dir = 0
        self._scroll_job: str | None = None
        self._expand_row = ""
        self._expand_job: str | None = None
        self._cancelled = False

    @property
    def active(self) -> bool:
        return self._source is not None

    def start(self, paths: list[Path], source: tk.Widget) -> None:
        self.cancel()
        self._paths = list(paths)
        self._source = source
        self._cancelled = False
        ghost = tk.Toplevel(self._root)
        ghost.wm_overrideredirect(True)
        try:
            ghost.attributes("-topmost", True)
        except tk.TclError:
            pass
        tk.Label(ghost, text=t("editor_drag_count").format(n=len(paths)), background="white", foreground="#0b6bcb", relief="solid", borderwidth=1, padx=8, pady=2, font=("TkDefaultFont", 9, "bold")).pack()
        self._ghost = ghost
        self._esc_id = self._root.bind("<Escape>", lambda e: self.cancel(), add="+")

    def move(self, x_root: int, y_root: int) -> None:
        if not self.active:
            return
        self._last = (x_root, y_root)
        if self._ghost is not None:
            self._ghost.wm_geometry(f"+{x_root + 14}+{y_root + 14}")
        row = self._row_at(x_root, y_root)
        valid = bool(row) and self._can_drop(row)
        self._set_over(row if valid else None)
        # 놓을 수 없는 폴더 위에서만 금지 커서를 보여 줌 (미리 표시하지 않음)
        self._set_cursor(_NO_CURSOR if row and not valid else "")
        self._update_autoscroll(x_root, y_root)
        self._update_expand(row)

    def finish(self, x_root: int, y_root: int) -> None:
        if not self.active:
            return
        row = self._row_at(x_root, y_root)
        paths = self._paths
        cancelled = self._cancelled
        self._cleanup()
        if not cancelled and row and self._can_drop(row):
            self._on_drop(paths, row)

    def cancel(self) -> None:
        if self.active:
            self._cancelled = True
            self._cleanup()
            self._cancelled = True   # 이후 도착하는 버튼 놓기 이벤트가 드롭으로 처리되지 않게 함

    # ─── 내부 ──────────────────────────────────────────────────

    def _row_at(self, x_root: int, y_root: int) -> str:
        tree = self._tree
        x, y = x_root - tree.winfo_rootx(), y_root - tree.winfo_rooty()
        if not (0 <= x < tree.winfo_width() and 0 <= y < tree.winfo_height()):
            return ""
        return tree.identify_row(y)

    def _set_cursor(self, cursor: str) -> None:
        for widget in (self._source, self._root):
            if widget is not None:
                try:
                    widget.configure(cursor=cursor)
                except tk.TclError:
                    pass

    def _update_autoscroll(self, x_root: int, y_root: int) -> None:
        tree = self._tree
        x, y = x_root - tree.winfo_rootx(), y_root - tree.winfo_rooty()
        inside_x = 0 <= x < tree.winfo_width()
        height = tree.winfo_height()
        if inside_x and -_EDGE <= y < _EDGE:
            self._scroll_dir = -1
        elif inside_x and height - _EDGE <= y < height + _EDGE:
            self._scroll_dir = 1
        else:
            self._scroll_dir = 0
        if self._scroll_dir and self._scroll_job is None:
            self._scroll_job = self._root.after(self._scroll_delay(y, height), self._scroll_tick)

    def _scroll_delay(self, y: int, height: int) -> int:
        # 가장자리에 가까울수록 빠르게 (최소 30ms ~ 최대 150ms)
        dist = min(abs(y), abs(height - y))
        return int(30 + min(dist, _EDGE) / _EDGE * 120)

    def _scroll_tick(self) -> None:
        self._scroll_job = None
        if not self.active or not self._scroll_dir:
            return
        self._tree.yview_scroll(self._scroll_dir, "units")
        self.move(*self._last)   # 스크롤 후 포인터 아래 행이 바뀌므로 강조/펼침을 다시 계산함

    def _update_expand(self, row: str) -> None:
        if row == self._expand_row:
            return
        self._expand_row = row
        if self._expand_job is not None:
            self._root.after_cancel(self._expand_job)
            self._expand_job = None
        if row and self._tree.get_children(row) and not self._tree.item(row, "open"):
            self._expand_job = self._root.after(_EXPAND_DELAY_MS, lambda: self._expand_now(row))

    def _expand_now(self, row: str) -> None:
        self._expand_job = None
        if self.active and self._tree.exists(row):
            self._expand(row)

    def _cleanup(self) -> None:
        if self._ghost is not None:
            self._ghost.destroy()
            self._ghost = None
        if self._esc_id is not None:
            self._root.unbind("<Escape>", self._esc_id)
            self._esc_id = None
        for job in (self._scroll_job, self._expand_job):
            if job is not None:
                self._root.after_cancel(job)
        self._scroll_job = self._expand_job = None
        self._scroll_dir = 0
        self._expand_row = ""
        self._set_over(None)
        self._set_cursor("")
        self._source = None
        self._paths = []
