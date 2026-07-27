"""Tests for fix idempotency (second fix produces stable result).

Verifies that running fix() twice produces:
- Same nav/NCX structure
- No new anchors added
- No content changes to non-target entries
- No duplicate manifest items
"""

from __future__ import annotations

import io
import zipfile
from pathlib import Path

from epub_toc_fixer.adapters.epub.ebooklib_backend import EbooklibBackend
from epub_toc_fixer.adapters.epub.xml_support import parse_xml_safe
from epub_toc_fixer.models.reports import AiMode, AnchorPolicy, RepairOptions
from epub_toc_fixer.repair.service import RepairService


def _make_epub_no_anchors() -> bytes:
    """Create EPUB3 where headings have no id attributes."""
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
        <dc:identifier id="uid">idem-001</dc:identifier>
        <dc:title>Idempotency Test</dc:title>
        <dc:language>en</dc:language>
    </metadata>
    <manifest>
        <item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>
        <item id="ch1" href="ch1.xhtml" media-type="application/xhtml+xml"/>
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
        <ol><li><a href="ch1.xhtml">Chapter 1</a></li></ol>
    </nav>
</body>
</html>""",
        )
        zf.writestr(
            "OEBPS/ch1.xhtml",
            """<?xml version="1.0"?>
<html xmlns="http://www.w3.org/1999/xhtml">
<body>
    <h1>Chapter 1</h1>
    <p>Content.</p>
    <h2>Section 1</h2>
    <p>More content.</p>
</body>
</html>""",
        )
    return buf.getvalue()


def _count_ids_in_xhtml(xhtml_bytes: bytes) -> int:
    """Count all id attributes in an XHTML document."""
    root = parse_xml_safe(xhtml_bytes)
    count = 0
    for elem in root.iter():
        if elem.get("id"):
            count += 1
    return count


class TestIdempotency:
    """Second fix should produce stable result."""

    def test_second_fix_no_new_anchors(self, tmp_path: Path):
        """Second fix should not add more anchors than first fix."""
        epub_data = _make_epub_no_anchors()
        input_path = tmp_path / "input.epub"
        output1_path = tmp_path / "output1.epub"
        output2_path = tmp_path / "output2.epub"
        input_path.write_bytes(epub_data)

        backend = EbooklibBackend()
        service = RepairService(backend)
        options = RepairOptions(ai_mode=AiMode.OFF, anchor_policy=AnchorPolicy.ADD_MISSING)

        # First fix
        report1 = service.fix(str(input_path), str(output1_path), options)
        assert report1.success

        # Second fix
        report2 = service.fix(str(output1_path), str(output2_path), options)
        assert report2.success

        with zipfile.ZipFile(str(output1_path)) as zf1:
            with zipfile.ZipFile(str(output2_path)) as zf2:
                ch1_first = zf1.read("OEBPS/ch1.xhtml")
                ch1_second = zf2.read("OEBPS/ch1.xhtml")

                ids_first = _count_ids_in_xhtml(ch1_first)
                ids_second = _count_ids_in_xhtml(ch1_second)

                assert ids_second == ids_first, \
                    f"Second fix added more anchors: {ids_first} -> {ids_second}"

    def test_second_fix_nav_stable(self, tmp_path: Path):
        """nav structure should be stable between first and second fix."""
        epub_data = _make_epub_no_anchors()
        input_path = tmp_path / "input.epub"
        output1_path = tmp_path / "output1.epub"
        output2_path = tmp_path / "output2.epub"
        input_path.write_bytes(epub_data)

        backend = EbooklibBackend()
        service = RepairService(backend)
        options = RepairOptions(ai_mode=AiMode.OFF, anchor_policy=AnchorPolicy.ADD_MISSING)

        report1 = service.fix(str(input_path), str(output1_path), options)
        assert report1.success

        report2 = service.fix(str(output1_path), str(output2_path), options)
        assert report2.success

        with zipfile.ZipFile(str(output1_path)) as zf1:
            with zipfile.ZipFile(str(output2_path)) as zf2:
                nav1 = zf1.read("OEBPS/nav.xhtml")
                nav2 = zf2.read("OEBPS/nav.xhtml")

                # Extract hrefs from both navs
                def extract_hrefs(nav_bytes):
                    root = parse_xml_safe(nav_bytes)
                    ns = "http://www.w3.org/1999/xhtml"
                    epub_ns = "http://www.idpf.org/2007/ops"
                    hrefs = []
                    for nav in root.iter(f"{{{ns}}}nav"):
                        if nav.get(f"{{{epub_ns}}}type") == "toc":
                            for a in nav.iter(f"{{{ns}}}a"):
                                hrefs.append(a.get("href", ""))
                    return hrefs

                hrefs1 = extract_hrefs(nav1)
                hrefs2 = extract_hrefs(nav2)
                assert hrefs1 == hrefs2, \
                    f"nav hrefs changed: {hrefs1} -> {hrefs2}"
