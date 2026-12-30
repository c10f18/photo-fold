import threading
from collections import OrderedDict, deque
from pathlib import Path
from typing import Callable, Hashable
from PIL import Image, ImageOps
from app.core.ext_groups import EXT_GROUPS
from app.core.exif_reader import SUPPORTED_EXTS  # noqa: F401  (HEIF opener 등록을 위해 먼저 불러옴)

THUMB_SMALL = 96
THUMB_LARGE = 120
_VIDEO_EXTS = frozenset(EXT_GROUPS["video"])


class _Missing:
    def __repr__(self) -> str:
        return "MISSING"


MISSING = _Missing()   # 캐시에 아직 없음 (None은 열 수 없는 파일로 확정된 상태)


def load_thumbnail(path: Path, size: int) -> Image.Image | None:
    # 정사각형 안에 맞춘 RGB 썸네일. 영상이거나 열 수 없으면 None (플레이스홀더 대상)
    if path.suffix.lower() in _VIDEO_EXTS:
        return None
    try:
        with Image.open(path) as img:
            img.draft("RGB", (size * 2, size * 2))   # JPEG은 축소 디코딩으로 빠르게 열고 다른 형식에서는 무시됨
            img = ImageOps.exif_transpose(img)
            img.thumbnail((size, size))
            return img.convert("RGB")
    except Exception:
        return None


def load_preview(path: Path, max_side: int) -> Image.Image | None:
    return load_thumbnail(path, max_side)


class ThumbCache:
    # 바이트 상한이 있는 LRU 캐시. None(열 수 없음)도 저장해 같은 파일을 다시 열지 않음
    def __init__(self, max_bytes: int = 64 * 1024 * 1024) -> None:
        self._max = max_bytes
        self._items: OrderedDict[Hashable, tuple[Image.Image | None, int]] = OrderedDict()
        self._bytes = 0
        self._lock = threading.Lock()

    @property
    def nbytes(self) -> int:
        return self._bytes

    def __len__(self) -> int:
        return len(self._items)

    def get(self, key: Hashable) -> Image.Image | None | _Missing:
        with self._lock:
            if key not in self._items:
                return MISSING
            self._items.move_to_end(key)
            return self._items[key][0]

    def put(self, key: Hashable, image: Image.Image | None) -> None:
        size = image.width * image.height * 3 if image is not None else 0
        with self._lock:
            if key in self._items:
                self._bytes -= self._items.pop(key)[1]
            self._items[key] = (image, size)
            self._bytes += size
            while self._bytes > self._max and len(self._items) > 1:
                _, (_, freed) = self._items.popitem(last=False)
                self._bytes -= freed


class ThumbnailLoader:
    # 보이는 칸만 요청받아 백그라운드 스레드에서 생성함. 새 요청이 오면 아직 시작하지 않은 이전 요청은 버림
    # post(fn): 결과 통지를 UI 스레드로 넘기는 함수 (예: lambda fn: root.after(0, fn))
    def __init__(self, cache: ThumbCache, size: int, post: Callable[[Callable[[], None]], None], on_ready: Callable[[Hashable], None], workers: int = 2) -> None:
        self._cache = cache
        self._size = size
        self._post = post
        self._on_ready = on_ready
        self._pending: deque[tuple[Hashable, Path, int]] = deque()
        self._inflight: set[Hashable] = set()
        self._cond = threading.Condition()
        self._closed = False
        self._threads = [threading.Thread(target=self._run, daemon=True) for _ in range(workers)]
        for th in self._threads:
            th.start()

    @property
    def size(self) -> int:
        return self._size

    def set_size(self, size: int) -> None:
        # 보기 크기가 바뀌면 이후 요청부터 새 크기로 만듦 (캐시 키에 크기를 포함해야 함)
        self._size = size

    def get(self, key: Hashable) -> Image.Image | None | _Missing:
        return self._cache.get(key)

    def request(self, entries: list[tuple[Hashable, Path]]) -> None:
        with self._cond:
            self._pending.clear()
            for key, path in entries:
                if key not in self._inflight and self._cache.get(key) is MISSING:
                    self._pending.append((key, path, self._size))
            self._cond.notify_all()

    def shutdown(self) -> None:
        with self._cond:
            self._closed = True
            self._pending.clear()
            self._cond.notify_all()

    def _run(self) -> None:
        while True:
            with self._cond:
                while not self._pending and not self._closed:
                    self._cond.wait()
                if self._closed:
                    return
                key, path, size = self._pending.popleft()
                self._inflight.add(key)
            image = load_thumbnail(path, size)
            self._cache.put(key, image)
            with self._cond:
                self._inflight.discard(key)
            self._post(lambda k=key: self._on_ready(k))
