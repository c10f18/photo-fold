import sys
from pathlib import Path

DATA_DIRNAME = ".photo_fold"


def get_base_dir() -> Path:
    # exe 실행 시 exe 폴더, 개발 시 프로젝트 루트
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parents[2]


def get_data_dir() -> Path:
    # settings.json, logs/ 를 모아두는 앱 전용 폴더. exe 옆의 흔한 이름과 충돌하지 않게 한 폴더로 묶음
    return get_base_dir() / DATA_DIRNAME
