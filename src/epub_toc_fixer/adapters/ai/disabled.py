"""禁用状态的 AI 适配器."""

from __future__ import annotations

from typing import TYPE_CHECKING

from ...errors import AIError
from ...ports.ai_reconciler import AiReconciler

if TYPE_CHECKING:
    from ...models.candidates import AvailableTarget
    from ...models.toc import AmbiguityReport, TocProposal


class DisabledAiReconciler(AiReconciler):
    """不执行任何 AI 调用的适配器."""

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
        """直接返回机械结果."""
        raise AIError("AI 已禁用")

    @property
    def is_available(self) -> bool:
        return False
