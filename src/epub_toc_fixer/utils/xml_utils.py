"""Shared XML utility functions."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from lxml import etree

    from ..models.candidates import AvailableTarget
    from ..models.toc import TocNode


def get_element_text(elem: etree._Element) -> str:
    """获取元素的完整文本内容 (含子元素的 tail)."""
    parts: list[str] = []
    if elem.text:
        parts.append(elem.text)
    for child in elem:
        if child.tail:
            parts.append(child.tail)
    return "".join(parts).strip()


def resolve_toc_href(
    node: TocNode,
    target_map: dict[str, AvailableTarget],
    base_href: str,
) -> str:
    """解析目录节点为完整的 href.

    如果 node.href 已包含 fragment, 直接返回;
    否则从 target_map 中查找对应的候选并拼接 fragment。
    """
    if "#" in node.href:
        return node.href

    candidate = target_map.get(node.href)
    if candidate:
        if candidate.fragment:
            return f"{candidate.document_href}#{candidate.fragment}"
        return candidate.document_href

    return node.href


def escape_xml_attr(text: str) -> str:
    """转义 XML 属性值."""
    return (
        text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")
    )


def escape_xml_text(text: str) -> str:
    """转义 XML 文本内容."""
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
