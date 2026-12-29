# 확장자 그룹 정의 및 그룹 선택 로직 (UI 비의존 순수 함수)

# 그룹 키 → 소속 확장자 (표시 순서 유지)
EXT_GROUPS: dict[str, list[str]] = {
    "photo": [".jpg", ".jpeg", ".png", ".heic", ".heif", ".tif", ".tiff", ".webp", ".bmp", ".gif"],
    "raw": [".raw", ".cr2", ".cr3", ".nef", ".nrw", ".arw", ".sr2", ".dng", ".raf", ".orf", ".rw2", ".srw", ".pef", ".rwl"],
    "video": [".mp4", ".mov", ".avi", ".mkv", ".m4v", ".3gp", ".wmv", ".mts", ".m2ts", ".mpg", ".webm"],
}

ALL_EXTS: list[str] = [ext for exts in EXT_GROUPS.values() for ext in exts]
DEFAULT_EXTS: set[str] = {".jpg", ".jpeg", ".png", ".mp4"}


def is_group_selected(group: str, selected: set[str]) -> bool:
    # 그룹 소속 확장자가 모두 선택된 경우만 True (일부만 선택이면 False)
    return all(ext in selected for ext in EXT_GROUPS[group])


def apply_group(group: str, selected: set[str], checked: bool) -> set[str]:
    # 그룹 체크/해제 시 소속 확장자 전체를 선택/해제한 새 집합 반환
    exts = set(EXT_GROUPS[group])
    return selected | exts if checked else selected - exts
