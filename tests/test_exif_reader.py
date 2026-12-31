import os
import datetime
import struct
import pytest
from pathlib import Path
from PIL import Image
from app.core.exif_reader import DATE_BASIS_MODIFIED, get_shoot_date, detect_shoot_date, DateSource, ShotDate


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


def test_no_date_uses_ctime_estimate() -> None:
    # EXIF 없고 파일명에도 날짜 없을 때 파일 생성일(추정)을 반환
    result = get_shoot_date(FIXTURES / "sample_no_exif.jpg")
    assert result == datetime.datetime.fromtimestamp((FIXTURES / "sample_no_exif.jpg").stat().st_ctime).date()


def test_no_date_falls_back_to_ctime_with_source() -> None:
    # EXIF/파일명 날짜가 없으면 파일 생성일(추정)을 ctime 출처로 반환
    result = detect_shoot_date(FIXTURES / "sample_no_exif.jpg")
    assert result.source == DateSource.CTIME
    assert result.date == datetime.datetime.fromtimestamp((FIXTURES / "sample_no_exif.jpg").stat().st_ctime).date()


def test_source_reflects_detection_path() -> None:
    assert detect_shoot_date(FIXTURES / "sample_with_exif.jpg") == ShotDate(datetime.date(2026, 1, 15), DateSource.EXIF)
    assert detect_shoot_date(FIXTURES / "20260115_photo.jpg") == ShotDate(datetime.date(2026, 1, 15), DateSource.FILENAME)


def test_missing_file_with_no_filename_date_is_none_source(tmp_path: Path) -> None:
    result = detect_shoot_date(tmp_path / "nothing_here.jpg")
    assert result == ShotDate(None, DateSource.NONE)


def test_png_exif_is_read_via_getexif(tmp_path: Path) -> None:
    # JPEG 외 포맷(PNG)의 EXIF도 읽음
    exif = Image.Exif()
    exif.get_ifd(0x8769)[0x9003] = "2025:07:04 10:00:00"
    f = tmp_path / "photo.png"
    Image.new("RGB", (4, 4)).save(f, exif=exif.tobytes())
    assert detect_shoot_date(f) == ShotDate(datetime.date(2025, 7, 4), DateSource.EXIF)


def test_heic_exif_is_read(tmp_path: Path) -> None:
    pillow_heif = pytest.importorskip("pillow_heif")
    exif = Image.Exif()
    exif.get_ifd(0x8769)[0x9003] = "2024:12:25 08:30:00"
    f = tmp_path / "photo.heic"
    pillow_heif.from_pillow(Image.new("RGB", (16, 16))).save(f, exif=exif.tobytes())
    assert detect_shoot_date(f) == ShotDate(datetime.date(2024, 12, 25), DateSource.EXIF)


def test_video_uses_container_metadata_before_filename(tmp_path: Path) -> None:
    utc = datetime.datetime(2026, 10, 31, 12, 0, tzinfo=datetime.timezone.utc)
    seconds = int((utc - datetime.datetime(1904, 1, 1, tzinfo=datetime.timezone.utc)).total_seconds())
    mvhd = struct.pack(">I4sB3xII", 8 + 4 + 8 + 80, b"mvhd", 0, seconds, seconds) + b"\x00" * 80
    f = tmp_path / "20200101_clip.mov"
    f.write_bytes(struct.pack(">I4s", 8 + len(mvhd), b"moov") + mvhd)
    result = detect_shoot_date(f)
    assert result == ShotDate(utc.astimezone().date(), DateSource.EXIF)


_XMP = '<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"><rdf:Description xmlns:xmp="http://ns.adobe.com/xap/1.0/" xmp:CreateDate="2026-11-20T15:28:00.472+09:00" xmp:ModifyDate="2026-11-22T10:00:00+09:00"/></rdf:RDF></x:xmpmeta>'


def _jpeg_with(path: Path, xmp: str | None = None, exif_modified: str | None = None) -> Path:
    exif = Image.Exif()
    if exif_modified:
        exif[0x0132] = exif_modified
    kwargs: dict = {"exif": exif.tobytes()}
    if xmp:
        kwargs["xmp"] = xmp.encode("utf-8")
    Image.new("RGB", (4, 4)).save(path, **kwargs)
    return path


def test_xmp_create_date_is_read_when_exif_dates_are_missing(tmp_path: Path) -> None:
    f = _jpeg_with(tmp_path / "a.jpg", xmp=_XMP)
    assert detect_shoot_date(f) == ShotDate(datetime.date(2026, 11, 20), DateSource.EXIF)


def test_xmp_create_date_wins_over_exif_modify_time(tmp_path: Path) -> None:
    # 편집으로 바뀐 EXIF DateTime(수정 시각)보다 XMP 생성일을 먼저 믿음
    f = _jpeg_with(tmp_path / "a.jpg", xmp=_XMP, exif_modified="2026:11:22 10:00:00")
    assert detect_shoot_date(f).date == datetime.date(2026, 11, 20)


def test_modified_basis_uses_file_mtime_even_when_metadata_exists(tmp_path: Path) -> None:
    f = _jpeg_with(tmp_path / "a.jpg", xmp=_XMP)
    stamp = datetime.datetime(2026, 11, 25, 9, 0).timestamp()
    os.utime(f, (stamp, stamp))
    assert detect_shoot_date(f, DATE_BASIS_MODIFIED) == ShotDate(datetime.date(2026, 11, 25), DateSource.MTIME)
