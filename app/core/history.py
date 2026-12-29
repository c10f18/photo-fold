from typing import Generic, TypeVar


T = TypeVar("T")


class History(Generic[T]):
    # 스냅샷 기반 되돌리기/다시 실행 (스냅샷은 불변 값이어야 함)

    def __init__(self, limit: int = 100) -> None:
        self._limit = limit
        self._undo: list[T] = []
        self._redo: list[T] = []

    @property
    def can_undo(self) -> bool:
        return bool(self._undo)

    @property
    def can_redo(self) -> bool:
        return bool(self._redo)

    def push(self, before: T) -> None:
        # 변경 직전 상태를 기록 (새 변경이 생기면 다시 실행 기록은 버림)
        self._undo.append(before)
        if len(self._undo) > self._limit:
            del self._undo[0]
        self._redo.clear()

    def undo(self, current: T) -> T | None:
        if not self._undo:
            return None
        self._redo.append(current)
        return self._undo.pop()

    def redo(self, current: T) -> T | None:
        if not self._redo:
            return None
        self._undo.append(current)
        return self._redo.pop()
