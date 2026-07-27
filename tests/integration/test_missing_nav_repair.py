"""Tests for missing nav/NCX repair (F16).

Covers all 6 scenarios where EPUB navigation is missing or broken.
Each test verifies that fix() creates proper navigation and updates OPF.
"""

from __future__ import annotations

import io
import zipfile
from pathlib import Path

import pytest

from epub_toc_fixer.adapters.epub.ebooklib_backend import EbooklibBackend
from epub_toc_fixer.adapters.epub.xml_support import NAMESPACES, parse_xml_safe
from epub_toc_fixer.models.reports import AiMode, AnchorPolicy, RepairOptions
from epub_toc_fixer.repair.service import RepairService


# ── Helpers ──────────────────────────────────────────────────────────────


def _make_epub3_no_nav_manifest() -> bytes:
    """EPUB3 whose OPF manifest has NO nav item at all."""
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
        <dc:identifier id="uid">no-nav-001</dc:identifier>
        <dc:title>No Nav Book</dc:title>
        <dc:language>en</dc:language>
    </metadata>
    <manifest>
        <item id="ch1" href="ch1.xhtml" media-type="application/xhtml+xml"/>
    </manifest>
    <spine>
        <itemref idref="ch1"/>
    </spine>
</package>""",
        )
        zf.writestr(
            "OEBPS/ch1.xhtml",
            """<?xml version="1.0"?>
<html xmlns="http://www.w3.org/1999/xhtml">
<body><h1 id="h1">Chapter 1</h1><p>Content.</p></body>
</html>""",
        )
    return buf.getvalue()


def _make_epub3_nav_item_but_file_missing() -> bytes:
    """EPUB3 with nav manifest item pointing to non-existent file."""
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
        <dc:identifier id="uid">missing-file-001</dc:identifier>
        <dc:title>Missing Nav File</dc:title>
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
        # nav.xhtml is NOT written — file is missing
        zf.writestr(
            "OEBPS/ch1.xhtml",
            """<?xml version="1.0"?>
<html xmlns="http://www.w3.org/1999/xhtml">
<body><h1 id="h1">Chapter 1</h1><p>Content.</p></body>
</html>""",
        )
    return buf.getvalue()


def _make_epub3_nav_exists_but_no_toc() -> bytes:
    """EPUB3 with nav file that has no epub:type='toc' nav element."""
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
        <dc:identifier id="uid">no-toc-001</dc:identifier>
        <dc:title>No TOC Nav</dc:title>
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
        # nav exists but has no toc nav — only landmarks
        zf.writestr(
            "OEBPS/nav.xhtml",
            """<?xml version="1.0"?>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops">
<body>
    <nav epub:type="landmarks" id="landmarks">
        <ol><li><a href="ch1.xhtml">Chapter 1</a></li></ol>
    </nav>
</body>
</html>""",
        )
        zf.writestr(
            "OEBPS/ch1.xhtml",
            """<?xml version="1.0"?>
<html xmlns="http://www.w3.org/1999/xhtml">
<body><h1 id="h1">Chapter 1</h1><p>Content.</p></body>
</html>""",
        )
    return buf.getvalue()


def _make_epub2_no_ncx() -> bytes:
    """EPUB2 with no NCX manifest item."""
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
<package version="2.0" xmlns="http://www.idpf.org/2007/opf" unique-identifier="uid">
    <metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
        <dc:identifier id="uid">no-ncx-001</dc:identifier>
        <dc:title>No NCX Book</dc:title>
        <dc:language>en</dc:language>
    </metadata>
    <manifest>
        <item id="ch1" href="ch1.xhtml" media-type="application/xhtml+xml"/>
    </manifest>
    <spine>
        <itemref idref="ch1"/>
    </spine>
</package>""",
        )
        zf.writestr(
            "OEBPS/ch1.xhtml",
            """<?xml version="1.0"?>
<html xmlns="http://www.w3.org/1999/xhtml">
<body><h1 id="h1">Chapter 1</h1><p>Content.</p></body>
</html>""",
        )
    return buf.getvalue()


def _make_epub2_ncx_item_but_file_missing() -> bytes:
    """EPUB2 with NCX manifest item pointing to non-existent file."""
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
<package version="2.0" xmlns="http://www.idpf.org/2007/opf" unique-identifier="uid">
    <metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
        <dc:identifier id="uid">missing-ncx-001</dc:identifier>
        <dc:title>Missing NCX File</dc:title>
        <dc:language>en</dc:language>
    </metadata>
    <manifest>
        <item id="ncx" href="toc.ncx" media-type="application/x-dtbncx+xml"/>
        <item id="ch1" href="ch1.xhtml" media-type="application/xhtml+xml"/>
    </manifest>
    <spine toc="ncx">
        <itemref idref="ch1"/>
    </spine>
</package>""",
        )
        # toc.ncx is NOT written
        zf.writestr(
            "OEBPS/ch1.xhtml",
            """<?xml version="1.0"?>
<html xmlns="http://www.w3.org/1999/xhtml">
<body><h1 id="h1">Chapter 1</h1><p>Content.</p></body>
</html>""",
        )
    return buf.getvalue()


def _make_epub2_spine_no_toc_attr() -> bytes:
    """EPUB2 with NCX but spine missing toc attribute."""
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
<package version="2.0" xmlns="http://www.idpf.org/2007/opf" unique-identifier="uid">
    <metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
        <dc:identifier id="uid">no-toc-attr-001</dc:identifier>
        <dc:title>Spine No TOC</dc:title>
        <dc:language>en</dc:language>
    </metadata>
    <manifest>
        <item id="ncx" href="toc.ncx" media-type="application/x-dtbncx+xml"/>
        <item id="ch1" href="ch1.xhtml" media-type="application/xhtml+xml"/>
    </manifest>
    <spine>
        <itemref idref="ch1"/>
    </spine>
</package>""",
        )
        zf.writestr(
            "OEBPS/toc.ncx",
            """<?xml version="1.0"?>
<ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" version="2005-1">
    <head><meta name="dtb:uid" content="no-toc-attr-001"/></head>
    <docTitle><text>Spine No TOC</text></docTitle>
    <navMap>
        <navPoint id="np-1" playOrder="1">
            <navLabel><text>Chapter 1</text></navLabel>
            <content src="ch1.xhtml"/>
        </navPoint>
    </navMap>
</ncx>""",
        )
        zf.writestr(
            "OEBPS/ch1.xhtml",
            """<?xml version="1.0"?>
<html xmlns="http://www.w3.org/1999/xhtml">
<body><h1 id="h1">Chapter 1</h1><p>Content.</p></body>
</html>""",
        )
    return buf.getvalue()


def _extract_nav_hrefs(nav_bytes: bytes) -> list[str]:
    """Extract all href values from a nav.xhtml document."""
    root = parse_xml_safe(nav_bytes)
    xhtml_ns = NAMESPACES["xhtml"]
    epub_ns = NAMESPACES["epub"]
    hrefs = []
    for nav in root.iter(f"{{{xhtml_ns}}}nav"):
        epub_type = nav.get(f"{{{epub_ns}}}type", "")
        if epub_type == "toc":
            for a in nav.iter(f"{{{xhtml_ns}}}a"):
                href = a.get("href", "")
                if href:
                    hrefs.append(href)
    return hrefs


def _extract_ncx_srcs(ncx_bytes: bytes) -> list[str]:
    """Extract all content src values from a toc.ncx document."""
    root = parse_xml_safe(ncx_bytes)
    ncx_ns = NAMESPACES["ncx"]
    srcs = []
    for content in root.iter(f"{{{ncx_ns}}}content"):
        src = content.get("src", "")
        if src:
            srcs.append(src)
    return srcs


def _get_manifest_nav_item(opf_bytes: bytes) -> dict | None:
    """Find the nav item in an OPF manifest."""
    root = parse_xml_safe(opf_bytes)
    opf_ns = NAMESPACES["opf"]
    manifest = root.find(f"{{{opf_ns}}}manifest")
    if manifest is None:
        manifest = root.find("manifest")
    if manifest is None:
        return None
    for item in manifest:
        tag = item.tag.split("}")[-1] if "}" in item.tag else item.tag
        if tag == "item":
            props = item.get("properties", "")
            if "nav" in props.split():
                return {
                    "id": item.get("id", ""),
                    "href": item.get("href", ""),
                    "media-type": item.get("media-type", ""),
                }
    return None


def _get_spine_toc_attr(opf_bytes: bytes) -> str | None:
    """Get the spine toc attribute value."""
    root = parse_xml_safe(opf_bytes)
    opf_ns = NAMESPACES["opf"]
    spine = root.find(f"{{{opf_ns}}}spine")
    if spine is None:
        spine = root.find("spine")
    if spine is None:
        return None
    return spine.get("toc")


# ── Tests ────────────────────────────────────────────────────────────────


class TestMissingNavRepair:
    """Tests for EPUB3 missing navigation document scenarios."""

    def test_epub3_no_nav_manifest_creates_nav(self, tmp_path: Path):
        """EPUB3 with no nav manifest item should get a new nav.xhtml."""
        epub_data = _make_epub3_no_nav_manifest()
        input_path = tmp_path / "input.epub"
        output_path = tmp_path / "output.epub"
        input_path.write_bytes(epub_data)

        backend = EbooklibBackend()
        service = RepairService(backend)
        options = RepairOptions(ai_mode=AiMode.OFF, anchor_policy=AnchorPolicy.PRESERVE)
        report = service.fix(str(input_path), str(output_path), options)

        assert report.success, f"fix failed: {report.messages}"
        assert output_path.exists()

        with zipfile.ZipFile(str(output_path)) as zf:
            names = zf.namelist()
            # A nav.xhtml must exist in output
            nav_entries = [n for n in names if n.endswith((".xhtml", ".html")) and "nav" in n.lower()]
            assert len(nav_entries) >= 1, f"No nav file created. Entries: {names}"

            # OPF must have a nav manifest item
            opf = zf.read("OEBPS/content.opf")
            nav_item = _get_manifest_nav_item(opf)
            assert nav_item is not None, "OPF manifest has no nav item after repair"
            assert "nav" in nav_item["media-type"] or nav_item["media-type"] == "application/xhtml+xml"

            # nav must have toc content
            nav_bytes = zf.read(nav_entries[0])
            hrefs = _extract_nav_hrefs(nav_bytes)
            assert len(hrefs) > 0, "nav has no toc links"

            # Each href must point to a real file (relative to nav location)
            nav_dir = nav_entries[0].rsplit("/", 1)[0] if "/" in nav_entries[0] else ""
            for href in hrefs:
                path_part = href.split("#")[0]
                if path_part:
                    # Resolve relative to nav location
                    if nav_dir:
                        full_path = f"{nav_dir}/{path_part}"
                    else:
                        full_path = path_part
                    assert full_path in names, f"nav href {href} points to non-existent file (resolved: {full_path})"

    def test_epub3_nav_file_missing_creates_new(self, tmp_path: Path):
        """EPUB3 with nav item but missing file should create nav."""
        epub_data = _make_epub3_nav_item_but_file_missing()
        input_path = tmp_path / "input.epub"
        output_path = tmp_path / "output.epub"
        input_path.write_bytes(epub_data)

        backend = EbooklibBackend()
        service = RepairService(backend)
        options = RepairOptions(ai_mode=AiMode.OFF, anchor_policy=AnchorPolicy.PRESERVE)
        report = service.fix(str(input_path), str(output_path), options)

        assert report.success, f"fix failed: {report.messages}"

        with zipfile.ZipFile(str(output_path)) as zf:
            names = zf.namelist()
            assert "OEBPS/nav.xhtml" in names, "nav.xhtml was not created"

            nav_bytes = zf.read("OEBPS/nav.xhtml")
            hrefs = _extract_nav_hrefs(nav_bytes)
            assert len(hrefs) > 0, "nav has no toc links"

    def test_epub3_nav_without_toc_gets_toc(self, tmp_path: Path):
        """EPUB3 with nav file but no toc nav should get toc."""
        epub_data = _make_epub3_nav_exists_but_no_toc()
        input_path = tmp_path / "input.epub"
        output_path = tmp_path / "output.epub"
        input_path.write_bytes(epub_data)

        backend = EbooklibBackend()
        service = RepairService(backend)
        options = RepairOptions(ai_mode=AiMode.OFF, anchor_policy=AnchorPolicy.PRESERVE)
        report = service.fix(str(input_path), str(output_path), options)

        assert report.success, f"fix failed: {report.messages}"

        with zipfile.ZipFile(str(output_path)) as zf:
            nav_bytes = zf.read("OEBPS/nav.xhtml")
            hrefs = _extract_nav_hrefs(nav_bytes)
            assert len(hrefs) > 0, "nav has no toc links after repair"

    def test_epub2_no_ncx_creates_ncx(self, tmp_path: Path):
        """EPUB2 with no NCX should get a new toc.ncx."""
        epub_data = _make_epub2_no_ncx()
        input_path = tmp_path / "input.epub"
        output_path = tmp_path / "output.epub"
        input_path.write_bytes(epub_data)

        backend = EbooklibBackend()
        service = RepairService(backend)
        options = RepairOptions(ai_mode=AiMode.OFF, anchor_policy=AnchorPolicy.PRESERVE)
        report = service.fix(str(input_path), str(output_path), options)

        assert report.success, f"fix failed: {report.messages}"

        with zipfile.ZipFile(str(output_path)) as zf:
            names = zf.namelist()
            ncx_entries = [n for n in names if n.endswith(".ncx")]
            assert len(ncx_entries) >= 1, f"No NCX file created. Entries: {names}"

            # OPF must have NCX manifest item
            opf = zf.read("OEBPS/content.opf")
            root = parse_xml_safe(opf)
            opf_ns = NAMESPACES["opf"]
            manifest = root.find(f"{{{opf_ns}}}manifest")
            has_ncx = False
            for item in manifest:
                tag = item.tag.split("}")[-1] if "}" in item.tag else item.tag
                if tag == "item" and item.get("media-type") == "application/x-dtbncx+xml":
                    has_ncx = True
                    break
            assert has_ncx, "OPF manifest has no NCX item after repair"

            # spine must have toc attribute
            spine_toc = _get_spine_toc_attr(opf)
            assert spine_toc is not None, "spine missing toc attribute after repair"

            # NCX must have content
            ncx_bytes = zf.read(ncx_entries[0])
            srcs = _extract_ncx_srcs(ncx_bytes)
            assert len(srcs) > 0, "NCX has no nav points"

    def test_epub2_ncx_file_missing_creates_new(self, tmp_path: Path):
        """EPUB2 with NCX item but missing file should create NCX."""
        epub_data = _make_epub2_ncx_item_but_file_missing()
        input_path = tmp_path / "input.epub"
        output_path = tmp_path / "output.epub"
        input_path.write_bytes(epub_data)

        backend = EbooklibBackend()
        service = RepairService(backend)
        options = RepairOptions(ai_mode=AiMode.OFF, anchor_policy=AnchorPolicy.PRESERVE)
        report = service.fix(str(input_path), str(output_path), options)

        assert report.success, f"fix failed: {report.messages}"

        with zipfile.ZipFile(str(output_path)) as zf:
            names = zf.namelist()
            assert "OEBPS/toc.ncx" in names, "toc.ncx was not created"

    def test_epub2_spine_missing_toc_attr(self, tmp_path: Path):
        """EPUB2 with NCX but spine missing toc attribute should be fixed."""
        epub_data = _make_epub2_spine_no_toc_attr()
        input_path = tmp_path / "input.epub"
        output_path = tmp_path / "output.epub"
        input_path.write_bytes(epub_data)

        backend = EbooklibBackend()
        service = RepairService(backend)
        options = RepairOptions(ai_mode=AiMode.OFF, anchor_policy=AnchorPolicy.PRESERVE)
        report = service.fix(str(input_path), str(output_path), options)

        assert report.success, f"fix failed: {report.messages}"

        with zipfile.ZipFile(str(output_path)) as zf:
            opf = zf.read("OEBPS/content.opf")
            spine_toc = _get_spine_toc_attr(opf)
            assert spine_toc is not None, "spine toc attribute not set"

    def test_input_file_not_modified(self, tmp_path: Path):
        """Input file must not be modified after fix."""
        epub_data = _make_epub3_no_nav_manifest()
        input_path = tmp_path / "input.epub"
        output_path = tmp_path / "output.epub"
        input_path.write_bytes(epub_data)

        original_bytes = input_path.read_bytes()

        backend = EbooklibBackend()
        service = RepairService(backend)
        options = RepairOptions(ai_mode=AiMode.OFF, anchor_policy=AnchorPolicy.PRESERVE)
        service.fix(str(input_path), str(output_path), options)

        assert input_path.read_bytes() == original_bytes, "Input file was modified"

    def test_second_fix_no_duplicate_manifest_items(self, tmp_path: Path):
        """Running fix twice should not add duplicate nav items to manifest."""
        epub_data = _make_epub3_no_nav_manifest()
        input_path = tmp_path / "input.epub"
        output1_path = tmp_path / "output1.epub"
        output2_path = tmp_path / "output2.epub"
        input_path.write_bytes(epub_data)

        backend = EbooklibBackend()
        service = RepairService(backend)
        options = RepairOptions(ai_mode=AiMode.OFF, anchor_policy=AnchorPolicy.PRESERVE)

        # First fix
        report1 = service.fix(str(input_path), str(output1_path), options)
        assert report1.success

        # Second fix (on output of first)
        report2 = service.fix(str(output1_path), str(output2_path), options)
        assert report2.success

        with zipfile.ZipFile(str(output2_path)) as zf:
            opf = zf.read("OEBPS/content.opf")
            root = parse_xml_safe(opf)
            opf_ns = NAMESPACES["opf"]
            manifest = root.find(f"{{{opf_ns}}}manifest")
            nav_count = 0
            for item in manifest:
                tag = item.tag.split("}")[-1] if "}" in item.tag else item.tag
                if tag == "item" and "nav" in (item.get("properties") or "").split():
                    nav_count += 1
            assert nav_count <= 1, f"Found {nav_count} nav items in manifest (should be <= 1)"

    def test_output_reread_has_nav(self, tmp_path: Path):
        """Output EPUB re-read must show has_nav=True."""
        epub_data = _make_epub3_no_nav_manifest()
        input_path = tmp_path / "input.epub"
        output_path = tmp_path / "output.epub"
        input_path.write_bytes(epub_data)

        backend = EbooklibBackend()
        service = RepairService(backend)
        options = RepairOptions(ai_mode=AiMode.OFF, anchor_policy=AnchorPolicy.PRESERVE)
        report = service.fix(str(input_path), str(output_path), options)

        assert report.success

        # Re-read the output
        structure = backend.read_structure(str(output_path))
        assert structure.has_nav, "Re-read output shows has_nav=False"
