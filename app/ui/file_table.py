import tkinter as tk
from pathlib import Path
from tkinter import ttk
from app.i18n import t
from app.ui.photo_view import PhotoRow, PhotoViewBase, PhotoViewHost

_NEW_FG = "#d00000"


class FileTable(PhotoViewBase, ttk.Frame):
    # 자세히 보기: 파일명/촬영일/날짜 출처/배치 폴더 표
    def __init__(self, parent: tk.Misc, host: "PhotoViewHost") -> None:
        ttk.Frame.__init__(self, parent)
        self._init_view(host)
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)
        cols = ("file", "date", "source", "folder")
        self._tree = ttk.Treeview(self, columns=cols, show="headings", selectmode="extended")
        for col, key, width in (("file", "editor_col_file", 220), ("date", "editor_col_date", 90), ("source", "editor_col_source", 110), ("folder", "editor_col_folder", 260)):
            self._tree.heading(col, text=t(key))
            self._tree.column(col, width=width, anchor="w", stretch=(col == "file"))
        self._tree.tag_configure("new", foreground=_NEW_FG)
        scroll = ttk.Scrollbar(self, orient="vertical", command=self._tree.yview)
        self._tree.configure(yscrollcommand=scroll.set)
        self._tree.grid(row=0, column=0, sticky="nsew")
        scroll.grid(row=0, column=1, sticky="ns")
        self.focus_widget = self._tree
        self._press_row = ""
        self._dragging = False
        self._press_xy = (0, 0)
        self._tree.bind("<<TreeviewSelect>>", lambda e: self._host.on_selection_changed())
        self._tree.bind("<ButtonPress-1>", self._on_press, add="+")
        self._tree.bind("<B1-Motion>", self._on_motion)
        self._tree.bind("<ButtonRelease-1>", self._on_release)
        self._tree.bind("<Double-1>", self._on_double)
        self._tree.bind("<Button-3>", self._on_right_click)
        self._tree.bind("<Control-a>", lambda e: (self.select_all(), "break")[1])
        self._tree.bind("<Return>", lambda e: self._open_selected())

    # ─── PhotoViewBase 구현 ────────────────────────────────────

    def set_rows(self, rows: list[PhotoRow]) -> None:
        keep = set(self.selection())
        self._tree.delete(*self._tree.get_children())
        self._rows = rows
        for row in rows:
            name = ("● " if row.is_new else "") + row.path.name
            self._tree.insert("", "end", iid=str(row.path), values=(name, row.date, row.source, row.folder), tags=("new",) if row.is_new else ())
        self.select_paths([r.path for r in rows if r.path in keep])

    def selection(self) -> list[Path]:
        return [Path(i) for i in self._tree.selection()]

    def select_paths(self, paths: list[Path]) -> None:
        ids = [str(p) for p in paths if self._tree.exists(str(p))]
        self._tree.selection_set(ids)

    def select_all(self) -> None:
        self._tree.selection_set(self._tree.get_children())

    # ─── 마우스 (탐색기 방식 드래그) ────────────────────────────

    def _on_press(self, event: tk.Event) -> str | None:  # type: ignore[type-arg]
        self._tree.focus_set()
        self._dragging = False
        self._press_xy = (event.x_root, event.y_root)
        self._press_row = self._tree.identify_row(event.y)
        # 이미 선택된 행을 (수정키 없이) 누르면 선택을 유지해 여러 장을 한꺼번에 끌 수 있게 함
        if self._press_row and self._press_row in self._tree.selection() and not (event.state & 0x5):
            return "break"
        return None

    def _on_motion(self, event: tk.Event) -> str | None:  # type: ignore[type-arg]
        if not self._press_row:
            return None
        if not self._dragging:
            if abs(event.x_root - self._press_xy[0]) < 5 and abs(event.y_root - self._press_xy[1]) < 5:
                return "break" if self._press_row in self._tree.selection() else None
            if self._press_row not in self._tree.selection():
                self._tree.selection_set(self._press_row)
            self._dragging = True
            self._host.drag_start(self.selection(), self._tree)
        self._host.drag_move(event.x_root, event.y_root)
        return "break"

    def _on_release(self, event: tk.Event) -> str | None:  # type: ignore[type-arg]
        if self._dragging:
            self._dragging = False
            self._host.drag_finish(event.x_root, event.y_root)
            return "break"
        if self._press_row and self._press_row in self._tree.selection() and not (event.state & 0x5):
            self._tree.selection_set(self._press_row)   # 끌지 않았다면 클릭한 한 장만 선택
        return None

    def _on_double(self, event: tk.Event) -> None:  # type: ignore[type-arg]
        self._open_selected()

    def _open_selected(self) -> None:
        paths = self.selection()
        if len(paths) == 1:
            self._host.open_file(paths[0])

    def _on_right_click(self, event: tk.Event) -> None:  # type: ignore[type-arg]
        self._host.show_context_menu(event.x_root, event.y_root)
