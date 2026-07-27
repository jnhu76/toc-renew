"""测试目录验证."""

from epub_toc_fixer.models.toc import TocNode, TocProposal
from epub_toc_fixer.validation.toc import validate_toc


def _make_node(title: str, href: str, children: list | None = None) -> TocNode:
    """创建测试用 TocNode."""
    return TocNode(
        title=title,
        href=href,
        children=children or [],
    )


class TestValidateToc:
    """测试 validate_toc."""

    def test_valid_toc(self):
        toc = TocProposal(
            nodes=[_make_node("Ch1", "ch1.xhtml")],
            source="test",
        )
        manifest_hrefs = {"ch1.xhtml"}
        spine_hrefs = ["ch1.xhtml"]
        available_ids = {"ch1.xhtml"}

        result = validate_toc(toc, manifest_hrefs, spine_hrefs, available_ids)
        assert result.is_valid is True

    def test_empty_toc_fails(self):
        toc = TocProposal(nodes=[], source="test")
        result = validate_toc(toc, set(), set(), set())
        assert result.is_valid is False
        assert "为空" in result.errors[0]

    def test_unknown_target_warns(self):
        toc = TocProposal(
            nodes=[_make_node("Ch1", "unknown.xhtml")],
            source="test",
        )
        result = validate_toc(toc, {"ch1.xhtml"}, ["ch1.xhtml"], {"ch1.xhtml"})
        assert result.is_valid is True
        assert len(result.warnings) > 0

    def test_deep_toc_warns(self):
        # Create a deeply nested TOC
        deep_node = _make_node("L5", "l5.xhtml")
        for i in range(4, 0, -1):
            deep_node = _make_node(f"L{i}", f"l{i}.xhtml", [deep_node])

        toc = TocProposal(nodes=[deep_node], source="test")
        manifest_hrefs = {f"l{i}.xhtml" for i in range(1, 6)}
        spine_hrefs = [f"l{i}.xhtml" for i in range(1, 6)]
        available_ids = {f"l{i}.xhtml" for i in range(1, 6)}

        result = validate_toc(toc, manifest_hrefs, spine_hrefs, available_ids)
        # Depth 5 is within limit (<=6), so it should be valid
        assert result.is_valid is True

    def test_very_deep_toc_warns(self):
        # Create a very deeply nested TOC (>6 levels)
        deep_node = _make_node("L7", "l7.xhtml")
        for i in range(6, 0, -1):
            deep_node = _make_node(f"L{i}", f"l{i}.xhtml", [deep_node])

        toc = TocProposal(nodes=[deep_node], source="test")
        manifest_hrefs = {f"l{i}.xhtml" for i in range(1, 8)}
        spine_hrefs = [f"l{i}.xhtml" for i in range(1, 8)]
        available_ids = {f"l{i}.xhtml" for i in range(1, 8)}

        result = validate_toc(toc, manifest_hrefs, spine_hrefs, available_ids)
        assert result.is_valid is True
        assert any("深度" in w for w in result.warnings)


class TestAmbiguity:
    """测试歧义检测."""

    def test_no_ambiguity_simple(self):
        from epub_toc_fixer.inference.ambiguity import detect_ambiguities
        from epub_toc_fixer.models.epub import EpubStructure, EpubVersion, PackageDocument

        structure = EpubStructure(
            version=EpubVersion.EPUB3,
            package=PackageDocument(
                path="OEBPS/content.opf",
                spine_items=[],
            ),
        )
        nodes = [_make_node("Ch1", "ch1.xhtml")]
        report = detect_ambiguities(nodes, [], structure)
        assert report.overall_confidence == "high"

    def test_coverage_check(self):
        from epub_toc_fixer.inference.ambiguity import detect_ambiguities
        from epub_toc_fixer.models.epub import (
            EpubStructure,
            EpubVersion,
            PackageDocument,
            SpineItem,
        )

        structure = EpubStructure(
            version=EpubVersion.EPUB3,
            package=PackageDocument(
                path="OEBPS/content.opf",
                spine_items=[SpineItem(idref=f"ch{i}") for i in range(10)],
            ),
        )
        # Only 1 node for 10 spine items = low coverage
        nodes = [_make_node("Ch1", "ch1.xhtml")]
        report = detect_ambiguities(nodes, [], structure)
        assert report.overall_confidence == "low"
        assert any(a.code == "low_coverage" for a in report.ambiguities)
