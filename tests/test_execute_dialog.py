from pathlib import Path
from app.ui.execute_dialog import is_inside


def test_is_inside_detects_target_in_or_equal_to_source(tmp_path: Path) -> None:
    src = tmp_path / "src"
    src.mkdir()
    assert is_inside(src, src)
    assert is_inside(src / "out" / "deep", src)
    assert not is_inside(tmp_path / "other", src)
    assert not is_inside(tmp_path, src)   # 소스의 상위 폴더는 안이 아님
