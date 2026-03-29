import pytest
from pathlib import Path
from tests.generate_testdata import generate, TESTDATA_DIR, MANIFEST_PATH


@pytest.fixture(scope="session", autouse=True)
def ensure_testdata() -> None:
    # 테스트 세션 시작 전 testData 폴더 및 manifest 자동 생성
    if not MANIFEST_PATH.exists() or len(list(TESTDATA_DIR.glob("*"))) < 100:
        generate()
