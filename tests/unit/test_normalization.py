"""测试标题规范化."""

from epub_toc_fixer.inference.normalization import (
    is_number_only,
    normalize_for_comparison,
    normalize_title,
)


class TestNormalizeTitle:
    """测试 normalize_title."""

    def test_basic(self):
        assert normalize_title("  Hello  World  ") == "Hello World"

    def test_empty(self):
        assert normalize_title("") == ""

    def test_fullwidth_space(self):
        assert normalize_title("Hello\u3000World") == "Hello World"

    def test_multiple_spaces(self):
        assert normalize_title("a   b    c") == "a b c"

    def test_newlines(self):
        assert normalize_title("a\nb\tc") == "a b c"

    def test_unicode_nfc(self):
        # é 的两种表示
        assert normalize_title("café") == "café"


class TestNormalizeForComparison:
    """测试 normalize_for_comparison."""

    def test_basic(self):
        assert normalize_for_comparison("  Hello  World  ") == "helloworld"

    def test_empty(self):
        assert normalize_for_comparison("") == ""


class TestIsNumberOnly:
    """测试 is_number_only."""

    def test_numbers(self):
        assert is_number_only("123") is True

    def test_not_numbers(self):
        assert is_number_only("Hello") is False

    def test_mixed(self):
        assert is_number_only("Chapter 1") is False
