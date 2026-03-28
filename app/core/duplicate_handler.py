import re
import datetime
from pathlib import Path
from typing import Callable


# 파일명 끝 숫자 접미사 패턴: a(1).jpg, IMG(2).JPG 등
_SUFFIX_PAT: re.Pattern[str] = re.compile(r"\(\d+\)$")


def get_base_name(filename: str) -> str:
    # 파일명에서 마지막 (숫자) 접미사 제거 후 원본 파일명 반환
    p = Path(filename)
    stem = _SUFFIX_PAT.sub("", p.stem)
    return stem + p.suffix


def resolve_shoot_date(
    file_path: Path,
    all_files: dict[str, Path],
    get_date_fn: Callable[[Path], datetime.date | None],
) -> datetime.date | None:
    # 원본 파일 존재 시 원본의 촬영일 반환, 없으면 자신의 촬영일 반환
    base = get_base_name(file_path.name)
    if base != file_path.name and base in all_files:
        return get_date_fn(all_files[base])
    return get_date_fn(file_path)
