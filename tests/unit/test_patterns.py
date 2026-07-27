"""测试章节模式识别."""

from epub_toc_fixer.inference.patterns import (
    detect_chapter_level,
    extract_chapter_number,
    is_chapter_title,
    is_numbered_title,
)


class TestDetectChapterLevel:
    """测试 detect_chapter_level."""

    def test_chinese_chapter(self):
        result = detect_chapter_level("第一章 开始")
        assert result is not None
        level, kind = result
        assert level == 2
        assert kind == "chapter"

    def test_chinese_volume(self):
        result = detect_chapter_level("第一卷")
        assert result is not None
        level, kind = result
        assert level == 0
        assert kind == "volume"

    def test_english_chapter(self):
        result = detect_chapter_level("Chapter 1")
        assert result is not None
        level, kind = result
        assert level == 2
        assert kind == "chapter"

    def test_english_volume(self):
        result = detect_chapter_level("Volume I")
        assert result is not None
        level, kind = result
        assert level == 0
        assert kind == "volume"

    def test_preface(self):
        result = detect_chapter_level("前言")
        assert result is not None
        _level, kind = result
        assert kind == "frontmatter"

    def test_none(self):
        assert detect_chapter_level("Hello World") is None


class TestExtractChapterNumber:
    """测试 extract_chapter_number."""

    def test_chinese(self):
        assert extract_chapter_number("第一章") == 1
        assert extract_chapter_number("第十章") == 10

    def test_arabic(self):
        assert extract_chapter_number("第1章") == 1
        assert extract_chapter_number("第99章") == 99

    def test_english(self):
        assert extract_chapter_number("Chapter 5") == 5


class TestIsNumberedTitle:
    """测试 is_numbered_title."""

    def test_numbered(self):
        assert is_numbered_title("第一章") is True
        assert is_numbered_title("第99章") is True
        assert is_numbered_title("Chapter 1") is True

    def test_not_numbered(self):
        assert is_numbered_title("Hello") is False


class TestIsChapterTitle:
    """测试 is_chapter_title."""

    def test_chapter(self):
        assert is_chapter_title("第一章") is True
        assert is_chapter_title("Chapter 1") is True

    def test_not_chapter(self):
        assert is_chapter_title("前言") is False
        assert is_chapter_title("Hello") is False
