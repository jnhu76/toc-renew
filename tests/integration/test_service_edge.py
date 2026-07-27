"""测试 service 的更多场景."""

import pytest

from epub_toc_fixer.adapters.epub.ebooklib_backend import EbooklibBackend
from epub_toc_fixer.models.reports import AiMode, RepairOptions
from epub_toc_fixer.repair.service import RepairService


class TestServiceEdgeCases:
    """测试服务边界情况."""

    def test_inspect_nonexistent_file(self):
        backend = EbooklibBackend()
        service = RepairService(backend)
        report = service.inspect("/nonexistent/file.epub")
        assert report.success is False
        assert report.exit_code != 0

    def test_inspect_invalid_zip(self, temp_dir):
        fake_epub = temp_dir / "fake.epub"
        fake_epub.write_text("not a zip")
        backend = EbooklibBackend()
        service = RepairService(backend)
        report = service.inspect(str(fake_epub))
        assert report.success is False
        assert report.exit_code != 0

    def test_fix_no_overwrite_input(self, sample_epub3_path):
        backend = EbooklibBackend()
        service = RepairService(backend)
        options = RepairOptions(ai_mode=AiMode.OFF)
        with pytest.raises(Exception):
            service.fix(str(sample_epub3_path), str(sample_epub3_path), options)

    def test_plan_epub2(self, sample_epub2_path):
        backend = EbooklibBackend()
        service = RepairService(backend)
        options = RepairOptions(ai_mode=AiMode.OFF)
        report = service.plan(str(sample_epub2_path), options)
        assert report.success is True
        assert report.mechanical_toc is not None

    def test_validate_command(self, sample_epub3_path):
        """Test the validate command logic."""
        backend = EbooklibBackend()
        preflight = backend.preflight_check(str(sample_epub3_path))
        assert preflight.is_safe is True
        assert preflight.entry_count > 0
