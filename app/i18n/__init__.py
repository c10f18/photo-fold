import json
import sys
from pathlib import Path


_lang: str = "ko"
_strings: dict[str, str] = {}


def _load(lang: str) -> dict[str, str]:
    # PyInstaller 번들 환경 대비 경로 처리
    base = Path(sys._MEIPASS) if hasattr(sys, "_MEIPASS") else Path(__file__).parent  # type: ignore[attr-defined]
    path = base / f"{lang}.json"
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def set_language(lang: str) -> None:
    global _lang, _strings
    _lang = lang
    _strings = _load(lang)


def t(key: str) -> str:
    # 현재 언어 문자열 반환, 없으면 키 그대로 반환
    return _strings.get(key, key)


set_language(_lang)
