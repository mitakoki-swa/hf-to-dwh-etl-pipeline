import pytest

from src.utils.validation import is_sufficient_length


@pytest.mark.parametrize(
    "text, min_len, expected",
    [
        # 正常系
        ("python", 3, True),
        ("abc", 5, False),
        # 境界値
        ("abc", 3, True),
        ("ab", 3, False),
        ("abcd", 3, True),
        # 特殊なケース
        ("", 0, True),
        ("", 1, False),
        (" ", 1, True),
    ],
)
def test_is_sufficient_length_param(text, min_len, expected):
    """様々な入力パターンと境界値での判定結果を確認"""
    assert is_sufficient_length(text, min_len) == expected
