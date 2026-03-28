import pytest
from app.core.duplicate_handler import get_base_name


@pytest.mark.parametrize("filename,expected", [
    ("a(1).jpg", "a.jpg"),
    ("IMG_1234(2).JPG", "IMG_1234.JPG"),
    ("a.jpg", "a.jpg"),
    ("(album)(1).jpg", "(album).jpg"),
])
def test_get_base_name(filename: str, expected: str) -> None:
    assert get_base_name(filename) == expected
