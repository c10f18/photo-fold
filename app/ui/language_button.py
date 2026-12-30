import tkinter as tk
from tkinter import ttk
from typing import Callable
from app.i18n import t
from app.ui.icons import glyph
from app.ui.tooltip import Tooltip


def _background(parent: tk.Misc) -> str:
    try:
        return parent.cget("background")
    except tk.TclError:
        return ttk.Style(parent).lookup("TFrame", "background") or "SystemButtonFace"


def language_button(parent: tk.Misc, current: str, on_select: Callable[[str], None]) -> tk.Menubutton:
    # 테두리 없는 검은 지구본 아이콘 버튼. 누르면 한국어/English 메뉴가 열림
    bg = _background(parent)
    btn = tk.Menubutton(parent, text=glyph(parent, "globe"), font=("Segoe MDL2 Assets", 13), relief="flat", borderwidth=0, highlightthickness=0, background=bg, foreground="black", activebackground=bg, activeforeground="black", cursor="hand2", padx=6, pady=2, indicatoron=False)
    menu = tk.Menu(btn, tearoff=False)
    choice = tk.StringVar(value=current)
    for lang, key in (("ko", "lang_ko"), ("en", "lang_en")):
        menu.add_radiobutton(label=t(key), value=lang, variable=choice, command=lambda l=lang: on_select(l))
    btn.configure(menu=menu)
    Tooltip(btn, t("start_language"))
    return btn
