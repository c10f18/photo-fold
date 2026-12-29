import sys
from pathlib import Path


def get_base_dir() -> Path:
    # logs/, settings.json 기준 경로. exe 실행 시 exe 폴더, 개발 시 프로젝트 루트
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parents[2]
