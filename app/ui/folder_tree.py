import tkinter as tk
from pathlib import Path
from tkinter import ttk
from typing import Callable
from app.core.plan import FolderNode
from app.i18n import t

_NEW_FG = "#d00000"


class FolderTree(ttk.Frame):
    # 폴더 트리 뷰: 모델이 계산한 FolderNode 트리를 그대로 그림. 접힘 상태와 선택은 다시 그려도 유지함
    def __init__(self, parent: tk.Misc, on_select: Callable[[str], None]) -> None:
        super().__init__(parent)
        self._on_select = on_select
        self._closed: set[str] = set()
        self._nodes: dict[str, FolderNode] = {}
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        self.title = tk.Label(self, text=t("editor_folders"), anchor="w", font=("TkDefaultFont", 9, "bold"))
        self.title.grid(row=0, column=0, sticky="w", padx=4)
        self.tree = ttk.Treeview(self, show="tree", selectmode="browse")
        scroll = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.grid(row=1, column=0, sticky="nsew")
        scroll.grid(row=1, column=1, sticky="ns")
        self.tree.tag_configure("new", foreground=_NEW_FG)
        self.tree.tag_configure("empty", foreground="#888888")
        self.tree.bind("<<TreeviewSelect>>", self._on_tree_select)
        self.tree.bind("<<TreeviewOpen>>", lambda e: self._closed.discard(self.tree.focus()))
        self.tree.bind("<<TreeviewClose>>", lambda e: self._closed.add(self.tree.focus()))

    def refresh(self, root: FolderNode, new_paths: set[Path], selected_id: str | None) -> None:
        self.tree.delete(*self.tree.get_children())
        self._nodes.clear()
        for child in root.children:
            self._insert("", child, new_paths)
        if selected_id and self.tree.exists(selected_id):
            self.tree.selection_set(selected_id)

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

    def select(self, folder_id: str) -> None:
        # 일정 목록 쪽 선택을 따라가기
        if self.tree.exists(folder_id):
            self.tree.selection_set(folder_id)
            self.tree.see(folder_id)

    def selected_id(self) -> str | None:
        sel = self.tree.selection()
        return sel[0] if sel else None

    def node(self, folder_id: str) -> FolderNode | None:
        return self._nodes.get(folder_id)

    def _on_tree_select(self, event: tk.Event) -> None:  # type: ignore[type-arg]
        fid = self.selected_id()
        if fid:
            self._on_select(fid)
