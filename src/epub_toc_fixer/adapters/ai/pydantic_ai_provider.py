"""Pydantic AI provider for EPUB TOC optimization."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from pydantic import BaseModel, Field

from ...errors import AIError
from ...models.toc import AmbiguityReport, TocNode, TocProposal
from ...ports.ai_reconciler import AiReconciler

if TYPE_CHECKING:
    from ...models.candidates import AvailableTarget

logger = logging.getLogger(__name__)


class AiTocNode(BaseModel):
    """AI output node schema."""

    title: str
    href: str
    children: list[AiTocNode] = Field(default_factory=list)
    reason: str | None = None
    confidence: float = Field(ge=0, le=1, default=0.5)


class AiTocResult(BaseModel):
    """AI output result schema."""

    nodes: list[AiTocNode] = Field(default_factory=list)
    summary: str = ""
    unresolved: list[str] = Field(default_factory=list)
    confidence: float = Field(ge=0, le=1, default=0.5)


class PydanticAiProvider(AiReconciler):
    """Pydantic AI-based reconciler.

    Supports:
    - OpenAI (openai:<model>)
    - OpenAI-compatible APIs via custom base_url
    - Ollama (ollama:<model>)
    """

    def __init__(
        self,
        model: str = "openai:gpt-4o-mini",
        base_url: str = "",
        api_key: str = "",
        temperature: float = 0.0,
        max_retries: int = 2,
        timeout: int = 60,
    ) -> None:
        self._model_name = model
        self._base_url = base_url
        self._api_key = api_key
        self._temperature = temperature
        self._max_retries = max_retries
        self._timeout = timeout

    async def reconcile(
        self,
        book_title: str,
        language: str,
        spine_summary: list[dict[str, object]],
        original_toc: TocProposal | None,
        mechanical_toc: TocProposal,
        candidates: list[AvailableTarget],
        ambiguity_report: AmbiguityReport,
    ) -> TocProposal:
        """Call AI to optimize TOC."""
        try:
            from pydantic_ai import Agent
            from pydantic_ai.models.openai import OpenAIChatModel
        except ImportError as e:
            raise AIError("pydantic-ai 未安装. 请运行: uv add pydantic-ai-slim") from e

        # Build model
        if self._base_url:
            from pydantic_ai.providers.openai import OpenAIProvider

            model_name = self._model_name.replace("openai:", "").replace("openai-compatible:", "")
            provider = OpenAIProvider(
                base_url=self._base_url,
                api_key=self._api_key or "sk-no-key",
            )
            model_obj = OpenAIChatModel(model_name, provider=provider)
            agent = Agent(
                model=model_obj,
                output_type=AiTocResult,
                model_settings={"temperature": self._temperature},
            )
        else:
            agent = Agent(
                self._model_name,
                output_type=AiTocResult,
                model_settings={"temperature": self._temperature},
            )

        # Build prompt
        prompt = self._build_prompt(
            book_title,
            language,
            spine_summary,
            original_toc,
            mechanical_toc,
            candidates,
            ambiguity_report,
        )

        try:
            result = await agent.run(prompt)
            ai_result = result.output
        except Exception as e:
            raise AIError(f"AI 调用失败: {e}") from e

        # Validate and convert to TocProposal
        return self._validate_ai_result(ai_result, mechanical_toc, candidates)

    def _build_prompt(
        self,
        book_title: str,
        language: str,
        spine_summary: list[dict[str, object]],
        original_toc: TocProposal | None,
        mechanical_toc: TocProposal,
        candidates: list[AvailableTarget],
        ambiguity_report: AmbiguityReport,
    ) -> str:
        """Build the AI prompt."""
        lines = [
            "你是一个 EPUB 目录优化助手。",
            f"书名: {book_title or '未知'}",
            f"语言: {language}",
            "",
            "机械生成的目录:",
        ]

        for node in mechanical_toc.nodes:
            lines.append(f"  - {node.title} (target: {node.href})")

        if original_toc:
            lines.append("\n原始目录:")
            for node in original_toc.nodes:
                lines.append(f"  - {node.title}")

        lines.extend(
            [
                "",
                f"置信度: {ambiguity_report.overall_confidence}",
                "歧义:",
            ]
        )

        if ambiguity_report.ambiguities:
            for amb in ambiguity_report.ambiguities[:5]:
                lines.append(f"  - [{amb.severity}] {amb.message}")
        else:
            lines.append("  无")

        lines.extend(
            [
                "",
                "可用 target_id (只能使用这些):",
            ]
        )
        for c in candidates[:30]:
            lines.append(f"  - {c.target_id}: {c.normalized_text}")

        lines.extend(
            [
                "",
                "安全约束:",
                "- 只能使用上面列出的 target_id",
                "- 不得创建新的 target_id 或修改 href",
                "- 输出必须符合 AiTocResult JSON schema",
            ]
        )

        return "\n".join(lines)

    def _validate_ai_result(
        self,
        ai_result: AiTocResult,
        mechanical_toc: TocProposal,
        candidates: list[AvailableTarget],
    ) -> TocProposal:
        """Validate AI output and convert to TocProposal."""
        available_ids = {c.target_id for c in candidates}

        def validate_node(ai_node: AiTocNode, depth: int = 0) -> TocNode | None:
            if ai_node.href not in available_ids:
                logger.warning("AI 引用了不存在的 href: %s", ai_node.href)
                return None

            children = []
            for child in ai_node.children:
                validated = validate_node(child, depth + 1)
                if validated is not None:
                    validated.level = depth + 1
                    children.append(validated)

            return TocNode(
                title=ai_node.title,
                href=ai_node.href,
                children=children,
                level=depth,
                source="ai",
                confidence=ai_node.confidence,
            )

        nodes = []
        for ai_node in ai_result.nodes:
            node = validate_node(ai_node)
            if node is not None:
                node.level = 0
                nodes.append(node)

        if not nodes:
            raise AIError("AI 返回空目录")

        return TocProposal(
            nodes=nodes,
            confidence=ai_result.confidence,
            source="ai",
            warnings=ai_result.unresolved,
        )

    @property
    def is_available(self) -> bool:
        """Check if pydantic-ai is installed."""
        try:
            import pydantic_ai  # noqa: F401

            return True
        except ImportError:
            return False
