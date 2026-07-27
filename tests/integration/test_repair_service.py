"""集成测试: 修复服务."""

import pytest

from epub_toc_fixer.adapters.epub.ebooklib_backend import EbooklibBackend
from epub_toc_fixer.models.reports import AiMode, AnchorPolicy, RepairOptions
from epub_toc_fixer.repair.service import RepairService


class TestRepairService:
    """测试 RepairService."""

    def test_inspect_epub3(self, sample_epub3_path):
        backend = EbooklibBackend()
        service = RepairService(backend)
        report = service.inspect(str(sample_epub3_path))

        assert report.exit_code == 0
        assert report.success is True
        assert report.structure is not None
        assert report.epub_version == "3.0"

    def test_inspect_epub2(self, sample_epub2_path):
        backend = EbooklibBackend()
        service = RepairService(backend)
        report = service.inspect(str(sample_epub2_path))

        assert report.exit_code == 0
        assert report.structure is not None
        assert report.epub_version == "2.0"

    def test_plan_epub3(self, sample_epub3_path):
        backend = EbooklibBackend()
        service = RepairService(backend)
        options = RepairOptions(ai_mode=AiMode.OFF)
        report = service.plan(str(sample_epub3_path), options)

        assert report.exit_code == 0
        assert report.mechanical_toc is not None
        assert report.ambiguity_report is not None

    def test_fix_epub3(self, sample_epub3_path, temp_dir):
        backend = EbooklibBackend()
        service = RepairService(backend)
        output_path = temp_dir / "fixed.epub"
        options = RepairOptions(
            ai_mode=AiMode.OFF,
            anchor_policy=AnchorPolicy.PRESERVE,
        )
        report = service.fix(str(sample_epub3_path), str(output_path), options)

        assert report.exit_code == 0
        assert report.success is True
        assert output_path.exists()

    def test_fix_epub2(self, sample_epub2_path, temp_dir):
        backend = EbooklibBackend()
        service = RepairService(backend)
        output_path = temp_dir / "fixed2.epub"
        options = RepairOptions(
            ai_mode=AiMode.OFF,
            anchor_policy=AnchorPolicy.PRESERVE,
        )
        report = service.fix(str(sample_epub2_path), str(output_path), options)

        assert report.exit_code == 0
        assert report.success is True
        assert output_path.exists()

    def test_fix_no_overwrite_input(self, sample_epub3_path, temp_dir):
        backend = EbooklibBackend()
        service = RepairService(backend)
        options = RepairOptions(ai_mode=AiMode.OFF)

        with pytest.raises(Exception):
            service.fix(str(sample_epub3_path), str(sample_epub3_path), options)
