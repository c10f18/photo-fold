import os
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Callable
from app.core.exif_reader import DateSource, ShotDate, detect_shoot_date
from app.core.duplicate_handler import pick_date_owner


class ScanCancelled(Exception):
    # 사용자가 스캔을 취소했을 때 발생
    pass


@dataclass(frozen=True)
class FileStamp:
    # 변경 감지용 파일 식별값 (크기, 수정 시각)
    size: int
    mtime_ns: int


@dataclass(frozen=True)
class PhotoRecord:
    path: Path
    own: ShotDate       # 파일 자체에서 판정한 촬영일 (중복 그루핑 적용 전)
    stamp: FileStamp


@dataclass
class ScanDiff:
    added: list[Path]
    removed: list[Path]
    modified: list[Path]

    @property
    def changed(self) -> bool:
        return bool(self.added or self.removed or self.modified)


def list_files(source_dir: Path, exts: frozenset[str]) -> dict[Path, FileStamp]:
    # 소스 폴더를 재귀 탐색해 선택 확장자 파일의 (크기, 수정 시각) 목록 반환. EXIF는 읽지 않음
    result: dict[Path, FileStamp] = {}
    stack = [source_dir]
    while stack:
        current = stack.pop()
        try:
            with os.scandir(current) as it:
                for entry in it:
                    try:
                        if entry.is_dir(follow_symlinks=False):
                            stack.append(Path(entry.path))
                        elif entry.is_file() and os.path.splitext(entry.name)[1].lower() in exts:
                            st = entry.stat()
                            result[Path(entry.path)] = FileStamp(st.st_size, st.st_mtime_ns)
                    except OSError:
                        continue
        except OSError:
            continue
    return result


def read_records(
    paths: list[Path],
    stamps: dict[Path, FileStamp],
    progress_cb: Callable[[int, int], None] | None = None,
    cancel: threading.Event | None = None,
) -> list[PhotoRecord]:
    # 지정한 파일들의 촬영일을 판정해 레코드 생성 (개별 오류는 판정 불가로 두고 계속 진행)
    total = len(paths)
    records: list[PhotoRecord] = []
    for idx, path in enumerate(paths, 1):
        if cancel is not None and cancel.is_set():
            raise ScanCancelled()
        try:
            own = detect_shoot_date(path)
        except Exception:
            own = ShotDate(None, DateSource.NONE)
        records.append(PhotoRecord(path, own, stamps.get(path, FileStamp(0, 0))))
        if progress_cb is not None:
            progress_cb(idx, total)
    return records


def scan(
    source_dir: Path,
    exts: frozenset[str],
    progress_cb: Callable[[int, int], None] | None = None,
    cancel: threading.Event | None = None,
) -> list[PhotoRecord]:
    # 전체 스캔: 목록 조회 후 모든 파일의 촬영일 판정. 파일은 읽기만 함
    stamps = list_files(source_dir, exts)
    return read_records(sorted(stamps), stamps, progress_cb, cancel)


def diff_listing(prev: dict[Path, FileStamp], cur: dict[Path, FileStamp]) -> ScanDiff:
    # 이전 목록과 현재 목록 비교 (이름 변경/이동은 삭제 + 추가로 나타남)
    added = sorted(p for p in cur if p not in prev)
    removed = sorted(p for p in prev if p not in cur)
    modified = sorted(p for p in cur if p in prev and cur[p] != prev[p])
    return ScanDiff(added, removed, modified)


def effective_dates(
    records: list[PhotoRecord],
    group_duplicates: bool,
    tolerance_days: int,
) -> dict[Path, ShotDate]:
    # 중복 파일명 그루핑을 적용한 최종 촬영일 (같은 폴더의 원본만 대상, 날짜 출처도 원본을 따름)
    own = {r.path: r.own for r in records}
    if not group_duplicates:
        return dict(own)

    by_dir: dict[Path, dict[str, Path]] = {}
    for path in own:
        by_dir.setdefault(path.parent, {})[path.name] = path

    result: dict[Path, ShotDate] = {}
    for path, shot in own.items():
        owner = pick_date_owner(path, by_dir[path.parent], lambda p: own[p].date, tolerance_days)
        result[path] = shot if owner == path else own[owner]
    return result
