"""测试 PDF backend."""

from pathlib import Path

import pytest

from epub_toc_fixer.adapters.pdf.backend import (
    extract_text_candidates,
    read_pdf_structure,
    write_pdf_toc,
)
from epub_toc_fixer.adapters.pdf.service import PdfRepairService
from epub_toc_fixer.models.reports import RepairOptions
from epub_toc_fixer.models.toc import TocNode


def _create_test_pdf(path: Path, with_text: bool = True, with_bookmarks: bool = False) -> Path:
    """创建测试 PDF."""
    from reportlab.lib.pagesizes import letter
    from reportlab.pdfgen import canvas

    c = canvas.Canvas(str(path), pagesize=letter)
    _width, height = letter

    for i in range(3):
        if with_text:
            c.setFont("Helvetica-Bold", 24)
            c.drawString(72, height - 144, f"Chapter {i + 1}: Title {i + 1}")
            c.setFont("Helvetica", 12)
            c.drawString(72, height - 200, f"Content for chapter {i + 1}.")
        c.showPage()

    c.save()

    if with_bookmarks:
        from pypdf import PdfReader, PdfWriter

        reader = PdfReader(str(path))
        writer = PdfWriter()
        for page in reader.pages:
            writer.add_page(page)
        writer.add_outline_item("Chapter 1", 0)
        writer.add_outline_item("Chapter 2", 1)
        writer.add_outline_item("Chapter 3", 2)
        with Path(path).open("wb") as f:
            writer.write(f)

    return path


class TestPdfBackend:
    """测试 PDF backend."""

    def test_read_with_text(self, tmp_path):
        pdf = _create_test_pdf(tmp_path / "test.pdf", with_text=True)
        structure = read_pdf_structure(str(pdf))
        assert structure.page_count == 3
        assert any(t.strip() for t in structure.texts)

    def test_reject_no_text(self, tmp_path):
        pdf = _create_test_pdf(tmp_path / "empty.pdf", with_text=False)
        with pytest.raises(ValueError, match="仅支持文本型 PDF"):
            read_pdf_structure(str(pdf))

    def test_read_outline(self, tmp_path):
        pdf = _create_test_pdf(tmp_path / "bookmarked.pdf", with_text=True, with_bookmarks=True)
        structure = read_pdf_structure(str(pdf))
        assert len(structure.existing_toc) == 3

    def test_extract_candidates(self, tmp_path):
        pdf = _create_test_pdf(tmp_path / "test.pdf", with_text=True)
        structure = read_pdf_structure(str(pdf))
        candidates = extract_text_candidates(structure)
        assert len(candidates) >= 3

    def test_write_toc(self, tmp_path):
        pdf = _create_test_pdf(tmp_path / "test.pdf", with_text=True)
        output = tmp_path / "output.pdf"
        nodes = [
            TocNode(title="Ch1", href="page-0"),
            TocNode(title="Ch2", href="page-1"),
        ]
        write_pdf_toc(str(pdf), str(output), nodes)
        assert output.exists()
        assert output.stat().st_size > 0


class TestPdfService:
    """测试 PDF service."""

    def test_inspect(self, tmp_path):
        pdf = _create_test_pdf(tmp_path / "test.pdf")
        service = PdfRepairService()
        report = service.inspect(str(pdf))
        assert report.success
        assert len(report.candidates) >= 3

    def test_plan(self, tmp_path):
        pdf = _create_test_pdf(tmp_path / "test.pdf")
        service = PdfRepairService()
        report = service.plan(str(pdf), RepairOptions())
        assert report.success
        assert report.mechanical_toc is not None
        assert len(report.mechanical_toc.nodes) >= 3

    def test_fix(self, tmp_path):
        pdf = _create_test_pdf(tmp_path / "test.pdf")
        output = tmp_path / "fixed.pdf"
        service = PdfRepairService()
        report = service.fix(str(pdf), str(output), RepairOptions())
        assert report.success
        assert output.exists()

    def test_reject_scanned_pdf(self, tmp_path):
        """测试拒绝无文本 PDF."""
        pdf = _create_test_pdf(tmp_path / "scanned.pdf", with_text=False)
        service = PdfRepairService()
        report = service.inspect(str(pdf))
        assert not report.success
        assert report.exit_code == 3
