import tkinter as tk
from dataclasses import replace
from tkinter import ttk
from typing import Callable
from app.core.plan import PlanSettings
from app.i18n import t
from app.settings_store import FORBIDDEN_CHARS, SEP_BLOCK_KEYS, SEP_RANGE_KEYS

_SPECIAL = ("sep_none", "sep_custom")


def _display(key: str) -> str:
    return t(key) if key in _SPECIAL else key


def _to_choice(value: str, keys: list[str]) -> tuple[str, str]:
    # 실제 구분자 값 → (콤보 선택 키, 직접 입력값)
    if value == "" and "sep_none" in keys:
        return "sep_none", ""
    if value in keys and value not in _SPECIAL:
        return value, ""
    return "sep_custom", value


class SettingsBar(ttk.Frame):
    # 편집 화면 상단 2번째 줄: 폴더명 구분자. 바꾸는 즉시 반영됨
    def __init__(self, parent: tk.Misc, get_settings: Callable[[], PlanSettings], on_change: Callable[[PlanSettings], None]) -> None:
        super().__init__(parent)
        self._get = get_settings   # 상단 바에서 레벨 등이 바뀔 수 있어 매번 최신 값에 덮어씀
        self._on_change = on_change
        self._loading = True
        settings = get_settings()
        self._block = self._sep_row(t("sep_block_short"), SEP_BLOCK_KEYS, settings.sep_block, 0)
        self._range = self._sep_row(t("sep_range_short"), SEP_RANGE_KEYS, settings.sep_range, 10)
        self._loading = False
        self._sync_state()

    def refresh(self) -> None:
        # 되돌리기 등으로 모델 설정이 바뀌면 컨트롤에 다시 반영
        settings = self._get()
        self._loading = True
        for parts, value, keys in ((self._block, settings.sep_block, SEP_BLOCK_KEYS), (self._range, settings.sep_range, SEP_RANGE_KEYS)):
            choice, custom = _to_choice(value, keys)
            parts[0].set(_display(choice))
            parts[1].set("".join(c for c in custom if c not in FORBIDDEN_CHARS))
        self._loading = False
        self._sync_state()

    def _sep_row(self, label: str, keys: list[str], value: str, padx: int) -> tuple[tk.StringVar, tk.StringVar, list[str], ttk.Entry]:
        choice, custom = _to_choice(value, keys)
        choice_var = tk.StringVar(value=_display(choice))
        custom_var = tk.StringVar(value="".join(c for c in custom if c not in FORBIDDEN_CHARS))
        ttk.Label(self, text=label).pack(side="left", padx=(padx, 4))
        combo = ttk.Combobox(self, textvariable=choice_var, state="readonly", width=7, values=[_display(k) for k in keys])
        combo.pack(side="left")
        entry = ttk.Entry(self, textvariable=custom_var, width=2)
        entry.pack(side="left", padx=(3, 0))
        combo.bind("<<ComboboxSelected>>", lambda e: self._changed())
        custom_var.trace_add("write", lambda *_: self._changed())
        return choice_var, custom_var, keys, entry

    def _resolve(self, parts: tuple[tk.StringVar, tk.StringVar, list[str], ttk.Entry]) -> str:
        choice_var, custom_var, keys, _ = parts
        shown = choice_var.get()
        key = next((k for k in keys if _display(k) == shown), keys[0])
        if key == "sep_none":
            return ""
        if key == "sep_custom":
            return "".join(c for c in custom_var.get() if c not in FORBIDDEN_CHARS)
        return key

    def _sync_state(self) -> None:
        for parts in (self._block, self._range):
            custom = next((k for k in parts[2] if _display(k) == parts[0].get()), "") == "sep_custom"
            parts[3].state(["!disabled"] if custom else ["disabled"])

    def _changed(self) -> None:
        if self._loading:
            return
        self._sync_state()
        current = self._get()
        updated = replace(current, sep_block=self._resolve(self._block), sep_range=self._resolve(self._range))
        if updated != current:
            self._on_change(updated)
