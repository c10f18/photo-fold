import sys
from pathlib import Path
from app.config import AppConfig
from app.core.organizer import run_organize


def test_frozen_exe_writes_log_next_to_exe(tmp_path: Path, monkeypatch) -> None:
    # exe 실행 시 로그가 임시 압축 해제 경로가 아닌 exe 옆 logs/ 에 남는지 확인
    (tmp_path / "source").mkdir()
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(tmp_path / "PhotoFold.exe"))
    config = AppConfig(source_dir=str(tmp_path / "source"), target_dir=str(tmp_path / "target"))

    result = run_organize(config, progress_cb=lambda *_: None, log_cb=lambda *_: None)

    assert Path(result.log_path).parent == tmp_path / "logs"
