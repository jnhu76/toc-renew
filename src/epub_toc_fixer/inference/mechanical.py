"""机械目录推断."""

from __future__ import annotations

from collections import defaultdict

from ..models.candidates import AvailableTarget
from ..models.epub import EpubStructure
from ..models.toc import AmbiguityReport, TocNode, TocProposal
from .ambiguity import detect_ambiguities
from .scoring import score_candidate

MIN_MECHANICAL_SCORE = 0.2


def generate_mechanical_toc(
    structure: EpubStructure,
    candidates: list[AvailableTarget],
    existing_toc: TocProposal | None,
) -> tuple[TocProposal, AmbiguityReport]:
    """生成机械目录."""
    existing_titles: set[str] = set()
    if existing_toc is not None:
        for title in existing_toc.all_titles():
            existing_titles.add(title.strip().lower())
            existing_titles.add(title)

    doc_candidates: dict[str, list[AvailableTarget]] = defaultdict(list)
    for c in candidates:
        doc_candidates[c.document_href].append(c)

    scored_candidates: list[AvailableTarget] = []
    for c in candidates:
        score_candidate(c, existing_titles, doc_candidates[c.document_href])
        if c.mechanical_score > MIN_MECHANICAL_SCORE and not c.is_noise:
            scored_candidates.append(c)

    spine_hrefs = structure.spine_hrefs if structure.spine_hrefs else []
    spine_order = {href: i for i, href in enumerate(spine_hrefs)}

    scored_candidates.sort(
        key=lambda c: (
            spine_order.get(c.document_href, 999999),
            c.document_order,
        )
    )

    nodes = _build_toc_tree(scored_candidates, existing_toc)
    ambiguity_report = detect_ambiguities(nodes, candidates, structure)

    confidence_map = {"high": 1.0, "medium": 0.6, "low": 0.3}
    proposal = TocProposal(
        nodes=nodes,
        confidence=confidence_map.get(ambiguity_report.overall_confidence, 0.5),
        source="mechanical",
    )

    return proposal, ambiguity_report


def _build_toc_tree(
    candidates: list[AvailableTarget],
    existing_toc: TocProposal | None,
) -> list[TocNode]:
    """从候选构建目录树."""
    if not candidates:
        return []

    nodes: list[TocNode] = []
    stack: list[TocNode] = []

    for c in candidates:
        level = _infer_level(c)

        node = TocNode(
            title=c.normalized_text,
            href=c.target_id,
            level=level,
            source="mechanical",
            confidence=c.mechanical_score,
        )

        while stack and stack[-1].level >= level:
            stack.pop()

        if stack:
            stack[-1].children.append(node)
        else:
            nodes.append(node)

        stack.append(node)

    return nodes


def _infer_level(candidate: AvailableTarget) -> int:
    """推断节点的目录层级."""
    from .patterns import detect_chapter_level

    chapter_level = detect_chapter_level(candidate.normalized_text)
    if chapter_level is not None:
        level, _ = chapter_level
        if level >= 0:
            return level
        return 0

    if candidate.heading_level is not None:
        return candidate.heading_level - 1

    return 0
