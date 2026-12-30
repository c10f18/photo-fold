import threading
import time
import tkinter as tk
from typing import Any, Callable

BASE_INTERVAL = 5.0
BACKOFF_FACTOR = 10.0
_MIN_GAP = 1.0   # 포커스 복귀 즉시 확인이 연달아 일어나지 않게 하는 최소 간격(초)


def next_interval(last_duration: float, base: float = BASE_INTERVAL, factor: float = BACKOFF_FACTOR) -> float:
    # 확인에 걸린 시간의 factor배 미만으로는 내려가지 않게 다음 간격을 늘림 (느린 저장소 보호)
    return max(base, last_duration * factor)


class ChangeWatcher:
    # 소스 폴더 폴링: 창이 활성일 때만 주기적으로 check_fn을 백그라운드에서 실행하고 결과는 UI 스레드로 전달함
    # on_result(result, error, tag): tag는 check_now에서 넘긴 값(주기 확인은 "")
    def __init__(self, root: tk.Misc, check_fn: Callable[[], Any], on_result: Callable[[Any, Exception | None, str], None], base: float = BASE_INTERVAL) -> None:
        self._root = root
        self._check_fn = check_fn
        self._on_result = on_result
        self._base = base
        self._interval = base
        self._running = False
        self._stopped = True
        self._pending: list[str] = []
        self._last_start = 0.0
        self._after_id: str | None = None
        self.last_checked: float | None = None

    def start(self) -> None:
        self._stopped = False
        self._root.bind("<FocusIn>", self._on_focus_in, add="+")
        self._schedule()

    def stop(self) -> None:
        self._stopped = True
        if self._after_id is not None:
            self._root.after_cancel(self._after_id)
            self._after_id = None

    def check_now(self, tag: str = "") -> None:
        # 즉시 확인 요청 (확인 중이면 끝난 직후 한 번 더 실행)
        if self._running:
            self._pending.append(tag)
        else:
            self._launch(tag)

    def _on_focus_in(self, event: tk.Event) -> None:  # type: ignore[type-arg]
        if self._stopped or event.widget is not self._root:
            return
        if time.monotonic() - self._last_start >= _MIN_GAP and not self._running:
            self._launch("")

    def _schedule(self) -> None:
        self._after_id = self._root.after(int(self._interval * 1000), self._tick)

    def _tick(self) -> None:
        self._after_id = None
        if self._stopped:
            return
        # 창이 비활성이면 건너뛰고 다음 주기를 기다림 (활성화 시 FocusIn에서 즉시 확인)
        if not self._running and self._root.focus_displayof() is not None:
            self._launch("")
        else:
            self._schedule()

    def _launch(self, tag: str) -> None:
        self._running = True
        self._last_start = time.monotonic()
        threading.Thread(target=self._worker, args=(tag,), daemon=True).start()

    def _worker(self, tag: str) -> None:
        start = time.monotonic()
        result: Any = None
        error: Exception | None = None
        try:
            result = self._check_fn()
        except Exception as exc:
            error = exc
        duration = time.monotonic() - start
        try:
            self._root.after(0, self._finish, result, error, tag, duration)
        except RuntimeError:
            pass  # 창이 이미 닫힘

    def _finish(self, result: Any, error: Exception | None, tag: str, duration: float) -> None:
        self._running = False
        self.last_checked = time.time()
        self._interval = next_interval(duration, self._base)
        if not self._stopped:
            self._on_result(result, error, tag)
        if self._stopped:
            return
        if self._pending:
            self._launch(self._pending.pop(0))
        elif self._after_id is None:
            self._schedule()
