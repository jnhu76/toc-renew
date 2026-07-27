"""EPUB 3 navigation document 写入."""

from __future__ import annotations

import io
import logging
from typing import TYPE_CHECKING

from lxml import etree  # type: ignore[import-untyped]

from ..adapters.epub.xml_support import NAMESPACES, create_safe_parser
from ..utils.xml_utils import escape_xml_attr, escape_xml_text, resolve_toc_href

logger = logging.getLogger(__name__)

if TYPE_CHECKING:
    from ..models.candidates import AvailableTarget
    from ..models.epub import EpubStructure
    from ..models.toc import TocNode


# nav.xhtml 模板
NAV_TEMPLATE = """<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml"
      xmlns:epub="http://www.idpf.org/2007/ops"
      xml:lang="en" lang="en">
<head>
    <meta charset="UTF-8"/>
    <title>Table of Contents</title>
</head>
<body>
    <nav epub:type="toc" id="toc">
        <h1>Table of Contents</h1>
        <ol>
            {toc_items}
        </ol>
    </nav>
</body>
</html>
"""


def write_nav_xhtml(
    structure: EpubStructure,
    toc_nodes: list[TocNode],
    candidates: list[AvailableTarget],
    base_href: str,
) -> bytes:
    """生成修复后的 navigation document.

    Args:
        structure: EPUB 结构.
        toc_nodes: 目录节点.
        candidates: 所有候选.
        base_href: nav 文档自身的 href.

    Returns:
        生成的 nav.xhtml 字节.
    """
    if structure.navigation is not None and structure.navigation.raw_bytes:
        # 尝试在现有 nav 基础上修改
        try:
            return _modify_existing_nav(structure, toc_nodes, candidates)
        except Exception:
            logger.debug("修改现有 nav 失败, 将生成新 nav")

    # 生成新的 nav
    return _generate_new_nav(toc_nodes, candidates, base_href)


def _generate_new_nav(
    toc_nodes: list[TocNode],
    candidates: list[AvailableTarget],
    base_href: str,
) -> bytes:
    """生成全新的 navigation document."""
    # 构建 href 到 candidate 的映射
    target_map = {c.target_id: c for c in candidates}

    def render_ol(nodes: list[TocNode], depth: int = 0) -> str:
        items: list[str] = []
        for node in nodes:
            href = resolve_toc_href(node, target_map, base_href)
            href_escaped = escape_xml_attr(href)
            title_escaped = escape_xml_text(node.title)

            children_html = ""
            if node.children:
                children_html = f"\n{'    ' * (depth + 2)}<ol>{render_ol(node.children, depth + 1)}\n{'    ' * (depth + 2)}</ol>"

            items.append(
                f"{'    ' * (depth + 1)}<li>"
                f'<a href="{href_escaped}">{title_escaped}</a>'
                f"{children_html}"
                f"{'    ' * (depth + 1)}</li>"
            )
        return "\n".join(items)

    toc_items = render_ol(toc_nodes)
    html = NAV_TEMPLATE.format(toc_items=toc_items)

    return html.encode("UTF-8")


def _modify_existing_nav(
    structure: EpubStructure,
    toc_nodes: list[TocNode],
    candidates: list[AvailableTarget],
) -> bytes:
    """修改现有的 navigation document."""
    if structure.navigation is None:
        raise ValueError("No navigation document")

    tree = etree.parse(
        io.BytesIO(structure.navigation.raw_bytes),
        create_safe_parser(),
    )
    root = tree.getroot()
    xhtml_ns = NAMESPACES["xhtml"]
    epub_ns = NAMESPACES["epub"]

    # 查找 toc nav
    for nav in root.iter(f"{{{xhtml_ns}}}nav"):
        epub_type = nav.get(f"{{{epub_ns}}}type", "")
        if epub_type == "toc":
            # 移除现有的 ol
            for ol in nav.iterchildren(f"{{{xhtml_ns}}}ol"):
                nav.remove(ol)

            # 构建新的 ol
            new_ol = etree.SubElement(nav, f"{{{xhtml_ns}}}ol")
            _populate_nav_ol(new_ol, toc_nodes, candidates, structure.navigation.href)

            result: bytes = etree.tostring(
                tree,
                xml_declaration=True,
                encoding="UTF-8",
                pretty_print=False,
            )
            return result

    raise ValueError("No toc nav found")


def _populate_nav_ol(
    ol: etree._Element,
    nodes: list[TocNode],
    candidates: list[AvailableTarget],
    base_href: str,
) -> None:
    """填充 nav ol."""
    target_map: dict[str, AvailableTarget] = {c.target_id: c for c in candidates}
    xhtml_ns = NAMESPACES["xhtml"]

    for node in nodes:
        li = etree.SubElement(ol, f"{{{xhtml_ns}}}li")
        a = etree.SubElement(li, f"{{{xhtml_ns}}}a")
        href = resolve_toc_href(node, target_map, base_href)
        a.set("href", href)
        a.text = node.title

        if node.children:
            child_ol = etree.SubElement(li, f"{{{xhtml_ns}}}ol")
            _populate_nav_ol(child_ol, node.children, candidates, base_href)
