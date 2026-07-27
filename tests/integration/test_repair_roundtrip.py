"""测试 repair writer 模块."""

from epub_toc_fixer.adapters.epub.ebooklib_backend import EbooklibBackend
from epub_toc_fixer.models.epub import (
    EpubStructure,
    EpubVersion,
    ManifestItem,
    NavigationDocument,
    NcxDocument,
    NcxNavPoint,
    PackageDocument,
    SpineItem,
)
from epub_toc_fixer.models.reports import AiMode, AnchorPolicy, RepairOptions
from epub_toc_fixer.models.toc import TocNode, TocProposal
from epub_toc_fixer.repair.anchors import resolve_anchor
from epub_toc_fixer.repair.nav_writer import write_nav_xhtml
from epub_toc_fixer.repair.ncx_writer import write_ncx
from epub_toc_fixer.repair.service import RepairService


def _make_epub3_structure() -> EpubStructure:
    """创建 EPUB3 结构."""
    return EpubStructure(
        version=EpubVersion.EPUB3,
        package=PackageDocument(
            path="OEBPS/content.opf",
            title="Test Book",
            language="en",
            unique_identifier="test-uid",
            manifest_items=[
                ManifestItem(
                    id="nav",
                    href="nav.xhtml",
                    media_type="application/xhtml+xml",
                    properties=["nav"],
                ),
                ManifestItem(
                    id="ch1",
                    href="ch1.xhtml",
                    media_type="application/xhtml+xml",
                ),
            ],
            spine_items=[SpineItem(idref="ch1")],
        ),
        navigation=NavigationDocument(
            href="nav.xhtml",
            item_id="nav",
            has_toc=True,
            raw_bytes=b"<html><body><nav epub:type='toc'><ol></ol></nav></body></html>",
        ),
    )


def _make_epub2_structure() -> EpubStructure:
    """创建 EPUB2 结构."""
    return EpubStructure(
        version=EpubVersion.EPUB2,
        package=PackageDocument(
            path="OEBPS/content.opf",
            title="Test Book 2",
            language="en",
            unique_identifier="test-uid-2",
            manifest_items=[
                ManifestItem(
                    id="ncx",
                    href="toc.ncx",
                    media_type="application/x-dtbncx+xml",
                ),
                ManifestItem(
                    id="ch1",
                    href="ch1.xhtml",
                    media_type="application/xhtml+xml",
                ),
            ],
            spine_items=[SpineItem(idref="ch1")],
        ),
        ncx=NcxDocument(
            href="toc.ncx",
            item_id="ncx",
            nav_points=[
                NcxNavPoint(
                    id="np-1",
                    play_order=1,
                    label="Chapter 1",
                    content_src="ch1.xhtml",
                ),
            ],
            raw_bytes=b"<ncx><navMap></navMap></ncx>",
        ),
    )


class TestNavWriter:
    """测试 nav_writer."""

    def test_generate_new_nav(self):
        structure = _make_epub3_structure()
        toc = TocProposal(
            nodes=[TocNode(title="Chapter 1", href="ch1.xhtml")],
            source="test",
        )
        candidates = []

        result = write_nav_xhtml(structure, toc.nodes, candidates, "nav.xhtml")
        assert isinstance(result, bytes)
        assert b"Chapter 1" in result
        assert b'epub:type="toc"' in result

    def test_generate_nav_with_children(self):
        structure = _make_epub3_structure()
        toc = TocProposal(
            nodes=[
                TocNode(
                    title="Part 1",
                    href="ch1.xhtml",
                    children=[
                        TocNode(title="Chapter 1", href="ch1.xhtml#c1"),
                    ],
                )
            ],
            source="test",
        )

        result = write_nav_xhtml(structure, toc.nodes, [], "nav.xhtml")
        assert b"Part 1" in result
        assert b"Chapter 1" in result


class TestNcxWriter:
    """测试 ncx_writer."""

    def test_generate_new_ncx(self):
        structure = _make_epub2_structure()
        toc = TocProposal(
            nodes=[TocNode(title="Chapter 1", href="ch1.xhtml")],
            source="test",
        )

        result = write_ncx(structure, toc.nodes, [], "toc.ncx")
        assert isinstance(result, bytes)
        assert b"Chapter 1" in result
        assert b'playOrder="1"' in result

    def test_generate_ncx_with_children(self):
        structure = _make_epub2_structure()
        toc = TocProposal(
            nodes=[
                TocNode(
                    title="Part 1",
                    href="ch1.xhtml",
                    children=[
                        TocNode(title="Chapter 1", href="ch1.xhtml#c1"),
                    ],
                )
            ],
            source="test",
        )

        result = write_ncx(structure, toc.nodes, [], "toc.ncx")
        assert b"Part 1" in result
        assert b"Chapter 1" in result


class TestAnchors:
    """测试 anchor 策略."""

    def test_preserve_with_existing_anchor(self):
        from epub_toc_fixer.models.candidates import AvailableTarget

        candidate = AvailableTarget(
            target_id="ch1.xhtml#myid",
            document_href="ch1.xhtml",
            fragment="myid",
            has_existing_anchor=True,
        )
        fragment, modified = resolve_anchor(candidate, b"<html></html>", "preserve")
        assert fragment == "myid"
        assert modified is None

    def test_preserve_without_anchor(self):
        from epub_toc_fixer.models.candidates import AvailableTarget

        candidate = AvailableTarget(
            target_id="ch1.xhtml",
            document_href="ch1.xhtml",
            fragment=None,
            has_existing_anchor=False,
        )
        fragment, modified = resolve_anchor(candidate, b"<html></html>", "preserve")
        assert fragment is None
        assert modified is None


class TestRoundTrip:
    """测试完整 round-trip."""

    def test_fix_epub3_roundtrip(self, sample_epub3_path, temp_dir):
        backend = EbooklibBackend()
        service = RepairService(backend)
        output = temp_dir / "roundtrip.epub"

        options = RepairOptions(ai_mode=AiMode.OFF, anchor_policy=AnchorPolicy.PRESERVE)
        report = service.fix(str(sample_epub3_path), str(output), options)

        assert report.success is True
        assert output.exists()

        # Verify the output can be re-read
        structure = backend.read_structure(str(output))
        assert structure.package is not None
        assert structure.version == EpubVersion.EPUB3

    def test_fix_epub2_roundtrip(self, sample_epub2_path, temp_dir):
        backend = EbooklibBackend()
        service = RepairService(backend)
        output = temp_dir / "roundtrip2.epub"

        options = RepairOptions(ai_mode=AiMode.OFF, anchor_policy=AnchorPolicy.PRESERVE)
        report = service.fix(str(sample_epub2_path), str(output), options)

        assert report.success is True
        assert output.exists()

        structure = backend.read_structure(str(output))
        assert structure.package is not None
        assert structure.version == EpubVersion.EPUB2
