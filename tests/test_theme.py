import tkinter as tk
from tkinter import ttk
import pytest
from app.ui.theme import BUTTON_EXTRA, apply_theme, control_height


@pytest.fixture
def root():
    try:
        r = tk.Tk()
    except tk.TclError:
        pytest.skip("화면을 쓸 수 없음")
    yield r
    r.destroy()


def test_buttons_entries_and_combos_share_one_height(root: tk.Tk) -> None:
    apply_theme(root)
    frame = ttk.Frame(root)
    frame.pack()
    widgets = [ttk.Button(frame, text="가"), ttk.Button(frame, text="가", style="Small.TButton"), ttk.Entry(frame), ttk.Combobox(frame), ttk.Button(frame, text="A", style="Icon.TButton")]
    for w in widgets:
        w.pack()
    root.update_idletasks()
    assert {w.winfo_reqheight() for w in widgets[2:4]} == {control_height()}
    # 버튼은 그려지는 면이 작아서 입력칸·콤보보다 자리를 조금 더 잡음 (눈에 보이는 높이가 같아짐)
    assert {w.winfo_reqheight() for w in (widgets[0], widgets[1], widgets[4])} == {control_height() + BUTTON_EXTRA}
