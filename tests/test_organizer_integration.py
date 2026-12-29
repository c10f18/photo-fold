"""
organizer 통합 테스트 - tests/testData/ 기반
테스트 시나리오:
    1. test_full_with_events       - 이벤트 설정, 중복 그루핑 ON, tolerance=7
    2. test_no_group_duplicates    - 중복 그루핑 OFF → 각자 날짜 폴더
    3. test_tolerance_boundary     - tolerance=6 시 7일 경계값 파일이 독립 분류
    4. test_ctime_fallback         - EXIF/파일명 날짜 없는 파일이 미분류 폴더로
    5. test_event_range_coverage   - 이벤트 범위 내 모든 파일이 이벤트 폴더로
    6. test_reverse_dup_independent- 역순 중복(원본이 더 최신)이 독립 분류
    7. test_no_events              - 이벤트 없을 때 일반 날짜 폴더로 분류
"""
import json
import datetime
import pytest
from pathlib import Path
from app.config import AppConfig, FolderEntry
from app.core.organizer import run_organize
from app.i18n import t
from tests.generate_testdata import TESTDATA_DIR, MANIFEST_PATH, FILE_SPECS

UNCLASSIFIED = t("folder_unclassified")

# 통합 테스트에서 사용할 전체 지원 확장자
_ALL_EXTS = [
    ".jpg", ".jpeg", ".png", ".mp4", ".heic", ".heif",
    ".tif", ".tiff", ".raw", ".cr2", ".nef", ".arw",
    ".dng", ".raf", ".orf", ".rw2", ".mov", ".avi", ".mkv", ".m4v",
]


def _load_manifest() -> dict:
    return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))


def _make_config(tmp_path: Path, group_duplicates: bool = True, tolerance: int = 7, with_events: bool = True) -> AppConfig:
    manifest = _load_manifest()
    entries = []
    if with_events:
        for ev in manifest["event_entries"]:
            entries.append(FolderEntry(start_date=ev["start"], end_date=ev["end"], folder_name=ev["name"]))
    return AppConfig(
        source_dir=str(TESTDATA_DIR),
        target_dir=str(tmp_path),
        delete_source=False,
        overwrite_duplicates=True,
        sep_block="_",
        sep_range="-",
        sep_text="_",
        folder_level=1,
        date_fmt_l1="yymmdd",
        group_duplicates=group_duplicates,
        dup_date_tolerance=tolerance,
        keep_empty_folders=False,
        selected_exts=_ALL_EXTS,
        folder_entries=entries,
    )


def _run(config: AppConfig) -> None:
    run_organize(config, progress_cb=lambda *_: None, log_cb=lambda *_: None)


def _assert_file_in(target_root: Path, folder: str, filename: str) -> None:
    expected = target_root / folder / filename
    assert expected.exists(), f"{filename} 이 {folder}/ 에 없음 (경로: {expected})"


# ─── 1. 전체 통합 테스트: 이벤트+그루핑 ON ───────────────────────────────────

def test_full_with_events(tmp_path: Path) -> None:
    config = _make_config(tmp_path, group_duplicates=True, tolerance=7, with_events=True)
    _run(config)

    manifest = _load_manifest()
    today_str = datetime.date.today().strftime("%y%m%d")

    for f in manifest["files"]:
        expected = f["expected_folder"]
        if expected == today_str:
            # 날짜를 알 수 없는 파일(ctime 추정)은 미분류 폴더로 감
            expected = UNCLASSIFIED
        _assert_file_in(tmp_path, expected, f["name"])


# ─── 2. 중복 그루핑 OFF → 각자 날짜 폴더 ────────────────────────────────────

def test_no_group_duplicates(tmp_path: Path) -> None:
    config = _make_config(tmp_path, group_duplicates=False, with_events=False)
    _run(config)

    dup_specs = [s for s in FILE_SPECS if s["cat"] in ("dup_close", "dup_far", "dup_reverse") and "expected_ng" in s]
    for s in dup_specs:
        _assert_file_in(tmp_path, s["expected_ng"], s["name"])


# ─── 3. tolerance 경계값 테스트 (tolerance=6 시 7일 파일 독립 분류) ───────────

def test_tolerance_boundary(tmp_path: Path) -> None:
    # tolerance=6 이면 7일 차이 파일(dup_close_c(1), dup_close_f(2))이 독립 분류됨
    config = _make_config(tmp_path, group_duplicates=True, tolerance=6, with_events=False)
    _run(config)

    # 7일 차이 → tolerance=6 초과 → 자신의 날짜 폴더
    _assert_file_in(tmp_path, "250908", "dup_close_c(1).jpg")   # 2025-09-08 독립
    _assert_file_in(tmp_path, "260317", "dup_close_f(2).jpg")   # 2026-03-17 독립

    # 6일 차이 → tolerance=6 이내 → 원본 날짜 폴더
    _assert_file_in(tmp_path, "260110", "dup_close_a(2).jpg")   # 2026-01-16, base=260110, 6일
    _assert_file_in(tmp_path, "251020", "dup_close_d(2).jpg")   # 2025-10-26, base=251020, 6일

    # 8일 차이 → 독립 (tolerance 상관 없이)
    _assert_file_in(tmp_path, "250809", "dup_far_e(1).jpg")


# ─── 4. st_ctime 폴백 테스트 ─────────────────────────────────────────────────

def test_ctime_fallback(tmp_path: Path) -> None:
    config = _make_config(tmp_path, group_duplicates=False, with_events=False)
    _run(config)

    ctime_files = ["no_date_photo_001.jpg", "no_date_photo_002.jpg",
                   "no_date_photo_003.jpg", "random_image_001.jpg", "random_image_002.jpg"]

    # 날짜를 알 수 없는 파일은 실행 날짜와 무관하게 타겟 루트의 미분류 폴더로 복사됨
    for fname in ctime_files:
        _assert_file_in(tmp_path, UNCLASSIFIED, fname)
    assert not (tmp_path / "unknown").exists()
    assert not (tmp_path / datetime.date.today().strftime("%y%m%d")).exists()


# ─── 5. 이벤트 범위 내 파일 전부 이벤트 폴더로 ─────────────────────────────

def test_event_range_coverage(tmp_path: Path) -> None:
    config = _make_config(tmp_path, group_duplicates=False, with_events=True)
    _run(config)

    # 일본여행 범위 (2026-01-01 ~ 2026-01-04) 파일
    japan_folder = "260101-260104_일본여행"
    for fname in ["event_japan_01.jpg", "event_japan_02.jpg", "event_japan_03.jpg", "event_japan_04.jpg"]:
        _assert_file_in(tmp_path, japan_folder, fname)

    # 이벤트 범위 밖 파일 → 일반 날짜 폴더
    _assert_file_in(tmp_path, "251231", "event_outside_01.jpg")
    _assert_file_in(tmp_path, "260105", "event_outside_02.jpg")
    _assert_file_in(tmp_path, "260217", "event_outside_03.jpg")

    # 제주도 범위 (2026-02-14 ~ 2026-02-16) 파일
    jeju_folder = "260214-260216_제주도"
    for fname in ["event_jeju_01.jpg", "event_jeju_02.jpg", "event_jeju_03.jpg"]:
        _assert_file_in(tmp_path, jeju_folder, fname)

    # 이벤트 범위 내 파일명/EXIF 구분 없이 이벤트 폴더로
    _assert_file_in(tmp_path, japan_folder, "IMG_20260101_newyear.jpg")   # 파일명 날짜
    _assert_file_in(tmp_path, jeju_folder,  "20260214_valentine.jpg")     # 파일명 날짜
    _assert_file_in(tmp_path, japan_folder, "normal_014.jpg" if False else "20260101_raw.arw")  # raw 파일


# ─── 6. 역순 중복 독립 분류 ─────────────────────────────────────────────────

def test_reverse_dup_independent(tmp_path: Path) -> None:
    config = _make_config(tmp_path, group_duplicates=True, tolerance=7, with_events=False)
    _run(config)

    # 원본이 사본보다 최신 → 사본은 자신의 날짜 폴더
    _assert_file_in(tmp_path, "260310", "dup_rev_a.jpg")
    _assert_file_in(tmp_path, "260105", "dup_rev_a(1).jpg")   # 독립
    _assert_file_in(tmp_path, "251220", "dup_rev_b.jpg")
    _assert_file_in(tmp_path, "251101", "dup_rev_b(1).jpg")   # 독립
    _assert_file_in(tmp_path, "250515", "dup_rev_c.jpg")
    _assert_file_in(tmp_path, "250210", "dup_rev_c(1).jpg")   # 독립


# ─── 7. 이벤트 없이 실행 시 일반 날짜 폴더 ──────────────────────────────────

def test_no_events(tmp_path: Path) -> None:
    config = _make_config(tmp_path, group_duplicates=False, with_events=False)
    _run(config)

    # 이벤트 설정 없으면 모두 날짜 폴더로 분류
    _assert_file_in(tmp_path, "260101", "event_japan_01.jpg")
    _assert_file_in(tmp_path, "260102", "event_japan_02.jpg")
    _assert_file_in(tmp_path, "260214", "event_jeju_01.jpg")

    # 이벤트 폴더가 생성되지 않아야 함
    assert not (tmp_path / "260101-260104_일본여행").exists(), "이벤트 미설정인데 이벤트 폴더 생성됨"
    assert not (tmp_path / "260214-260216_제주도").exists(), "이벤트 미설정인데 이벤트 폴더 생성됨"


# ─── 8. 다양한 확장자 파일 처리 확인 ────────────────────────────────────────

def test_various_extensions(tmp_path: Path) -> None:
    config = _make_config(tmp_path, group_duplicates=False, with_events=False)
    _run(config)

    ext_checks = [
        ("250501", "20250501_clip.mp4"),
        ("250602", "20250602_clip.mov"),
        ("250703", "20250703_clip.avi"),
        ("251001", "20251001_raw.cr2"),
        ("251101", "20251101_raw.nef"),
        ("250415", "20250415_photo.heic"),
        ("250315", "20250315_photo.png"),
        ("250115", "20250115_photo.jpeg"),
    ]
    for folder, fname in ext_checks:
        _assert_file_in(tmp_path, folder, fname)


# ─── 9. 파일명 날짜 패턴 추출 확인 ──────────────────────────────────────────

def test_filename_date_extraction(tmp_path: Path) -> None:
    config = _make_config(tmp_path, group_duplicates=False, with_events=False)
    _run(config)

    fname_checks = [
        ("250610", "20250610_beach.jpg"),
        ("251224", "20251224_christmas.jpg"),
        ("250920", "20250920_autumn.jpg"),
        ("250315", "20250315_spring.jpg"),
    ]
    for folder, fname in fname_checks:
        _assert_file_in(tmp_path, folder, fname)


# ─── 10. total/success 카운트 확인 ───────────────────────────────────────────

def test_result_counts(tmp_path: Path) -> None:
    config = _make_config(tmp_path, group_duplicates=True, tolerance=7, with_events=True)
    result = run_organize(config, progress_cb=lambda *_: None, log_cb=lambda *_: None)

    assert result.total == 100
    assert result.success == 100
    assert result.error == 0
