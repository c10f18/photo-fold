# 확장자 그룹 정의 및 그룹 선택 로직 (UI 비의존 순수 함수)
import re

# 그룹 키 → 소속 확장자 (표시 순서 유지)
EXT_GROUPS: dict[str, list[str]] = {
    "photo": [".jpg", ".jpeg", ".png", ".heic", ".heif", ".tif", ".tiff", ".webp", ".bmp", ".gif"],
    "raw": [".raw", ".cr2", ".cr3", ".nef", ".nrw", ".arw", ".sr2", ".dng", ".raf", ".orf", ".rw2", ".srw", ".pef", ".rwl"],
    "video": [".mp4", ".mov", ".avi", ".mkv", ".m4v", ".3gp", ".wmv", ".mts", ".m2ts", ".mpg", ".webm"],
}

ALL_EXTS: list[str] = [ext for exts in EXT_GROUPS.values() for ext in exts]
DEFAULT_EXTS: set[str] = {".jpg", ".jpeg", ".png", ".heic", ".mp4", ".mov"}


def is_group_selected(group: str, selected: set[str]) -> bool:
    # 그룹 소속 확장자가 모두 선택된 경우만 True (일부만 선택이면 False)
    return all(ext in selected for ext in EXT_GROUPS[group])


def apply_group(group: str, selected: set[str], checked: bool) -> set[str]:
    # 그룹 체크/해제 시 소속 확장자 전체를 선택/해제한 새 집합 반환
    exts = set(EXT_GROUPS[group])
    return selected | exts if checked else selected - exts


_EXT_PAT = re.compile(r"\.?[A-Za-z0-9]+")


def parse_exts(text: str) -> list[str] | None:
    # 쉼표로 구분한 확장자 입력을 소문자·점 포함 목록으로 변환. 형식이 틀리거나 비어 있으면 None (목록에 없는 확장자도 허용)
    result: list[str] = []
    for item in text.split(","):
        item = item.strip()
        if not _EXT_PAT.fullmatch(item):
            return None
        ext = item.lower() if item.startswith(".") else "." + item.lower()
        if ext not in result:
            result.append(ext)
    return result


def format_exts(selected: set[str] | list[str], extra_order: list[str] | None = None, dot: bool = True) -> str:
    # 확장자 집합을 입력창 문자열로 변환: 알려진 확장자는 그룹 순서, 그 외는 extra_order(없으면 정렬) 순서로 뒤에 붙임
    chosen = set(selected)
    known = [e for e in ALL_EXTS if e in chosen]
    others = [e for e in (extra_order if extra_order is not None else sorted(chosen)) if e in chosen and e not in ALL_EXTS]
    return ", ".join(e if dot else e.lstrip(".") for e in known + others)
