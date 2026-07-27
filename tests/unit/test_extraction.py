"""测试提取和推理模块."""

from epub_toc_fixer.extraction.existing_toc import extract_nav_toc
from epub_toc_fixer.extraction.headings import extract_heading_candidates
from epub_toc_fixer.extraction.package import resolve_href
from epub_toc_fixer.inference.scoring import score_candidate
from epub_toc_fixer.models.candidates import AvailableTarget
from epub_toc_fixer.models.epub import ManifestItem

SAMPLE_XHTML = b"""<?xml version="1.0"?>
<html xmlns="http://www.w3.org/1999/xhtml">
<head><title>Test</title></head>
<body>
    <h1 id="ch1">Chapter 1</h1>
    <p>Content.</p>
    <h2>Section 1.1</h2>
    <p>More content.</p>
    <p class="chapter-title">Next Chapter</p>
    <h1 id="ch2">Chapter 2</h1>
</body>
</html>"""

SAMPLE_NAV = b"""<?xml version="1.0"?>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops">
<body>
    <nav epub:type="toc" id="toc">
        <ol>
            <li><a href="ch1.xhtml">Chapter 1</a>
                <ol>
                    <li><a href="ch1.xhtml#sec1">Section 1</a></li>
                </ol>
            </li>
            <li><a href="ch2.xhtml">Chapter 2</a></li>
        </ol>
    </nav>
</body>
</html>"""


class TestHeadings:
    """测试标题提取."""

    def test_extract_h1_h2(self):
        item = ManifestItem(id="ch1", href="ch1.xhtml", media_type="application/xhtml+xml")
        candidates = extract_heading_candidates(SAMPLE_XHTML, "ch1.xhtml", 0, item)
        assert len(candidates) >= 2  # h1 + h2

    def test_extract_with_anchor(self):
        item = ManifestItem(id="ch1", href="ch1.xhtml", media_type="application/xhtml+xml")
        candidates = extract_heading_candidates(SAMPLE_XHTML, "ch1.xhtml", 0, item)
        with_anchor = [c for c in candidates if c.has_existing_anchor]
        assert len(with_anchor) > 0

    def test_extract_class_semantics(self):
        item = ManifestItem(id="ch1", href="ch1.xhtml", media_type="application/xhtml+xml")
        candidates = extract_heading_candidates(SAMPLE_XHTML, "ch1.xhtml", 0, item)
        semantic = [c for c in candidates if c.source == "class-semantics"]
        assert len(semantic) > 0


class TestExistingToc:
    """测试现有目录提取."""

    def test_extract_nav_toc(self):
        result = extract_nav_toc("nav.xhtml", SAMPLE_NAV)
        assert result is not None
        assert len(result.nodes) == 2

    def test_extract_nav_nested(self):
        result = extract_nav_toc("nav.xhtml", SAMPLE_NAV)
        assert result is not None
        assert len(result.nodes[0].children) == 1


class TestResolveHref:
    """测试 href 解析."""

    def test_simple_relative(self):
        assert resolve_href("OEBPS/ch1.xhtml", "../images/cover.jpg") == "images/cover.jpg"

    def test_with_fragment(self):
        result = resolve_href("OEBPS/ch1.xhtml", "ch2.xhtml#section")
        assert "ch2.xhtml" in result
        assert "#section" in result

    def test_absolute(self):
        assert resolve_href("ch1.xhtml", "/absolute/path.xhtml") == "/absolute/path.xhtml"


class TestScoring:
    """测试评分."""

    def test_score_basic(self):
        candidate = AvailableTarget(
            target_id="ch1.xhtml",
            document_href="ch1.xhtml",
            text="Chapter 1",
            normalized_text="Chapter 1",
            source="heading",
            heading_level=1,
            document_order=0,
        )
        score = score_candidate(candidate, set(), [candidate])
        assert score > 0.3

    def test_score_noise(self):
        candidate = AvailableTarget(
            target_id="ch1.xhtml",
            document_href="ch1.xhtml",
            text="返回顶部",
            normalized_text="返回顶部",
            source="heading",
            heading_level=2,
        )
        score = score_candidate(candidate, set(), [candidate])
        assert score < 0.3

    def test_score_existing_toc(self):
        candidate = AvailableTarget(
            target_id="ch1.xhtml",
            document_href="ch1.xhtml",
            text="Chapter 1",
            normalized_text="Chapter 1",
            source="heading",
            heading_level=1,
        )
        score = score_candidate(candidate, {"ch1.xhtml"}, [candidate])
        assert score > 0.4
