"""AI 优化器端口接口."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ..models.candidates import AvailableTarget
    from ..models.toc import AmbiguityReport, TocProposal

SpineSummaryItem = dict[str, str | bool]


class AiReconciler(ABC):
    """AI 目录优化器接口."""

    @abstractmethod
    async def reconcile(
        self,
        book_title: str,
        language: str,
        spine_summary: list[SpineSummaryItem],
        original_toc: TocProposal | None,
        mechanical_toc: TocProposal,
        candidates: list[AvailableTarget],
        ambiguity_report: AmbiguityReport,
    ) -> TocProposal:
        """调用 AI 优化目录.

        Args:
            book_title: 书名.
            language: 语言代码.
            spine_summary: spine 摘要信息.
            original_toc: 原始目录.
            mechanical_toc: 机械生成的目录.
            candidates: 可用候选目标.
            ambiguity_report: 歧义报告.

        Returns:
            优化后的目录提议.

        Raises:
            AIError: AI 调用失败.
        """
        ...

    @property
    @abstractmethod
    def is_available(self) -> bool:
        """AI 是否可用."""
        ...
