import base64
import io
import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk
from typing import Callable
from PIL import Image, ImageDraw
from app.ui.tooltip import Tooltip

_MDL2 = "Segoe MDL2 Assets"
# 이름 → (MDL2 글리프, 글리프 폰트가 없을 때 쓸 대체 문자)
_GLYPHS = {
    "undo": ("\uE7A7", "↩"),
    "redo": ("\uE7A6", "↪"),
    "add": ("\uE710", "＋"),
    "globe": ("\uE774", "🌐"),
    "edit": ("\uE70F", "✎"),
    "clone": ("\uE8C8", "⧉"),
    "delete": ("\uE74D", "✕"),
    "calendar": ("\uE787", "▦"),
    "details": ("\uE8FD", "☰"),
    "small": ("\uE80A", "▦"),
    "large": ("\uE8A9", "▣"),
}
_state: dict[str, bool] = {}


def _has_mdl2(root: tk.Misc) -> bool:
    if "ok" not in _state:
        _state["ok"] = _MDL2 in tkfont.families(root)
        style = ttk.Style(root)
        family = _MDL2 if _state["ok"] else "TkDefaultFont"
        style.configure("Icon.TButton", font=(family, 10), padding=(5, 3))
        style.configure("Icon.Toolbutton", font=(family, 10), padding=(5, 3))
        style.configure("Small.TButton", padding=(5, 3))
    return _state["ok"]


def glyph(root: tk.Misc, name: str) -> str:
    return _GLYPHS[name][0 if _has_mdl2(root) else 1]


_INK = (27, 27, 27, 255)
_INK_OFF = (170, 170, 170, 255)
_K = 8   # 부드럽게 보이도록 8배로 그려 줄임


def _paint_folder_plus(d: ImageDraw.ImageDraw, u: float, lw: int, ink: tuple[int, int, int, int]) -> None:
    # u: 논리 1칸의 픽셀 수 (화면 배율 반영). 18x16 칸 안에 그림
    d.line([(1 * u, 4 * u), (1 * u, 14 * u), (12 * u, 14 * u)], fill=ink, width=lw, joint="curve")
    d.line([(1 * u, 4 * u), (1 * u, 2 * u), (5 * u, 2 * u), (6.5 * u, 4 * u), (13 * u, 4 * u), (13 * u, 8 * u)], fill=ink, width=lw, joint="curve")
    d.line([(14.5 * u, 9.5 * u), (14.5 * u, 15.5 * u)], fill=ink, width=lw)
    d.line([(11.5 * u, 12.5 * u), (17.5 * u, 12.5 * u)], fill=ink, width=lw)


def _paint_undo(d: ImageDraw.ImageDraw, u: float, lw: int, ink: tuple[int, int, int, int], mirror: bool = False) -> None:
    # U자로 꺾여 돌아오는 화살표 (되돌리기: 왼쪽을 향함, 다시 실행은 좌우 반전)
    def x(v: float) -> float:
        return (18 - v if mirror else v) * u

    top, bottom, r = 5.5, 12.5, 3.5
    cx = 11.5
    d.line([(x(3.5), top * u), (x(cx), top * u)], fill=ink, width=lw)
    d.line([(x(3.5), bottom * u), (x(cx), bottom * u)], fill=ink, width=lw)
    box = [(cx - r) * u, top * u, (cx + r) * u, bottom * u]
    if mirror:
        box = [x(cx + r), top * u, x(cx - r), bottom * u]
        d.arc(box, start=90, end=270, fill=ink, width=lw)
    else:
        d.arc(box, start=270, end=90, fill=ink, width=lw)
    d.line([(x(6.3), (top - 3) * u), (x(3.3), top * u), (x(6.3), (top + 3) * u)], fill=ink, width=lw, joint="curve")


_PAINTERS = {
    "folder_plus": _paint_folder_plus,
    "undo": _paint_undo,
    "redo": lambda d, u, lw, ink: _paint_undo(d, u, lw, ink, mirror=True),
}


def _icon_images(root: tk.Misc, name: str) -> tuple[tk.PhotoImage, tk.PhotoImage]:
    # 글꼴에 없는 모양은 직접 그림. 화면 배율에 맞춰 크기와 선 굵기를 키우고, 비활성용 회색 이미지도 함께 만듦
    scale = max(1.0, float(root.tk.call("tk", "scaling")) / 1.3333)
    w, h = round(18 * scale), round(16 * scale)
    images = []
    for ink in (_INK, _INK_OFF):
        im = Image.new("RGBA", (w * _K, h * _K), (0, 0, 0, 0))
        _PAINTERS[name](ImageDraw.Draw(im), _K * scale, max(1, round(1.0 * _K * scale)), ink)
        buf = io.BytesIO()
        im.resize((w, h), Image.LANCZOS).save(buf, "PNG")
        images.append(tk.PhotoImage(master=root, data=base64.b64encode(buf.getvalue())))
    return images[0], images[1]


def icon_button(parent: tk.Misc, name: str, tip: str, command: Callable[[], None]) -> ttk.Button:
    if name in _PAINTERS:
        _has_mdl2(parent)
        normal, off = _icon_images(parent, name)
        img_btn = ttk.Button(parent, image=(normal, "disabled", off), style="Icon.TButton", width=3, command=command)
        img_btn.images = (normal, off)  # type: ignore[attr-defined]   # PhotoImage가 지워지지 않게 붙들어 둠
        Tooltip(img_btn, tip)
        return img_btn
    btn = ttk.Button(parent, text=glyph(parent, name), style="Icon.TButton", width=3, command=command)
    Tooltip(btn, tip)
    return btn


def icon_radio(parent: tk.Misc, name: str, tip: str, variable: tk.StringVar, value: str, command: Callable[[], None]) -> ttk.Radiobutton:
    btn = ttk.Radiobutton(parent, text=glyph(parent, name), style="Icon.Toolbutton", width=3, variable=variable, value=value, command=command)
    Tooltip(btn, tip)
    return btn


def text_button(parent: tk.Misc, text: str, command: Callable[[], None]) -> ttk.Button:
    _has_mdl2(parent)
    return ttk.Button(parent, text=text, style="Small.TButton", command=command)
