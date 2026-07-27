"""安全的 XML 解析支持.

提供统一的 lxml parser factory, 关闭所有不安全的特性.
"""

from __future__ import annotations

from lxml import etree  # type: ignore[import-untyped]

# ── 安全的 parser 工厂 ──────────────────────────────────────────────


def create_safe_parser() -> etree.XMLParser:
    """创建安全的 XML parser.

    关闭:
    - 外部实体解析 (resolve_entities=False)
    - 网络访问 (no_network=True)
    - 外部 DTD 加载 (load_dtd=False)
    - XInclude (xinclude=False)
    - 宽松恢复模式 (recover=False)
    - 大文档模式 (huge_tree=False)

    保留:
    - namespace 处理
    - comments
    - processing instructions
    - 原始空白
    """
    return etree.XMLParser(
        resolve_entities=False,
        no_network=True,
        load_dtd=False,
        recover=False,
        huge_tree=False,
        remove_comments=False,
        remove_pis=False,
        strip_cdata=False,
    )


def parse_xml_safe(data: bytes) -> etree._Element:
    """安全地解析 XML.

    Args:
        data: XML 字节数据.

    Returns:
        解析后的根元素.

    Raises:
        etree.XMLSyntaxError: XML 语法错误.
    """
    parser = create_safe_parser()
    return etree.fromstring(data, parser=parser)


def parse_xml_tree_safe(data: bytes) -> etree._ElementTree:
    """安全地解析 XML 为树.

    Args:
        data: XML 字节数据.

    Returns:
        解析后的元素树.

    Raises:
        etree.XMLSyntaxError: XML 语法错误.
    """
    parser = create_safe_parser()
    return etree.fromstring(data, parser=parser).getroottree()


# ── 常用 namespace ──────────────────────────────────────────────────

NAMESPACES = {
    "opf": "http://www.idpf.org/2007/opf",
    "dc": "http://purl.org/dc/elements/1.1/",
    "container": "urn:oasis:names:tc:opendocument:xmlns:container",
    "ncx": "http://www.daisy.org/z3986/2005/ncx/",
    "xhtml": "http://www.w3.org/1999/xhtml",
    "epub": "http://www.idpf.org/2007/ops",
    "xml": "http://www.w3.org/XML/1998/namespace",
}


def get_namespace_prefix(tag: str) -> tuple[str | None, str]:
    """解析标签的 namespace 前缀."""
    if tag.startswith("{"):
        ns, local = tag[1:].split("}", 1)
        return ns, local
    return None, tag
