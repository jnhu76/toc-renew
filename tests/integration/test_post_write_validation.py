"""Tests for post-write validation (F11).

Verifies that fix() re-opens the output and validates structure,
rejecting corrupted output.
"""

from __future__ import annotations

import io
import zipfile
from pathlib import Path

import pytest

from epub_toc_fixer.adapters.epub.ebooklib_backend import EbooklibBackend
from epub_toc_fixer.models.reports import AiMode, AnchorPolicy, RepairOptions
from epub_toc_fixer.repair.service import RepairService


def _make_valid_epub() -> bytes:
    """Create a minimal valid EPUB3."""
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
        <dc:identifier id="uid">pwv-001</dc:identifier>
        <dc:title>Post-Write Validation Test</dc:title>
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
<body><h1 id="ch1-h1">Chapter 1</h1><p>Content.</p></body>
</html>""",
        )
    return buf.getvalue()


class CorruptingBackend(EbooklibBackend):
    """Backend that corrupts nav href after writing."""

    def write_epub(self, source_path, output_path, modified_entries, new_entries=None):
        super().write_epub(source_path, output_path, modified_entries, new_entries)
        # Corrupt the nav href after writing
        with zipfile.ZipFile(output_path, "a") as zf:
            nav = zf.read("OEBPS/nav.xhtml")
            corrupted = nav.replace(b"ch1.xhtml", b"nonexistent.xhtml")
            # We can't easily modify in-place, so we rewrite
            # Use a temp approach
            import tempfile
            import os

            tmp_path = str(output_path) + ".corrupt.tmp"
            with zipfile.ZipFile(tmp_path, "w") as zf_out:
                for name in zf.namelist():
                    data = zf.read(name)
                    if name == "OEBPS/nav.xhtml":
                        data = corrupted
                    zf_out.writestr(name, data)
            os.replace(tmp_path, output_path)


class TestPostWriteValidation:
    """F11: fix() must validate output and reject corruption."""

    def test_corrupted_output_rejected(self, tmp_path: Path):
        """If output nav is corrupted, fix() must report failure."""
        epub_data = _make_valid_epub()
        input_path = tmp_path / "input.epub"
        output_path = tmp_path / "output.epub"
        input_path.write_bytes(epub_data)

        backend = CorruptingBackend()
        service = RepairService(backend)
        options = RepairOptions(ai_mode=AiMode.OFF, anchor_policy=AnchorPolicy.PRESERVE)
        report = service.fix(str(input_path), str(output_path), options)

        # fix() should detect the corruption and fail
        assert report.success is False, \
            f"fix() should reject corrupted output. Messages: {report.messages}"

    def test_valid_output_succeeds(self, tmp_path: Path):
        """Normal valid output should succeed."""
        epub_data = _make_valid_epub()
        input_path = tmp_path / "input.epub"
        output_path = tmp_path / "output.epub"
        input_path.write_bytes(epub_data)

        backend = EbooklibBackend()
        service = RepairService(backend)
        options = RepairOptions(ai_mode=AiMode.OFF, anchor_policy=AnchorPolicy.PRESERVE)
        report = service.fix(str(input_path), str(output_path), options)

        assert report.success, f"fix failed: {report.messages}"
