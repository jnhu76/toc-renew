"""anchor 策略."""

from __future__ import annotations

import hashlib
import io
import re
from typing import TYPE_CHECKING

from lxml import etree  # type: ignore[import-untyped]

from ..adapters.epub.xml_support import create_safe_parser

if TYPE_CHECKING:
    from ..models.candidates import AvailableTarget


def resolve_anchor(
    candidate: AvailableTarget,
    xhtml_bytes: bytes,
    policy: str = "preserve",
    existing_ids: set[str] | None = None,
) -> tuple[str | None, bytes | None]:
    """解析 anchor.

    Args:
        candidate: 候选目标.
        xhtml_bytes: XHTML 文档字节.
        policy: anchor 策略 ("preserve" 或 "add-missing").
        existing_ids: 当前文档中所有已有的 id 集合 (用于避免冲突).

    Returns:
        (fragment, 修改后的 XHTML 字节).
        如果不需要修改, 返回 (None, None).
    """
    if policy == "preserve":
        return _resolve_preserve(candidate)
    if policy == "add-missing":
        return _resolve_add_missing(candidate, xhtml_bytes, existing_ids or set())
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
    existing_ids: set[str],
) -> tuple[str | None, bytes | None]:
    """为缺失的标题添加 anchor."""
    if candidate.has_existing_anchor and candidate.fragment:
        return candidate.fragment, None

    # 生成确定性 anchor ID
    anchor_id = _generate_anchor_id(candidate, existing_ids)

    # 修改 XHTML 添加 id
    try:
        modified = _add_id_to_element(xhtml_bytes, candidate, anchor_id)
        return anchor_id, modified
    except Exception:
        return None, None


def _generate_anchor_id(
    candidate: AvailableTarget,
    existing_ids: set[str],
) -> str:
    """生成确定性的 anchor ID，确保不与现有 ID 冲突.

    使用 candidate 的 locator 和 document_order 生成稳定 ID。
    """
    # Base the ID on the locator (e.g., "h1:0") and document_order for uniqueness
    base = f"{candidate.locator}-{candidate.document_order}"
    short_hash = hashlib.sha256(base.encode()).hexdigest()[:8]

    candidate_id = f"tocfix-{short_hash}"

    # Ensure no conflict with existing IDs
    if candidate_id not in existing_ids:
        return candidate_id

    # If collision, append a counter
    counter = 1
    while f"{candidate_id}-{counter}" in existing_ids:
        counter += 1
    return f"{candidate_id}-{counter}"


def _add_id_to_element(
    xhtml_bytes: bytes,
    candidate: AvailableTarget,
    anchor_id: str,
) -> bytes:
    """在 XHTML 中为特定元素添加 id.

    使用 locator (tag:ordinal) 精确定位元素，而不是文本匹配。
    """
    try:
        tree = etree.parse(
            io.BytesIO(xhtml_bytes),
            create_safe_parser(),
        )
    except Exception:
        return xhtml_bytes

    root = tree.getroot()

    # Use locator to find the specific element
    # locator format: "tag:ordinal" (e.g., "h1:0" = first h1)
    target_elem = _find_element_by_locator(root, candidate.locator)
    if target_elem is None:
        return xhtml_bytes

    # Check if already has id
    if target_elem.get("id"):
        return xhtml_bytes

    target_elem.set("id", anchor_id)
    return etree.tostring(
        tree,
        xml_declaration=True,
        encoding="UTF-8",
        pretty_print=False,
    )


def _find_element_by_locator(
    root: etree._Element,
    locator: str,
) -> etree._Element | None:
    """通过 locator 查找元素.

    locator 格式: "tag:ordinal" (e.g., "h1:0" = 文档中第 1 个 h1 元素).
    """
    if not locator or ":" not in locator:
        return None

    tag, ordinal_str = locator.rsplit(":", 1)
    try:
        ordinal = int(ordinal_str)
    except ValueError:
        return None

    # Find namespace for XHTML tags
    # The tag in locator is the local name; we need to match with namespace
    count = -1
    for elem in root.iter():
        elem_tag = elem.tag.split("}")[-1] if "}" in elem.tag else elem.tag
        if elem_tag == tag:
            count += 1
            if count == ordinal:
                return elem

    return None


def collect_existing_ids(xhtml_bytes: bytes) -> set[str]:
    """收集 XHTML 文档中所有已有的 id 属性."""
    ids: set[str] = set()
    try:
        root = etree.parse(
            io.BytesIO(xhtml_bytes),
            create_safe_parser(),
        )
    except Exception:
        return ids

    for elem in root.iter():
        elem_id = elem.get("id")
        if elem_id:
            ids.add(elem_id)
    return ids


def is_valid_anchor_id(id_str: str) -> bool:
    """检查 ID 是否是合法的 XML ID (NCName)."""
    if not id_str:
        return False
    return bool(re.match(r"^[a-zA-Z_][\w.\-]*$", id_str))
