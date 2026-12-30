import tkinter as tk
from tkinter import ttk
from typing import Callable
from app.core.plan import FolderKind, Schedule
from app.i18n import t

_WARN_BG = "#fff4c2"   # 겹침 경고는 오류처럼 보이지 않게 노란 계열 사용


class ScheduleList(ttk.Frame):
    # 일정 목록 뷰: 모델의 일정을 그대로 보여 주고, 선택/편집 요청만 콜백으로 전달함
    def __init__(self, parent: tk.Misc, on_select: Callable[[str], None], on_add: Callable[[], None], on_edit: Callable[[str], None], on_delete: Callable[[str], None]) -> None:
        super().__init__(parent)
        self._on_select = on_select
        self._on_edit = on_edit
        self._on_delete = on_delete
        self._warn_tips: dict[str, str] = {}
        self._tip: tk.Toplevel | None = None
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        head = tk.Frame(self)
        head.grid(row=0, column=0, columnspan=2, sticky="ew")
        self._title = tk.Label(head, text=t("editor_schedules"), anchor="w", font=("TkDefaultFont", 9, "bold"))
        self._title.pack(side="left", padx=4)
        ttk.Button(head, text="-", width=3, command=self._delete_selected).pack(side="right", padx=2)
        ttk.Button(head, text=t("editor_edit"), command=self._edit_selected).pack(side="right", padx=2)
        ttk.Button(head, text="+", width=3, command=on_add).pack(side="right", padx=2)

        self._banner = tk.Label(self, foreground="#92400e", background=_WARN_BG, anchor="w")
        self._tree = ttk.Treeview(self, columns=("warn", "start", "end", "name"), show="headings", selectmode="browse", height=6)
        for col, text, width, anchor in (("warn", "", 26, "center"), ("start", t("editor_col_start"), 90, "center"), ("end", t("editor_col_end"), 90, "center"), ("name", t("editor_col_name"), 200, "w")):
            self._tree.heading(col, text=text)
            self._tree.column(col, width=width, anchor=anchor, stretch=(col == "name"))
        self._tree.tag_configure("warn", background=_WARN_BG)
        self._tree.tag_configure("month", foreground="#555555")
        scroll = ttk.Scrollbar(self, orient="vertical", command=self._tree.yview)
        self._tree.configure(yscrollcommand=scroll.set)
        self._tree.grid(row=2, column=0, sticky="nsew")
        scroll.grid(row=2, column=1, sticky="ns")
        self.rowconfigure(2, weight=1)
        self._tree.bind("<<TreeviewSelect>>", self._on_tree_select)
        self._tree.bind("<Double-1>", lambda e: self._edit_selected())
        self._tree.bind("<Delete>", lambda e: self._delete_selected())
        self._tree.bind("<Motion>", self._on_motion)
        self._tree.bind("<Leave>", lambda e: self._hide_tip())

    def refresh(self, schedules: tuple[Schedule, ...], warnings: dict[str, list[str]], show_banner: bool, selected_id: str | None) -> None:
        by_id = {s.id: s for s in schedules}
        self._tree.delete(*self._tree.get_children())
        self._warn_tips.clear()
        for s in schedules:
            if s.kind == FolderKind.EVENT:
                values = ("", s.start.isoformat(), s.end.isoformat(), s.name)
                tags: tuple[str, ...] = ()
            else:
                values = ("", s.month.strftime("%Y-%m"), t("editor_month_row"), s.name)
                tags = ("month",)
            if s.id in warnings:
                values = ("⚠",) + values[1:]
                tags += ("warn",)
                names = ", ".join(by_id[o].name or by_id[o].start.isoformat() for o in warnings[s.id] if o in by_id)
                self._warn_tips[s.id] = t("editor_overlap_tip").format(names=names)
            self._tree.insert("", "end", iid=s.id, values=values, tags=tags)
        if selected_id and self._tree.exists(selected_id):
            self._tree.selection_set(selected_id)
        if show_banner:
            self._banner.config(text=t("editor_no_events_banner"))
            self._banner.grid(row=1, column=0, columnspan=2, sticky="ew")
        else:
            self._banner.grid_remove()

    def select(self, schedule_id: str) -> bool:
        # 폴더 트리 쪽 선택을 따라가기. 일정이 아니면 선택을 해제함
        if self._tree.exists(schedule_id):
            self._tree.selection_set(schedule_id)
            self._tree.see(schedule_id)
            found = True
        else:
            self._tree.selection_remove(*self._tree.selection())
            found = False
        return found

    def selected_id(self) -> str | None:
        sel = self._tree.selection()
        return sel[0] if sel else None

    def _on_tree_select(self, event: tk.Event) -> None:  # type: ignore[type-arg]
        sid = self.selected_id()
        if sid:
            self._on_select(sid)

    def _edit_selected(self) -> None:
        sid = self.selected_id()
        if sid:
            self._on_edit(sid)

    def _delete_selected(self) -> None:
        sid = self.selected_id()
        if sid:
            self._on_delete(sid)

    def _on_motion(self, event: tk.Event) -> None:  # type: ignore[type-arg]
        row = self._tree.identify_row(event.y)
        if row in self._warn_tips and self._tree.identify_column(event.x) == "#1":
            if self._tip is None:
                self._tip = tk.Toplevel(self)
                self._tip.wm_overrideredirect(True)
                tk.Label(self._tip, text=self._warn_tips[row], background=_WARN_BG, relief="solid", borderwidth=1, wraplength=320, justify="left").pack()
            self._tip.wm_geometry(f"+{event.x_root + 12}+{event.y_root + 16}")
        else:
            self._hide_tip()

    def _hide_tip(self) -> None:
        if self._tip is not None:
            self._tip.destroy()
            self._tip = None
