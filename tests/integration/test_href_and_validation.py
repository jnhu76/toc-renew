"""Tests for href resolution (F14) and strict validation (F10).

Covers:
- F14: nav hrefs relative to nav location, not OPF
- F10: strict validation rejects broken links
"""

from __future__ import annotations

import io
import zipfile
from pathlib import Path

import pytest

from epub_toc_fixer.adapters.epub.ebooklib_backend import EbooklibBackend
from epub_toc_fixer.adapters.epub.xml_support import parse_xml_safe
from epub_toc_fixer.models.reports import AiMode, AnchorPolicy, RepairOptions
from epub_toc_fixer.models.toc import TocNode, TocProposal
from epub_toc_fixer.repair.service import RepairService
from epub_toc_fixer.validation.toc import validate_toc


def _make_nonflat_epub() -> bytes:
    """Create EPUB3 with nav in same dir as OPF, content in subdirectory.

    OPF: OEBPS/content.opf
    nav: OEBPS/nav.xhtml
    content: OEBPS/Text/ch1.xhtml
    """
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("mimetype", "application/epub+zip", compress_type=zipfile.ZIP_STORED)
        zf.writestr(
            "META-INF/container.xml",
            """<?xml version="1.0"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
    <rootfiles>
        <rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/>
    </rootfiles>
</container>""",
        )
        zf.writestr(
            "OEBPS/content.opf",
            """<?xml version="1.0"?>
<package version="3.0" xmlns="http://www.idpf.org/2007/opf" unique-identifier="uid">
    <metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
        <dc:identifier id="uid">nonflat-001</dc:identifier>
        <dc:title>Non-Flat EPUB</dc:title>
        <dc:language>en</dc:language>
    </metadata>
    <manifest>
        <item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>
        <item id="ch1" href="Text/ch1.xhtml" media-type="application/xhtml+xml"/>
    </manifest>
    <spine>
        <itemref idref="ch1"/>
    </spine>
</package>""",
        )
        zf.writestr(
            "OEBPS/nav.xhtml",
            """<?xml version="1.0"?>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops">
<body>
    <nav epub:type="toc" id="toc">
        <ol><li><a href="Text/ch1.xhtml">Chapter 1</a></li></ol>
    </nav>
</body>
</html>""",
        )
        zf.writestr(
            "OEBPS/Text/ch1.xhtml",
            """<?xml version="1.0"?>
<html xmlns="http://www.w3.org/1999/xhtml">
<body><h1 id="ch1-h1">Chapter 1</h1><p>Content.</p></body>
</html>""",
        )
    return buf.getvalue()


class TestNonFlatHref:
    """F14: nav hrefs must be relative to nav location."""

    def test_href_relative_to_nav_with_anchor(self, tmp_path: Path):
        """With ADD_MISSING, nav href should be Text/ch1.xhtml#generated-id."""
        epub_data = _make_nonflat_epub()
        input_path = tmp_path / "input.epub"
        output_path = tmp_path / "output.epub"
        input_path.write_bytes(epub_data)

        backend = EbooklibBackend()
        service = RepairService(backend)
        options = RepairOptions(ai_mode=AiMode.OFF, anchor_policy=AnchorPolicy.ADD_MISSING)
        report = service.fix(str(input_path), str(output_path), options)

        assert report.success, f"fix failed: {report.messages}"

        with zipfile.ZipFile(str(output_path)) as zf:
            nav = zf.read("OEBPS/nav.xhtml")

        # nav href should be relative to nav location (OEBPS/)
        # Content is at OEBPS/Text/ch1.xhtml, so href should be Text/ch1.xhtml#...
        nav_str = nav.decode("utf-8")
        assert "Text/ch1.xhtml" in nav_str, \
            f"nav href should be relative to nav location. Got: {nav_str}"
        # Should NOT be OEBPS/Text/ch1.xhtml (that would be relative to ZIP root)
        assert "OEBPS/Text/ch1.xhtml" not in nav_str, \
            f"nav href should not include OPF dir prefix. Got: {nav_str}"


class TestStrictValidation:
    """F10: strict validation must reject broken links."""

    def test_strict_rejects_nonexistent_xhtml(self):
        """TOC pointing to non-existent XHTML should fail strict validation."""
        toc = TocProposal(
            nodes=[TocNode(title="Bad", href="nonexistent.xhtml")],
            source="test",
        )
        result = validate_toc(
            toc,
            manifest_hrefs={"ch1.xhtml"},
            spine_hrefs=["ch1.xhtml"],
            available_target_ids={"ch1.xhtml"},
            strict=True,
        )
        assert result.is_valid is False, "Strict validation should reject non-existent XHTML"

    def test_strict_rejects_javascript_url(self):
        """javascript: URL should be rejected."""
        toc = TocProposal(
            nodes=[TocNode(title="Evil", href="javascript:alert(1)")],
            source="test",
        )
        result = validate_toc(
            toc,
            manifest_hrefs={"ch1.xhtml"},
            spine_hrefs=["ch1.xhtml"],
            available_target_ids={"ch1.xhtml"},
            strict=True,
        )
        assert result.is_valid is False, "javascript: URL should be rejected"

    def test_strict_rejects_empty_href(self):
        """Empty href should be rejected."""
        toc = TocProposal(
            nodes=[TocNode(title="Empty", href="")],
            source="test",
        )
        result = validate_toc(
            toc,
            manifest_hrefs={"ch1.xhtml"},
            spine_hrefs=["ch1.xhtml"],
            available_target_ids={"ch1.xhtml"},
            strict=True,
        )
        assert result.is_valid is False, "Empty href should be rejected"

    def test_nonstrict_warns_on_unknown_target(self):
        """Non-strict mode should warn (not error) on unknown targets."""
        toc = TocProposal(
            nodes=[TocNode(title="Unknown", href="unknown.xhtml")],
            source="test",
        )
        result = validate_toc(
            toc,
            manifest_hrefs={"ch1.xhtml"},
            spine_hrefs=["ch1.xhtml"],
            available_target_ids={"ch1.xhtml"},
            strict=False,
        )
        # Non-strict should still be valid but with warnings
        assert result.is_valid is True
        assert len(result.warnings) > 0
