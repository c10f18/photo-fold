import tkinter as tk
from pathlib import Path
from tkinter import ttk
from typing import Callable
from app.core.plan import FolderNode
from app.i18n import t
from app.ui.tooltip import HoverTip

_NEW_FG = "#d00000"


class FolderTree(ttk.Frame):
    # 폴더 트리 뷰: 모델이 계산한 FolderNode 트리를 그대로 그림. 접힘 상태와 선택은 다시 그려도 유지함
    def __init__(self, parent: tk.Misc, on_select: Callable[[str], None], on_rename: Callable[[str, str], None], name_of: Callable[[str], str], sep_of: Callable[[], str]) -> None:
        super().__init__(parent)
        self._on_select = on_select
        self._on_rename = on_rename
        self._name_of = name_of
        self._sep_of = sep_of
        self._editor: tk.Entry | None = None
        self._edit_box: tk.Frame | None = None
        self._edit_id = ""
        self._editable: set[str] = set()   # 더블클릭으로 고칠 수 있는 일정/월 폴더 ID
        self._tip = HoverTip(self)
        self._closed: set[str] = set()
        self._nodes: dict[str, FolderNode] = {}
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        head = tk.Frame(self)
        head.grid(row=0, column=0, columnspan=2, sticky="ew")
        self.title = tk.Label(head, text=t("editor_folders"), anchor="w", font=("TkDefaultFont", 9, "bold"))
        self.title.pack(side="left", padx=4)
        self.toolbar = tk.Frame(head)   # 추가/편집/복제/삭제 버튼은 화면(EditorScreen)이 채움
        self.toolbar.pack(side="right")
        self.tree = ttk.Treeview(self, show="tree", selectmode="extended")
        scroll = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.grid(row=1, column=0, sticky="nsew")
        scroll.grid(row=1, column=1, sticky="ns")
        self.tree.tag_configure("new", foreground=_NEW_FG)
        self.tree.tag_configure("empty", foreground="#888888")
        self.tree.tag_configure("dragover", background="#0b6bcb", foreground="white")
        self._over = ""
        self.tree.bind("<<TreeviewSelect>>", self._on_tree_select)
        self.tree.bind("<<TreeviewOpen>>", lambda e: self._closed.discard(self.tree.focus()))
        self.tree.bind("<<TreeviewClose>>", lambda e: self._closed.add(self.tree.focus()))
        self.tree.bind("<Double-1>", self._on_double)
        self.tree.bind("<Motion>", self._on_motion)
        self.tree.bind("<Leave>", lambda e: self._tip.hide())
        self.tree.bind("<ButtonPress>", lambda e: self._tip.hide(), add="+")

    def node_ids(self) -> list[str]:
        return list(self._nodes)

    def set_editable(self, ids: set[str]) -> None:
        self._editable = ids

    def _on_double(self, event: tk.Event) -> str | None:  # type: ignore[type-arg]
        row = self.tree.identify_row(event.y)
        if row in self._editable:
            self._tip.hide()
            self.after_idle(lambda: self._begin_rename(row))
            return "break"
        return None

    # ─── 이름 바로 편집 (더블클릭) ─────────────────────────────

    _FORBIDDEN = set('\\/:*?"<>|')

    def _begin_rename(self, row: str) -> None:
        self._end_rename(commit=True)
        if not self.tree.exists(row):
            return
        self.tree.see(row)
        self.update_idletasks()
        bbox = self.tree.bbox(row, "#0")
        if not bbox:
            return
        x, y, w, h = bbox
        name = self._name_of(row)
        node = self._nodes.get(row)
        label = node.label if node is not None else row.split(":", 1)[-1]
        prefix = label[:len(label) - len(name)] if name and label.endswith(name) else label + self._sep_of()   # 날짜 부분은 그대로 두고 이름 구간만 편집함
        count = len(node.all_photos()) if node is not None else 0
        depth = 0
        parent = self.tree.parent(row)
        while parent:
            depth += 1
            parent = self.tree.parent(parent)
        var = tk.StringVar(value=name)
        box = tk.Frame(self.tree, background="white")
        box.place(x=x, y=y, width=w, height=h)
        tk.Label(box, text=prefix, background="white", anchor="w", padx=0, borderwidth=0).pack(side="left", padx=(self._text_offset(depth), 0), pady=0)
        entry = tk.Entry(box, textvariable=var, width=max(14, len(name) + 4), relief="solid", borderwidth=1, highlightthickness=0)
        entry.pack(side="left")
        tk.Label(box, text=f" ({count})", background="white").pack(side="left")
        entry.focus_set()
        entry.select_range(0, "end")
        self._editor, self._edit_id, self._edit_box = entry, row, box

        def strip(*_: object) -> None:
            value = var.get()
            cleaned = "".join(c for c in value if c not in self._FORBIDDEN)
            if cleaned != value:
                var.set(cleaned)

        var.trace_add("write", strip)
        entry.bind("<Return>", lambda e: self._end_rename(commit=True))
        entry.bind("<Escape>", lambda e: self._end_rename(commit=False))
        entry.bind("<FocusOut>", lambda e: self._end_rename(commit=True))

    def _text_offset(self, depth: int) -> int:
        # 트리 글자가 시작하는 x (들여쓰기 폭은 화면 배율에 따라 달라져 스타일에서 읽음)
        indent = ttk.Style(self).lookup("Treeview", "indent")
        try:
            step = round(self.winfo_fpixels(str(indent)))   # "15p"처럼 포인트로 오므로 픽셀로 환산
        except tk.TclError:
            step = 20
        return (depth + 1) * step - 2

    def _end_rename(self, commit: bool) -> None:
        entry = self._editor
        if entry is None:
            return
        self._editor = None
        text = entry.get().strip()
        row = self._edit_id
        if self._edit_box is not None:
            self._edit_box.destroy()
            self._edit_box = None
        entry.destroy()
        self.tree.focus_set()
        if commit and text != self._name_of(row).strip():
            self._on_rename(row, text)

    def _on_motion(self, event: tk.Event) -> None:  # type: ignore[type-arg]
        row = self.tree.identify_row(event.y)
        if row in self._editable:
            self._tip.show(t("editor_dblclick_edit"), event.x_root, event.y_root)
        else:
            self._tip.hide()

    def refresh(self, root: FolderNode, new_paths: set[Path], selected_ids: list[str]) -> None:
        self._over = ""
        self._end_rename(commit=False)
        self.tree.delete(*self.tree.get_children())
        self._nodes.clear()
        for child in root.children:
            self._insert("", child, new_paths)
        keep = [i for i in selected_ids if self.tree.exists(i)]
        if keep:
            self.tree.selection_set(keep)

    def _insert(self, parent: str, node: FolderNode, new_paths: set[Path]) -> None:
        photos = node.all_photos()
        new_count = sum(1 for p in photos if p in new_paths)
        text = f"{node.label} ({len(photos)})"
        tags: tuple[str, ...] = ()
        if new_count:
            text = f"● {text} +{new_count}"
            tags = ("new",)
        elif not photos:
            tags = ("empty",)
        self._nodes[node.id] = node
        self.tree.insert(parent, "end", iid=node.id, text=text, open=node.id not in self._closed, tags=tags)
        for child in node.children:
            self._insert(node.id, child, new_paths)

    def select(self, folder_ids: list[str]) -> None:
        # 일정 목록 쪽 선택을 따라가기 (여러 개 가능)
        keep = [i for i in folder_ids if self.tree.exists(i)]
        if set(keep) != set(self.tree.selection()):
            self.tree.selection_set(keep)
        if keep:
            self.tree.see(keep[0])

    def expand(self, folder_id: str) -> None:
        # 드래그 중 자동 펼침. 다시 그려도 펼친 상태를 유지하도록 접힘 목록에서 뺌
        if self.tree.exists(folder_id):
            self.tree.item(folder_id, open=True)
            self._closed.discard(folder_id)

    def set_drag_over(self, folder_id: str | None) -> None:
        # 놓을 수 있는 폴더 위에 있을 때만 강조 (None이면 강조 해제)
        target = folder_id or ""
        if target == self._over:
            return
        if self._over and self.tree.exists(self._over):
            tags = tuple(x for x in self.tree.item(self._over, "tags") if x != "dragover")
            self.tree.item(self._over, tags=tags)
        if target and self.tree.exists(target):
            self.tree.item(target, tags=tuple(self.tree.item(target, "tags")) + ("dragover",))
        self._over = target

    def selected_ids(self) -> list[str]:
        return list(self.tree.selection())

    def node(self, folder_id: str) -> FolderNode | None:
        return self._nodes.get(folder_id)

    def _on_tree_select(self, event: tk.Event) -> None:  # type: ignore[type-arg]
        ids = self.selected_ids()
        if ids:
            self._on_select(ids)
