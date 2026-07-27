"""测试评分模块的更多场景."""

from epub_toc_fixer.extraction.headings import extract_heading_candidates
from epub_toc_fixer.inference.normalization import normalize_for_comparison, normalize_title
from epub_toc_fixer.inference.patterns import detect_chapter_level, extract_chapter_number
from epub_toc_fixer.inference.scoring import score_candidate
from epub_toc_fixer.models.candidates import AvailableTarget
from epub_toc_fixer.models.epub import ManifestItem

XHTML_WITH_EPUB_TYPE = b"""<?xml version="1.0"?>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops">
<head><title>Test</title></head>
<body>
    <h1>Chapter 1</h1>
    <p>Content.</p>
    <h3 id="sec1">Section 1</h3>
    <p>More content.</p>
    <h4>Subsection</h4>
    <h5>Deep heading</h5>
    <h6>Very deep</h6>
</body>
</html>"""

XHTML_BROKEN = b"""<?xml version="1.0"?>
<html><body>"""


class TestMoreHeadings:
    """更多标题提取测试."""

    def test_h4_h6_coverage(self):
        """Test that h4, h5, h6 are extracted."""
        item = ManifestItem(id="ch1", href="ch1.xhtml", media_type="application/xhtml+xml")
        candidates = extract_heading_candidates(XHTML_WITH_EPUB_TYPE, "ch1.xhtml", 0, item)
        levels = {c.heading_level for c in candidates if c.heading_level}
        assert 4 in levels
        assert 5 in levels
        assert 6 in levels

    def test_broken_xhtml_returns_empty(self):
        item = ManifestItem(id="ch1", href="ch1.xhtml", media_type="application/xhtml+xml")
        candidates = extract_heading_candidates(XHTML_BROKEN, "ch1.xhtml", 0, item)
        assert len(candidates) == 0

    def test_h4_h5_h6_levels(self):
        item = ManifestItem(id="ch1", href="ch1.xhtml", media_type="application/xhtml+xml")
        candidates = extract_heading_candidates(XHTML_WITH_EPUB_TYPE, "ch1.xhtml", 0, item)
        levels = {c.heading_level for c in candidates if c.heading_level}
        assert 4 in levels
        assert 5 in levels
        assert 6 in levels


class TestMoreScoring:
    """更多评分测试."""

    def test_score_long_text_penalty(self):
        candidate = AvailableTarget(
            target_id="ch1.xhtml",
            document_href="ch1.xhtml",
            text="A" * 100,
            normalized_text="A" * 100,
            source="heading",
        )
        score = score_candidate(candidate, set(), [candidate])
        assert score < 0.5

    def test_score_short_text_penalty(self):
        candidate = AvailableTarget(
            target_id="ch1.xhtml",
            document_href="ch1.xhtml",
            text="A",
            normalized_text="A",
            source="heading",
        )
        score = score_candidate(candidate, set(), [candidate])
        # Very short text gets penalty
        assert score < 0.4

    def test_score_number_only(self):
        candidate = AvailableTarget(
            target_id="ch1.xhtml",
            document_href="ch1.xhtml",
            text="123",
            normalized_text="123",
            source="heading",
        )
        score = score_candidate(candidate, set(), [candidate])
        assert score < 0.3

    def test_score_english_chapter(self):
        candidate = AvailableTarget(
            target_id="ch1.xhtml",
            document_href="ch1.xhtml",
            text="Chapter 5: The Beginning",
            normalized_text="Chapter 5: The Beginning",
            source="heading",
            heading_level=1,
            document_order=0,
        )
        score = score_candidate(candidate, set(), [candidate])
        assert score > 0.5


class TestNormalization:
    """更多规范化测试."""

    def test_normalize_preserves_case(self):
        assert normalize_title("Hello World") == "Hello World"

    def test_normalize_comparison(self):
        assert normalize_for_comparison("  Hello World  ") == "helloworld"


class TestPatterns:
    """更多模式识别测试."""

    def test_detect_english_part(self):
        result = detect_chapter_level("Part I")
        assert result is not None
        assert result[1] == "part"

    def test_detect_english_book(self):
        result = detect_chapter_level("Book 1")
        assert result is not None
        assert result[1] == "part"

    def test_extract_chinese_number(self):
        assert extract_chapter_number("第十二章") == 12

    def test_extract_english_number(self):
        assert extract_chapter_number("Chapter 42") == 42
