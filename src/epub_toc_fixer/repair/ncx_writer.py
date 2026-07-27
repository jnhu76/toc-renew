"""EPUB 2 toc.ncx 写入."""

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


# NCX 模板
NCX_TEMPLATE = """<?xml version="1.0" encoding="UTF-8"?>
<ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" version="2005-1">
    <head>
        <meta name="dtb:uid" content="{uid}"/>
        <meta name="dtb:depth" content="{depth}"/>
        <meta name="dtb:totalPageCount" content="0"/>
        <meta name="dtb:maxPageNumber" content="0"/>
    </head>
    <docTitle>
        <text>{title}</text>
    </docTitle>
    <navMap>
        {nav_points}
    </navMap>
</ncx>
"""


def write_ncx(
    structure: EpubStructure,
    toc_nodes: list[TocNode],
    candidates: list[AvailableTarget],
    base_href: str,
) -> bytes:
    """生成修复后的 toc.ncx.

    Args:
        structure: EPUB 结构.
        toc_nodes: 目录节点.
        candidates: 所有候选.
        base_href: NCX 文档自身的 href.

    Returns:
        生成的 toc.ncx 字节.
    """
    if structure.ncx is not None and structure.ncx.raw_bytes:
        try:
            return _modify_existing_ncx(structure, toc_nodes, candidates)
        except Exception:
            logger.debug("修改现有 ncx 失败, 将生成新 ncx")

    return _generate_new_ncx(structure, toc_nodes, candidates, base_href)


def _generate_new_ncx(
    structure: EpubStructure,
    toc_nodes: list[TocNode],
    candidates: list[AvailableTarget],
    base_href: str,
) -> bytes:
    """生成全新的 toc.ncx."""
    target_map = {c.target_id: c for c in candidates}

    def render_nav_points(nodes: list[TocNode], order: int = 1) -> tuple[str, int]:
        points: list[str] = []
        current_order = order
        for node in nodes:
            content_src = resolve_toc_href(node, target_map, base_href)
            content_src_escaped = escape_xml_attr(content_src)
            title_escaped = escape_xml_text(node.title)
            np_id = f"np-{current_order}"
            play_order = str(current_order)
            current_order += 1

            children_html = ""
            if node.children:
                children_html, current_order = render_nav_points(node.children, current_order)

            points.append(
                f'<navPoint id="{np_id}" playOrder="{play_order}">'
                f"<navLabel><text>{title_escaped}</text></navLabel>"
                f'<content src="{content_src_escaped}"/>'
                f"{children_html}"
                f"</navPoint>"
            )

        return "".join(points), current_order

    nav_points, _ = render_nav_points(toc_nodes)

    title = ""
    uid = ""
    if structure.package is not None:
        title = structure.package.title
        uid = structure.package.unique_identifier or ""

    max_depth = _compute_max_depth(toc_nodes)

    xml = NCX_TEMPLATE.format(
        uid=escape_xml_attr(uid),
        depth=max_depth,
        title=escape_xml_text(title),
        nav_points=nav_points,
    )

    return xml.encode("UTF-8")


def _modify_existing_ncx(
    structure: EpubStructure,
    toc_nodes: list[TocNode],
    candidates: list[AvailableTarget],
) -> bytes:
    """修改现有的 toc.ncx."""
    if structure.ncx is None:
        raise ValueError("No NCX document")

    tree = etree.parse(
        io.BytesIO(structure.ncx.raw_bytes),
        create_safe_parser(),
    )
    root = tree.getroot()
    ncx_ns = NAMESPACES["ncx"]

    # 查找 navMap
    for nav_map in root.iter(f"{{{ncx_ns}}}navMap"):
        # 移除现有 navPoint
        for child in list(nav_map):
            nav_map.remove(child)

        # 添加新 navPoint
        _populate_ncx_nav_map(nav_map, toc_nodes, candidates, structure.ncx.href, 1)

        result: bytes = etree.tostring(
            tree,
            xml_declaration=True,
            encoding="UTF-8",
            pretty_print=False,
        )
        return result

    raise ValueError("No navMap found")


def _populate_ncx_nav_map(
    nav_map: etree._Element,
    nodes: list[TocNode],
    candidates: list[AvailableTarget],
    base_href: str,
    start_order: int,
) -> int:
    """填充 NCX navMap.

    Returns:
        下一个可用的 playOrder 值.
    """
    target_map: dict[str, AvailableTarget] = {c.target_id: c for c in candidates}
    ncx_ns = NAMESPACES["ncx"]
    order = start_order

    for node in nodes:
        np = etree.SubElement(nav_map, f"{{{ncx_ns}}}navPoint")
        np.set("id", f"np-{order}")
        np.set("playOrder", str(order))
        order += 1

        nav_label = etree.SubElement(np, f"{{{ncx_ns}}}navLabel")
        text_elem = etree.SubElement(nav_label, f"{{{ncx_ns}}}text")
        text_elem.text = node.title

        content_src = resolve_toc_href(node, target_map, base_href)
        content = etree.SubElement(np, f"{{{ncx_ns}}}content")
        content.set("src", content_src)

        if node.children:
            order = _populate_ncx_nav_map(np, node.children, candidates, base_href, order)

    return order


def _compute_max_depth(nodes: list[TocNode]) -> int:
    """计算目录树最大深度."""
    if not nodes:
        return 1
    max_depth = 1
    for node in nodes:
        if node.children:
            child_depth = _compute_max_depth(node.children)
            max_depth = max(max_depth, child_depth + 1)
    return max_depth
