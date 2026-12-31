import json
from pathlib import Path
from app.config import AppConfig, FolderEntry
from app.settings_store import SepState, apply_settings, load_settings, resolve_sep, save_settings, serialize_settings, default_seps


def _custom_config() -> tuple[AppConfig, dict[str, SepState]]:
    cfg = AppConfig(
        source_dir="D:/src", target_dir="D:/dst", overwrite_duplicates=False, folder_level=3,
        date_fmt_l1="yy", date_fmt_l2="mm", date_fmt_l3="dd",
        keep_empty_folders=True, selected_exts=[".jpg", ".heic", ".mov"], language="en",
    )
    seps = {"sep_block": SepState("sep_custom", "@@"), "sep_range": SepState("~"), "sep_text": SepState("sep_none")}
    return cfg, seps


def test_roundtrip(tmp_path: Path) -> None:
    cfg, seps = _custom_config()
    path = tmp_path / "settings.json"
    save_settings(path, cfg, seps)

    restored = AppConfig()
    restored_seps = load_settings(path, restored)

    assert restored.source_dir == "D:/src"
    assert restored.target_dir == "D:/dst"
    assert restored.overwrite_duplicates is False
    assert (restored.folder_level, restored.date_fmt_l1, restored.date_fmt_l2, restored.date_fmt_l3) == (3, "yy", "mm", "dd")
    assert restored.keep_empty_folders is True
    assert restored.selected_exts == [".jpg", ".heic", ".mov"]
    assert restored.language == "en"
    assert restored_seps == seps
    # 복원된 구분자는 실제 값으로 config에 반영됨
    assert (restored.sep_block, restored.sep_range, restored.sep_text) == ("@@", "~", "")


def test_missing_file_uses_defaults(tmp_path: Path) -> None:
    cfg = AppConfig()
    seps = load_settings(tmp_path / "none.json", cfg)
    assert cfg == AppConfig()
    assert seps == default_seps(AppConfig())


def test_corrupted_json_falls_back_to_defaults(tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    for content in ("{not json", "[1, 2]", "null", ""):
        path.write_text(content, encoding="utf-8")
        cfg = AppConfig()
        load_settings(path, cfg)
        assert cfg == AppConfig()


def test_invalid_items_fall_back_individually() -> None:
    data = {
        "source_dir": "D:/ok",
        "target_dir": 123,
        "overwrite_duplicates": "yes",
        "folder_level": 9,
        "date_fmt_l1": "zzz",
        "keep_empty_folders": True,
        "selected_exts": [".jpg", "bad ext", 5, ".jpg", ".png", ""],
        "language": "fr",
        "sep_block": {"choice": "nope", "custom": "x"},
        "sep_range": {"choice": "sep_custom", "custom": "a/b*c"},
        "unknown_key": 1,
    }
    cfg = AppConfig()
    seps = apply_settings(cfg, data)

    assert cfg.source_dir == "D:/ok"
    assert cfg.target_dir == ""
    assert cfg.overwrite_duplicates is True
    assert (cfg.folder_level, cfg.date_fmt_l1) == (1, "yymmdd")
    assert cfg.keep_empty_folders is True
    assert cfg.selected_exts == [".jpg", ".png"]
    assert cfg.language == "ko"
    # 잘못된 구분자는 기본값, 직접입력의 금지 문자는 제거됨
    assert seps["sep_block"] == SepState("_")
    assert seps["sep_range"] == SepState("sep_custom", "abc")
    assert cfg.sep_range == "abc"


def test_level_and_formats_must_match() -> None:
    # 레벨2에서 허용되지 않는 형식이면 레벨 묶음 전체가 기본값 유지
    cfg = AppConfig()
    apply_settings(cfg, {"folder_level": 2, "date_fmt_l1": "yy", "date_fmt_l2": "dd2"})
    assert (cfg.folder_level, cfg.date_fmt_l1, cfg.date_fmt_l2) == (1, "yymmdd", "")

    apply_settings(cfg, {"folder_level": 2, "date_fmt_l1": "yy", "date_fmt_l2": "mm-dd"})
    assert (cfg.folder_level, cfg.date_fmt_l1, cfg.date_fmt_l2, cfg.date_fmt_l3) == (2, "yy", "mm-dd", "")


def test_delete_source_and_folder_entries_not_saved(tmp_path: Path) -> None:
    cfg, seps = _custom_config()
    cfg.delete_source = True
    cfg.folder_entries = [FolderEntry("2026-01-01", "2026-01-04", "여행")]
    path = tmp_path / "settings.json"
    save_settings(path, cfg, seps)

    saved = json.loads(path.read_text(encoding="utf-8"))
    assert "delete_source" not in saved and "folder_entries" not in saved

    # 파일에 값이 들어 있어도 복원 시 무시됨
    saved["delete_source"] = True
    saved["folder_entries"] = [{"start_date": "2026-01-01", "end_date": "2026-01-01", "folder_name": "x"}]
    restored = AppConfig()
    apply_settings(restored, saved)
    assert restored.delete_source is False
    assert restored.folder_entries == []


def test_save_failure_is_ignored(tmp_path: Path) -> None:
    cfg, seps = _custom_config()
    # 존재하지 않는 디렉토리에 쓰기 → 예외 없이 무시
    save_settings(tmp_path / "no_dir" / "settings.json", cfg, seps)


def test_resolve_sep() -> None:
    assert resolve_sep(SepState("sep_none")) == ""
    assert resolve_sep(SepState("sep_custom", "ab")) == "ab"
    assert resolve_sep(SepState(" ")) == " "


def test_serialize_has_expected_keys() -> None:
    cfg, seps = _custom_config()
    data = serialize_settings(cfg, seps)
    assert data["sep_block"] == {"choice": "sep_custom", "custom": "@@"}
    assert data["selected_exts"] == [".jpg", ".heic", ".mov"]


def test_legacy_settings_used_once_when_new_location_missing(tmp_path: Path) -> None:
    legacy = tmp_path / "settings.json"
    new = tmp_path / ".photo_fold" / "settings.json"
    legacy.write_text(json.dumps({"source_dir": "D:/old", "language": "en"}), encoding="utf-8")
    config = AppConfig()
    seps = load_settings(new, config, legacy)
    assert config.source_dir == "D:/old" and config.language == "en"
    save_settings(new, config, seps)
    assert new.exists()
    legacy.write_text(json.dumps({"source_dir": "D:/changed"}), encoding="utf-8")
    config2 = AppConfig()
    load_settings(new, config2, legacy)
    assert config2.source_dir == "D:/old"


def test_save_creates_missing_folder(tmp_path: Path) -> None:
    path = tmp_path / ".photo_fold" / "settings.json"
    save_settings(path, AppConfig(), default_seps(AppConfig()))
    assert path.exists()


def test_extension_outside_known_list_is_restored(tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    config = AppConfig(selected_exts=[".jpg", ".xyz"])
    save_settings(path, config, default_seps(config))
    restored = AppConfig()
    load_settings(path, restored)
    assert restored.selected_exts == [".jpg", ".xyz"]


def test_date_basis_is_restored_and_invalid_value_is_ignored() -> None:
    cfg = AppConfig()
    apply_settings(cfg, {"date_basis": "modified"})
    assert cfg.date_basis == "modified"
    apply_settings(cfg, {"date_basis": "weird"})
    assert cfg.date_basis == "modified"
    assert AppConfig().date_basis == "shot"
