import sys
from pathlib import Path
from app.core.organizer import ExecuteOptions, PlanHeader, execute_plan
from app.core.plan import ExecutionPlan


def test_frozen_exe_writes_log_next_to_exe(tmp_path: Path, monkeypatch) -> None:
    # exe 실행 시 로그가 임시 압축 해제 경로가 아닌 exe 옆 .photo_fold/logs/ 에 남는지 확인
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(tmp_path / "PhotoFold.exe"))
    header = PlanHeader(tmp_path / "source", tmp_path / "target", 1, ("yymmdd", "", ""), "_", "-", "복사")

    result = execute_plan(ExecutionPlan([], []), header, ExecuteOptions(False, True, False), lambda *_: None, lambda *_: None)

    assert Path(result.log_path).parent == tmp_path / ".photo_fold" / "logs"
