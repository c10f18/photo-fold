from app.core.ext_groups import ALL_EXTS, DEFAULT_EXTS, EXT_GROUPS, apply_group, is_group_selected, format_exts, parse_exts


def test_groups_cover_all_exts_without_overlap():
    flat = [ext for exts in EXT_GROUPS.values() for ext in exts]
    assert len(flat) == len(set(flat))
    assert set(ALL_EXTS) == set(flat)


def test_default_exts_are_part_of_groups():
    assert DEFAULT_EXTS <= set(ALL_EXTS)


def test_apply_group_check_selects_all_members_only():
    result = apply_group("raw", {".jpg"}, True)
    assert result == {".jpg", *EXT_GROUPS["raw"]}


def test_apply_group_uncheck_removes_members_only():
    result = apply_group("photo", {".jpg", ".png", ".mp4"}, False)
    assert result == {".mp4"}


def test_apply_group_does_not_mutate_input():
    selected = {".jpg"}
    apply_group("video", selected, True)
    assert selected == {".jpg"}


def test_is_group_selected_requires_all_members():
    assert not is_group_selected("photo", DEFAULT_EXTS)
    assert is_group_selected("photo", set(EXT_GROUPS["photo"]))
    assert not is_group_selected("video", set())


def test_group_state_follows_individual_change():
    selected = set(EXT_GROUPS["video"])
    assert is_group_selected("video", selected)
    selected.discard(".mov")
    assert not is_group_selected("video", selected)


def test_parse_exts_accepts_comma_separated_with_or_without_dot() -> None:
    assert parse_exts("jpg, .PNG ,mp4") == [".jpg", ".png", ".mp4"]
    assert parse_exts(".jpg, .jpg") == [".jpg"]
    assert parse_exts("xyz") == [".xyz"]   # 목록에 없는 확장자도 허용


def test_parse_exts_rejects_bad_format() -> None:
    for text in ("", "  ", "jpg png", "jpg;png", "jpg,,png", "jpg,", ".", "j.pg", "jp-g"):
        assert parse_exts(text) is None


def test_format_exts_orders_known_then_extra() -> None:
    assert format_exts({".mp4", ".jpg", ".xyz", ".abc"}, [".xyz", ".abc"]) == ".jpg, .mp4, .xyz, .abc"
    assert parse_exts(format_exts({".png", ".cr2"})) == [".png", ".cr2"]


def test_app_config_default_exts_follow_default_exts() -> None:
    # 신규 설치 기본값과 [기본값 복구]가 같은 정의를 씀
    from app.config import AppConfig
    assert set(AppConfig().selected_exts) == DEFAULT_EXTS
