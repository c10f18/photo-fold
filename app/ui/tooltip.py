import tkinter as tk


class Tooltip:
    # 마우스 오버 툴팁 (아이콘 버튼 설명용)
    def __init__(self, widget: tk.Widget, text: str) -> None:
        self._widget = widget
        self._text = text
        self._tip: tk.Toplevel | None = None
        widget.bind("<Enter>", self._show, add="+")
        widget.bind("<Leave>", self._hide, add="+")
        widget.bind("<ButtonPress>", self._hide, add="+")

    def _show(self, event: tk.Event) -> None:  # type: ignore[type-arg]
        if self._tip is not None:
            return
        self._tip = tk.Toplevel(self._widget)
        self._tip.wm_overrideredirect(True)
        self._tip.wm_geometry(f"+{self._widget.winfo_rootx() + 12}+{self._widget.winfo_rooty() + self._widget.winfo_height() + 4}")
        tk.Label(self._tip, text=self._text, background="#ffffe0", relief="solid", borderwidth=1).pack()

    def _hide(self, event: tk.Event) -> None:  # type: ignore[type-arg]
        if self._tip is not None:
            self._tip.destroy()
            self._tip = None


class HoverTip:
    # 표(Treeview) 셀처럼 위젯 안의 위치에 따라 문구가 바뀌는 툴팁
    def __init__(self, master: tk.Misc) -> None:
        self._master = master
        self._tip: tk.Toplevel | None = None
        self._label: tk.Label | None = None

    def show(self, text: str, x_root: int, y_root: int, background: str = "#ffffe0", foreground: str = "black") -> None:
        if self._tip is None or self._label is None:
            self._tip = tk.Toplevel(self._master)
            self._tip.wm_overrideredirect(True)
            self._label = tk.Label(self._tip, relief="solid", borderwidth=1, wraplength=320, justify="left")
            self._label.pack()
        self._label.config(text=text, background=background, foreground=foreground)
        self._tip.wm_geometry(f"+{x_root + 12}+{y_root + 16}")

    def hide(self) -> None:
        if self._tip is not None:
            self._tip.destroy()
            self._tip = None
            self._label = None
