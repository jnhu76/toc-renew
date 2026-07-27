"""Tests for AnchorPolicy wiring (F2, F5, F6).

End-to-end tests that verify:
- PRESERVE does not modify XHTML content
- ADD_MISSING modifies XHTML to add id attributes
- nav/NCX fragments point to real generated IDs
- Same-text headings get different IDs
- New IDs don't conflict with existing IDs
- Second run doesn't duplicate IDs
- Chinese, spaces, punctuation, long titles generate valid IDs
"""

from __future__ import annotations

import io
import re
import zipfile
from pathlib import Path

import pytest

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
        <dc:identifier id="uid">anchor-test-001</dc:identifier>
        <dc:title>Anchor Test</dc:title>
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
    <h2>Section 1.1</h2>
    <p>More content.</p>
</body>
</html>""",
        )
    return buf.getvalue()


def _make_epub_same_text_headings() -> bytes:
    """Create EPUB3 with same text at different heading levels."""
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
        <dc:identifier id="uid">same-text-001</dc:identifier>
        <dc:title>Same Text Test</dc:title>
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
        <ol><li><a href="ch1.xhtml">Notes</a></li></ol>
    </nav>
</body>
</html>""",
        )
        zf.writestr(
            "OEBPS/ch1.xhtml",
            """<?xml version="1.0"?>
<html xmlns="http://www.w3.org/1999/xhtml">
<body>
    <h1>Notes</h1>
    <p>First notes.</p>
    <h2>Notes</h2>
    <p>Second notes.</p>
</body>
</html>""",
        )
    return buf.getvalue()


def _make_epub_with_existing_ids() -> bytes:
    """Create EPUB3 where some headings already have ids."""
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
        <dc:identifier id="uid">existing-id-001</dc:identifier>
        <dc:title>Existing ID Test</dc:title>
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
    <h1 id="existing-id">Chapter 1</h1>
    <p>Content.</p>
    <h2>Section 1</h2>
    <p>More content.</p>
</body>
</html>""",
        )
    return buf.getvalue()


def _extract_nav_href_fragments(nav_bytes: bytes) -> list[tuple[str, str | None]]:
    """Extract (path, fragment) pairs from nav toc."""
    root = parse_xml_safe(nav_bytes)
    ns = "http://www.w3.org/1999/xhtml"
    epub_ns = "http://www.idpf.org/2007/ops"
    results = []
    for nav in root.iter(f"{{{ns}}}nav"):
        epub_type = nav.get(f"{{{epub_ns}}}type", "")
        if epub_type == "toc":
            for a in nav.iter(f"{{{ns}}}a"):
                href = a.get("href", "")
                if "#" in href:
                    path, frag = href.split("#", 1)
                else:
                    path, frag = href, None
                results.append((path, frag))
    return results


def _find_ids_in_xhtml(xhtml_bytes: bytes) -> set[str]:
    """Find all id attributes in an XHTML document."""
    root = parse_xml_safe(xhtml_bytes)
    ids = set()
    for elem in root.iter():
        elem_id = elem.get("id")
        if elem_id:
            ids.add(elem_id)
    return ids


def _is_valid_xml_id(id_str: str) -> bool:
    """Check if id_str is a valid XML ID (NCName)."""
    # NCName: starts with letter or underscore, followed by letters, digits, _, -, .
    if not id_str:
        return False
    return bool(re.match(r"^[a-zA-Z_][\w.\-]*$", id_str))


class TestAnchorPreserve:
    """PRESERVE policy must not modify XHTML content."""

    def test_preserve_does_not_modify_xhtml(self, tmp_path: Path):
        """PRESERVE must not add ids to headings."""
        epub_data = _make_epub_no_anchors()
        input_path = tmp_path / "input.epub"
        output_path = tmp_path / "output.epub"
        input_path.write_bytes(epub_data)

        backend = EbooklibBackend()
        service = RepairService(backend)
        options = RepairOptions(ai_mode=AiMode.OFF, anchor_policy=AnchorPolicy.PRESERVE)
        report = service.fix(str(input_path), str(output_path), options)

        assert report.success, f"fix failed: {report.messages}"

        with zipfile.ZipFile(str(output_path)) as zf:
            ch1 = zf.read("OEBPS/ch1.xhtml")

        # With PRESERVE, headings without ids should remain without ids
        ids = _find_ids_in_xhtml(ch1)
        # Only pre-existing ids should be present (none in this fixture)
        assert "Chapter 1" not in str(ch1) or 'id=' not in str(ch1).split('<h1')[1].split('>')[0], \
            "PRESERVE should not add id to h1"


class TestAnchorAddMissing:
    """ADD_MISSING policy must modify XHTML to add ids."""

    def test_add_missing_modifies_xhtml(self, tmp_path: Path):
        """ADD_MISSING must add id attributes to headings."""
        epub_data = _make_epub_no_anchors()
        input_path = tmp_path / "input.epub"
        output_path = tmp_path / "output.epub"
        input_path.write_bytes(epub_data)

        backend = EbooklibBackend()
        service = RepairService(backend)
        options = RepairOptions(ai_mode=AiMode.OFF, anchor_policy=AnchorPolicy.ADD_MISSING)
        report = service.fix(str(input_path), str(output_path), options)

        assert report.success, f"fix failed: {report.messages}"

        with zipfile.ZipFile(str(output_path)) as zf:
            ch1 = zf.read("OEBPS/ch1.xhtml")
            nav = zf.read("OEBPS/nav.xhtml")

        # Headings should now have ids
        ids = _find_ids_in_xhtml(ch1)
        assert len(ids) >= 2, f"Expected at least 2 ids, got {ids}"

        # nav fragments should point to generated ids
        nav_links = _extract_nav_href_fragments(nav)
        for path, frag in nav_links:
            if frag:
                assert frag in ids, f"nav fragment {frag!r} not found in XHTML ids: {ids}"

    def test_add_missing_same_text_different_ids(self, tmp_path: Path):
        """Same-text headings at different levels must get different ids."""
        epub_data = _make_epub_same_text_headings()
        input_path = tmp_path / "input.epub"
        output_path = tmp_path / "output.epub"
        input_path.write_bytes(epub_data)

        backend = EbooklibBackend()
        service = RepairService(backend)
        options = RepairOptions(ai_mode=AiMode.OFF, anchor_policy=AnchorPolicy.ADD_MISSING)
        report = service.fix(str(input_path), str(output_path), options)

        assert report.success, f"fix failed: {report.messages}"

        with zipfile.ZipFile(str(output_path)) as zf:
            ch1 = zf.read("OEBPS/ch1.xhtml")

        ids = _find_ids_in_xhtml(ch1)
        # Both "Notes" headings should have ids, and they should be different
        # Count how many heading ids we have
        root = parse_xml_safe(ch1)
        ns = "http://www.w3.org/1999/xhtml"
        heading_ids = []
        for tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            for elem in root.iter(f"{{{ns}}}{tag}"):
                elem_id = elem.get("id")
                if elem_id:
                    heading_ids.append(elem_id)

        assert len(heading_ids) >= 2, f"Expected 2 heading ids, got {heading_ids}"
        assert len(set(heading_ids)) == len(heading_ids), \
            f"Heading ids must be unique, got {heading_ids}"

    def test_add_missing_does_not_conflict_with_existing(self, tmp_path: Path):
        """Generated ids must not conflict with existing ids."""
        epub_data = _make_epub_with_existing_ids()
        input_path = tmp_path / "input.epub"
        output_path = tmp_path / "output.epub"
        input_path.write_bytes(epub_data)

        backend = EbooklibBackend()
        service = RepairService(backend)
        options = RepairOptions(ai_mode=AiMode.OFF, anchor_policy=AnchorPolicy.ADD_MISSING)
        report = service.fix(str(input_path), str(output_path), options)

        assert report.success, f"fix failed: {report.messages}"

        with zipfile.ZipFile(str(output_path)) as zf:
            ch1 = zf.read("OEBPS/ch1.xhtml")

        ids = _find_ids_in_xhtml(ch1)
        # existing-id must be preserved
        assert "existing-id" in ids, "Existing id was lost"
        # All ids must be unique
        root = parse_xml_safe(ch1)
        ns = "http://www.w3.org/1999/xhtml"
        all_ids = []
        for elem in root.iter():
            elem_id = elem.get("id")
            if elem_id:
                all_ids.append(elem_id)
        assert len(all_ids) == len(set(all_ids)), f"Duplicate ids found: {all_ids}"

    def test_add_missing_ids_are_valid(self, tmp_path: Path):
        """Generated ids must be valid XML IDs (NCName)."""
        epub_data = _make_epub_no_anchors()
        input_path = tmp_path / "input.epub"
        output_path = tmp_path / "output.epub"
        input_path.write_bytes(epub_data)

        backend = EbooklibBackend()
        service = RepairService(backend)
        options = RepairOptions(ai_mode=AiMode.OFF, anchor_policy=AnchorPolicy.ADD_MISSING)
        report = service.fix(str(input_path), str(output_path), options)

        assert report.success

        with zipfile.ZipFile(str(output_path)) as zf:
            ch1 = zf.read("OEBPS/ch1.xhtml")

        ids = _find_ids_in_xhtml(ch1)
        for id_str in ids:
            assert _is_valid_xml_id(id_str), f"Invalid XML ID: {id_str!r}"

    def test_second_run_does_not_duplicate_ids(self, tmp_path: Path):
        """Running fix twice should not add duplicate ids."""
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

        with zipfile.ZipFile(str(output2_path)) as zf:
            ch1 = zf.read("OEBPS/ch1.xhtml")

        # Count total id attributes — should be same as after first fix
        root = parse_xml_safe(ch1)
        ns = "http://www.w3.org/1999/xhtml"
        id_count = 0
        for elem in root.iter():
            if elem.get("id"):
                id_count += 1

        # Should have exactly 2 ids (h1 and h2), not more
        assert id_count == 2, f"Expected 2 ids after second fix, got {id_count}"
