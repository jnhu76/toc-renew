"""目录树模型."""

from __future__ import annotations

from pydantic import BaseModel, Field

from .severity import Severity


class TocNode(BaseModel):
    """目录树节点."""

    title: str
    href: str
    children: list[TocNode] = Field(default_factory=list)
    level: int = 0
    source: str = "mechanical"
    confidence: float = 1.0
    warnings: list[str] = Field(default_factory=list)

    def iter_flat(self) -> list[TocNode]:
        """深度优先展平为节点列表."""
        result: list[TocNode] = [self]
        for child in self.children:
            result.extend(child.iter_flat())
        return result

    def flatten(self) -> list[tuple[TocNode, int]]:
        """展平为 (节点, 层级) 列表."""
        result: list[tuple[TocNode, int]] = [(self, self.level)]
        for child in self.children:
            result.extend(child.flatten())
        return result

    def all_hrefs(self) -> list[str]:
        """获取所有 href."""
        ids = [self.href]
        for child in self.children:
            ids.extend(child.all_hrefs())
        return ids

    def all_titles(self) -> list[str]:
        """获取所有标题."""
        titles = [self.title]
        for child in self.children:
            titles.extend(child.all_titles())
        return titles


class TocProposal(BaseModel):
    """目录提议."""

    nodes: list[TocNode] = Field(default_factory=list)
    confidence: float = 1.0
    warnings: list[str] = Field(default_factory=list)
    source: str = "mechanical"

    @property
    def is_empty(self) -> bool:
        return len(self.nodes) == 0

    def iter_flat(self) -> list[TocNode]:
        """深度优先展平所有节点."""
        result: list[TocNode] = []
        for node in self.nodes:
            result.extend(node.iter_flat())
        return result

    def all_hrefs(self) -> list[str]:
        ids: list[str] = []
        for node in self.nodes:
            ids.extend(node.all_hrefs())
        return ids

    def all_titles(self) -> list[str]:
        titles: list[str] = []
        for node in self.nodes:
            titles.extend(node.all_titles())
        return titles


class Ambiguity(BaseModel):
    """歧义报告项."""

    code: str
    message: str
    target_ids: list[str] = Field(default_factory=list)
    severity: Severity = Severity.WARNING

    def __str__(self) -> str:
        return f"[{self.severity.value.upper()}] {self.code}: {self.message}"


class AmbiguityReport(BaseModel):
    """歧义报告."""

    ambiguities: list[Ambiguity] = Field(default_factory=list)
    overall_confidence: str = "high"  # high, medium, low

    @property
    def has_errors(self) -> bool:
        return any(a.severity == "error" for a in self.ambiguities)

    @property
    def has_warnings(self) -> bool:
        return any(a.severity == "warning" for a in self.ambiguities)

    @property
    def error_count(self) -> int:
        return sum(1 for a in self.ambiguities if a.severity == "error")

    @property
    def warning_count(self) -> int:
        return sum(1 for a in self.ambiguities if a.severity == "warning")

    @property
    def should_call_ai(self) -> bool:
        """是否应调用 AI."""
        return self.overall_confidence != "high" or self.has_errors or self.has_warnings
