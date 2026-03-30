#!/usr/bin/env python3
"""
tests/testData/ 에 테스트용 더미 파일 100개 생성 및 manifest.json 저장

실행 방법:
    python tests/generate_testdata.py

생성 파일 구성:
    A. 일반 EXIF JPEG/TIFF          (22개) - EXIF DateTimeOriginal 포함
    B. 중복 - 날짜 근접 7일 이내     (15개) - group_duplicates 시 원본 날짜로 통합
    C. 중복 - 날짜 초과 7일 초과     (10개) - tolerance 초과로 독립 분류
    D. 중복 - 역순 원본이 더 최신     (6개)  - 원본 > 사본 날짜 → 독립 분류
    E. EXIF 없음, 파일명 날짜 패턴   (10개) - 2순위: 파일명 날짜 추출
    F. EXIF 없음, 파일명 날짜 없음   (5개)  - 3순위: st_ctime 폴백
    G. 이벤트 폴더 범위 테스트       (10개) - 범위 내/외 이벤트 폴더 분류
    H. 다양한 확장자 더미 파일        (22개) - mp4/mov/cr2/nef 등
"""
import json
import datetime
from pathlib import Path

import piexif
from PIL import Image

TESTDATA_DIR = Path(__file__).parent / "testData"
MANIFEST_PATH = TESTDATA_DIR / "manifest.json"

# 통합 테스트에서 사용할 이벤트 폴더 설정
EVENT_ENTRIES = [
    {"start": "2026-01-01", "end": "2026-01-04", "name": "일본여행"},
    {"start": "2026-02-14", "end": "2026-02-16", "name": "제주도"},
]

# F그룹: st_ctime 폴백 → 생성 시점(오늘) 날짜
_today_str = datetime.date.today().strftime("%y%m%d")

# ─── 파일 스펙 ────────────────────────────────────────────────────────────────
# name        : 파일명
# cat         : 카테고리
# shoot       : EXIF DateTimeOriginal (YYYY-MM-DD or None)
# create      : EXIF DateTime=파일생성일 (YYYY-MM-DD or None)
# expected    : 예상 폴더명 (level=1, yymmdd, 이벤트 설정 포함)
# expected_ng : group_duplicates=False 시 예상 폴더명 (dup 그룹 전용)
# ext_type    : jpeg | tiff | jpeg_no_exif | png_no_exif | dummy

FILE_SPECS: list[dict] = [
    # ══ A. 일반 EXIF JPEG/TIFF (22개) ═══════════════════════════════════════
    {"name": "normal_001.jpg",  "cat": "normal", "shoot": "2025-01-15", "create": "2025-01-15", "expected": "250115",                 "ext_type": "jpeg"},
    {"name": "normal_002.jpg",  "cat": "normal", "shoot": "2025-02-20", "create": "2025-02-20", "expected": "250220",                 "ext_type": "jpeg"},
    {"name": "normal_003.jpg",  "cat": "normal", "shoot": "2025-03-05", "create": "2025-03-06", "expected": "250305",                 "ext_type": "jpeg"},
    {"name": "normal_004.jpg",  "cat": "normal", "shoot": "2025-04-10", "create": "2025-04-10", "expected": "250410",                 "ext_type": "jpeg"},
    {"name": "normal_005.jpg",  "cat": "normal", "shoot": "2025-05-22", "create": "2025-05-23", "expected": "250522",                 "ext_type": "jpeg"},
    {"name": "normal_006.jpg",  "cat": "normal", "shoot": "2025-06-14", "create": "2025-06-14", "expected": "250614",                 "ext_type": "jpeg"},
    {"name": "normal_007.jpg",  "cat": "normal", "shoot": "2025-07-04", "create": "2025-07-04", "expected": "250704",                 "ext_type": "jpeg"},
    {"name": "normal_008.jpg",  "cat": "normal", "shoot": "2025-08-17", "create": "2025-08-17", "expected": "250817",                 "ext_type": "jpeg"},
    {"name": "normal_009.jpg",  "cat": "normal", "shoot": "2025-09-30", "create": "2025-09-30", "expected": "250930",                 "ext_type": "jpeg"},
    {"name": "normal_010.jpg",  "cat": "normal", "shoot": "2025-10-11", "create": "2025-10-11", "expected": "251011",                 "ext_type": "jpeg"},
    {"name": "normal_011.jpg",  "cat": "normal", "shoot": "2025-11-25", "create": "2025-11-26", "expected": "251125",                 "ext_type": "jpeg"},
    {"name": "normal_012.jpg",  "cat": "normal", "shoot": "2025-12-03", "create": "2025-12-03", "expected": "251203",                 "ext_type": "jpeg"},
    {"name": "normal_013.jpg",  "cat": "normal", "shoot": "2026-01-08", "create": "2026-01-08", "expected": "260108",                 "ext_type": "jpeg"},
    {"name": "normal_014.jpg",  "cat": "normal", "shoot": "2026-02-14", "create": "2026-02-14", "expected": "260214-260216_제주도",   "ext_type": "jpeg"},
    {"name": "normal_015.jpg",  "cat": "normal", "shoot": "2026-03-01", "create": "2026-03-01", "expected": "260301",                 "ext_type": "jpeg"},
    {"name": "normal_016.jpg",  "cat": "normal", "shoot": "2024-12-25", "create": "2024-12-25", "expected": "241225",                 "ext_type": "jpeg"},
    {"name": "normal_017.jpg",  "cat": "normal", "shoot": "2024-11-11", "create": "2024-11-11", "expected": "241111",                 "ext_type": "jpeg"},
    {"name": "normal_018.jpg",  "cat": "normal", "shoot": "2024-10-31", "create": "2024-10-31", "expected": "241031",                 "ext_type": "jpeg"},
    {"name": "normal_019.jpg",  "cat": "normal", "shoot": "2024-09-15", "create": "2024-09-15", "expected": "240915",                 "ext_type": "jpeg"},
    {"name": "normal_020.jpg",  "cat": "normal", "shoot": "2024-08-20", "create": "2024-08-20", "expected": "240820",                 "ext_type": "jpeg"},
    # TIFF: Pillow _getexif()이 JPEG 전용이라 EXIF 미지원 → 파일명 날짜 사용
    {"name": "20250425_normal.tiff", "cat": "normal", "shoot": None, "create": None, "expected": "250425", "ext_type": "dummy"},
    {"name": "20250808_normal.tiff", "cat": "normal", "shoot": None, "create": None, "expected": "250808", "ext_type": "dummy"},

    # ══ B. 중복 - 날짜 근접 ≤7일 (15개) ════════════════════════════════════════
    # group_duplicates=True 시 expected(원본날짜), False 시 expected_ng(자신날짜)
    {"name": "dup_close_a.jpg",    "cat": "dup_close", "shoot": "2026-01-10", "create": "2026-01-10", "expected": "260110",  "expected_ng": "260110", "ext_type": "jpeg"},
    {"name": "dup_close_a(1).jpg", "cat": "dup_close", "shoot": "2026-01-13", "create": "2026-01-13", "expected": "260110",  "expected_ng": "260113", "ext_type": "jpeg"},  # 3일
    {"name": "dup_close_a(2).jpg", "cat": "dup_close", "shoot": "2026-01-16", "create": "2026-01-16", "expected": "260110",  "expected_ng": "260116", "ext_type": "jpeg"},  # 6일
    {"name": "dup_close_b.jpg",    "cat": "dup_close", "shoot": "2026-02-05", "create": "2026-02-05", "expected": "260205",  "expected_ng": "260205", "ext_type": "jpeg"},
    {"name": "dup_close_b(1).jpg", "cat": "dup_close", "shoot": "2026-02-10", "create": "2026-02-10", "expected": "260205",  "expected_ng": "260210", "ext_type": "jpeg"},  # 5일
    {"name": "dup_close_c.jpg",    "cat": "dup_close", "shoot": "2025-09-01", "create": "2025-09-01", "expected": "250901",  "expected_ng": "250901", "ext_type": "jpeg"},
    {"name": "dup_close_c(1).jpg", "cat": "dup_close", "shoot": "2025-09-08", "create": "2025-09-08", "expected": "250901",  "expected_ng": "250908", "ext_type": "jpeg"},  # 7일 경계값
    {"name": "dup_close_d.jpg",    "cat": "dup_close", "shoot": "2025-10-20", "create": "2025-10-20", "expected": "251020",  "expected_ng": "251020", "ext_type": "jpeg"},
    {"name": "dup_close_d(1).jpg", "cat": "dup_close", "shoot": "2025-10-24", "create": "2025-10-24", "expected": "251020",  "expected_ng": "251024", "ext_type": "jpeg"},  # 4일
    {"name": "dup_close_d(2).jpg", "cat": "dup_close", "shoot": "2025-10-26", "create": "2025-10-26", "expected": "251020",  "expected_ng": "251026", "ext_type": "jpeg"},  # 6일
    {"name": "dup_close_e.jpg",    "cat": "dup_close", "shoot": "2025-12-25", "create": "2025-12-25", "expected": "251225",  "expected_ng": "251225", "ext_type": "jpeg"},
    {"name": "dup_close_e(1).jpg", "cat": "dup_close", "shoot": "2025-12-28", "create": "2025-12-28", "expected": "251225",  "expected_ng": "251228", "ext_type": "jpeg"},  # 3일
    {"name": "dup_close_f.jpg",    "cat": "dup_close", "shoot": "2026-03-10", "create": "2026-03-10", "expected": "260310",  "expected_ng": "260310", "ext_type": "jpeg"},
    {"name": "dup_close_f(1).jpg", "cat": "dup_close", "shoot": "2026-03-15", "create": "2026-03-15", "expected": "260310",  "expected_ng": "260315", "ext_type": "jpeg"},  # 5일
    {"name": "dup_close_f(2).jpg", "cat": "dup_close", "shoot": "2026-03-17", "create": "2026-03-17", "expected": "260310",  "expected_ng": "260317", "ext_type": "jpeg"},  # 7일 경계값

    # ══ C. 중복 - 날짜 초과 >7일 (10개) ════════════════════════════════════════
    {"name": "dup_far_a.jpg",    "cat": "dup_far", "shoot": "2025-01-01", "create": "2025-01-01", "expected": "250101", "ext_type": "jpeg"},
    {"name": "dup_far_a(1).jpg", "cat": "dup_far", "shoot": "2025-01-15", "create": "2025-01-15", "expected": "250115", "ext_type": "jpeg"},  # 14일 → 독립
    {"name": "dup_far_b.jpg",    "cat": "dup_far", "shoot": "2025-03-01", "create": "2025-03-01", "expected": "250301", "ext_type": "jpeg"},
    {"name": "dup_far_b(1).jpg", "cat": "dup_far", "shoot": "2025-04-20", "create": "2025-04-20", "expected": "250420", "ext_type": "jpeg"},  # 50일 → 독립
    {"name": "dup_far_c.jpg",    "cat": "dup_far", "shoot": "2025-06-01", "create": "2025-06-01", "expected": "250601", "ext_type": "jpeg"},
    {"name": "dup_far_c(1).jpg", "cat": "dup_far", "shoot": "2025-07-20", "create": "2025-07-20", "expected": "250720", "ext_type": "jpeg"},  # 49일 → 독립
    {"name": "dup_far_d.jpg",    "cat": "dup_far", "shoot": "2024-12-01", "create": "2024-12-01", "expected": "241201", "ext_type": "jpeg"},
    {"name": "dup_far_d(1).jpg", "cat": "dup_far", "shoot": "2025-01-20", "create": "2025-01-20", "expected": "250120", "ext_type": "jpeg"},  # 50일 → 독립
    {"name": "dup_far_e.jpg",    "cat": "dup_far", "shoot": "2025-08-01", "create": "2025-08-01", "expected": "250801", "ext_type": "jpeg"},
    {"name": "dup_far_e(1).jpg", "cat": "dup_far", "shoot": "2025-08-09", "create": "2025-08-09", "expected": "250809", "ext_type": "jpeg"},  # 8일(경계+1) → 독립

    # ══ D. 중복 - 역순: 원본이 더 나중 날짜 (6개) ═══════════════════════════
    {"name": "dup_rev_a.jpg",    "cat": "dup_reverse", "shoot": "2026-03-10", "create": "2026-03-10", "expected": "260310", "ext_type": "jpeg"},
    {"name": "dup_rev_a(1).jpg", "cat": "dup_reverse", "shoot": "2026-01-05", "create": "2026-01-05", "expected": "260105", "ext_type": "jpeg"},  # 사본이 더 오래됨 → 독립
    {"name": "dup_rev_b.jpg",    "cat": "dup_reverse", "shoot": "2025-12-20", "create": "2025-12-20", "expected": "251220", "ext_type": "jpeg"},
    {"name": "dup_rev_b(1).jpg", "cat": "dup_reverse", "shoot": "2025-11-01", "create": "2025-11-01", "expected": "251101", "ext_type": "jpeg"},  # 사본이 더 오래됨 → 독립
    {"name": "dup_rev_c.jpg",    "cat": "dup_reverse", "shoot": "2025-05-15", "create": "2025-05-15", "expected": "250515", "ext_type": "jpeg"},
    {"name": "dup_rev_c(1).jpg", "cat": "dup_reverse", "shoot": "2025-02-10", "create": "2025-02-10", "expected": "250210", "ext_type": "jpeg"},  # 사본이 더 오래됨 → 독립

    # ══ E. EXIF 없음, 파일명 날짜 패턴 (10개) ══════════════════════════════
    {"name": "20250610_beach.jpg",       "cat": "no_exif_fname", "shoot": None, "create": None, "expected": "250610",               "ext_type": "jpeg_no_exif"},
    {"name": "20251224_christmas.jpg",   "cat": "no_exif_fname", "shoot": None, "create": None, "expected": "251224",               "ext_type": "jpeg_no_exif"},
    {"name": "IMG_20260101_newyear.jpg", "cat": "no_exif_fname", "shoot": None, "create": None, "expected": "260101-260104_일본여행", "ext_type": "jpeg_no_exif"},
    {"name": "20250920_autumn.jpg",      "cat": "no_exif_fname", "shoot": None, "create": None, "expected": "250920",               "ext_type": "jpeg_no_exif"},
    {"name": "20250315_spring.jpg",      "cat": "no_exif_fname", "shoot": None, "create": None, "expected": "250315",               "ext_type": "jpeg_no_exif"},
    {"name": "20250720_summer.jpg",      "cat": "no_exif_fname", "shoot": None, "create": None, "expected": "250720",               "ext_type": "jpeg_no_exif"},
    {"name": "20251115_fall.jpg",        "cat": "no_exif_fname", "shoot": None, "create": None, "expected": "251115",               "ext_type": "jpeg_no_exif"},
    {"name": "20260214_valentine.jpg",   "cat": "no_exif_fname", "shoot": None, "create": None, "expected": "260214-260216_제주도",  "ext_type": "jpeg_no_exif"},
    {"name": "20250501_labor.jpg",       "cat": "no_exif_fname", "shoot": None, "create": None, "expected": "250501",               "ext_type": "jpeg_no_exif"},
    {"name": "20250808_summer2.jpg",     "cat": "no_exif_fname", "shoot": None, "create": None, "expected": "250808",               "ext_type": "jpeg_no_exif"},

    # ══ F. EXIF 없음, 파일명 날짜 없음 → st_ctime 폴백 (5개) ═══════════════
    {"name": "no_date_photo_001.jpg", "cat": "no_exif_ctime", "shoot": None, "create": None, "expected": _today_str, "ext_type": "jpeg_no_exif"},
    {"name": "no_date_photo_002.jpg", "cat": "no_exif_ctime", "shoot": None, "create": None, "expected": _today_str, "ext_type": "jpeg_no_exif"},
    {"name": "no_date_photo_003.jpg", "cat": "no_exif_ctime", "shoot": None, "create": None, "expected": _today_str, "ext_type": "jpeg_no_exif"},
    {"name": "random_image_001.jpg",  "cat": "no_exif_ctime", "shoot": None, "create": None, "expected": _today_str, "ext_type": "jpeg_no_exif"},
    {"name": "random_image_002.jpg",  "cat": "no_exif_ctime", "shoot": None, "create": None, "expected": _today_str, "ext_type": "jpeg_no_exif"},

    # ══ G. 이벤트 폴더 범위 테스트 (10개) ══════════════════════════════════
    {"name": "event_japan_01.jpg",  "cat": "event_range",   "shoot": "2026-01-01", "create": "2026-01-01", "expected": "260101-260104_일본여행", "ext_type": "jpeg"},
    {"name": "event_japan_02.jpg",  "cat": "event_range",   "shoot": "2026-01-02", "create": "2026-01-02", "expected": "260101-260104_일본여행", "ext_type": "jpeg"},
    {"name": "event_japan_03.jpg",  "cat": "event_range",   "shoot": "2026-01-03", "create": "2026-01-03", "expected": "260101-260104_일본여행", "ext_type": "jpeg"},
    {"name": "event_japan_04.jpg",  "cat": "event_range",   "shoot": "2026-01-04", "create": "2026-01-04", "expected": "260101-260104_일본여행", "ext_type": "jpeg"},
    {"name": "event_jeju_01.jpg",   "cat": "event_range",   "shoot": "2026-02-14", "create": "2026-02-14", "expected": "260214-260216_제주도",   "ext_type": "jpeg"},
    {"name": "event_jeju_02.jpg",   "cat": "event_range",   "shoot": "2026-02-15", "create": "2026-02-15", "expected": "260214-260216_제주도",   "ext_type": "jpeg"},
    {"name": "event_jeju_03.jpg",   "cat": "event_range",   "shoot": "2026-02-16", "create": "2026-02-16", "expected": "260214-260216_제주도",   "ext_type": "jpeg"},
    {"name": "event_outside_01.jpg","cat": "event_outside", "shoot": "2025-12-31", "create": "2025-12-31", "expected": "251231",                 "ext_type": "jpeg"},
    {"name": "event_outside_02.jpg","cat": "event_outside", "shoot": "2026-01-05", "create": "2026-01-05", "expected": "260105",                 "ext_type": "jpeg"},
    {"name": "event_outside_03.jpg","cat": "event_outside", "shoot": "2026-02-17", "create": "2026-02-17", "expected": "260217",                 "ext_type": "jpeg"},

    # ══ H. 다양한 확장자 더미 파일 (22개) ══════════════════════════════════
    # Video (파일명 날짜 패턴)
    {"name": "20250501_clip.mp4",   "cat": "ext_video", "shoot": None, "create": None, "expected": "250501",                 "ext_type": "dummy"},
    {"name": "20250602_clip.mov",   "cat": "ext_video", "shoot": None, "create": None, "expected": "250602",                 "ext_type": "dummy"},
    {"name": "20250703_clip.avi",   "cat": "ext_video", "shoot": None, "create": None, "expected": "250703",                 "ext_type": "dummy"},
    {"name": "20250804_clip.mkv",   "cat": "ext_video", "shoot": None, "create": None, "expected": "250804",                 "ext_type": "dummy"},
    {"name": "20250905_clip.m4v",   "cat": "ext_video", "shoot": None, "create": None, "expected": "250905",                 "ext_type": "dummy"},
    {"name": "20251005_clip.mp4",   "cat": "ext_video", "shoot": None, "create": None, "expected": "251005",                 "ext_type": "dummy"},
    {"name": "20260101_event.mp4",  "cat": "ext_video", "shoot": None, "create": None, "expected": "260101-260104_일본여행", "ext_type": "dummy"},  # 이벤트 범위 내
    # RAW
    {"name": "20251001_raw.cr2",    "cat": "ext_raw",   "shoot": None, "create": None, "expected": "251001",                 "ext_type": "dummy"},
    {"name": "20251101_raw.nef",    "cat": "ext_raw",   "shoot": None, "create": None, "expected": "251101",                 "ext_type": "dummy"},
    {"name": "20251201_raw.raf",    "cat": "ext_raw",   "shoot": None, "create": None, "expected": "251201",                 "ext_type": "dummy"},
    {"name": "20260201_raw.dng",    "cat": "ext_raw",   "shoot": None, "create": None, "expected": "260201",                 "ext_type": "dummy"},
    {"name": "20260220_raw.rw2",    "cat": "ext_raw",   "shoot": None, "create": None, "expected": "260220",                 "ext_type": "dummy"},
    {"name": "20260101_raw.arw",    "cat": "ext_raw",   "shoot": None, "create": None, "expected": "260101-260104_일본여행", "ext_type": "dummy"},  # 이벤트 범위 내
    # HEIC/HEIF
    {"name": "20250415_photo.heic", "cat": "ext_heic",  "shoot": None, "create": None, "expected": "250415",                 "ext_type": "dummy"},
    {"name": "20250515_photo.heif", "cat": "ext_heic",  "shoot": None, "create": None, "expected": "250515",                 "ext_type": "dummy"},
    # PNG (Pillow _getexif 미지원 → 파일명 날짜 사용)
    {"name": "20250315_photo.png",  "cat": "ext_png",   "shoot": None, "create": None, "expected": "250315",                 "ext_type": "png_no_exif"},
    {"name": "20250820_photo.png",  "cat": "ext_png",   "shoot": None, "create": None, "expected": "250820",                 "ext_type": "png_no_exif"},
    {"name": "20260115_photo.png",  "cat": "ext_png",   "shoot": None, "create": None, "expected": "260115",                 "ext_type": "png_no_exif"},
    # TIFF (EXIF 없음, 파일명 날짜)
    {"name": "20251010_photo.tiff", "cat": "ext_tiff",  "shoot": None, "create": None, "expected": "251010",                 "ext_type": "dummy"},
    {"name": "20251110_photo.tiff", "cat": "ext_tiff",  "shoot": None, "create": None, "expected": "251110",                 "ext_type": "dummy"},
    # JPEG (확장자 .jpeg)
    {"name": "20250115_photo.jpeg", "cat": "ext_jpeg",  "shoot": None, "create": None, "expected": "250115",                 "ext_type": "jpeg_no_exif"},
    {"name": "20250215_photo.jpeg", "cat": "ext_jpeg",  "shoot": None, "create": None, "expected": "250215",                 "ext_type": "jpeg_no_exif"},
]

assert len(FILE_SPECS) == 100, f"파일 스펙 수 오류: {len(FILE_SPECS)}개 (100개 필요)"


# ─── 파일 생성 유틸 ───────────────────────────────────────────────────────────

def _make_exif_bytes(shoot: datetime.date | None, create: datetime.date | None = None) -> bytes:
    # piexif로 EXIF bytes 생성
    exif_dict: dict = {"Exif": {}, "0th": {}}
    if shoot:
        s = shoot.strftime("%Y:%m:%d 00:00:00").encode()
        exif_dict["Exif"][piexif.ExifIFD.DateTimeOriginal] = s
        exif_dict["Exif"][piexif.ExifIFD.DateTimeDigitized] = s
    if create:
        c = create.strftime("%Y:%m:%d 00:00:00").encode()
        exif_dict["0th"][piexif.ImageIFD.DateTime] = c
    return piexif.dump(exif_dict)


def _create_jpeg(path: Path, shoot: datetime.date | None, create: datetime.date | None) -> None:
    # EXIF 포함 1x1 JPEG 생성
    img = Image.new("RGB", (1, 1), color=(128, 128, 128))
    img.save(path, format="JPEG", exif=_make_exif_bytes(shoot, create))


def _create_tiff(path: Path, shoot: datetime.date | None, create: datetime.date | None) -> None:
    # EXIF 포함 1x1 TIFF 생성
    img = Image.new("RGB", (1, 1), color=(200, 100, 100))
    img.save(path, format="TIFF", exif=_make_exif_bytes(shoot, create))


def _create_jpeg_no_exif(path: Path) -> None:
    # EXIF 없는 최소 JPEG 생성
    img = Image.new("RGB", (1, 1), color=(50, 50, 50))
    img.save(path, format="JPEG")


def _create_png_no_exif(path: Path) -> None:
    # EXIF 없는 최소 PNG 생성
    img = Image.new("RGB", (1, 1), color=(100, 150, 200))
    img.save(path, format="PNG")


def _create_dummy(path: Path) -> None:
    # 더미 바이너리 파일 생성 (비이미지 확장자용)
    path.write_bytes(b"\x00" * 32)


# ─── 생성 메인 ───────────────────────────────────────────────────────────────

def generate() -> None:
    TESTDATA_DIR.mkdir(parents=True, exist_ok=True)

    _creator_map = {
        "jpeg":         lambda p, s: _create_jpeg(p, s["shoot_dt"], s["create_dt"]),
        "tiff":         lambda p, s: _create_tiff(p, s["shoot_dt"], s["create_dt"]),
        "jpeg_no_exif": lambda p, s: _create_jpeg_no_exif(p),
        "png_no_exif":  lambda p, s: _create_png_no_exif(p),
        "dummy":        lambda p, s: _create_dummy(p),
    }

    manifest = []
    for spec in FILE_SPECS:
        path = TESTDATA_DIR / spec["name"]
        shoot_dt = datetime.date.fromisoformat(spec["shoot"]) if spec.get("shoot") else None
        create_dt = datetime.date.fromisoformat(spec["create"]) if spec.get("create") else None

        ext_type = spec.get("ext_type", "jpeg")
        _creator_map[ext_type](path, {"shoot_dt": shoot_dt, "create_dt": create_dt})

        entry = {
            "name": spec["name"],
            "category": spec["cat"],
            "shoot_date": spec.get("shoot"),
            "create_date": spec.get("create"),
            "ext_type": ext_type,
            "expected_folder": spec["expected"],
        }
        if "expected_ng" in spec:
            entry["expected_folder_no_group"] = spec["expected_ng"]
        manifest.append(entry)

    MANIFEST_PATH.write_text(json.dumps({"event_entries": EVENT_ENTRIES, "files": manifest}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"생성 완료: {len(manifest)}개 파일 → {TESTDATA_DIR}")
    print(f"매니페스트: {MANIFEST_PATH}")


if __name__ == "__main__":
    generate()
