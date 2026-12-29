import struct
import datetime
from pathlib import Path
from app.core.video_meta import read_mp4_creation_date

_EPOCH = datetime.datetime(1904, 1, 1, tzinfo=datetime.timezone.utc)


def _atom(typ: bytes, payload: bytes) -> bytes:
    return struct.pack(">I4s", 8 + len(payload), typ) + payload


def _mvhd(seconds: int, version: int = 0) -> bytes:
    if version == 1:
        body = struct.pack(">B3xQQ", 1, seconds, seconds)
    else:
        body = struct.pack(">B3xII", 0, seconds, seconds)
    return _atom(b"mvhd", body + b"\x00" * 80)


def _to_seconds(dt: datetime.datetime) -> int:
    return int((dt - _EPOCH).total_seconds())


def _write_mp4(path: Path, seconds: int, version: int = 0, moov_last: bool = True) -> Path:
    ftyp = _atom(b"ftyp", b"isom\x00\x00\x02\x00isom")
    mdat = _atom(b"mdat", b"\x00" * 1000)
    moov = _atom(b"moov", _mvhd(seconds, version))
    path.write_bytes(ftyp + (mdat + moov if moov_last else moov + mdat))
    return path


def test_reads_creation_date_converted_to_local_date(tmp_path: Path) -> None:
    # UTC로 저장된 생성 시각을 로컬 시간대 날짜로 변환해 반환
    utc = datetime.datetime(2026, 10, 31, 23, 30, tzinfo=datetime.timezone.utc)
    f = _write_mp4(tmp_path / "a.mp4", _to_seconds(utc))
    assert read_mp4_creation_date(f) == utc.astimezone().date()


def test_moov_before_and_after_mdat(tmp_path: Path) -> None:
    utc = datetime.datetime(2026, 5, 10, 12, 0, tzinfo=datetime.timezone.utc)
    sec = _to_seconds(utc)
    first = _write_mp4(tmp_path / "first.mov", sec, moov_last=False)
    last = _write_mp4(tmp_path / "last.mov", sec, moov_last=True)
    assert read_mp4_creation_date(first) == read_mp4_creation_date(last) == utc.astimezone().date()


def test_version1_64bit_time(tmp_path: Path) -> None:
    utc = datetime.datetime(2025, 3, 3, 12, 0, tzinfo=datetime.timezone.utc)
    f = _write_mp4(tmp_path / "v1.mp4", _to_seconds(utc), version=1)
    assert read_mp4_creation_date(f) == utc.astimezone().date()


def test_zero_or_ancient_value_is_invalid(tmp_path: Path) -> None:
    assert read_mp4_creation_date(_write_mp4(tmp_path / "zero.mp4", 0)) is None
    old = _to_seconds(datetime.datetime(1980, 1, 1, tzinfo=datetime.timezone.utc))
    assert read_mp4_creation_date(_write_mp4(tmp_path / "old.mp4", old)) is None


def test_broken_or_missing_files_return_none(tmp_path: Path) -> None:
    truncated = tmp_path / "cut.mp4"
    truncated.write_bytes(_atom(b"ftyp", b"isom")[:5])
    garbage = tmp_path / "junk.mp4"
    garbage.write_bytes(b"\xff" * 64)
    assert read_mp4_creation_date(truncated) is None
    assert read_mp4_creation_date(garbage) is None
    assert read_mp4_creation_date(tmp_path / "missing.mp4") is None
