import tkinter as tk
from pathlib import Path
from tkinter import ttk
from PIL import ImageTk
from app.core.thumbnails import MISSING, ThumbnailLoader
from app.ui.photo_view import PhotoRow, PhotoViewBase, PhotoViewHost

_PAD = 8
_LABEL_H = 18
_CELL_GAP = 10
_DRAG_THRESHOLD = 5
_SEL_FILL = "#dbeafe"
_SEL_LINE = "#0b6bcb"


class ThumbGrid(PhotoViewBase, ttk.Frame):
    # 썸네일 그리드: 보이는 줄만 그리는 Canvas. 선택·드래그는 탐색기와 같은 방식
    def __init__(self, parent: tk.Misc, host: PhotoViewHost, loader: ThumbnailLoader) -> None:
        ttk.Frame.__init__(self, parent)
        self._init_view(host)
        self._loader = loader
        self._size = loader.size
        self._sel: set[int] = set()
        self._anchor = 0
        self._cursor = 0
        self._tk_images: dict[object, ImageTk.PhotoImage] = {}
        self._visible_keys: set[object] = set()
        self._redraw_id: str | None = None
        self._press_idx: int | None = None
        self._press_xy = (0, 0)
        self._press_ctrl = False
        self._dragging = False
        self._band_start: tuple[int, int] | None = None
        self._band_base: set[int] = set()
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)

        self._canvas = tk.Canvas(self, background="white", highlightthickness=1, highlightbackground="#adadad", highlightcolor=_SEL_LINE, takefocus=True, yscrollincrement=40)
        scroll = ttk.Scrollbar(self, orient="vertical", command=self._canvas.yview)
        self._canvas.configure(yscrollcommand=self._on_yscroll_set)
        self._scroll = scroll
        self._canvas.grid(row=0, column=0, sticky="nsew")
        scroll.grid(row=0, column=1, sticky="ns")
        self.focus_widget = self._canvas

        c = self._canvas
        c.bind("<Configure>", lambda e: self._relayout())
        c.bind("<MouseWheel>", lambda e: (c.yview_scroll(int(-e.delta / 120) * 2, "units"), self._schedule_redraw()))
        c.bind("<ButtonPress-1>", self._on_press)
        c.bind("<B1-Motion>", self._on_motion)
        c.bind("<ButtonRelease-1>", self._on_release)
        c.bind("<Double-1>", self._on_double)
        c.bind("<Button-3>", self._on_right_click)
        c.bind("<Control-a>", lambda e: (self.select_all(), "break")[1])
        c.bind("<Return>", lambda e: self._open_cursor())
        for key, delta in (("Left", -1), ("Right", 1), ("Up", None), ("Down", None)):
            c.bind(f"<{key}>", lambda e, k=key: self._on_arrow(k, False))
            c.bind(f"<Shift-{key}>", lambda e, k=key: self._on_arrow(k, True))
        c.bind("<Home>", lambda e: self._jump(0, False))
        c.bind("<End>", lambda e: self._jump(len(self._rows) - 1, False))
        c.bind("<Shift-Home>", lambda e: self._jump(0, True))
        c.bind("<Shift-End>", lambda e: self._jump(len(self._rows) - 1, True))

    # ─── 레이아웃 ──────────────────────────────────────────────

    def set_size(self, size: int) -> None:
        self._size = size
        self._loader.set_size(size)
        self._tk_images.clear()
        self._relayout()

    @property
    def _cell_w(self) -> int:
        return self._size + _CELL_GAP

    @property
    def _cell_h(self) -> int:
        return self._size + _LABEL_H + 6

    def _cols(self) -> int:
        return max(1, (self._canvas.winfo_width() - _PAD) // self._cell_w)

    def _relayout(self) -> None:
        cols = self._cols()
        rows = (len(self._rows) + cols - 1) // cols
        total = _PAD * 2 + rows * self._cell_h
        self._canvas.configure(scrollregion=(0, 0, max(1, self._canvas.winfo_width()), total))
        self._draw()

    def _cell_xy(self, idx: int) -> tuple[int, int]:
        cols = self._cols()
        return _PAD + (idx % cols) * self._cell_w, _PAD + (idx // cols) * self._cell_h

    def _index_at(self, x: int, y: int) -> int | None:
        # 캔버스 좌표 → 사진 인덱스 (칸 사이 빈 곳은 None)
        cols = self._cols()
        col, row = (x - _PAD) // self._cell_w, (y - _PAD) // self._cell_h
        if x < _PAD or y < _PAD or col >= cols:
            return None
        if (x - _PAD) % self._cell_w >= self._size + 4 or (y - _PAD) % self._cell_h >= self._cell_h - 2:
            return None
        idx = row * cols + col
        return idx if 0 <= idx < len(self._rows) else None

    def _on_yscroll_set(self, lo: str, hi: str) -> None:
        self._scroll.set(lo, hi)
        self._schedule_redraw()

    def _schedule_redraw(self) -> None:
        if self._redraw_id is None:
            self._redraw_id = self.after(15, self._draw)

    # ─── 그리기 ────────────────────────────────────────────────

    def _draw(self) -> None:
        self._redraw_id = None
        c = self._canvas
        c.delete("cell")
        if not self._rows:
            return
        cols = self._cols()
        top, bottom = c.canvasy(0), c.canvasy(c.winfo_height())
        first = max(0, int((top - _PAD) // self._cell_h))
        last = min((len(self._rows) - 1) // cols, int((bottom - _PAD) // self._cell_h))
        request: list[tuple[object, Path]] = []
        self._visible_keys = set()
        for r in range(first, last + 1):
            for idx in range(r * cols, min(len(self._rows), (r + 1) * cols)):
                self._draw_cell(idx, request)
        if len(self._tk_images) > 600:   # 화면 밖 PhotoImage는 필요할 때 다시 만들면 되므로 한꺼번에 비움
            keep = self._visible_keys
            self._tk_images = {k: v for k, v in self._tk_images.items() if k in keep}
        self._loader.request(request)

    def _draw_cell(self, idx: int, request: list[tuple[object, Path]]) -> None:
        c, row = self._canvas, self._rows[idx]
        x, y = self._cell_xy(idx)
        size = self._size
        selected = idx in self._sel
        if selected:
            c.create_rectangle(x - 3, y - 3, x + size + 3, y + size + _LABEL_H, fill=_SEL_FILL, outline=_SEL_LINE, tags="cell")
        key = (row.path, row.stamp, size)
        self._visible_keys.add(key)
        img = self._loader.get(key)
        if img is MISSING:
            request.append((key, row.path))
            c.create_rectangle(x, y, x + size, y + size, fill="#f1f1f1", outline="#dcdcdc", tags="cell")
        elif img is None:
            c.create_rectangle(x, y, x + size, y + size, fill="#e4e4e4", outline="#cccccc", tags="cell")
            c.create_text(x + size // 2, y + size // 2, text=row.path.suffix.lstrip(".").upper(), fill="#666666", font=("TkDefaultFont", 11, "bold"), tags="cell")
        else:
            photo = self._tk_images.get(key)
            if photo is None:
                photo = ImageTk.PhotoImage(img)
                self._tk_images[key] = photo
            c.create_image(x + size // 2, y + size // 2, image=photo, tags="cell")
            c.create_rectangle(x, y, x + size, y + size, outline="#cccccc", tags="cell")
        name = row.path.name
        limit = max(6, size // 6)
        if len(name) > limit:
            name = name[: limit - 1] + "…"
        c.create_text(x + size // 2, y + size + 10, text=name, font=("TkDefaultFont", 8), fill="#1a1a1a", tags="cell")
        if row.is_new:
            c.create_oval(x + size - 12, y + 3, x + size - 3, y + 12, fill="#d00000", outline="white", tags="cell")

    def on_thumbnail_ready(self, key: object) -> None:
        if key in self._visible_keys:
            self._schedule_redraw()

    # ─── PhotoViewBase ─────────────────────────────────────────

    def set_rows(self, rows: list[PhotoRow]) -> None:
        keep = {self._rows[i].path for i in self._sel if i < len(self._rows)}
        same_folder = [r.path for r in rows] == [r.path for r in self._rows]
        self._rows = rows
        self._sel = {i for i, r in enumerate(rows) if r.path in keep}
        if not same_folder:
            self._canvas.yview_moveto(0)
        self._relayout()

    def selection(self) -> list[Path]:
        return [self._rows[i].path for i in sorted(self._sel) if i < len(self._rows)]

    def select_paths(self, paths: list[Path]) -> None:
        wanted = set(paths)
        self._sel = {i for i, r in enumerate(self._rows) if r.path in wanted}
        self._draw()

    def select_all(self) -> None:
        self._sel = set(range(len(self._rows)))
        self._after_selection_change()

    def _after_selection_change(self) -> None:
        self._draw()
        self._host.on_selection_changed()

    # ─── 마우스 ────────────────────────────────────────────────

    def _canvas_xy(self, event: tk.Event) -> tuple[int, int]:  # type: ignore[type-arg]
        return int(self._canvas.canvasx(event.x)), int(self._canvas.canvasy(event.y))

    def _on_press(self, event: tk.Event) -> None:  # type: ignore[type-arg]
        self._canvas.focus_set()
        x, y = self._canvas_xy(event)
        idx = self._index_at(x, y)
        ctrl, shift = bool(event.state & 0x4), bool(event.state & 0x1)
        self._dragging = False
        self._press_xy = (event.x_root, event.y_root)
        self._press_idx = idx
        self._press_ctrl = ctrl
        self._band_start = None
        if idx is None:
            # 빈 곳: 영역 선택 시작 (Ctrl이면 기존 선택에 더함)
            self._band_start = (x, y)
            self._band_base = set(self._sel) if ctrl else set()
            if not ctrl:
                self._sel = set()
                self._after_selection_change()
            return
        if shift:
            self._select_range(idx)
        elif ctrl:
            self._sel ^= {idx}
            self._anchor = self._cursor = idx
        elif idx not in self._sel:
            self._sel = {idx}
            self._anchor = self._cursor = idx
        # 선택된 칸을 수정키 없이 누른 경우는 놓을 때까지 선택을 유지함 (여러 장을 끌 수 있게)
        self._after_selection_change()

    def _on_motion(self, event: tk.Event) -> None:  # type: ignore[type-arg]
        x, y = self._canvas_xy(event)
        if self._band_start is not None:
            self._update_band(x, y)
            return
        if self._press_idx is None:
            return
        if not self._dragging:
            if abs(event.x_root - self._press_xy[0]) < _DRAG_THRESHOLD and abs(event.y_root - self._press_xy[1]) < _DRAG_THRESHOLD:
                return
            self._dragging = True
            self._host.drag_start(self.selection(), self._canvas)
        self._host.drag_move(event.x_root, event.y_root)

    def _on_release(self, event: tk.Event) -> None:  # type: ignore[type-arg]
        if self._band_start is not None:
            self._canvas.delete("band")
            self._band_start = None
            return
        if self._dragging:
            self._dragging = False
            self._press_idx = None
            self._host.drag_finish(event.x_root, event.y_root)
            return
        idx = self._press_idx
        self._press_idx = None
        if idx is not None and not self._press_ctrl and not (event.state & 0x1) and idx in self._sel and len(self._sel) > 1:
            self._sel = {idx}    # 끌지 않고 놓았다면 클릭한 한 장만 선택
            self._anchor = self._cursor = idx
            self._after_selection_change()

    def _update_band(self, x: int, y: int) -> None:
        assert self._band_start is not None
        x0, y0 = self._band_start
        c = self._canvas
        c.delete("band")
        c.create_rectangle(x0, y0, x, y, outline=_SEL_LINE, fill="", dash=(3, 2), tags="band")
        lx, hx, ly, hy = min(x0, x), max(x0, x), min(y0, y), max(y0, y)
        hit = set()
        for idx in range(len(self._rows)):
            cx, cy = self._cell_xy(idx)
            if cx < hx and cx + self._size > lx and cy < hy and cy + self._size + _LABEL_H > ly:
                hit.add(idx)
        new_sel = self._band_base | hit
        if new_sel != self._sel:
            self._sel = new_sel
            self._after_selection_change()

    def _on_double(self, event: tk.Event) -> None:  # type: ignore[type-arg]
        x, y = self._canvas_xy(event)
        idx = self._index_at(x, y)
        if idx is not None:
            self._host.open_file(self._rows[idx].path)

    def _on_right_click(self, event: tk.Event) -> None:  # type: ignore[type-arg]
        self._canvas.focus_set()
        x, y = self._canvas_xy(event)
        idx = self._index_at(x, y)
        if idx is not None and idx not in self._sel:
            self._sel = {idx}
            self._anchor = self._cursor = idx
            self._after_selection_change()
        self._host.show_context_menu(event.x_root, event.y_root)

    # ─── 키보드 ────────────────────────────────────────────────

    def _select_range(self, idx: int) -> None:
        lo, hi = sorted((self._anchor, idx))
        self._sel = set(range(lo, hi + 1))
        self._cursor = idx

    def _on_arrow(self, key: str, extend: bool) -> str:
        if not self._rows:
            return "break"
        cols = self._cols()
        step = {"Left": -1, "Right": 1, "Up": -cols, "Down": cols}[key]
        self._jump(max(0, min(len(self._rows) - 1, self._cursor + step)), extend)
        return "break"

    def _jump(self, idx: int, extend: bool) -> str:
        if not self._rows:
            return "break"
        idx = max(0, min(len(self._rows) - 1, idx))
        if extend:
            self._select_range(idx)
        else:
            self._sel = {idx}
            self._anchor = self._cursor = idx
        self._scroll_to(idx)
        self._after_selection_change()
        return "break"

    def _scroll_to(self, idx: int) -> None:
        c = self._canvas
        _, y = self._cell_xy(idx)
        top, bottom = c.canvasy(0), c.canvasy(c.winfo_height())
        total = max(1.0, float(c.cget("scrollregion").split()[3]))
        if y < top:
            c.yview_moveto(max(0.0, (y - _PAD) / total))
        elif y + self._cell_h > bottom:
            c.yview_moveto(max(0.0, (y + self._cell_h + _PAD - c.winfo_height()) / total))

    def _open_cursor(self) -> str:
        paths = self.selection()
        if len(paths) == 1:
            self._host.open_file(paths[0])
        return "break"
