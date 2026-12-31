import tkinter as tk
from tkinter import ttk
from typing import Callable
from app.i18n import t
from app.ui.icons import glyph
from app.ui.tooltip import Tooltip

_HOVER_BG = "#cce4f7"


def _background(parent: tk.Misc) -> str:
    try:
        return parent.cget("background")
    except tk.TclError:
        return ttk.Style(parent).lookup("TFrame", "background") or "SystemButtonFace"


def language_button(parent: tk.Misc, current: str, on_select: Callable[[str], None]) -> tk.Button:
    # 테두리 없는 검은 지구본 아이콘 버튼. 누르면 한국어/English 목록이 버튼 왼쪽 아래로 열림 (오른쪽 끝에 있어도 창 밖으로 나가지 않음)
    bg = _background(parent)
    btn = tk.Button(parent, text=glyph(parent, "globe"), font=("Segoe MDL2 Assets", 13), relief="flat", borderwidth=0, highlightthickness=0, background=bg, foreground="black", activebackground=bg, activeforeground="black", cursor="hand2", padx=6, pady=2)
    state: dict[str, tk.Toplevel | None] = {"popup": None}

    def close(_event: tk.Event | None = None) -> None:  # type: ignore[type-arg]
        popup = state["popup"]
        if popup is not None:
            state["popup"] = None
            btn.winfo_toplevel().unbind_all("<Button-1>")
            popup.destroy()

    def choose(lang: str) -> None:
        close()
        on_select(lang)

    def on_outside_click(event: tk.Event) -> None:  # type: ignore[type-arg]
        popup = state["popup"]
        if popup is not None and not str(event.widget).startswith(str(popup)):
            close()

    def open_popup() -> None:
        if state["popup"] is not None:
            close()
            return
        popup = tk.Toplevel(btn)
        popup.wm_overrideredirect(True)
        box = tk.Frame(popup, background="white", highlightthickness=1, highlightbackground="#7a7a7a")
        box.pack()
        for lang, key in (("ko", "lang_ko"), ("en", "lang_en")):
            label = tk.Label(box, text=t(key), background="white", anchor="w", padx=16, pady=3, font=("TkDefaultFont", 10, "bold" if lang == current else "normal"))
            label.pack(fill="x")
            label.bind("<Enter>", lambda e, w=label: w.config(background=_HOVER_BG))
            label.bind("<Leave>", lambda e, w=label: w.config(background="white"))
            label.bind("<Button-1>", lambda e, l=lang: choose(l))
        popup.update_idletasks()
        x = btn.winfo_rootx() + btn.winfo_width() - popup.winfo_reqwidth()
        popup.wm_geometry(f"+{x}+{btn.winfo_rooty() + btn.winfo_height()}")
        popup.bind("<Escape>", close)
        state["popup"] = popup
        btn.winfo_toplevel().bind_all("<Button-1>", on_outside_click, add="+")

    btn.configure(command=lambda: btn.after_idle(open_popup))
    btn.bind("<Destroy>", close, add="+")
    Tooltip(btn, t("start_language"))
    return btn
