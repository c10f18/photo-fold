import datetime
from pathlib import Path
from app.core.exif_reader import get_shoot_date


FIXTURES = Path(__file__).parent / "fixtures"


def test_datetime_original() -> None:
    # DateTimeOriginal 있을 때 해당 날짜 반환
    result = get_shoot_date(FIXTURES / "sample_with_exif.jpg")
    assert result == datetime.date(2026, 1, 15)


def test_fallback_to_digitized() -> None:
    # DateTimeOriginal 없고 DateTimeDigitized 있을 때 폴백
    result = get_shoot_date(FIXTURES / "sample_digitized.jpg")
    assert result == datetime.date(2026, 2, 20)


def test_filename_parse() -> None:
    # EXIF 없고 파일명에 날짜 패턴 있을 때 파일명 파싱
    result = get_shoot_date(FIXTURES / "20260115_photo.jpg")
    assert result == datetime.date(2026, 1, 15)


def test_no_date_returns_none() -> None:
    # EXIF 없고 파일명에도 날짜 없을 때 None 반환
    result = get_shoot_date(FIXTURES / "sample_no_exif.jpg")
    assert result is None
