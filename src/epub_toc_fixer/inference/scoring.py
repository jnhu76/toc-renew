"""标题评分."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

from . import patterns
from .normalization import normalize_title

if TYPE_CHECKING:
    from ..models.candidates import AvailableTarget


def score_candidate(
    candidate: AvailableTarget,
    existing_toc_titles: set[str],
    document_headings: list[AvailableTarget],
) -> float:
    """对候选目标进行机械评分.

    分数范围 0.0-1.0, 越高越可能是有效目录项。

    Args:
        candidate: 候选目标.
        existing_toc_titles: 现有目录标题集合.
        document_headings: 同一文档的所有标题.

    Returns:
        评分.
    """
    score = 0.0
    explanations: list[str] = []

    # 1. 标题长度 (太短或太长都扣分)
    text_len = len(candidate.normalized_text)
    if 2 <= text_len <= 50:
        score += 0.1
        explanations.append("标题长度合适")
    elif text_len > 50:
        score -= 0.05
        explanations.append("标题过长")
    elif text_len < 2:
        score -= 0.1
        explanations.append("标题过短")

    # 2. heading level
    if candidate.heading_level is not None:
        if candidate.heading_level == 1:
            score += 0.2
            explanations.append("h1 标题")
        elif candidate.heading_level == 2:
            score += 0.15
            explanations.append("h2 标题")
        elif candidate.heading_level == 3:
            score += 0.1
            explanations.append("h3 标题")
        elif candidate.heading_level >= 4:
            score += 0.05
            explanations.append(f"h{candidate.heading_level} 标题")

    # 3. 章节模式匹配
    chapter_level = patterns.detect_chapter_level(candidate.normalized_text)
    if chapter_level is not None:
        level, kind = chapter_level
        if level >= 0:
            score += 0.25
            explanations.append(f"匹配{kind}模式")
        else:
            score += 0.15
            explanations.append("匹配前言/后记模式")

    # 4. 是否存在于原目录
    if candidate.normalized_text in existing_toc_titles:
        score += 0.2
        explanations.append("存在于原目录")

    # 5. 是否有有效 anchor
    if candidate.has_existing_anchor:
        score += 0.05
        explanations.append("已有 anchor")

    # 6. 是否可寻址
    if candidate.addressable:
        score += 0.05
        explanations.append("可寻址")

    # 7. 来源加分
    if candidate.source == "heading":
        score += 0.05
        explanations.append("来源: heading")
    elif candidate.source == "class-semantics":
        score += 0.03
        explanations.append("来源: class 语义")
    elif candidate.source == "epub-type":
        score += 0.04
        explanations.append("来源: epub:type")

    # 8. 噪声检查
    if _is_noise(candidate.normalized_text):
        score -= 0.3
        explanations.append("疑似噪声")

    # 9. 纯数字或标点
    if _is_number_or_punct_only(candidate.normalized_text):
        score -= 0.2
        explanations.append("纯数字或标点")

    # 10. 文档位置 (越靠前越可能是标题)
    if candidate.document_order == 0:
        score += 0.1
        explanations.append("文档首个元素")
    elif candidate.document_order <= 2:
        score += 0.05
        explanations.append("文档靠前位置")

    # 限制在 0-1 范围
    score = max(0.0, min(1.0, score))
    candidate.mechanical_score = score
    candidate.score_explanation = explanations
    return score


def _is_noise(text: str) -> bool:
    """检查是否是噪声."""
    noise_keywords = [
        "返回顶部",
        "上一页",
        "下一页",
        "上一章",
        "下一章",
        "分享",
        "收藏",
        "推荐",
        "投票",
        "打赏",
    ]
    text = normalize_title(text)
    return any(text == keyword for keyword in noise_keywords)


def _is_number_or_punct_only(text: str) -> bool:
    """检查是否仅为数字或标点."""
    text = normalize_title(text)
    if not text:
        return True
    # 移除所有标点和数字
    cleaned = re.sub(r"[\d\s!\"#$%&'()*+,\-./:;<=>?@\[\\\]^_`{|}~]", "", text)
    return not cleaned
