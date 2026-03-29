import shutil
import logging
import time
import datetime
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Callable
from app.config import AppConfig, FolderEntry
from app.core.date_utils import normalize_date, format_date_component
from app.core.exif_reader import get_shoot_date, SUPPORTED_EXTS
from app.core.duplicate_handler import get_base_name, resolve_shoot_date


@dataclass
class OrganizerResult:
    total: int
    success: int
    error: int
    elapsed: float
    log_path: str


def make_unique_path(target_dir: Path, filename: str) -> Path:
    # 동일 파일명 충돌 시 stem_1.ext 형식으로 유니크 경로 반환
    p = Path(filename)
    stem, ext = p.stem, p.suffix
    candidate = target_dir / filename
    idx = 1
    while candidate.exists():
        candidate = target_dir / f"{stem}_{idx}{ext}"
        idx += 1
    return candidate


def _parse_entry_dates(entry: FolderEntry) -> tuple[datetime.date | None, datetime.date | None]:
    from app.core.date_utils import normalize_date as nd
    s = nd(entry.start_date)
    if s is None:
        return None, None
    e = nd(entry.end_date) if entry.end_date else s
    if e is None:
        return None, None
    start = datetime.date.fromisoformat(s)
    end = datetime.date.fromisoformat(e)
    return start, end


def _has_day_format(fmt: str) -> bool:
    # 날짜 형식에 일(d) 컴포넌트 포함 여부 확인
    return "d" in fmt


def _format_event_folder_name(entry: FolderEntry, start: datetime.date, end: datetime.date, config: AppConfig) -> str:
    # 이벤트 폴더명: 날짜범위(최하위레벨 포맷) + sep_block + folder_name
    fmt_map = {1: config.date_fmt_l1, 2: config.date_fmt_l2, 3: config.date_fmt_l3}
    deepest_fmt = fmt_map.get(config.folder_level, config.date_fmt_l1)
    start_str = format_date_component(start, deepest_fmt)
    if start == end:
        date_prefix = start_str
    else:
        end_str = format_date_component(end, deepest_fmt)
        date_prefix = f"{start_str}{config.sep_range}{end_str}"
    if entry.folder_name:
        return f"{date_prefix}{config.sep_block}{entry.folder_name}"
    return date_prefix


def build_target_path(shoot_date: datetime.date | None, config: AppConfig) -> Path:
    target_root = Path(config.target_dir)
    if shoot_date is None:
        return target_root / "unknown"

    # 최하위 레벨 날짜 형식에 일(day) 컴포넌트가 있을 때만 이벤트 폴더 적용
    fmt_map = {1: config.date_fmt_l1, 2: config.date_fmt_l2, 3: config.date_fmt_l3}
    deepest_fmt = fmt_map.get(config.folder_level, config.date_fmt_l1)
    if _has_day_format(deepest_fmt):
        for entry in config.folder_entries:
            start, end = _parse_entry_dates(entry)
            if start is None or end is None:
                continue
            if start <= shoot_date <= end:
                # 이벤트 폴더는 최하위 날짜 레벨 대체
                parent = _build_date_parent(shoot_date, config)
                return parent / _format_event_folder_name(entry, start, end, config)

    # 날짜 폴더 구성
    return _build_date_folder(shoot_date, config)


def _build_date_parent(shoot_date: datetime.date, config: AppConfig) -> Path:
    # 이벤트 폴더의 부모 날짜 경로 구성 (최하위 레벨 제외)
    target_root = Path(config.target_dir)
    if config.folder_level == 1:
        return target_root
    if config.folder_level == 2:
        l1 = format_date_component(shoot_date, config.date_fmt_l1)
        return target_root / l1
    # level 3
    l1 = format_date_component(shoot_date, config.date_fmt_l1)
    l2 = format_date_component(shoot_date, config.date_fmt_l2)
    return target_root / l1 / l2


def _build_date_folder(shoot_date: datetime.date, config: AppConfig) -> Path:
    # 날짜 기반 폴더 경로 구성
    target_root = Path(config.target_dir)
    l1 = format_date_component(shoot_date, config.date_fmt_l1)
    if config.folder_level == 1:
        return target_root / l1
    l2 = format_date_component(shoot_date, config.date_fmt_l2)
    if config.folder_level == 2:
        return target_root / l1 / l2
    l3 = format_date_component(shoot_date, config.date_fmt_l3)
    return target_root / l1 / l2 / l3


def run_organize(
    config: AppConfig,
    progress_cb: Callable[[int, int], None],
    log_cb: Callable[[str, bool], None],
) -> OrganizerResult:
    start_time = time.time()

    # 로그 파일 경로 설정 (exe 위치 기준)
    exe_dir = Path(os.path.dirname(os.path.abspath(__file__))).parent.parent
    log_dir = exe_dir / "logs"
    log_dir.mkdir(exist_ok=True)
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    log_path = log_dir / f"{ts}.log"

    file_handler = logging.FileHandler(str(log_path), encoding="utf-8")
    file_handler.setFormatter(logging.Formatter("%(message)s"))
    logger = logging.getLogger(f"organizer_{ts}")
    logger.setLevel(logging.DEBUG)
    logger.addHandler(file_handler)

    # 소스 폴더 재귀 스캔 (선택된 확장자만)
    source_root = Path(config.source_dir)
    selected_exts = frozenset(config.selected_exts)
    files: list[Path] = [
        p for p in source_root.rglob("*")
        if p.is_file() and p.suffix.lower() in selected_exts
    ]

    total = len(files)
    success = 0
    error = 0

    # 중복 처리를 위한 all_files dict 구성
    all_files: dict[str, Path] = {f.name: f for f in files}

    for idx, file_path in enumerate(files, 1):
        progress_cb(idx, total)
        try:
            # 촬영일 결정
            if config.group_duplicates:
                shoot_date = resolve_shoot_date(file_path, all_files, get_shoot_date, config.dup_date_tolerance)
            else:
                shoot_date = get_shoot_date(file_path)

            target_dir = build_target_path(shoot_date, config)
            target_dir.mkdir(parents=True, exist_ok=True)
            dest = target_dir / file_path.name if config.overwrite_duplicates else make_unique_path(target_dir, file_path.name)

            if config.delete_source:
                shutil.move(str(file_path), str(dest))
                action = "이동"
            else:
                shutil.copy2(str(file_path), str(dest))
                action = "복사"

            msg = f"[{datetime.datetime.now().strftime('%H:%M:%S')}] {file_path} → {dest}"
            logger.info(msg)
            log_cb(msg, False)
            success += 1

        except Exception as exc:
            err_msg = f"[{datetime.datetime.now().strftime('%H:%M:%S')}] 오류: {file_path} - {exc}"
            logger.error(err_msg)
            log_cb(err_msg, True)
            error += 1

    # 빈 폴더 삭제 (keep_empty_folders=False 일 때)
    if not config.keep_empty_folders:
        target_root = Path(config.target_dir)
        for dirpath, dirnames, filenames in os.walk(str(target_root), topdown=False):
            folder = Path(dirpath)
            if folder == target_root:
                continue
            photo_files = [f for f in filenames if Path(f).suffix.lower() in selected_exts]
            if not photo_files and not list(folder.iterdir()):
                try:
                    folder.rmdir()
                    msg = f"[{datetime.datetime.now().strftime('%H:%M:%S')}] 빈 폴더 삭제: {folder}"
                    logger.info(msg)
                    log_cb(msg, False)
                except Exception as exc:
                    logger.warning(f"빈 폴더 삭제 실패: {folder} - {exc}")

    elapsed = time.time() - start_time
    file_handler.close()
    logger.removeHandler(file_handler)

    return OrganizerResult(
        total=total,
        success=success,
        error=error,
        elapsed=elapsed,
        log_path=str(log_path),
    )
