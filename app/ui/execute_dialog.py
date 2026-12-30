import tkinter as tk
from pathlib import Path
from tkinter import filedialog, ttk
from app.core.organizer import ExecuteOptions
from app.i18n import t
from app.ui.dialog_base import ModalDialog

_WARN_BG = "#fff4c2"


def is_inside(target: Path, source: Path) -> bool:
    # 타겟이 소스 폴더 안(또는 같은 폴더)인지. 소스를 다시 스캔·삭제할 때 꼬일 수 있어 경고함
    try:
        t_res, s_res = target.resolve(), source.resolve()
    except OSError:
        return False
    return t_res == s_res or s_res in t_res.parents


class ExecuteDialog(ModalDialog):
    # 실행 직전 확인 창: 타겟 폴더와 실행 옵션을 정하고 요약을 확인함
    def __init__(self, parent: tk.Misc, source: Path, target: str, options: ExecuteOptions, summary: tuple[int, int, int]) -> None:
        super().__init__(parent, t("exec_title"))
        self.result: tuple[Path, ExecuteOptions] | None = None
        self._source = source
        body = ttk.Frame(self, padding=14)
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=1)

        ttk.Label(body, text=t("label_target")).grid(row=0, column=0, sticky="w")
        row = ttk.Frame(body)
        row.grid(row=1, column=0, sticky="ew", pady=(2, 4))
        row.columnconfigure(0, weight=1)
        self._target = tk.StringVar(value=target)
        self._target.trace_add("write", lambda *_: self._validate())
        ttk.Entry(row, textvariable=self._target, width=52).grid(row=0, column=0, sticky="ew")
        ttk.Button(row, text=t("btn_browse"), command=self._browse).grid(row=0, column=1, padx=(6, 0))
        self._inside = tk.Label(body, text=t("exec_target_inside_source"), background=_WARN_BG, anchor="w", justify="left", wraplength=420)

        self._delete = tk.BooleanVar(value=options.delete_source)
        self._overwrite = tk.BooleanVar(value=options.overwrite_duplicates)
        self._keep_empty = tk.BooleanVar(value=options.keep_empty_folders)
        opts = ttk.Frame(body)
        opts.grid(row=3, column=0, sticky="ew", pady=(8, 4))
        ttk.Checkbutton(opts, text=t("warning_delete_check"), variable=self._delete, command=self._validate).pack(anchor="w")
        self._delete_warn = tk.Label(opts, text=t("warning_delete_desc"), foreground="#c00000", anchor="w")
        ttk.Checkbutton(opts, text=t("overwrite_duplicates"), variable=self._overwrite).pack(anchor="w", pady=(4, 0))
        ttk.Checkbutton(opts, text=t("keep_empty_folders"), variable=self._keep_empty).pack(anchor="w", pady=(4, 0))
        self._opts = opts

        photos, folders, unclassified = summary
        ttk.Label(body, text=t("exec_summary").format(photos=photos, folders=folders, unclassified=unclassified), foreground="#444444").grid(row=4, column=0, sticky="w", pady=(8, 0))

        bar = ttk.Frame(body)
        bar.grid(row=5, column=0, sticky="e", pady=(14, 0))
        self._start_text = tk.StringVar()
        self._start_btn = ttk.Button(bar, textvariable=self._start_text, command=self._start)
        self._start_btn.pack(side="left", padx=(0, 6))
        ttk.Button(bar, text=t("dlg_cancel"), command=self.destroy).pack(side="left")
        self._validate()

    def _browse(self) -> None:
        chosen = filedialog.askdirectory(parent=self, initialdir=self._target.get() or None)
        if chosen:
            self._target.set(chosen)

    def _validate(self) -> None:
        target = self._target.get().strip()
        if target and is_inside(Path(target), self._source):
            self._inside.grid(row=2, column=0, sticky="ew")
        else:
            self._inside.grid_remove()
        if self._delete.get():
            self._delete_warn.pack(anchor="w", after=self._opts.winfo_children()[0])
        else:
            self._delete_warn.pack_forget()
        self._start_text.set(t("exec_start_move") if self._delete.get() else t("exec_start"))
        self._start_btn.state(["!disabled"] if target else ["disabled"])

    def _start(self) -> None:
        target = self._target.get().strip()
        if not target:
            return
        self.result = (Path(target), ExecuteOptions(self._delete.get(), self._overwrite.get(), self._keep_empty.get()))
        self.destroy()


def ask_execute(parent: tk.Misc, source: Path, target: str, options: ExecuteOptions, summary: tuple[int, int, int]) -> tuple[Path, ExecuteOptions] | None:
    dlg = ExecuteDialog(parent, source, target, options, summary)
    dlg.show()
    return dlg.result
