"""可用目标提取与解析."""

from __future__ import annotations

import urllib.parse
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    pass


def resolve_target_href(
    document_href: str,
    fragment: str | None,
    opf_path: str,
) -> str:
    """解析目标为完整的 href.

    Args:
        document_href: 文档 href (相对于 OPF).
        fragment: 片段标识符.
        opf_path: OPF 文件路径.

    Returns:
        解析后的完整 href.
    """
    from ..utils.href import resolve

    if "#" in document_href:
        document_href, fragment = document_href.split("#", 1)

    href = f"{document_href}#{fragment}" if fragment else document_href
    return resolve(opf_path, href)


def make_target_id(document_href: str, fragment: str | None) -> str:
    """生成稳定的 target_id."""
    if fragment:
        return f"{document_href}#{fragment}"
    return document_href


def percent_encode_href(href: str) -> str:
    """对 href 进行百分号编码."""
    if "#" in href:
        path_part, fragment = href.split("#", 1)
        return f"{urllib.parse.quote(path_part, safe='/:@!$&()*+,;=-._~')}#{fragment}"
    return urllib.parse.quote(href, safe="/:@!$&()*+,;=-._~")


def decode_href(href: str) -> str:
    """解码 href."""
    return urllib.parse.unquote(href)
