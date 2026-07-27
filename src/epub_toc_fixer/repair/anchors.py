"""anchor 策略."""

from __future__ import annotations

import hashlib
import io
from typing import TYPE_CHECKING

from lxml import etree  # type: ignore[import-untyped]

from ..adapters.epub.xml_support import create_safe_parser

if TYPE_CHECKING:
    from ..models.candidates import AvailableTarget


def resolve_anchor(
    candidate: AvailableTarget,
    xhtml_bytes: bytes,
    policy: str = "preserve",
) -> tuple[str | None, bytes | None]:
    """解析 anchor.

    Args:
        candidate: 候选目标.
        xhtml_bytes: XHTML 文档字节.
        policy: anchor 策略 ("preserve" 或 "add-missing").

    Returns:
        (fragment, 修改后的 XHTML 字节).
        如果不需要修改, 返回 (None, None).
    """
    if policy == "preserve":
        return _resolve_preserve(candidate)
    if policy == "add-missing":
        return _resolve_add_missing(candidate, xhtml_bytes)
    return candidate.fragment, None


def _resolve_preserve(candidate: AvailableTarget) -> tuple[str | None, None]:
    """保留现有 anchor."""
    if candidate.has_existing_anchor and candidate.fragment:
        return candidate.fragment, None
    # 没有 anchor 的文档主标题可以链接到文件本身
    return None, None


def _resolve_add_missing(
    candidate: AvailableTarget,
    xhtml_bytes: bytes,
) -> tuple[str | None, bytes | None]:
    """为缺失的标题添加 anchor."""
    if candidate.has_existing_anchor and candidate.fragment:
        return candidate.fragment, None

    # 生成确定性 anchor ID
    anchor_id = _generate_anchor_id(candidate)

    # 修改 XHTML 添加 id
    try:
        modified = _add_id_to_element(xhtml_bytes, candidate, anchor_id)
        return anchor_id, modified
    except Exception:
        return None, None


def _generate_anchor_id(candidate: AvailableTarget) -> str:
    """生成确定性的 anchor ID."""
    # 使用候选信息生成稳定 ID
    source = f"{candidate.document_href}::{candidate.normalized_text[:30]}"
    short_hash = hashlib.sha256(source.encode()).hexdigest()[:8]
    return f"tocfix-{short_hash}"


def _add_id_to_element(
    xhtml_bytes: bytes,
    candidate: AvailableTarget,
    anchor_id: str,
) -> bytes:
    """在 XHTML 中为元素添加 id.

    这是一个简化的实现。完整实现需要精确定位元素。
    """
    try:
        tree = etree.parse(
            io.BytesIO(xhtml_bytes),
            create_safe_parser(),
        )
    except Exception:
        return xhtml_bytes

    root = tree.getroot()

    # 通过文本内容查找元素
    target_text = candidate.normalized_text

    for elem in root.iter():
        tag = elem.tag.split("}")[-1] if "}" in elem.tag else elem.tag
        if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            text = "".join(elem.itertext()).strip()
            if text == target_text:
                # 检查 id 冲突
                existing_id = elem.get("id")
                if existing_id:
                    return xhtml_bytes  # 已有 id, 不修改
                elem.set("id", anchor_id)
                result: bytes = etree.tostring(
                    tree,
                    xml_declaration=True,
                    encoding="UTF-8",
                    pretty_print=False,
                )
                return result

    return xhtml_bytes
