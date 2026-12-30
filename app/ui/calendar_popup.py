import calendar
import datetime
import tkinter as tk
from tkinter import font as tkfont
from typing import Callable
from app.i18n import t

_current: list["CalendarPopup"] = []
_CELL = 32
_PAD = 6
_FG = "#262c33"
_BAND = "#eef0f3"
_MUTED = "#8a919a"
_PW = _CELL * 7 // 4   # 월/연도 선택 칸 크기
_PH = _CELL * 3 // 2


class CalendarPopup(tk.Toplevel):
    # 기간 선택 달력 팝업: 첫 클릭이 시작일, 두 번째 클릭이 종료일(같은 날을 다시 누르면 하루). 일요일 시작.
    # 시작일을 누른 뒤에는 마우스를 올린 날까지 범위를 미리 보여 줌. Esc나 바깥 클릭(포커스 이동)으로 닫힘
    def __init__(self, anchor: tk.Misc, x_root: int, y_root: int, start: datetime.date, end: datetime.date, on_pick: Callable[[datetime.date, datetime.date], None], on_month: Callable[[datetime.date], None] | None) -> None:
        super().__init__(anchor)
        self.wm_overrideredirect(True)
        self._on_pick = on_pick
        self._on_month = on_month
        self._start = start
        self._end = end
        self._anchor_day: datetime.date | None = None   # 시작일만 고른 상태
        self._hover: datetime.date | None = None
        self._shown = start.replace(day=1)
        self._body = tk.Frame(self, background="white", highlightbackground="#c9ced4", highlightthickness=1)
        self._body.pack()
        self._head = tk.Frame(self._body, background="white")
        self._head.pack(fill="x", padx=_PAD, pady=(4, 0))
        self._mode = "day"   # day / month(월 고르기) / year(연도 고르기)
        self._year_lbl = self._title_label("year")
        self._month_lbl = self._title_label("month")
        if on_month is not None:
            self._round_button(self._head, t("editor_add_month"), self._make_month).pack(side="left", padx=(10, 0))
        for text, step in (("›", 1), ("‹", -1)):
            tk.Button(self._head, text=text, relief="flat", background="white", font=("TkDefaultFont", 15), padx=4, pady=0, cursor="hand2", command=lambda s=step: self._shift(s)).pack(side="right")
        self._canvas = tk.Canvas(self._body, width=_CELL * 7 + _PAD * 2, height=_CELL * 7 + 2, background="white", highlightthickness=0)
        self._canvas.pack()
        self._canvas.bind("<Button-1>", self._on_click)
        self._canvas.bind("<Motion>", self._on_motion)
        self._draw()
        self.geometry(f"+{x_root}+{y_root}")
        self.bind("<Escape>", lambda e: self.destroy())
        self.bind("<FocusOut>", lambda e: self.after(60, self._check_focus))
        self.after(10, self.focus_force)

    def _title_label(self, mode: str) -> tk.Label:
        # 연도/월 글자를 누르면 각각 연도 선택, 월 선택 화면으로 바뀜
        lbl = tk.Label(self._head, background="white", foreground=_FG, font=("TkDefaultFont", 11, "bold"), cursor="hand2")
        lbl.pack(side="left", padx=(0, 4))
        lbl.bind("<Button-1>", lambda e: self._set_mode("day" if self._mode == mode else mode))
        lbl.bind("<Enter>", lambda e: lbl.config(foreground="#0b6bcb"))
        lbl.bind("<Leave>", lambda e: lbl.config(foreground=_FG))
        return lbl

    @staticmethod
    def _round_button(parent: tk.Misc, text: str, command: Callable[[], None]) -> tk.Canvas:
        # 둥근 알약 모양 버튼 (tk.Button은 모서리를 둥글게 못 함)
        font = tkfont.Font(font=("TkDefaultFont", 9))
        w, h = font.measure(text) + 22, font.metrics("linespace") + 10
        cv = tk.Canvas(parent, width=w, height=h, background="white", highlightthickness=0, cursor="hand2")
        r = h // 2
        pts = [r, 0, w - r, 0, w, 0, w, r, w, h - r, w, h, w - r, h, r, h, 0, h, 0, h - r, 0, r, 0, 0]
        shape = cv.create_polygon(pts, smooth=True, fill=_BAND, outline="#d5d9de")
        cv.create_text(w // 2, h // 2, text=text, fill=_FG, font=font)
        cv.bind("<Enter>", lambda e: cv.itemconfig(shape, fill="#dfe4ea"))
        cv.bind("<Leave>", lambda e: cv.itemconfig(shape, fill=_BAND))
        cv.bind("<Button-1>", lambda e: command())
        return cv

    def _set_mode(self, mode: str) -> None:
        self._mode = mode
        self._hover = None
        self._draw()

    def _check_focus(self) -> None:
        if self.winfo_exists() and self.focus_displayof() is None:
            self.destroy()

    def _shift(self, step: int) -> None:
        # 화살표: 날짜 화면은 한 달, 월 선택은 한 해, 연도 선택은 12년씩 이동
        months = step * {"day": 1, "month": 12, "year": 144}[self._mode]
        total = self._shown.year * 12 + self._shown.month - 1 + months
        self._shown = datetime.date(total // 12, total % 12 + 1, 1)
        self._draw()

    def _cells(self) -> list[tuple[datetime.date, int, int]]:
        weeks = calendar.Calendar(firstweekday=6).monthdayscalendar(self._shown.year, self._shown.month)
        return [(datetime.date(self._shown.year, self._shown.month, day), r, c) for r, week in enumerate(weeks) for c, day in enumerate(week) if day]

    def _range(self) -> tuple[datetime.date, datetime.date]:
        if self._anchor_day is None:
            return self._start, self._end
        other = self._hover or self._anchor_day
        return min(self._anchor_day, other), max(self._anchor_day, other)

    def _draw(self) -> None:
        cv = self._canvas
        cv.delete("all")
        self._year_lbl.config(text=t("cal_year").format(year=self._shown.year))
        self._month_lbl.config(text=t("cal_month").format(month=self._shown.month))
        if self._mode != "day":
            self._draw_picker()
            return
        for i, name in enumerate(t("cal_weekdays").split(",")):
            cv.create_text(_PAD + i * _CELL + _CELL // 2, _CELL // 2, text=name, fill=_MUTED)
        cv.config(height=(max(r for _, r, _ in self._cells()) + 2) * _CELL + 2)   # 주 수에 맞춰 아래 여백을 줄임
        lo, hi = self._range()
        today = datetime.date.today()
        r_ = _CELL // 2 - 2
        for d, r, c in self._cells():
            cx, cy = _PAD + c * _CELL + _CELL // 2, (r + 1) * _CELL + _CELL // 2
            if lo != hi and lo <= d <= hi:
                left = cx if d == lo else cx - _CELL // 2
                right = cx if d == hi else cx + _CELL // 2
                cv.create_rectangle(left, cy - r_, right, cy + r_, fill=_BAND, outline=_BAND)
            if d in (lo, hi):
                cv.create_oval(cx - r_, cy - r_, cx + r_, cy + r_, fill=_FG, outline=_FG)
                color = "white"
            else:
                if d == today:
                    cv.create_oval(cx - r_, cy - r_, cx + r_, cy + r_, fill="#f1f3f5", outline="#f1f3f5")
                color = "#c0392b" if c == 0 else _FG
            cv.create_text(cx, cy, text=str(d.day), fill=color, font=("TkDefaultFont", 9))

    def _picker_items(self) -> list[tuple[int, str]]:
        if self._mode == "month":
            return list(enumerate(t("cal_months").split(","), start=1))
        base = self._shown.year - 4
        return [(y, str(y)) for y in range(base, base + 12)]

    def _draw_picker(self) -> None:
        cv = self._canvas
        cv.config(height=_PH * 3 + 2)
        current = self._shown.month if self._mode == "month" else self._shown.year
        for i, (value, text) in enumerate(self._picker_items()):
            cx, cy = _PAD + (i % 4) * _PW + _PW // 2, (i // 4) * _PH + _PH // 2
            if value == current:
                cv.create_oval(cx - 22, cy - 16, cx + 22, cy + 16, fill=_FG, outline=_FG)
            cv.create_text(cx, cy, text=text, fill="white" if value == current else _FG, font=("TkDefaultFont", 10))

    def _day_at(self, x: int, y: int) -> datetime.date | None:
        c, r = (x - _PAD) // _CELL, y // _CELL - 1
        return next((d for d, rr, cc in self._cells() if (rr, cc) == (r, c)), None) if 0 <= c < 7 and r >= 0 else None

    def _on_motion(self, event: tk.Event) -> None:  # type: ignore[type-arg]
        if self._anchor_day is None or self._mode != "day":
            return
        day = self._day_at(event.x, event.y)
        if day is not None and day != self._hover:
            self._hover = day
            self._draw()

    def _on_click(self, event: tk.Event) -> None:  # type: ignore[type-arg]
        if self._mode != "day":
            col, row = (event.x - _PAD) // _PW, event.y // _PH
            index = row * 4 + col
            if 0 <= col < 4 and 0 <= row < 3:
                value = self._picker_items()[index][0]
                self._shown = self._shown.replace(month=value) if self._mode == "month" else self._shown.replace(year=value)
                self._set_mode("day")
            return
        day = self._day_at(event.x, event.y)
        if day is None:
            return
        if self._anchor_day is None:
            self._anchor_day = day
            self._hover = day
            self._draw()
            return
        a, b = sorted((self._anchor_day, day))
        self.destroy()
        self._on_pick(a, b)

    def _make_month(self) -> None:
        # 지금 보고 있는 달의 월 폴더를 만듦
        assert self._on_month is not None
        month = self._shown
        self.destroy()
        self._on_month(month)


def open_calendar(anchor: tk.Misc, x_root: int, y_root: int, start: datetime.date, end: datetime.date, on_pick: Callable[[datetime.date, datetime.date], None], on_month: Callable[[datetime.date], None] | None = None) -> None:
    # 한 번에 하나만 띄움
    for popup in _current:
        if popup.winfo_exists():
            popup.destroy()
    _current.clear()
    _current.append(CalendarPopup(anchor, x_root, y_root, start, end, on_pick, on_month))
