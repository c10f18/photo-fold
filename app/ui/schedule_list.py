import datetime
import tkinter as tk
from dataclasses import replace
from tkinter import ttk
from typing import Callable
from app.core.date_utils import parse_flexible_date
from app.core.plan import FolderKind, Schedule
from app.core.schedule_text import parse_schedule_text, schedules_to_text
from app.i18n import t
from app.ui.calendar_popup import open_calendar
from app.ui.tooltip import HoverTip

_WARN_BG = "#fff4c2"   # 겹침 경고는 오류처럼 보이지 않게 노란 계열 사용
_NEW_ROW = "__new__"
_COLS = ("warn", "start", "end", "cal", "name")
_EDIT_COLS = ("start", "end", "name")
_FORBIDDEN = set('\\/:*?"<>|')


class ScheduleList(ttk.Frame):
    # 일정 목록 뷰: 스프레드시트처럼 셀을 클릭하면 바로 편집됨. 모델 변경은 콜백으로만 요청함
    def __init__(
        self,
        parent: tk.Misc,
        on_select: Callable[[list[str]], None],
        on_add: Callable[[], None],
        on_update: Callable[[Schedule], None],
        on_delete: Callable[[list[str]], None],
        on_paste: Callable[[list[Schedule], int], None],
    ) -> None:
        super().__init__(parent)
        self._on_select = on_select
        self._on_add = on_add
        self._on_update = on_update
        self._on_delete = on_delete
        self._on_paste = on_paste
        self._by_id: dict[str, Schedule] = {}
        self._warn_tips: dict[str, str] = {}
        self._tip = HoverTip(self)
        self._editor: ttk.Entry | None = None
        self._edit_iid = ""
        self._edit_col = ""
        self._active_col = "name"
        self._press_plain = False
        self.on_month: Callable[[datetime.date], None] | None = None   # 달력 팝업의 `월 폴더 만들기`를 화면이 연결함
        self.columnconfigure(0, weight=1)

        head = tk.Frame(self)
        head.grid(row=0, column=0, columnspan=2, sticky="ew")
        self._title = tk.Label(head, text=t("editor_schedules"), anchor="w", font=("TkDefaultFont", 9, "bold"))
        self._title.pack(side="left", padx=4)
        self.toolbar = tk.Frame(head)   # 추가/복제/삭제 버튼은 화면(EditorScreen)이 채움
        self.toolbar.pack(side="right")
        self._banner = tk.Label(self, foreground="#92400e", background=_WARN_BG, anchor="w")
        self._tree = ttk.Treeview(self, columns=_COLS, show="headings", selectmode="extended", height=6)
        self._headings = {"warn": "", "start": t("editor_col_start"), "end": t("editor_col_end"), "cal": "", "name": t("editor_col_name")}
        for col, width, anchor in (("warn", 26, "center"), ("start", 90, "center"), ("end", 90, "center"), ("cal", 28, "center"), ("name", 200, "w")):
            self._tree.column(col, width=width, anchor=anchor, stretch=(col == "name"))
        self._update_headings()
        self._tree.tag_configure("warn", background=_WARN_BG)
        self._tree.tag_configure("month", foreground="#555555")
        self._tree.tag_configure("newrow", foreground="#888888")
        scroll = ttk.Scrollbar(self, orient="vertical", command=self._tree.yview)
        self._tree.configure(yscrollcommand=scroll.set)
        self._tree.grid(row=2, column=0, sticky="nsew")
        scroll.grid(row=2, column=1, sticky="ns")
        self.rowconfigure(2, weight=1)

        tree = self._tree
        tree.bind("<<TreeviewSelect>>", self._on_tree_select)
        tree.bind("<Button-1>", self._on_press, add="+")
        tree.bind("<ButtonRelease-1>", self._on_release)
        tree.bind("<Double-1>", self._on_double)
        tree.bind("<Delete>", lambda e: self._delete_selected())
        tree.bind("<Motion>", self._on_motion)
        tree.bind("<Leave>", lambda e: self._hide_tip())
        tree.bind("<Control-c>", lambda e: self._copy())
        tree.bind("<Control-v>", lambda e: self._paste())
        tree.bind("<Control-a>", lambda e: self._select_all())
        tree.bind("<F2>", lambda e: self._begin_edit_selected())
        tree.bind("<Return>", lambda e: self._begin_edit_selected())
        tree.bind("<Left>", lambda e: self._move_active_col(-1))
        tree.bind("<Right>", lambda e: self._move_active_col(1))
        tree.bind("<Key>", self._on_key)

    # ─── 표시 ─────────────────────────────────────────────────

    def refresh(self, schedules: tuple[Schedule, ...], warnings: dict[str, list[str]], show_banner: bool, selected_ids: list[str]) -> None:
        self._end_edit(commit=False)
        self._by_id = {s.id: s for s in schedules}
        self._tree.delete(*self._tree.get_children())
        self._warn_tips.clear()
        cal = "📅"   # 달력 열: 누르면 기간 선택 팝업
        for s in sorted(schedules, key=lambda x: (x.start or x.month, x.kind != FolderKind.MONTH)):   # 날짜순 (같은 날이면 월 폴더가 먼저)
            if s.kind == FolderKind.EVENT:
                values = ("", s.start.isoformat(), s.end.isoformat(), cal, s.name)
                tags: tuple[str, ...] = ()
            else:
                values = ("", s.month.strftime("%Y-%m"), t("editor_month_row"), "", s.name)
                tags = ("month",)
            if s.id in warnings:
                values = ("⚠",) + values[1:]
                tags += ("warn",)
                names = ", ".join(self._by_id[o].name or self._by_id[o].start.isoformat() for o in warnings[s.id] if o in self._by_id)
                self._warn_tips[s.id] = t("editor_overlap_tip").format(names=names)
            self._tree.insert("", "end", iid=s.id, values=values, tags=tags)
        keep = [i for i in selected_ids if self._tree.exists(i)]
        if keep:
            self._tree.selection_set(keep)
        if show_banner:
            self._banner.config(text=t("editor_no_events_banner"))
            self._banner.grid(row=1, column=0, columnspan=2, sticky="ew")
        else:
            self._banner.grid_remove()

    def _update_headings(self) -> None:
        for col in _COLS:
            text = self._headings[col]
            if col == self._active_col and col in _EDIT_COLS:
                text = "▸ " + text
            self._tree.heading(col, text=text)

    def select(self, schedule_id: str) -> None:
        # 폴더 트리 쪽 선택을 따라가기. 일정이 아니면 선택을 해제함
        if self._tree.exists(schedule_id) and schedule_id != _NEW_ROW:
            if self.selected_ids() != [schedule_id]:
                self._tree.selection_set(schedule_id)
            self._tree.see(schedule_id)
        elif self._tree.selection():
            self._tree.selection_remove(*self._tree.selection())

    def selected_ids(self) -> list[str]:
        return [i for i in self._tree.selection() if i != _NEW_ROW]

    def begin_edit(self, iid: str, col: str) -> None:
        self._active_col = col
        self._update_headings()
        self._begin_edit(iid, col)

    def focus_tree(self) -> None:
        self._tree.focus_set()

    def _on_tree_select(self, event: tk.Event) -> None:  # type: ignore[type-arg]
        if _NEW_ROW in self._tree.selection():
            self._tree.selection_remove(_NEW_ROW)
        ids = self.selected_ids()
        if ids:
            self._on_select(ids)

    def _select_all(self) -> str:
        self._tree.selection_set([i for i in self._tree.get_children() if i != _NEW_ROW])
        return "break"

    # ─── 셀 편집 ──────────────────────────────────────────────

    def _on_press(self, event: tk.Event) -> str | None:  # type: ignore[type-arg]
        self._hide_tip()
        self._end_edit(commit=True)
        self._press_plain = not (event.state & 0x5)   # Shift/Ctrl 클릭은 다중 선택용이라 편집하지 않음
        if self._tree.identify_row(event.y) == _NEW_ROW:
            self._press_plain = False
            self.after_idle(self._on_add)
            return "break"   # 새 일정 행은 선택하지 않음
        return None

    def _on_release(self, event: tk.Event) -> None:  # type: ignore[type-arg]
        # 한 번 클릭은 행 선택만 함. 달력 열을 누르면 날짜 선택 팝업을 띄움
        if not self._press_plain:
            return
        row = self._tree.identify_row(event.y)
        col = self._column_name(self._tree.identify_column(event.x))
        if row and row != _NEW_ROW and col == "cal" and self._is_event(row) and self.selected_ids() == [row]:
            self._open_calendar(row)

    def _on_double(self, event: tk.Event) -> str | None:  # type: ignore[type-arg]
        # 더블클릭하면 그 칸의 내용을 편집함
        row = self._tree.identify_row(event.y)
        col = self._column_name(self._tree.identify_column(event.x))
        if self._is_month(row) and col in ("start", "end", "cal"):
            col = "name"   # 월 폴더는 이름만 고칠 수 있으므로 어느 칸을 더블클릭해도 이름 편집
        if row and row != _NEW_ROW and col in _EDIT_COLS and self._editable(row, col):
            self._active_col = col
            self._update_headings()
            self.after_idle(lambda: self._begin_edit(row, col))
            return "break"
        return None

    def _is_month(self, iid: str) -> bool:
        s = self._by_id.get(iid)
        return s is not None and s.kind == FolderKind.MONTH

    def _is_event(self, iid: str) -> bool:
        s = self._by_id.get(iid)
        return s is not None and s.kind == FolderKind.EVENT

    def _open_calendar(self, iid: str) -> None:
        schedule = self._by_id.get(iid)
        if schedule is None or schedule.start is None or schedule.end is None:
            return
        bbox = self._tree.bbox(iid, "cal")
        if not bbox:
            return
        x, y, w, h = bbox
        open_calendar(self, self._tree.winfo_rootx() + x, self._tree.winfo_rooty() + y + h, schedule.start, schedule.end, lambda a, b: self._on_update(replace(schedule, start=a, end=b)), self.on_month)

    def _column_name(self, ident: str) -> str:
        return _COLS[int(ident[1:]) - 1] if ident.startswith("#") and ident[1:].isdigit() and 0 < int(ident[1:]) <= len(_COLS) else ""

    def _editable(self, iid: str, col: str) -> bool:
        s = self._by_id.get(iid)
        return s is not None and (col == "name" or s.kind == FolderKind.EVENT) and col in _EDIT_COLS

    def _begin_edit_selected(self) -> str:
        ids = self.selected_ids()
        if len(ids) == 1:
            self._begin_edit(ids[0], self._active_col)
        return "break"

    def _begin_edit(self, iid: str, col: str, initial: str | None = None) -> None:
        if not self._tree.exists(iid) or not self._editable(iid, col):
            return
        self._end_edit(commit=True)
        self._tree.see(iid)
        self.update_idletasks()
        bbox = self._tree.bbox(iid, col)
        if not bbox:
            return
        x, y, w, h = bbox
        self._tree.selection_set(iid)
        entry = ttk.Entry(self._tree)
        text = self._cell_text(iid, col) if initial is None else initial
        entry.insert(0, text)
        entry.place(x=x, y=y, width=w, height=h)
        entry.focus_set()
        if initial is None:
            entry.select_range(0, "end")
        else:
            entry.icursor("end")
        self._editor, self._edit_iid, self._edit_col = entry, iid, col
        entry.bind("<Return>", lambda e: self._finish_edit("down"))
        entry.bind("<Tab>", lambda e: self._finish_edit("next"))
        entry.bind("<ISO_Left_Tab>", lambda e: self._finish_edit("prev"))
        entry.bind("<Shift-Tab>", lambda e: self._finish_edit("prev"))
        entry.bind("<Up>", lambda e: self._finish_edit("up"))
        entry.bind("<Down>", lambda e: self._finish_edit("down"))
        entry.bind("<Escape>", lambda e: self._cancel_edit())
        entry.bind("<FocusOut>", lambda e: self._on_editor_focus_out())
        if col == "name":
            var = tk.StringVar(value=text)
            entry.config(textvariable=var)
            var.trace_add("write", lambda *_: self._strip_forbidden(var))

    def _strip_forbidden(self, var: tk.StringVar) -> None:
        value = var.get()
        cleaned = "".join(c for c in value if c not in _FORBIDDEN)
        if cleaned != value:
            var.set(cleaned)

    def _cell_text(self, iid: str, col: str) -> str:
        return str(self._tree.set(iid, col))

    def _cancel_edit(self) -> str:
        self._end_edit(commit=False)
        self._tree.focus_set()
        return "break"

    def _on_editor_focus_out(self) -> None:
        # 다른 곳을 눌러 포커스가 빠지면 값을 확정함 (잘못된 날짜면 원래 값으로 되돌림)
        if self._editor is not None:
            self._end_edit(commit=True)

    def _end_edit(self, commit: bool) -> bool:
        editor = self._editor
        if editor is None:
            return True
        iid, col = self._edit_iid, self._edit_col
        text = editor.get()
        self._editor = None
        ok = True
        if commit:
            ok = self._apply(iid, col, text)
        editor.destroy()
        return ok

    def _apply(self, iid: str, col: str, text: str) -> bool:
        schedule = self._by_id.get(iid)
        if schedule is None:
            return True
        text = text.strip()
        if col == "name":
            updated = replace(schedule, name=text)
        else:
            assert schedule.start is not None and schedule.end is not None
            ref_year = (schedule.start if col == "end" else schedule.end).year
            if col == "end" and not text:
                parsed: datetime.date | None = schedule.start    # 종료일을 비우면 시작일과 동일
            else:
                parsed = parse_flexible_date(text, ref_year)
            if parsed is None:
                return False
            if col == "start":
                updated = replace(schedule, start=parsed, end=max(schedule.end, parsed))   # 시작일이 종료일보다 늦어지면 종료일을 같이 옮김
            else:
                updated = replace(schedule, end=parsed, start=min(schedule.start, parsed))
        if updated != schedule:
            self._on_update(updated)
        return True

    def _finish_edit(self, move: str) -> str:
        iid, col = self._edit_iid, self._edit_col
        if not self._end_edit(commit=True):
            self._begin_edit(iid, col)   # 날짜를 해석하지 못하면 원래 값으로 다시 편집하게 함
            return "break"
        target = self._neighbor(iid, col, move)
        self._tree.focus_set()
        if target is not None:
            self.after_idle(lambda: self._begin_edit(*target))
        return "break"

    def _neighbor(self, iid: str, col: str, move: str) -> tuple[str, str] | None:
        rows = [i for i in self._tree.get_children() if i != _NEW_ROW]
        if iid not in rows:
            return None
        r = rows.index(iid)
        if move in ("up", "down"):
            r += -1 if move == "up" else 1
            return (rows[r], col) if 0 <= r < len(rows) and self._editable(rows[r], col) else None
        step = 1 if move == "next" else -1
        c = _EDIT_COLS.index(col)
        while True:
            c += step
            if c < 0 or c >= len(_EDIT_COLS):
                r += step
                if not 0 <= r < len(rows):
                    return None
                c = 0 if step > 0 else len(_EDIT_COLS) - 1
            if self._editable(rows[r], _EDIT_COLS[c]):
                return rows[r], _EDIT_COLS[c]

    def _move_active_col(self, step: int) -> str:
        c = max(0, min(len(_EDIT_COLS) - 1, _EDIT_COLS.index(self._active_col) + step))
        self._active_col = _EDIT_COLS[c]
        self._update_headings()
        return "break"

    def _on_key(self, event: tk.Event) -> str | None:  # type: ignore[type-arg]
        # 글자를 바로 입력하면 선택한 행의 현재 칸이 그 글자로 시작하는 편집 상태가 됨
        if event.state & 0x4 or event.state & 0x20000 or not event.char or not event.char.isprintable() or event.char == " ":
            return None
        ids = self.selected_ids()
        if len(ids) == 1 and self._editable(ids[0], self._active_col):
            self._begin_edit(ids[0], self._active_col, initial=event.char)
            return "break"
        return None

    # ─── 삭제 / 복사 / 붙여넣기 ─────────────────────────────────

    def _delete_selected(self) -> str:
        ids = self.selected_ids()
        if ids:
            self._on_delete(ids)
        return "break"

    def _copy(self) -> str:
        rows = [self._by_id[i] for i in self.selected_ids() if i in self._by_id]
        text = schedules_to_text(rows)
        if text:
            self.clipboard_clear()
            self.clipboard_append(text)
        return "break"

    def _paste(self) -> str:
        try:
            text = self.clipboard_get()
        except tk.TclError:
            return "break"
        items, skipped = parse_schedule_text(text, datetime.date.today().year)
        if items or skipped:
            self._on_paste(items, skipped)
        return "break"

    # ─── 마우스 오버 툴팁 ──────────────────────────────────────

    def _on_motion(self, event: tk.Event) -> None:  # type: ignore[type-arg]
        row = self._tree.identify_row(event.y)
        col = self._column_name(self._tree.identify_column(event.x))
        if row in self._warn_tips and col == "warn":
            self._tip.show(self._warn_tips[row], event.x_root, event.y_root, _WARN_BG)
        elif row and row != _NEW_ROW and col == "cal" and self._is_event(row):
            self._tip.show(t("editor_pick_date"), event.x_root, event.y_root)
        elif row and row != _NEW_ROW and ((col in _EDIT_COLS and self._editable(row, col)) or (self._is_month(row) and col in ("start", "end"))):
            self._tip.show(t("editor_dblclick_edit"), event.x_root, event.y_root)
        else:
            self._tip.hide()

    def _hide_tip(self) -> None:
        self._tip.hide()
