"""测试用 fake AI 适配器."""

from __future__ import annotations

from typing import TYPE_CHECKING

from ...models.toc import TocProposal
from ...ports.ai_reconciler import AiReconciler

if TYPE_CHECKING:
    from ...models.candidates import AvailableTarget
    from ...models.toc import AmbiguityReport


class FakeAiReconciler(AiReconciler):
    """用于测试的 fake AI 适配器.

    不调用真实 API, 而是返回机械结果加上一个标记。
    可以配置为返回预设结果或模拟失败。
    """

    def __init__(
        self,
        preset_result: TocProposal | None = None,
        should_fail: bool = False,
        failure_message: str = "fake AI failure",
    ) -> None:
        self._preset_result = preset_result
        self._should_fail = should_fail
        self._failure_message = failure_message
        self.call_count = 0
        self.last_request: dict[str, object] | None = None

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
        """返回预设结果或机械结果."""
        self.call_count += 1
        self.last_request = {
            "book_title": book_title,
            "language": language,
            "spine_summary": spine_summary,
            "original_toc": original_toc.model_dump() if original_toc else None,
            "mechanical_toc": mechanical_toc.model_dump(),
            "candidates_count": len(candidates),
            "ambiguity_report": ambiguity_report.model_dump(),
        }

        if self._should_fail:
            raise Exception(self._failure_message)

        if self._preset_result is not None:
            return self._preset_result

        # 默认返回机械结果
        return mechanical_toc

    @property
    def is_available(self) -> bool:
        return True
