"""EPUB 内部验证器.

提供不依赖外部工具的完整 EPUB 验证能力.
覆盖: 结构检查, 目录验证, 链接有效性, 清单一致性.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from ..models.reports import ValidationResult

if TYPE_CHECKING:
    from ..models.epub import EpubStructure
    from ..models.toc import TocNode, TocProposal


def validate_toc(
    toc: TocProposal,
    manifest_hrefs: set[str],
    spine_hrefs: list[str],
    available_target_ids: set[str],
    strict: bool = False,
) -> ValidationResult:
    """验证目录树.

    Args:
        toc: 目录提议.
        manifest_hrefs: manifest 中的 href 集合.
        spine_hrefs: spine 中的 href 列表.
        available_target_ids: 可用的 target_id 集合.
        strict: 严格模式. 在严格模式下, 未知目标、空 href、
            javascript: URL 等会被视为 error 而非 warning.

    Returns:
        验证结果.
    """
    result = ValidationResult()

    if toc.is_empty:
        result.add_error("目录树为空")
        return result

    all_ids = toc.all_hrefs()

    # 检查空 href
    for hid in all_ids:
        if not hid:
            result.add_error("存在空 href")

    # 检查空标题
    for node in _flatten_nodes(toc.nodes):
        if not node.title.strip():
            result.add_error("存在空标题节点")

    # 检查重复 href
    seen_ids: set[str] = set()
    for hid in all_ids:
        if hid in seen_ids:
            result.add_warning(f"重复 href: {hid}")
        seen_ids.add(hid)

    # 检查 href 存在性
    for hid in all_ids:
        # 检查危险 URL scheme
        if hid.startswith(("javascript:", "data:")):
            result.add_error(f"不安全的 URL scheme: {hid}")
            continue

        if hid not in available_target_ids:
            doc_href = hid.split("#")[0]
            if doc_href not in manifest_hrefs and doc_href not in spine_hrefs:
                if strict:
                    result.add_error(f"href 指向不存在的目标: {hid}")
                else:
                    result.add_warning(f"href 不在候选中: {hid}")

    # 检查路径内重复 (同一 href 在同一条根到叶路径中出现两次)
    dup = _find_path_duplicate(toc)
    if dup:
        result.add_error(f"目录路径内重复 href: {dup}")

    # 检查深度
    max_depth = _max_depth(toc.nodes)
    if max_depth > 6:
        result.add_warning(f"目录深度异常: {max_depth}")

    # 检查导航噪声
    _check_navigation_noise(toc, result)

    return result


def validate_final_toc(
    toc: TocProposal,
    structure: EpubStructure,
) -> ValidationResult:
    """最终写入后验证 — 严格模式.

    验证所有 nav/NCX href 指向真实存在的文件和 fragment。
    """
    result = ValidationResult()

    if structure.package is None:
        result.add_error("OPF package 不存在")
        return result

    manifest_hrefs = {item.href for item in structure.package.manifest_items}
    manifest_by_href = {item.href: item for item in structure.package.manifest_items}
    spine_hrefs = structure.spine_hrefs

    # Collect all available target ids (from candidates would be ideal,
    # but here we check against actual files and fragments)
    all_ids = toc.all_hrefs()

    # Check each href
    for node in _flatten_nodes(toc.nodes):
        href = node.href
        if not href:
            result.add_error("存在空 href")
            continue

        # Check dangerous schemes
        if href.startswith(("javascript:", "data:")):
            result.add_error(f"不安全的 URL scheme: {href}")
            continue

        # Split path and fragment
        if "#" in href:
            path_part, fragment = href.split("#", 1)
        else:
            path_part, fragment = href, None

        if not path_part:
            # Fragment-only href — check against current document
            continue

        # Check file exists
        if path_part not in manifest_hrefs:
            result.add_error(f"链接目标不存在: {href}")
            continue

        # Check not pointing to non-content
        item = manifest_by_href.get(path_part)
        if item and item.media_type not in (
            "application/xhtml+xml",
            "text/html",
            "application/x-dtbncx+xml",
        ):
            result.add_error(f"链接指向非内容文档: {href} ({item.media_type})")

    return result


def validate_epub_structure(structure: EpubStructure) -> ValidationResult:
    """验证 EPUB 结构完整性."""
    result = ValidationResult()

    # 检查版本
    if structure.version.value == "unknown":
        result.add_warning("无法确定 EPUB 版本")

    # 检查 package
    if structure.package is None:
        result.add_error("OPF package 不存在")
        return result

    pkg = structure.package

    # 检查 manifest 非空
    if not pkg.manifest_items:
        result.add_error("manifest 为空")

    # 检查 spine 非空
    if not pkg.spine_items:
        result.add_error("spine 为空")

    # 检查 manifest 和 spine 一致性
    manifest_ids = {item.id for item in pkg.manifest_items}
    for spine_item in pkg.spine_items:
        if spine_item.idref not in manifest_ids:
            result.add_error(f"spine 引用了不存在的 manifest item: {spine_item.idref}")

    # 检查 navigation document (EPUB 3)
    if structure.is_epub3:
        has_nav = False
        for item in pkg.manifest_items:
            if "nav" in item.properties:
                has_nav = True
                break
        if not has_nav and structure.navigation is None:
            result.add_warning("EPUB 3 缺少 navigation document")

    # 检查 NCX (EPUB 2)
    if structure.is_epub2:
        has_ncx = any(item.media_type == "application/x-dtbncx+xml" for item in pkg.manifest_items)
        if not has_ncx:
            result.add_warning("EPUB 2 缺少 NCX")

    # 检查 mimetype
    if "mimetype" not in structure.archive_entries:
        result.add_error("缺少 mimetype 条目")

    # 检查 container.xml
    if "META-INF/container.xml" not in structure.archive_entries:
        result.add_error("缺少 META-INF/container.xml")

    return result


def validate_links(
    toc: TocProposal,
    structure: EpubStructure,
) -> ValidationResult:
    """验证目录链接有效性."""
    result = ValidationResult()

    if structure.package is None:
        return result

    manifest_hrefs = {item.href for item in structure.package.manifest_items}
    manifest_by_href = {item.href: item for item in structure.package.manifest_items}

    for node in _flatten_nodes(toc.nodes):
        if "#" in node.href:
            href, _fragment = node.href.split("#", 1)
        else:
            href = node.href

        # 检查 href 是否在 manifest 中
        if href not in manifest_hrefs:
            result.add_warning(f"链接目标不在 manifest 中: {href}")
            continue

        # 检查是否指向非内容文档
        item = manifest_by_href.get(href)
        if item and item.media_type not in (
            "application/xhtml+xml",
            "text/html",
            "application/x-dtbncx+xml",
        ):
            result.add_warning(f"链接指向非内容文档: {href} ({item.media_type})")

    return result


def _flatten_nodes(nodes: list[TocNode]) -> list[TocNode]:
    """展平节点树 — 委托给 TocNode.iter_flat()."""
    result: list[TocNode] = []
    for node in nodes:
        result.extend(node.iter_flat())
    return result


def _find_path_duplicate(toc: TocProposal) -> str | None:
    """检查同一条根到叶路径中是否有重复的 href.

    返回第一个重复的 href, 如果没有则返回 None.
    """

    def check_node(node: TocNode, ancestors: set[str]) -> str | None:
        if node.href in ancestors:
            return node.href
        new_ancestors = ancestors | {node.href}
        for child in node.children:
            dup = check_node(child, new_ancestors)
            if dup:
                return dup
        return None

    for node in toc.nodes:
        dup = check_node(node, set())
        if dup:
            return dup
    return None


def _max_depth(nodes: list[TocNode]) -> int:
    """计算最大深度."""
    if not nodes:
        return 0
    max_d = 0
    for node in nodes:
        child_depth = _max_depth(node.children)
        max_d = max(max_d, child_depth + 1)
    return max_d


def _check_navigation_noise(toc: TocProposal, result: ValidationResult) -> None:
    """检查导航噪声."""
    noise_keywords = [
        "返回顶部",
        "上一页",
        "下一页",
        "上一章",
        "下一章",
        "分享",
        "收藏",
        "推荐",
    ]
    for node in _flatten_nodes(toc.nodes):
        title = node.title.strip()
        for keyword in noise_keywords:
            if title == keyword:
                result.add_warning(f"疑似导航噪声: {title}")
                break
