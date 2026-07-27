"""标题候选模型."""

from __future__ import annotations

from pydantic import BaseModel, Field


class AvailableTarget(BaseModel):
    """可寻址的标题候选目标."""

    target_id: str
    document_href: str
    fragment: str | None = None
    resolved_href: str = ""
    spine_index: int = -1
    document_order: int = -1
    tag: str | None = None
    heading_level: int | None = None
    text: str = ""
    normalized_text: str = ""
    source: str = ""
    candidate_kind: str = ""
    context_before: str | None = None
    context_after: str | None = None
    has_existing_anchor: bool = False
    addressable: bool = True
    mechanical_score: float = 0.0
    score_explanation: list[str] = Field(default_factory=list)
    is_noise: bool = False
    noise_reason: str | None = None
    merged_from: list[str] = Field(default_factory=list)
    # Stable locator for element identification (not text-based)
    # Format: "tag:ordinal" where ordinal is the depth-first index among same-tag elements
    locator: str = ""


class CandidateGroup(BaseModel):
    """候选分组."""

    document_href: str
    targets: list[AvailableTarget] = Field(default_factory=list)
