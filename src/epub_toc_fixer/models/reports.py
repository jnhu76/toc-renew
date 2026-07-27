"""报告模型."""

from __future__ import annotations

from enum import StrEnum
from pathlib import Path

from pydantic import BaseModel, Field, field_serializer

from .candidates import AvailableTarget
from .epub import EpubStructure, PreflightCheck, ValidationResult
from .toc import AmbiguityReport, TocProposal

__all__ = [
    "AiMode",
    "AnchorPolicy",
    "PreflightCheck",
    "RepairOptions",
    "RepairReport",
    "ValidationResult",
]


class AiMode(StrEnum):
    """AI 模式."""

    OFF = "off"
    AUTO = "auto"
    ALWAYS = "always"


class AnchorPolicy(StrEnum):
    """anchor 策略."""

    PRESERVE = "preserve"
    ADD_MISSING = "add-missing"


class RepairOptions(BaseModel):
    """修复选项."""

    ai_mode: AiMode = AiMode.OFF
    anchor_policy: AnchorPolicy = AnchorPolicy.PRESERVE
    keep_workdir: bool = False
    run_epubcheck: bool = False
    output_path: str | None = None


class RepairReport(BaseModel):
    """修复报告."""

    input_path: str = ""
    output_path: str | None = None

    @field_serializer("input_path", "output_path")
    def _strip_path(self, value: str | None) -> str | None:
        """序列化时仅保留文件名，防止泄露本地路径."""
        if not value:
            return value
        return Path(value).name
    epub_version: str = ""
    structure: EpubStructure | None = None
    original_toc: TocProposal | None = None
    mechanical_toc: TocProposal | None = None
    final_toc: TocProposal | None = None
    ambiguity_report: AmbiguityReport | None = None
    candidates: list[AvailableTarget] = Field(default_factory=list)
    validation: ValidationResult = Field(default_factory=ValidationResult)
    preflight: PreflightCheck | None = None
    ai_used: bool = False
    ai_fallback: bool = False
    success: bool = False
    exit_code: int = 0
    messages: list[str] = Field(default_factory=list)

    def summary(self) -> str:
        """生成人类可读的摘要."""
        lines: list[str] = []
        lines.append(f"Input: {self.input_path}")
        if self.output_path:
            lines.append(f"Output: {self.output_path}")
        lines.append(f"Version: {self.epub_version}")
        lines.append(f"Success: {self.success}")
        if self.mechanical_toc:
            lines.append(f"Mechanical TOC nodes: {len(self.mechanical_toc.all_hrefs())}")
        if self.final_toc:
            lines.append(f"Final TOC nodes: {len(self.final_toc.all_hrefs())}")
        if self.ai_used:
            lines.append(f"AI used: {self.ai_used}")
            lines.append(f"AI fallback: {self.ai_fallback}")
        if self.ambiguity_report:
            lines.append(f"Confidence: {self.ambiguity_report.overall_confidence}")
        return "\n".join(lines)
