import threading
from pathlib import Path
from PIL import Image
from app.core.thumbnails import MISSING, ThumbCache, ThumbnailLoader, load_thumbnail


def make_image(path: Path, size: tuple[int, int] = (400, 200), color=(200, 30, 30), exif_orientation: int | None = None) -> Path:
    img = Image.new("RGB", size, color)
    if exif_orientation is not None:
        exif = Image.Exif()
        exif[0x0112] = exif_orientation
        img.save(path, exif=exif.tobytes())
    else:
        img.save(path)
    return path


def test_thumbnail_fits_inside_square_and_keeps_aspect(tmp_path: Path) -> None:
    thumb = load_thumbnail(make_image(tmp_path / "a.jpg"), 96)
    assert thumb is not None and thumb.size == (96, 48)


def test_thumbnail_applies_exif_rotation(tmp_path: Path) -> None:
    thumb = load_thumbnail(make_image(tmp_path / "r.jpg", (400, 200), exif_orientation=6), 100)   # 6 = 90도 회전
    assert thumb is not None and thumb.size == (50, 100)


def test_unreadable_or_video_returns_none(tmp_path: Path) -> None:
    bad = tmp_path / "bad.jpg"
    bad.write_bytes(b"not an image")
    assert load_thumbnail(bad, 96) is None
    assert load_thumbnail(tmp_path / "missing.jpg", 96) is None
    movie = make_image(tmp_path / "clip.jpg")
    movie = movie.rename(tmp_path / "clip.mp4")   # 이미지 내용이어도 영상 확장자는 플레이스홀더 대상
    assert load_thumbnail(movie, 96) is None


def test_cache_evicts_oldest_over_byte_budget_and_get_refreshes() -> None:
    img = Image.new("RGB", (10, 10))   # 300바이트
    cache = ThumbCache(max_bytes=700)
    cache.put("a", img)
    cache.put("b", img)
    assert cache.get("a") is img        # a를 최근 사용으로 갱신
    cache.put("c", img)                 # 900 > 700 → 가장 오래된 b 제거
    assert cache.get("b") is MISSING
    assert cache.get("a") is img and cache.get("c") is img
    assert cache.nbytes <= 700


def test_cache_remembers_unreadable_as_none() -> None:
    cache = ThumbCache()
    assert cache.get("x") is MISSING
    cache.put("x", None)
    assert cache.get("x") is None


def wait_for(keys: set, loader_events: list, timeout: float = 5.0) -> bool:
    done = threading.Event()
    def check() -> None:
        if keys <= set(loader_events):
            done.set()
    check()
    return done.wait(0.0) or _poll(keys, loader_events, timeout)


def _poll(keys: set, events: list, timeout: float) -> bool:
    import time
    end = time.time() + timeout
    while time.time() < end:
        if keys <= set(events):
            return True
        time.sleep(0.01)
    return False


def test_loader_generates_requested_and_skips_cached(tmp_path: Path) -> None:
    paths = [make_image(tmp_path / f"{i}.jpg") for i in range(3)]
    events: list = []
    cache = ThumbCache()
    loader = ThumbnailLoader(cache, 64, lambda fn: fn(), events.append)
    try:
        loader.request([(p.name, p) for p in paths])
        assert _poll({p.name for p in paths}, events, 5.0)
        assert all(loader.get(p.name) is not MISSING for p in paths)
        events.clear()
        loader.request([(p.name, p) for p in paths])   # 이미 캐시에 있으면 다시 만들지 않음
        import time
        time.sleep(0.2)
        assert events == []
    finally:
        loader.shutdown()


def test_loader_marks_unreadable_as_none_without_retry(tmp_path: Path) -> None:
    bad = tmp_path / "bad.jpg"
    bad.write_bytes(b"x")
    events: list = []
    loader = ThumbnailLoader(ThumbCache(), 64, lambda fn: fn(), events.append)
    try:
        loader.request([("bad", bad)])
        assert _poll({"bad"}, events, 5.0)
        assert loader.get("bad") is None
    finally:
        loader.shutdown()


def test_new_request_discards_pending_ones_not_yet_started(tmp_path: Path) -> None:
    gate = threading.Event()
    events: list = []
    cache = ThumbCache()
    loader = ThumbnailLoader(cache, 64, lambda fn: fn(), events.append, workers=1)
    import app.core.thumbnails as mod
    original = mod.load_thumbnail
    mod.load_thumbnail = lambda path, size: (gate.wait(5), original(path, size))[1]   # 첫 작업을 붙잡아 둠
    try:
        first = [make_image(tmp_path / f"f{i}.jpg") for i in range(4)]
        loader.request([(p.name, p) for p in first])
        import time
        time.sleep(0.2)                                   # 워커가 첫 항목을 집어 감
        later = make_image(tmp_path / "later.jpg")
        loader.request([("later", later)])                # 대기 중이던 나머지 3개는 버려짐
        gate.set()
        assert _poll({"later"}, events, 5.0)
        time.sleep(0.3)
        done = {e for e in events}
        assert "later" in done
        assert len(done & {p.name for p in first}) <= 1   # 이미 시작한 1개만 완료될 수 있음
    finally:
        mod.load_thumbnail = original
        gate.set()
        loader.shutdown()
