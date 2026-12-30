import shutil
import logging
import time
import datetime
from dataclasses import dataclass
from pathlib import Path
from typing import Callable
from app.config import FolderEntry
from app.core.paths import get_data_dir
from app.core.date_utils import normalize_date
from app.core.plan import ExecutionPlan, FolderKind, Schedule, new_schedule_id


@dataclass
class OrganizerResult:
    total: int
    success: int
    error: int
    elapsed: float
    log_path: str


@dataclass(frozen=True)
class ExecuteOptions:
    delete_source: bool
    overwrite_duplicates: bool
    keep_empty_folders: bool


@dataclass(frozen=True)
class PlanHeader:
    # 계획 로그 헤더에 기록할 실행 설정
    source_dir: Path
    target_dir: Path
    level: int
    date_fmts: tuple[str, str, str]
    sep_block: str
    sep_range: str
    mode: str   # "복사" | "이동"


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
    s = normalize_date(entry.start_date)
    if s is None:
        return None, None
    e = normalize_date(entry.end_date) if entry.end_date else s
    if e is None:
        return None, None
    start = datetime.date.fromisoformat(s)
    end = datetime.date.fromisoformat(e)
    return start, end


def format_plan_log(plan: ExecutionPlan, header: PlanHeader) -> list[str]:
    # 실행 전에 남기는 가상 폴더 분류 정보. 중단되어도 어디까지 처리됐는지 처리 로그와 대조할 수 있음
    lines = [
        f"[PLAN] 시작 소스={header.source_dir} 타겟={header.target_dir} 모드={header.mode} 파일={len(plan.items)} 폴더={len(plan.folders)}",
        f"[PLAN] 설정 레벨={header.level} 형식={'/'.join(header.date_fmts[:header.level])} 블록구분자={header.sep_block} 범위구분자={header.sep_range}",
    ]
    for parts, photos in plan.folders:
        lines.append(f"[PLAN] 폴더 {Path(*parts)} ({len(photos)}개)")
        lines.extend(f"[PLAN]   {p}" for p in photos)
    lines.append("[PLAN] 끝")
    return lines


def _now() -> str:
    return datetime.datetime.now().strftime("%H:%M:%S")


def execute_plan(
    plan: ExecutionPlan,
    header: PlanHeader,
    options: ExecuteOptions,
    progress_cb: Callable[[int, int], None],
    log_cb: Callable[[str, bool], None],
    log_dir: Path | None = None,
) -> OrganizerResult:
    # 계획에 적힌 대로만 복사/이동함 (실행 시점에 날짜를 다시 판정하지 않음)
    start_time = time.time()
    log_dir = log_dir or get_data_dir() / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    log_path = log_dir / f"{ts}.log"

    file_handler = logging.FileHandler(str(log_path), encoding="utf-8")
    file_handler.setFormatter(logging.Formatter("%(message)s"))
    logger = logging.getLogger(f"organizer_{ts}_{id(file_handler)}")
    logger.setLevel(logging.DEBUG)
    logger.addHandler(file_handler)

    # 파일 처리 전에 계획 전체를 로그 파일에 기록, 화면에는 요약만 표시
    for line in format_plan_log(plan, header):
        logger.info(line)
    log_cb(f"[PLAN] 폴더 {len(plan.folders)}개, 파일 {len(plan.items)}개 (상세는 로그 파일 참조)", False)

    total = len(plan.items)
    success = 0
    error = 0
    written: set[Path] = set()   # 이번 실행에서 쓴 파일 (덮어쓰기 대상에서 제외)

    for idx, item in enumerate(plan.items, 1):
        progress_cb(idx, total)
        try:
            item.dest_dir.mkdir(parents=True, exist_ok=True)
            dest = item.dest_dir / item.src.name
            # 덮어쓰기는 실행 전부터 있던 파일에만 적용, 이번 실행에서 쓴 파일과 겹치면 항상 _1, _2 suffix
            if dest.exists() and not (options.overwrite_duplicates and dest not in written):
                dest = make_unique_path(item.dest_dir, item.src.name)
            if options.delete_source:
                shutil.move(str(item.src), str(dest))
            else:
                shutil.copy2(str(item.src), str(dest))
            written.add(dest)

            msg = f"[{_now()}] {item.src} → {dest}"
            logger.info(msg)
            log_cb(msg, False)
            success += 1
        except Exception as exc:
            err_msg = f"[{_now()}] 오류: {item.src} - {exc}"
            logger.error(err_msg)
            log_cb(err_msg, True)
            error += 1

    # 사진 없는 폴더 유지: 계획에 있는 빈 폴더만 생성 (타겟의 기존 폴더는 건드리지 않음)
    if options.keep_empty_folders:
        for parts, photos in plan.folders:
            if photos:
                continue
            folder = Path(header.target_dir).joinpath(*parts)
            try:
                folder.mkdir(parents=True, exist_ok=True)
                msg = f"[{_now()}] 빈 폴더 생성: {folder}"
                logger.info(msg)
                log_cb(msg, False)
            except Exception as exc:
                logger.warning(f"빈 폴더 생성 실패: {folder} - {exc}")

    elapsed = time.time() - start_time
    file_handler.close()
    logger.removeHandler(file_handler)

    return OrganizerResult(total=total, success=success, error=error, elapsed=elapsed, log_path=str(log_path))


def schedule_from_entry(entry: FolderEntry) -> Schedule | None:
    start, end = _parse_entry_dates(entry)
    if start is None or end is None:
        return None
    return Schedule(new_schedule_id(), FolderKind.EVENT, entry.folder_name, start, end)
