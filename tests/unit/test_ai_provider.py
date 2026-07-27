"""测试 AI provider."""

import pytest

from epub_toc_fixer.adapters.ai import create_ai_reconciler
from epub_toc_fixer.adapters.ai.disabled import DisabledAiReconciler
from epub_toc_fixer.adapters.ai.fake import FakeAiReconciler


class TestProviderFactory:
    """测试 provider 工厂."""

    def test_disabled(self):
        r = create_ai_reconciler("off")
        assert isinstance(r, DisabledAiReconciler)
        assert r.is_available is False

    def test_fake(self):
        r = create_ai_reconciler("fake")
        assert isinstance(r, FakeAiReconciler)
        assert r.is_available is True

    def test_unknown_fallback(self):
        r = create_ai_reconciler("nonexistent")
        assert isinstance(r, DisabledAiReconciler)

    def test_openai_available(self):
        r = create_ai_reconciler("openai")
        # Should be available since pydantic-ai is installed
        assert r.is_available is True


class TestPydanticAiProvider:
    """测试 PydanticAI provider."""

    def test_init(self):
        from epub_toc_fixer.adapters.ai.pydantic_ai_provider import PydanticAiProvider

        provider = PydanticAiProvider(model="openai:gpt-4o-mini")
        assert provider.is_available is True

    def test_invalid_target_rejected(self):
        """测试 AI 引用不存在的 target_id 被拒绝."""
        from epub_toc_fixer.adapters.ai.pydantic_ai_provider import (
            AiTocNode,
            AiTocResult,
            PydanticAiProvider,
        )
        from epub_toc_fixer.models.candidates import AvailableTarget
        from epub_toc_fixer.models.toc import TocNode, TocProposal

        provider = PydanticAiProvider()

        # Create AI result with invalid target
        ai_result = AiTocResult(
            nodes=[
                AiTocNode(title="Invalid", href="nonexistent.xhtml"),
            ]
        )

        candidates = [
            AvailableTarget(
                target_id="ch1.xhtml",
                document_href="ch1.xhtml",
                normalized_text="Chapter 1",
            )
        ]

        mechanical_toc = TocProposal(nodes=[TocNode(title="Ch1", href="ch1.xhtml")])

        with pytest.raises(Exception):
            provider._validate_ai_result(ai_result, mechanical_toc, candidates)
