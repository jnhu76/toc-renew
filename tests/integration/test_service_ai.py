"""测试 service 和 AI 相关功能."""

from epub_toc_fixer.adapters.ai.fake import FakeAiReconciler
from epub_toc_fixer.adapters.epub.ebooklib_backend import EbooklibBackend
from epub_toc_fixer.models.reports import AiMode, RepairOptions
from epub_toc_fixer.repair.anchors import _generate_anchor_id
from epub_toc_fixer.repair.service import RepairService


class TestRepairServiceWithAI:
    """测试带 AI 的修复服务."""

    def test_plan_with_ai_always(self, sample_epub3_path):
        backend = EbooklibBackend()
        fake_ai = FakeAiReconciler()
        service = RepairService(backend, fake_ai)
        options = RepairOptions(ai_mode=AiMode.ALWAYS)
        report = service.plan(str(sample_epub3_path), options)
        # plan doesn't call AI, but should succeed
        assert report.success is True

    def test_fix_ai_always(self, sample_epub3_path, temp_dir):
        backend = EbooklibBackend()
        fake_ai = FakeAiReconciler()
        service = RepairService(backend, fake_ai)
        output = temp_dir / "ai_fixed.epub"
        options = RepairOptions(ai_mode=AiMode.ALWAYS)
        report = service.fix(str(sample_epub3_path), str(output), options)
        assert report.success is True
        assert report.ai_used is True

    def test_fix_ai_not_called_when_high_confidence(self, sample_epub3_path, temp_dir):
        """AI AUTO mode should not be called when confidence is high."""
        backend = EbooklibBackend()
        fake_ai = FakeAiReconciler()
        service = RepairService(backend, fake_ai)
        output = temp_dir / "no_ai.epub"
        options = RepairOptions(ai_mode=AiMode.AUTO)
        report = service.fix(str(sample_epub3_path), str(output), options)
        # Confidence is high, so AI should NOT be called
        assert report.success is True
        assert report.ai_used is False

    def test_fix_ai_always_fails_no_fallback(self, sample_epub3_path, temp_dir):
        backend = EbooklibBackend()
        failing_ai = FakeAiReconciler(should_fail=True)
        service = RepairService(backend, failing_ai)
        output = temp_dir / "fail.epub"
        options = RepairOptions(ai_mode=AiMode.ALWAYS)
        report = service.fix(str(sample_epub3_path), str(output), options)
        # ALWAYS mode should fail when AI fails
        assert report.success is False


class TestAnchorGeneration:
    """测试 anchor 生成."""

    def test_generate_deterministic(self):
        from epub_toc_fixer.models.candidates import AvailableTarget

        candidate = AvailableTarget(
            target_id="ch1.xhtml",
            document_href="ch1.xhtml",
            normalized_text="Chapter 1",
            locator="h1:0",
            document_order=0,
        )
        id1 = _generate_anchor_id(candidate, set())
        id2 = _generate_anchor_id(candidate, set())
        assert id1 == id2
        assert id1.startswith("tocfix-")

    def test_generate_unique(self):
        from epub_toc_fixer.models.candidates import AvailableTarget

        c1 = AvailableTarget(
            target_id="ch1.xhtml",
            document_href="ch1.xhtml",
            normalized_text="Chapter 1",
            locator="h1:0",
            document_order=0,
        )
        c2 = AvailableTarget(
            target_id="ch2.xhtml",
            document_href="ch2.xhtml",
            normalized_text="Chapter 2",
            locator="h1:0",
            document_order=1,
        )
        assert _generate_anchor_id(c1, set()) != _generate_anchor_id(c2, set())
