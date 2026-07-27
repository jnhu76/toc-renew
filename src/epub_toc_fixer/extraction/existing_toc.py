"""现有目录提取."""

from __future__ import annotations

from typing import TYPE_CHECKING

from lxml import etree  # type: ignore[import-untyped]

from ..adapters.epub.xml_support import NAMESPACES, parse_xml_safe
from ..models.toc import TocNode, TocProposal
from ..utils.xml_utils import get_element_text as _get_element_text

if TYPE_CHECKING:
    from ..models.epub import EpubStructure, NcxNavPoint


def extract_existing_toc(structure: EpubStructure) -> TocProposal | None:
    """提取现有目录.

    优先使用 nav.xhtml, 否则使用 toc.ncx。

    Args:
        structure: EPUB 结构.

    Returns:
        现有目录, 如果不存在则返回 None.
    """
    if structure.has_nav and structure.navigation is not None:
        return extract_nav_toc(structure.navigation.href, structure.navigation.raw_bytes)
    if structure.has_toc_ncx and structure.ncx is not None:
        return extract_ncx_toc(structure.ncx.href, structure.ncx.nav_points)
    return None


def extract_nav_toc(base_href: str, nav_bytes: bytes) -> TocProposal | None:
    """从 navigation document 提取目录.

    Args:
        base_href: nav 文档的 href.
        nav_bytes: nav 文档字节.

    Returns:
        目录提议.
    """
    try:
        root = parse_xml_safe(nav_bytes)
    except Exception:
        return None

    xhtml_ns = NAMESPACES["xhtml"]
    epub_ns = NAMESPACES["epub"]

    # 查找 toc nav
    for nav in root.iter(f"{{{xhtml_ns}}}nav"):
        epub_type = nav.get(f"{{{epub_ns}}}type", "")
        if epub_type == "toc":
            # 查找 ol
            for ol in nav.iter(f"{{{xhtml_ns}}}ol"):
                nodes = _parse_nav_ol(ol, base_href, 0)
                if nodes:
                    return TocProposal(
                        nodes=nodes,
                        confidence=1.0,
                        source="existing-nav",
                    )
    return None


def _parse_nav_ol(ol: etree._Element, base_href: str, depth: int) -> list[TocNode]:
    """递归解析 nav ol."""
    xhtml_ns = NAMESPACES["xhtml"]
    nodes: list[TocNode] = []

    for li in ol.iterchildren(f"{{{xhtml_ns}}}li"):
        # 查找 a 元素
        for a in li.iterchildren(f"{{{xhtml_ns}}}a"):
            href = a.get("href", "")
            title = _get_element_text(a)
            if not title:
                continue

            # 解析 href
            full_href = _resolve_nav_href(base_href, href)
            if "#" in full_href:
                _doc_href, _fragment = full_href.split("#", 1)

            # 递归解析子节点
            children: list[TocNode] = []
            for child_ol in li.iterchildren(f"{{{xhtml_ns}}}ol"):
                children.extend(_parse_nav_ol(child_ol, base_href, depth + 1))

            nodes.append(
                TocNode(
                    title=title,
                    href=full_href,
                    children=children,
                    level=depth,
                    source="existing-nav",
                )
            )
            break  # 只取第一个 a

    return nodes


def extract_ncx_toc(base_href: str, nav_points: list[NcxNavPoint]) -> TocProposal | None:
    """从 NCX navPoints 提取目录.

    Args:
        base_href: NCX 文档的 href.
        nav_points: navPoint 列表.

    Returns:
        目录提议.
    """
    if not nav_points:
        return None

    nodes = [_parse_ncx_nav_point(base_href, np, 0) for np in nav_points]
    return TocProposal(
        nodes=nodes,
        confidence=1.0,
        source="existing-ncx",
    )


def _parse_ncx_nav_point(base_href: str, nav_point: NcxNavPoint, depth: int) -> TocNode:
    """递归解析 NCX navPoint."""
    content_src = nav_point.content_src
    doc_href = base_href
    fragment = None

    if content_src:
        if "#" in content_src:
            doc_href, fragment = content_src.split("#", 1)
        else:
            doc_href = content_src

    full_href = f"{doc_href}#{fragment}" if fragment else doc_href
    children = [_parse_ncx_nav_point(base_href, child, depth + 1) for child in nav_point.children]

    return TocNode(
        title=nav_point.label,
        href=full_href,
        children=children,
        level=depth,
        source="existing-ncx",
    )


def _resolve_nav_href(base_href: str, href: str) -> str:
    """解析 nav 中的 href."""
    from ..utils.href import resolve

    return resolve(base_href, href)
