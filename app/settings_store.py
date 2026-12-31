import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from app.config import AppConfig
from app.core.exif_reader import DATE_BASIS_MODIFIED, DATE_BASIS_SHOT
from app.core.ext_groups import parse_exts


SETTINGS_FILENAME = "settings.json"

# 구분자 콤보박스 내부 키 (UI와 공유)
SEP_BLOCK_KEYS = ["_", "-", ".", " ", "sep_none", "sep_custom"]
SEP_RANGE_KEYS = ["-", "_", "~", "to", "sep_custom"]
SEP_TEXT_KEYS = ["_", "-", ".", "sep_none", "sep_custom"]
_SEP_KEYS = {"sep_block": SEP_BLOCK_KEYS, "sep_range": SEP_RANGE_KEYS, "sep_text": SEP_TEXT_KEYS}

# 직접입력 금지 문자
FORBIDDEN_CHARS = set('\\/:*?"<>|')

# 레벨별 날짜 형식 옵션
FMT_L1_OPTS = ["yymmdd", "yyyymmdd", "yy-mm-dd", "yyyy-mm-dd", "mm.dd.yy", "yyyymm", "yymm", "yyyy", "yy"]
FMT_L1_L2_OPTS = ["yyyy", "yy", "yyyymm", "yymm", "yyyy-mm", "yy-mm"]
FMT_L1_L3_OPTS = ["yyyy", "yy"]
FMT_L2_L2_OPTS = ["mm", "m", "mmdd", "mm-dd", "dd", "d"]
FMT_L2_L3_OPTS = ["mm", "m"]
FMT_L3_L3_OPTS = ["dd", "d"]

FMT_OPTS_BY_LEVEL = {
    1: (FMT_L1_OPTS, [], []),
    2: (FMT_L1_L2_OPTS, FMT_L2_L2_OPTS, []),
    3: (FMT_L1_L3_OPTS, FMT_L2_L3_OPTS, FMT_L3_L3_OPTS),
}
_LANGUAGES = ("ko", "en")


def fit_formats(level: int, fmts: tuple[str, str, str]) -> tuple[str, str, str]:
    # 레벨에 맞지 않는 형식은 해당 레벨 목록의 첫 값으로 바꾸고, 쓰지 않는 레벨 칸은 비움
    opts = FMT_OPTS_BY_LEVEL[level]
    fitted = tuple((f if f in opts[i] else opts[i][0]) if opts[i] else "" for i, f in enumerate(fmts))
    return fitted  # type: ignore[return-value]


@dataclass
class SepState:
    # 구분자 콤보 선택 키 + 직접입력 값
    choice: str
    custom: str = ""


def default_seps(config: AppConfig) -> dict[str, SepState]:
    # config의 구분자 값을 콤보 선택 상태로 역변환함 (기본값은 키에 포함되어 있음)
    result: dict[str, SepState] = {}
    for name, keys in _SEP_KEYS.items():
        val = getattr(config, name)
        if val == "" and "sep_none" in keys:
            result[name] = SepState("sep_none")
        elif val in keys and val not in ("sep_none", "sep_custom"):
            result[name] = SepState(val)
        else:
            result[name] = SepState("sep_custom", _clean_custom(val))
    return result


def resolve_sep(state: SepState) -> str:
    # 콤보 선택 상태를 실제 구분자 문자열로 변환함
    if state.choice == "sep_none":
        return ""
    if state.choice == "sep_custom":
        return state.custom
    return state.choice


def _clean_custom(val: str) -> str:
    return "".join(c for c in val if c not in FORBIDDEN_CHARS)


def serialize_settings(config: AppConfig, seps: dict[str, SepState]) -> dict[str, Any]:
    # delete_source, folder_entries는 저장 대상에서 제외함
    data: dict[str, Any] = {
        "source_dir": config.source_dir,
        "target_dir": config.target_dir,
        "overwrite_duplicates": config.overwrite_duplicates,
        "folder_level": config.folder_level,
        "date_fmt_l1": config.date_fmt_l1,
        "date_fmt_l2": config.date_fmt_l2,
        "date_fmt_l3": config.date_fmt_l3,
        "keep_empty_folders": config.keep_empty_folders,
        "selected_exts": list(config.selected_exts),
        "date_basis": config.date_basis,
        "language": config.language,
    }
    for name in _SEP_KEYS:
        data[name] = {"choice": seps[name].choice, "custom": seps[name].custom}
    return data


def _is_int(val: Any) -> bool:
    return isinstance(val, int) and not isinstance(val, bool)


def _restore_seps(data: dict[str, Any], config: AppConfig) -> dict[str, SepState]:
    seps = default_seps(config)
    for name, keys in _SEP_KEYS.items():
        raw = data.get(name)
        if not isinstance(raw, dict):
            continue
        choice = raw.get("choice")
        custom = raw.get("custom", "")
        if choice not in keys or not isinstance(custom, str):
            continue
        state = SepState(choice, _clean_custom(custom))
        seps[name] = state
        setattr(config, name, resolve_sep(state))
    return seps


def apply_settings(config: AppConfig, data: Any) -> dict[str, SepState]:
    # 유효한 항목만 config에 반영하고, 잘못된 항목은 config 기존 값(기본값)을 유지함
    if not isinstance(data, dict):
        return default_seps(config)

    for key in ("source_dir", "target_dir"):
        if isinstance(data.get(key), str):
            setattr(config, key, data[key])
    for key in ("overwrite_duplicates", "keep_empty_folders"):
        if isinstance(data.get(key), bool):
            setattr(config, key, data[key])

    if data.get("date_basis") in (DATE_BASIS_SHOT, DATE_BASIS_MODIFIED):
        config.date_basis = data["date_basis"]

    if data.get("language") in _LANGUAGES:
        config.language = data["language"]

    exts = data.get("selected_exts")
    if isinstance(exts, list):
        # 형식이 맞는 확장자만 복원함 (지원 목록 밖 확장자도 시작 화면에서 쓸 수 있으므로 버리지 않음)
        valid = [parsed[0] for e in exts if isinstance(e, str) and (parsed := parse_exts(e)) is not None]
        config.selected_exts = list(dict.fromkeys(valid))

    # 레벨과 날짜 형식은 서로 의존하므로 함께 검증함 (하나라도 틀리면 레벨 묶음 전체를 기본값으로 둠)
    level = data.get("folder_level")
    if _is_int(level) and level in FMT_OPTS_BY_LEVEL:
        opts = FMT_OPTS_BY_LEVEL[level]
        fmts = [data.get(f"date_fmt_l{i + 1}") if opts[i] else "" for i in range(3)]
        if all(f in opts[i] if opts[i] else f == "" for i, f in enumerate(fmts)):
            config.folder_level = level
            config.date_fmt_l1, config.date_fmt_l2, config.date_fmt_l3 = fmts

    return _restore_seps(data, config)


def load_settings(path: Path, config: AppConfig, legacy_path: Path | None = None) -> dict[str, SepState]:
    # 읽기 실패/손상 시 기본값 사용. path가 없고 legacy_path(v1.1.0 위치)가 있으면 한 번 읽어서 초기값으로 씀
    if not path.exists() and legacy_path is not None and legacy_path.exists():
        path = legacy_path
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        data = None
    return apply_settings(config, data)


def save_settings(path: Path, config: AppConfig, seps: dict[str, SepState]) -> None:
    # 쓰기 실패는 무시함. 폴더가 없으면 생성함
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(serialize_settings(config, seps), ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass
