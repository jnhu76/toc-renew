"""EPUB package 信息提取."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ..models.epub import EpubStructure, ManifestItem


def get_spine_manifest_items(
    structure: EpubStructure,
) -> list[ManifestItem]:
    """获取 spine 中引用的 manifest 条目.

    Args:
        structure: EPUB 结构.

    Returns:
        spine 顺序的 manifest 条目列表.
    """
    if structure.package is None:
        return []
    manifest_by_id = structure.package.manifest_by_id
    result: list[ManifestItem] = []
    for spine_item in structure.package.spine_items:
        item = manifest_by_id.get(spine_item.idref)
        if item is not None:
            result.append(item)
    return result


def get_content_document_hrefs(structure: EpubStructure) -> set[str]:
    """获取所有内容文档的 href.

    Args:
        structure: EPUB 结构.

    Returns:
        内容文档 href 集合.
    """
    items = get_spine_manifest_items(structure)
    return {
        item.href for item in items if item.media_type in ("application/xhtml+xml", "text/html")
    }


def get_manifest_item_by_href(structure: EpubStructure, href: str) -> ManifestItem | None:
    """通过 href 查找 manifest 条目."""
    if structure.package is None:
        return None
    return structure.package.manifest_by_href.get(href)


def resolve_href(base_href: str, relative_href: str) -> str:
    """解析相对 href.

    Args:
        base_href: 基础 href.
        relative_href: 相对 href.

    Returns:
        解析后的 href.
    """
    from ..utils.href import resolve

    return resolve(base_href, relative_href)
