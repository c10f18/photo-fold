import re
import datetime
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from PIL import Image
from app.core.ext_groups import ALL_EXTS
from app.core.video_meta import MP4_EXTS, read_mp4_creation_date

try:
    # HEIC/HEIF 읽기 지원 (미설치 시 해당 포맷은 파일명/ctime으로 폴백)
    from pillow_heif import register_heif_opener
    register_heif_opener()
except ImportError:
    pass


SUPPORTED_EXTS: frozenset[str] = frozenset(ALL_EXTS)

# Exif 하위 IFD 포인터와 날짜 태그 (DateTimeOriginal, DateTimeDigitized는 하위 IFD, DateTime은 기본 IFD)
_EXIF_IFD_POINTER = 0x8769
_SUB_IFD_DATE_TAGS: tuple[int, ...] = (0x9003, 0x9004)
_BASE_DATE_TAG = 0x0132

_DATE_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"(\d{4})(\d{2})(\d{2})"),
    re.compile(r"(\d{4})[_\-](\d{2})[_\-](\d{2})"),
]


class DateSource(str, Enum):
    # exif: EXIF/영상 메타데이터, filename: 파일명, ctime: 파일 생성일(추정), none: 판정 불가
    EXIF = "exif"
    FILENAME = "filename"
    CTIME = "ctime"
    NONE = "none"


@dataclass(frozen=True)
class ShotDate:
    date: datetime.date | None
    source: DateSource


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


def _read_exif_date(file_path: Path) -> datetime.date | None:
    # getexif()로 읽어 DateTimeOriginal → DateTimeDigitized → DateTime 순으로 확인
    try:
        with Image.open(file_path) as img:
            exif = img.getexif()
            if not exif:
                return None
            candidates: list[object] = []
            sub_ifd = exif.get_ifd(_EXIF_IFD_POINTER)
            candidates.extend(sub_ifd.get(tag) for tag in _SUB_IFD_DATE_TAGS)
            candidates.append(exif.get(_BASE_DATE_TAG))
            for val in candidates:
                if val:
                    d = _parse_exif_date(str(val))
                    if d:
                        return d
    except Exception:
        pass
    return None


def detect_shoot_date(file_path: Path) -> ShotDate:
    # 1순위: EXIF (영상은 컨테이너 메타데이터)
    if file_path.suffix.lower() in MP4_EXTS:
        d = read_mp4_creation_date(file_path)
    else:
        d = _read_exif_date(file_path)
    if d:
        return ShotDate(d, DateSource.EXIF)

    # 2순위: 파일명 날짜 패턴
    d = _parse_from_filename(file_path.name)
    if d:
        return ShotDate(d, DateSource.FILENAME)

    # 3순위: 파일 생성일 (Windows: st_ctime), 추정 날짜
    try:
        return ShotDate(datetime.datetime.fromtimestamp(file_path.stat().st_ctime).date(), DateSource.CTIME)
    except Exception:
        return ShotDate(None, DateSource.NONE)


def get_shoot_date(file_path: Path) -> datetime.date | None:
    # 기존 호출부 호환용 래퍼 (날짜만 반환)
    return detect_shoot_date(file_path).date
