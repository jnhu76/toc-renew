"""歧义检测."""

from __future__ import annotations

from ..models.candidates import AvailableTarget
from ..models.epub import EpubStructure
from ..models.toc import Ambiguity, AmbiguityReport, TocNode


def detect_ambiguities(
    toc_nodes: list[TocNode],
    candidates: list[AvailableTarget],
    structure: EpubStructure,
) -> AmbiguityReport:
    """检测目录生成中的歧义."""
    ambiguities: list[Ambiguity] = []

    _check_coverage(toc_nodes, candidates, structure, ambiguities)
    _check_heading_level_jumps(toc_nodes, candidates, ambiguities)
    _check_duplicate_titles(toc_nodes, ambiguities)
    _check_toc_conflicts(toc_nodes, candidates, ambiguities)
    _check_chapter_number_continuity(toc_nodes, ambiguities)
    _check_single_child_nesting(toc_nodes, ambiguities)
    _check_spine_order_violations(toc_nodes, structure, ambiguities)

    overall_confidence = _compute_overall_confidence(ambiguities)

    return AmbiguityReport(
        ambiguities=ambiguities,
        overall_confidence=overall_confidence,
    )


def _check_coverage(
    toc_nodes: list[TocNode],
    candidates: list[AvailableTarget],
    structure: EpubStructure,
    ambiguities: list[Ambiguity],
) -> None:
    """检查标题覆盖率."""
    if not structure.package or not toc_nodes:
        return

    spine_count = len(structure.package.spine_items)
    toc_count = len(_flatten_nodes(toc_nodes))

    if spine_count > 0:
        coverage = toc_count / spine_count
        if coverage < 0.3:
            ambiguities.append(
                Ambiguity(
                    code="low_coverage",
                    message=f"标题覆盖率过低: {coverage:.0%} ({toc_count}/{spine_count})",
                    severity="error",
                )
            )
        elif coverage < 0.6:
            ambiguities.append(
                Ambiguity(
                    code="medium_coverage",
                    message=f"标题覆盖率偏低: {coverage:.0%} ({toc_count}/{spine_count})",
                    severity="warning",
                )
            )


def _check_heading_level_jumps(
    toc_nodes: list[TocNode],
    candidates: list[AvailableTarget],
    ambiguities: list[Ambiguity],
) -> None:
    """检查 heading 层级跳跃."""
    levels = [node.level for node in _flatten_nodes(toc_nodes)]
    if len(levels) < 2:
        return

    jumps = 0
    for i in range(1, len(levels)):
        diff = levels[i] - levels[i - 1]
        if diff > 1:
            jumps += 1

    if jumps > 0:
        ambiguities.append(
            Ambiguity(
                code="heading_level_jumps",
                message=f"存在 {jumps} 次 heading 层级跳跃",
                severity="warning" if jumps <= 3 else "error",
            )
        )


def _check_duplicate_titles(
    toc_nodes: list[TocNode],
    ambiguities: list[Ambiguity],
) -> None:
    """检查重复标题."""
    seen: dict[str, int] = {}
    for node in _flatten_nodes(toc_nodes):
        title = node.title.strip()
        seen[title] = seen.get(title, 0) + 1

    duplicates = {t: c for t, c in seen.items() if c > 1}
    if duplicates:
        dup_list = ", ".join(f'"{t}" ({c})' for t, c in list(duplicates.items())[:5])
        ambiguities.append(
            Ambiguity(
                code="duplicate_titles",
                message=f"存在重复标题: {dup_list}",
                severity="warning",
            )
        )


def _check_toc_conflicts(
    toc_nodes: list[TocNode],
    candidates: list[AvailableTarget],
    ambiguities: list[Ambiguity],
) -> None:
    """检查原目录与正文目录冲突."""
    used_ids = set()
    for node in _flatten_nodes(toc_nodes):
        used_ids.add(node.href)

    unused_candidates = [c for c in candidates if c.target_id not in used_ids]
    if len(unused_candidates) > len(used_ids) * 2 and len(unused_candidates) > 10:
        ambiguities.append(
            Ambiguity(
                code="many_unused_candidates",
                message=f"大量候选未被使用: {len(unused_candidates)}",
                severity="info",
            )
        )


def _check_chapter_number_continuity(
    toc_nodes: list[TocNode],
    ambiguities: list[Ambiguity],
) -> None:
    """检查章节编号连续性."""
    from .patterns import extract_chapter_number

    numbers = []
    for node in _flatten_nodes(toc_nodes):
        num = extract_chapter_number(node.title)
        if num is not None:
            numbers.append(num)

    if len(numbers) < 3:
        return

    gaps = 0
    for i in range(1, len(numbers)):
        if numbers[i] - numbers[i - 1] > 1:
            gaps += 1

    if gaps > 0:
        ambiguities.append(
            Ambiguity(
                code="chapter_number_gaps",
                message=f"章节编号存在 {gaps} 处不连续",
                severity="info" if gaps <= 2 else "warning",
            )
        )


def _check_single_child_nesting(
    toc_nodes: list[TocNode],
    ambiguities: list[Ambiguity],
) -> None:
    """检查单节点连续嵌套."""

    def count_single_child_nesting(nodes: list[TocNode], depth: int = 0) -> int:
        count = 0
        for node in nodes:
            if len(node.children) == 1:
                count += 1 + depth
                count += count_single_child_nesting(node.children, depth + 1)
            else:
                count += count_single_child_nesting(node.children, 0)
        return count

    nesting = count_single_child_nesting(toc_nodes)
    if nesting > 3:
        ambiguities.append(
            Ambiguity(
                code="single_child_nesting",
                message=f"存在 {nesting} 处单节点连续嵌套",
                severity="info",
            )
        )


def _check_spine_order_violations(
    toc_nodes: list[TocNode],
    structure: EpubStructure,
    ambiguities: list[Ambiguity],
) -> None:
    """检查目录顺序是否违反 spine."""
    if not structure.spine_hrefs:
        return

    spine_order = {href: i for i, href in enumerate(structure.spine_hrefs)}
    violations = 0

    flat = _flatten_nodes(toc_nodes)
    for i in range(1, len(flat)):
        prev_href = flat[i - 1].href.split("#")[0]
        curr_href = flat[i].href.split("#")[0]
        prev_order = spine_order.get(prev_href, -1)
        curr_order = spine_order.get(curr_href, -1)
        if prev_order > curr_order >= 0:
            violations += 1

    if violations > 0:
        ambiguities.append(
            Ambiguity(
                code="spine_order_violations",
                message=f"目录顺序存在 {violations} 处违反 spine",
                severity="error" if violations > 3 else "warning",
            )
        )


def _compute_overall_confidence(ambiguities: list[Ambiguity]) -> str:
    """计算总体置信度."""
    errors = sum(1 for a in ambiguities if a.severity == "error")
    warnings = sum(1 for a in ambiguities if a.severity == "warning")

    if errors > 0:
        return "low"
    if warnings > 2:
        return "low"
    if warnings > 0:
        return "medium"
    return "high"


def _flatten_nodes(nodes: list[TocNode]) -> list[TocNode]:
    """展平节点 — 委托给 TocNode.iter_flat()."""
    result: list[TocNode] = []
    for node in nodes:
        result.extend(node.iter_flat())
    return result
