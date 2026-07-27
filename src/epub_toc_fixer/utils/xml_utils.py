"""Shared XML utility functions."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from lxml import etree

    from ..models.candidates import AvailableTarget
    from ..models.toc import TocNode


def get_element_text(elem: etree._Element) -> str:
    """获取元素的完整文本内容 (含所有子元素文本).

    使用 itertext() 收集所有 inline text，包括深层嵌套的子元素。
    &nbsp; (U+00A0) 会被转为普通空格，所有连续空白归一为单个空格。
    """
    import re

    # itertext() yields: text before first child, then for each child:
    # the child's text and its tail. This covers all visible inline text.
    parts: list[str] = []
    for text in elem.itertext():
        if text:
            # Convert non-breaking space to regular space
            text = text.replace(" ", " ")
            parts.append(text)

    # Join fragments directly (no extra spaces added between them)
    raw = "".join(parts)
    # Collapse any consecutive whitespace (including nbsp-derived) to single space
    return re.sub(r"\s+", " ", raw).strip()


def resolve_toc_href(
    node: TocNode,
    target_map: dict[str, AvailableTarget],
    base_href: str,
) -> str:
    """解析目录节点为完整的 href.

    如果 node.href 已包含 fragment, 直接返回;
    否则从 target_map 中查找对应的候选并拼接 fragment。
    返回的 href 相对于 base_href (nav/NCX 文件位置) 计算。
    """
    if "#" in node.href:
        # Already has fragment — relativize the path part
        path_part, fragment = node.href.split("#", 1)
        rel_path = _relativize(base_href, path_part)
        return f"{rel_path}#{fragment}"

    candidate = target_map.get(node.href)
    if candidate:
        if candidate.fragment:
            rel_path = _relativize(base_href, candidate.document_href)
            return f"{rel_path}#{candidate.fragment}"
        return _relativize(base_href, candidate.document_href)

    return node.href


def _relativize(base_href: str, target_href: str) -> str:
    """计算 target_href 相对于 base_href 的相对路径.

    使用 POSIX EPUB 路径逻辑，不使用操作系统 Path.relative_to()。
    """
    import posixpath

    if not base_href or not target_href:
        return target_href

    base_dir = posixpath.dirname(base_href)
    if not base_dir:
        return target_href

    # Compute relative path from base_dir to target_href
    base_parts = base_dir.split("/")
    target_parts = target_href.split("/")

    # Find common prefix
    common = 0
    for b, t in zip(base_parts, target_parts, strict=False):
        if b == t:
            common += 1
        else:
            break

    # Go up from base_dir to common ancestor, then down to target
    up_count = len(base_parts) - common
    down_parts = target_parts[common:]

    result_parts = [".."] * up_count + down_parts
    return "/".join(result_parts) if result_parts else target_href


def escape_xml_attr(text: str) -> str:
    """转义 XML 属性值."""
    return (
        text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")
    )


def escape_xml_text(text: str) -> str:
    """转义 XML 文本内容."""
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
