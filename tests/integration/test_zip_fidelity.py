"""Tests for ZIP entry metadata preservation (F3, F7).

Verifies that unmodified entries preserve:
- Decompressed content (SHA-256)
- CRC
- compress_type
- mimetype is first and ZIP_STORED
"""

from __future__ import annotations

import hashlib
import io
import zipfile
from pathlib import Path

from epub_toc_fixer.adapters.epub.ebooklib_backend import EbooklibBackend
from epub_toc_fixer.models.reports import AiMode, AnchorPolicy, RepairOptions
from epub_toc_fixer.repair.service import RepairService


def _make_epub_with_stored_image() -> bytes:
    """Create EPUB3 with a STORED image (not compressed)."""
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
        <dc:identifier id="uid">zip-fidelity-001</dc:identifier>
        <dc:title>ZIP Fidelity Test</dc:title>
        <dc:language>en</dc:language>
    </metadata>
    <manifest>
        <item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>
        <item id="ch1" href="ch1.xhtml" media-type="application/xhtml+xml"/>
        <item id="img" href="image.png" media-type="image/png"/>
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
<body><h1 id="ch1-h1">Chapter 1</h1><p>Content.</p></body>
</html>""",
        )
        # Add a STORED image (simulating a pre-compressed PNG)
        image_data = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100  # fake PNG
        zf.writestr("OEBPS/image.png", image_data, compress_type=zipfile.ZIP_STORED)
    return buf.getvalue()


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class TestZipFidelity:
    """F3, F7: Unmodified entries must preserve content and metadata."""

    def test_unmodified_entries_preserve_content(self, tmp_path: Path):
        """Non-target entries must have identical decompressed content."""
        epub_data = _make_epub_with_stored_image()
        input_path = tmp_path / "input.epub"
        output_path = tmp_path / "output.epub"
        input_path.write_bytes(epub_data)

        backend = EbooklibBackend()
        service = RepairService(backend)
        options = RepairOptions(ai_mode=AiMode.OFF, anchor_policy=AnchorPolicy.PRESERVE)
        report = service.fix(str(input_path), str(output_path), options)

        assert report.success, f"fix failed: {report.messages}"

        with zipfile.ZipFile(str(input_path)) as zf_in:
            with zipfile.ZipFile(str(output_path)) as zf_out:
                for name in zf_in.namelist():
                    if name in ("OEBPS/nav.xhtml", "OEBPS/content.opf"):
                        continue  # modified entries
                    in_data = zf_in.read(name)
                    out_data = zf_out.read(name)
                    assert _sha256(in_data) == _sha256(out_data), \
                        f"Entry {name} content changed"

    def test_unmodified_entries_preserve_compression(self, tmp_path: Path):
        """Non-target entries must retain original compress_type."""
        epub_data = _make_epub_with_stored_image()
        input_path = tmp_path / "input.epub"
        output_path = tmp_path / "output.epub"
        input_path.write_bytes(epub_data)

        backend = EbooklibBackend()
        service = RepairService(backend)
        options = RepairOptions(ai_mode=AiMode.OFF, anchor_policy=AnchorPolicy.PRESERVE)
        report = service.fix(str(input_path), str(output_path), options)

        assert report.success

        with zipfile.ZipFile(str(input_path)) as zf_in:
            with zipfile.ZipFile(str(output_path)) as zf_out:
                for name in zf_in.namelist():
                    if name in ("OEBPS/nav.xhtml", "OEBPS/content.opf"):
                        continue
                    in_info = zf_in.getinfo(name)
                    out_info = zf_out.getinfo(name)
                    assert in_info.compress_type == out_info.compress_type, \
                        f"Entry {name} compress_type changed: {in_info.compress_type} -> {out_info.compress_type}"

    def test_mimetype_first_and_stored(self, tmp_path: Path):
        """mimetype must be first entry and ZIP_STORED."""
        epub_data = _make_epub_with_stored_image()
        input_path = tmp_path / "input.epub"
        output_path = tmp_path / "output.epub"
        input_path.write_bytes(epub_data)

        backend = EbooklibBackend()
        service = RepairService(backend)
        options = RepairOptions(ai_mode=AiMode.OFF, anchor_policy=AnchorPolicy.PRESERVE)
        report = service.fix(str(input_path), str(output_path), options)

        assert report.success

        with zipfile.ZipFile(str(output_path)) as zf_out:
            entries = zf_out.namelist()
            assert entries[0] == "mimetype", f"mimetype not first: {entries}"
            info = zf_out.getinfo("mimetype")
            assert info.compress_type == zipfile.ZIP_STORED, \
                f"mimetype compress_type: {info.compress_type}"
