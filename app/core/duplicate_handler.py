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
    tolerance_days: int = 7,
) -> datetime.date | None:
    # 원본 파일 존재 시 날짜 순서 및 허용 범위 검증 후 동일 폴더 여부 결정
    base = get_base_name(file_path.name)
    if base == file_path.name or base not in all_files:
        return get_date_fn(file_path)

    base_date = get_date_fn(all_files[base])
    self_date = get_date_fn(file_path)

    # 원본(a.jpg)이 사본(a(1).jpg)보다 나중 날짜이면 별개 파일로 판단
    if base_date is None or self_date is None:
        return self_date if base_date is None else get_date_fn(all_files[base])
    if base_date > self_date:
        return self_date

    # 날짜 차이가 허용 범위 초과 시 독립 분류
    if (self_date - base_date).days > tolerance_days:
        return self_date

    return base_date
