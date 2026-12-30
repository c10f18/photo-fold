from dataclasses import dataclass
from pathlib import Path
from typing import Protocol


@dataclass(frozen=True)
class PhotoRow:
    # 우측 영역에 보여 줄 사진 한 장의 표시 정보
    path: Path
    date: str
    source: str
    folder: str
    is_new: bool
    stamp: tuple = ()   # 썸네일 캐시 키용 (수정 시각, 크기)


class PhotoViewHost(Protocol):
    # 사진 보기 위젯이 부모(편집 화면)에 알리는 이벤트
    def on_selection_changed(self) -> None: ...
    def drag_start(self, paths: list[Path], source) -> None: ...
    def drag_move(self, x_root: int, y_root: int) -> None: ...
    def drag_finish(self, x_root: int, y_root: int) -> None: ...
    def open_file(self, path: Path) -> None: ...
    def show_context_menu(self, x_root: int, y_root: int) -> None: ...


class PhotoViewBase:
    # 자세히 표 / 썸네일 그리드가 공유하는 인터페이스
    focus_widget = None

    def _init_view(self, host: PhotoViewHost) -> None:
        self._host = host
        self._rows: list[PhotoRow] = []

    def set_rows(self, rows: list[PhotoRow]) -> None:
        raise NotImplementedError

    def selection(self) -> list[Path]:
        raise NotImplementedError

    def select_all(self) -> None:
        raise NotImplementedError

    def select_paths(self, paths: list) -> None:
        raise NotImplementedError
