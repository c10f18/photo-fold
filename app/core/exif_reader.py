import re
import datetime
from pathlib import Path
from PIL import Image


SUPPORTED_EXTS: frozenset[str] = frozenset({
    ".jpg", ".jpeg", ".png", ".heic", ".heif",
    ".tif", ".tiff", ".raw", ".cr2", ".nef",
    ".arw", ".dng", ".raf", ".orf", ".rw2",
})

# EXIF 날짜 태그 우선순위: DateTimeOriginal, DateTimeDigitized, DateTime
_EXIF_DATE_TAGS: tuple[int, ...] = (0x9003, 0x9004, 0x0132)

_DATE_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"(\d{4})(\d{2})(\d{2})"),
    re.compile(r"(\d{4})[_\-](\d{2})[_\-](\d{2})"),
]


def _parse_exif_date(raw: str) -> datetime.date | None:
    # "YYYY:MM:DD HH:MM:SS" 포맷 파싱
    try:
        return datetime.datetime.strptime(raw[:10], "%Y:%m:%d").date()
    except ValueError:
        return None


def _parse_from_filename(name: str) -> datetime.date | None:
    # 파일명에서 날짜 패턴 추출
    for pat in _DATE_PATTERNS:
        m = pat.search(name)
        if m:
            try:
                return datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
            except ValueError:
                continue
    return None


def get_shoot_date(file_path: Path) -> datetime.date | None:
    # EXIF 우선, 실패 시 파일명 파싱
    try:
        with Image.open(file_path) as img:
            exif_data = img._getexif()  # type: ignore[attr-defined]
            if exif_data:
                for tag in _EXIF_DATE_TAGS:
                    val = exif_data.get(tag)
                    if val:
                        d = _parse_exif_date(str(val))
                        if d:
                            return d
    except Exception:
        pass
    return _parse_from_filename(file_path.name)
