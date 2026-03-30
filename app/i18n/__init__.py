import json
import sys
from pathlib import Path


_lang: str = "ko"
_strings: dict[str, str] = {}


def _load(lang: str) -> dict[str, str]:
    # frozen: _MEIPASS/app/i18n/, 개발: 소스 파일과 같은 디렉토리
    if hasattr(sys, "_MEIPASS"):
        base = Path(sys._MEIPASS) / "app" / "i18n"  # type: ignore[attr-defined]
    else:
        base = Path(__file__).parent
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
