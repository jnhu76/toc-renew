"""标题候选提取."""

from __future__ import annotations

import hashlib
import re
from typing import TYPE_CHECKING

from lxml import etree  # type: ignore[import-untyped]

from ..adapters.epub.xml_support import NAMESPACES, parse_xml_safe
from ..models.candidates import AvailableTarget
from ..utils.xml_utils import get_element_text as _get_element_text

if TYPE_CHECKING:
    from ..models.epub import ManifestItem

# ── 标题相关 class/id 模式 ──────────────────────────────────────────

TITLE_CLASS_PATTERNS = [
    r"title",
    r"chapter",
    r"chapter[-_]title",
    r"chapter[-_]name",
    r"section",
    r"section[-_]title",
    r"part",
    r"part[-_]title",
    r"volume",
    r"volume[-_]title",
    r"book[-_]title",
    r"headline",
    r"heading",
    r"preface",
    r"foreword",
    r"afterword",
    r"appendix",
    r"prologue",
    r"epilogue",
]

# 中文语义模式
CHINESE_TITLE_PATTERNS = [
    r"卷",
    r"部",
    r"篇",
    r"章",
    r"节",
    r"回",
    r"序",
    r"序言",
    r"前言",
    r"引言",
    r"楔子",
    r"尾声",
    r"后记",
    r"附录",
    r"目录",
    r"版权",
    r"作者简介",
    r"译者序",
    r"出版说明",
]

# 英文语义模式
ENGLISH_TITLE_PATTERNS = [
    r"volume",
    r"book",
    r"part",
    r"chapter",
    r"section",
    r"prologue",
    r"epilogue",
    r"preface",
    r"foreword",
    r"afterword",
    r"appendix",
    r"introduction",
    r"contents",
]


def extract_heading_candidates(
    xhtml_bytes: bytes,
    document_href: str,
    spine_index: int,
    item: ManifestItem,
) -> list[AvailableTarget]:
    """从 XHTML 文档中提取标题候选.

    使用单次 depth-first DOM traversal，每个 DOM 元素最多产生一个候选。
    候选具有全局 DOM ordinal 作为稳定的 document_order。

    Args:
        xhtml_bytes: XHTML 文档字节.
        document_href: 文档 href.
        spine_index: spine 索引.
        item: manifest 条目.

    Returns:
        候选目标列表.
    """
    candidates: list[AvailableTarget] = []

    try:
        root = parse_xml_safe(xhtml_bytes)
    except Exception:
        return candidates

    xhtml_ns = NAMESPACES["xhtml"]
    epub_ns = NAMESPACES["epub"]

    # Global DOM ordinal counter for stable depth-first ordering.
    # root.iter() visits each element exactly once, so no dedup needed.
    dom_ordinal = 0
    # Per-tag counter for locator (e.g., "h1:0", "h1:1", "h2:0")
    tag_counter: dict[str, int] = {}

    for elem in root.iter():
        tag = elem.tag.split("}")[-1] if "}" in elem.tag else elem.tag

        # Determine if this element is a heading candidate and its source
        source = _classify_element(tag, elem, xhtml_ns, epub_ns)
        if source is None:
            continue

        text = _get_element_text(elem)
        if not text:
            continue

        heading_level = _heading_level_from_tag(tag)
        fragment = elem.get("id")

        # Build stable locator: "tag:ordinal among same-tag elements"
        tag_idx = tag_counter.get(tag, 0)
        locator = f"{tag}:{tag_idx}"
        tag_counter[tag] = tag_idx + 1

        candidates.append(
            AvailableTarget(
                target_id=_make_href(document_href, elem),
                document_href=document_href,
                fragment=fragment,
                resolved_href=document_href,
                spine_index=spine_index,
                document_order=dom_ordinal,
                tag=tag,
                heading_level=heading_level,
                text=text,
                normalized_text=_normalize_text(text),
                source=source,
                candidate_kind=_kind_from_source(source),
                has_existing_anchor=fragment is not None,
                locator=locator,
            )
        )
        dom_ordinal += 1

    return candidates


def _classify_element(
    tag: str,
    elem: etree._Element,
    xhtml_ns: str,
    epub_ns: str,
) -> str | None:
    """Classify an element as a heading candidate.

    Returns the source string if it's a candidate, None otherwise.
    Priority: heading > epub:type > class-semantics.
    """
    # 1. h1-h6 headings
    if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
        return "heading"

    # 2. epub:type chapter semantics (higher priority than class)
    epub_type = elem.get(f"{{{epub_ns}}}type", "")
    if epub_type in (
        "chapter",
        "part",
        "section",
        "preface",
        "foreword",
        "afterword",
        "appendix",
        "prologue",
        "epilogue",
    ):
        return "epub-type"

    # 3. class/id title semantics
    elem_class = elem.get("class", "") or ""
    elem_id_attr = elem.get("id", "") or ""
    if _has_title_semantics(elem_class) or _has_title_semantics(elem_id_attr):
        return "class-semantics"

    return None


def _kind_from_source(source: str) -> str:
    """Map source string to candidate_kind."""
    mapping = {
        "heading": "heading",
        "class-semantics": "semantic",
        "epub-type": "epub-type",
    }
    return mapping.get(source, "unknown")


def _heading_level_from_tag(tag: str) -> int | None:
    """Extract heading level from tag name (h1-h6)."""
    if len(tag) == 2 and tag[0] == "h" and tag[1].isdigit():
        return int(tag[1])
    return None


def _make_href(document_href: str, elem: etree._Element) -> str:
    """生成稳定的 href."""
    elem_id = elem.get("id")
    if elem_id:
        return f"{document_href}#{elem_id}"
    # 使用元素标签和文本的稳定哈希 (md5 保证跨运行一致)
    text = _get_element_text(elem)[:50]
    tag = elem.tag.split("}")[-1] if "}" in elem.tag else elem.tag
    hash_val = int(hashlib.md5(text.encode("utf-8")).hexdigest()[:6], 16)  # noqa: S324
    return f"{document_href}::{tag}::{hash_val}"


def _has_title_semantics(text: str) -> bool:
    """检查文本是否包含标题语义."""
    text_lower = text.lower()
    for pattern in TITLE_CLASS_PATTERNS:
        if re.search(pattern, text_lower):
            return True
    for pattern in CHINESE_TITLE_PATTERNS:
        if pattern in text:
            return True
    return any(re.search(pattern, text_lower) for pattern in ENGLISH_TITLE_PATTERNS)


def _normalize_text(text: str) -> str:
    """规范化标题文本."""
    # Unicode 空白归一
    text = re.sub(r"\s+", " ", text)
    # 去除首尾空白
    return text.strip()
