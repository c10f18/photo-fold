from app.core.ext_groups import ALL_EXTS, DEFAULT_EXTS, EXT_GROUPS, apply_group, is_group_selected


def test_groups_cover_all_exts_without_overlap():
    flat = [ext for exts in EXT_GROUPS.values() for ext in exts]
    assert len(flat) == len(set(flat)) == 20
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
