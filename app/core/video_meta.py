import struct
import datetime
from pathlib import Path


# MP4 계열 컨테이너 (moov/mvhd 구조)
MP4_EXTS: frozenset[str] = frozenset({".mp4", ".mov", ".m4v", ".3gp"})

# mvhd 시각 기준: 1904-01-01 00:00:00 UTC
_MP4_EPOCH = datetime.datetime(1904, 1, 1, tzinfo=datetime.timezone.utc)

# 이 연도 이전 값은 미설정(0) 또는 쓰레기 값으로 보고 무효 처리
_MIN_VALID_YEAR = 1990


def _find_mvhd_seconds(fh, end: int) -> int | None:
    # 최상위 atom을 헤더만 읽으며 moov 안의 mvhd 생성 시각(초) 반환
    while fh.tell() < end:
        pos = fh.tell()
        header = fh.read(8)
        if len(header) < 8:
            return None
        size, typ = struct.unpack(">I4s", header)
        if size == 1:
            ext = fh.read(8)
            if len(ext) < 8:
                return None
            size = struct.unpack(">Q", ext)[0]
        elif size == 0:
            size = end - pos
        if size < 8:
            return None
        if typ == b"moov":
            found = _find_mvhd_seconds(fh, min(pos + size, end))
            if found is not None:
                return found
        elif typ == b"mvhd":
            ver = fh.read(1)
            if not ver:
                return None
            fh.read(3)
            if ver[0] == 1:
                raw = fh.read(8)
                return struct.unpack(">Q", raw)[0] if len(raw) == 8 else None
            raw = fh.read(4)
            return struct.unpack(">I", raw)[0] if len(raw) == 4 else None
        fh.seek(pos + size)
    return None


def read_mp4_creation_date(path: Path) -> datetime.date | None:
    # MP4 계열 영상의 생성 시각을 로컬 시간대 날짜로 반환 (읽기 실패/무효 값은 None)
    try:
        with open(path, "rb") as fh:
            fh.seek(0, 2)
            end = fh.tell()
            fh.seek(0)
            seconds = _find_mvhd_seconds(fh, end)
        if not seconds:
            return None
        created = _MP4_EPOCH + datetime.timedelta(seconds=seconds)
        if created.year < _MIN_VALID_YEAR:
            return None
        return created.astimezone().date()
    except (OSError, OverflowError, ValueError, struct.error):
        return None
