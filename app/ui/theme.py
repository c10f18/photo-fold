import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

MDL2 = "Segoe MDL2 Assets"

# 화면 전체에서 같이 쓰는 간격 (같은 묶음 안의 컨트롤 사이 / 묶음 사이 / 화면 가장자리)
GAP = 4
GAP_GROUP = 12
MARGIN = 16

# 테마가 그리는 버튼 면은 자리보다 위아래 1px씩 작아서, 입력칸·콤보와 눈에 보이는 높이를 맞추려고 버튼 자리를 2px 크게 잡음
BUTTON_EXTRA = 2
BUTTON_STYLES = ("TButton", "Small.TButton", "Icon.TButton", "Icon.Toolbutton")

_state: dict[str, int] = {}


def has_mdl2(root: tk.Misc) -> bool:
    return MDL2 in tkfont.families(root)


def control_height() -> int:
    # 버튼·입력칸·콤보박스가 모두 맞춰진 높이 (apply_theme 이후에 유효)
    return _state.get("height", 0)


def _measure(frame: ttk.Frame, cls: type, **kw: object) -> int:
    widget = cls(frame, **kw)
    widget.pack()
    frame.update_idletasks()
    height = widget.winfo_reqheight()
    widget.destroy()
    return height


def apply_theme(root: tk.Misc) -> None:
    # 컨트롤 종류마다 제각각이던 기본 높이를 하나로 맞춤: 가장 큰 높이를 기준으로 나머지 스타일의 세로 패딩을 늘림
    style = ttk.Style(root)
    icon_font = (MDL2 if has_mdl2(root) else "TkDefaultFont", 10)
    style.configure("Icon.TButton", font=icon_font)
    style.configure("Icon.Toolbutton", font=icon_font)
    pads = {"TButton": 8, "Small.TButton": 8, "Icon.TButton": 5, "Icon.Toolbutton": 5, "TEntry": 4, "TCombobox": 4}
    # 아이콘 버튼은 그림 이미지가 들어가므로 아이콘 글꼴 줄 높이만큼의 이미지로 높이를 잼
    probe = tk.PhotoImage(master=root, width=1, height=tkfont.Font(root=root, font=icon_font).metrics("linespace"))
    kinds: dict[str, tuple[type, dict[str, object]]] = {
        "TButton": (ttk.Button, {"text": "가"}),
        "Small.TButton": (ttk.Button, {"text": "가", "style": "Small.TButton"}),
        "Icon.TButton": (ttk.Button, {"image": probe, "style": "Icon.TButton"}),
        "Icon.Toolbutton": (ttk.Radiobutton, {"text": "A", "style": "Icon.Toolbutton"}),
        "TEntry": (ttk.Entry, {}),
        "TCombobox": (ttk.Combobox, {}),
    }
    for name, x in pads.items():
        style.configure(name, padding=(x, 0, x, 0))
    frame = ttk.Frame(root)
    frame.pack()
    target = max(_measure(frame, cls, **kw) for cls, kw in kinds.values())
    for name, (cls, kw) in kinds.items():
        diff = target + (BUTTON_EXTRA if name in BUTTON_STYLES else 0) - _measure(frame, cls, **kw)
        style.configure(name, padding=(pads[name], diff // 2, pads[name], diff - diff // 2))
    frame.destroy()
    _state["height"] = target
