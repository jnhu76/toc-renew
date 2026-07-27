"""PDF backend for text-based PDFs.

Supports:
- Reading text from PDF pages
- Reading existing bookmarks/outline
- Extracting heading candidates from text
- Writing bookmarks back to PDF

NOTE: Only works for text-based PDFs, not scanned/image PDFs.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any

from pypdf import PdfReader, PdfWriter

from ...models.candidates import AvailableTarget
from ...models.toc import TocNode
from ...utils.encoding import decode_pdf_string, fix_garbled_text, is_garbled_text

logger = logging.getLogger(__name__)


class PdfStructure:
    """PDF 结构表示."""

    def __init__(self) -> None:
        self.page_count: int = 0
        self.texts: list[str] = []  # per-page text
        self.existing_toc: list[TocNode] = []
        self.metadata: dict[str, str] = {}


def read_pdf_structure(pdf_path: str) -> PdfStructure:
    """读取 PDF 结构.

    Args:
        pdf_path: PDF 文件路径.

    Returns:
        PDF 结构表示.

    Raises:
        ValueError: PDF 无法读取或不是文本型 PDF.
    """
    structure = PdfStructure()

    try:
        reader = PdfReader(pdf_path)
    except Exception as e:
        raise ValueError(f"无法读取 PDF: {e}") from e

    structure.page_count = len(reader.pages)

    # Extract metadata
    if reader.metadata:
        meta = reader.metadata
        raw_title = meta.get("/Title", "")
        raw_author = meta.get("/Author", "")
        structure.metadata = {
            "title": decode_pdf_string(raw_title) if raw_title else "",
            "author": decode_pdf_string(raw_author) if raw_author else "",
        }

    # Extract text from each page
    text_page_count = 0
    for i, page in enumerate(reader.pages):
        try:
            text = page.extract_text() or ""
            if text.strip():
                text_page_count += 1
            structure.texts.append(text)
        except Exception as e:
            logger.warning("提取第 %d 页文本失败: %s", i + 1, e)
            structure.texts.append("")

    # Require majority of pages to have text (handles cover-only text PDFs)
    page_count = len(reader.pages)
    if page_count > 0 and text_page_count < max(1, page_count * 0.3):
        raise ValueError(
            f"PDF 仅有 {text_page_count}/{page_count} 页包含可提取文本. "
            "可能是扫描件或图片型 PDF, 本工具仅支持文本型 PDF."
        )

    # Extract existing outline/bookmarks
    structure.existing_toc = _extract_outline(reader)

    return structure


def _extract_outline(reader: PdfReader) -> list[TocNode]:
    """提取 PDF 大纲/书签."""
    toc: list[TocNode] = []

    try:
        outline = reader.outline
    except Exception:
        return toc

    def process_outline_item(item: Any, depth: int = 0) -> TocNode | None:
        try:
            if isinstance(item, list):
                results = []
                for sub in item:
                    node = process_outline_item(sub, depth)
                    if node:
                        results.append(node)
                return results[0] if results else None

            title = item.title if hasattr(item, "title") else str(item)
            # 处理 PDF 书签标题编码
            title = decode_pdf_string(title)
            if is_garbled_text(title):
                title = fix_garbled_text(title)
            page_obj = item.page if hasattr(item, "page") else None

            page_num: int = 0
            if page_obj is not None:
                try:
                    page_num = reader.get_destination_page_number(item) or 0
                except Exception:
                    page_num = 0

            return TocNode(
                title=title,
                href=f"page-{page_num}",
                children=[],
                level=depth,
                source="pdf-outline",
            )
        except Exception as e:
            logger.debug("解析 outline 项失败: %s", e)
            return None

    def process_outline_list(outline_list: Any, depth: int = 0) -> list[TocNode]:
        nodes: list[TocNode] = []
        for item in outline_list:
            if isinstance(item, list):
                nodes.extend(process_outline_list(item, depth + 1))
            else:
                node = process_outline_item(item, depth)
                if node:
                    nodes.append(node)
        return nodes

    try:
        toc = process_outline_list(outline)
    except Exception as e:
        logger.warning("提取 PDF 大纲失败: %s", e)

    return toc


def extract_text_candidates(structure: PdfStructure) -> list[AvailableTarget]:
    """从 PDF 文本中提取标题候选.

    Args:
        structure: PDF 结构.

    Returns:
        候选目标列表.
    """
    candidates: list[AvailableTarget] = []

    # 收集所有行的统计信息，用于噪声过滤
    all_lines: list[str] = []
    for text in structure.texts:
        for line in text.split("\n"):
            stripped = line.strip()
            if stripped:
                all_lines.append(stripped)

    # 统计重复行（可能是页眉页脚）
    line_counts: dict[str, int] = {}
    for line in all_lines:
        line_counts[line] = line_counts.get(line, 0) + 1

    # 重复超过 3 次的短行可能是页眉页脚
    repeated_lines = {line for line, count in line_counts.items() if count > 3 and len(line) < 50}

    for page_num, text in enumerate(structure.texts):
        if not text.strip():
            continue

        lines = text.split("\n")
        for line_num, line in enumerate(lines):
            line = line.strip()
            if not line:
                continue

            # 跳过重复的页眉页脚
            if line in repeated_lines:
                continue

            # 跳过纯页码
            if re.match(r"^\d{1,4}$", line):
                continue

            # 标题检测与评分
            heading_level, score = _detect_heading(line, page_num, len(lines), line_num)

            if heading_level is not None and score > 0.3:
                candidates.append(
                    AvailableTarget(
                        target_id=f"page-{page_num}-line-{line_num}",
                        document_href=f"page-{page_num}",
                        fragment=None,
                        resolved_href=f"page-{page_num}",
                        spine_index=page_num,
                        document_order=line_num,
                        tag="text",
                        heading_level=heading_level,
                        text=line,
                        normalized_text=line,
                        source="pdf-text",
                        candidate_kind="pdf-heading",
                        mechanical_score=score,
                    )
                )

    return candidates


def _detect_heading(
    line: str, page_num: int, total_lines: int, line_num: int
) -> tuple[int | None, float]:
    """检测标题并返回 (heading_level, score).

    Returns:
        (heading_level, score) 或 (None, 0.0) 如果不是标题.
    """
    # 中文模式: 第X章/回/节/卷/篇/部
    if re.match(r"^第[零一二三四五六七八九十百千万\d]+[章回]", line):
        return 0, 0.95
    if re.match(r"^第[零一二三四五六七八九十百千万\d]+[节]", line):
        return 1, 0.90
    if re.match(r"^第[零一二三四五六七八九十百千万\d]+[卷篇部]", line):
        return 0, 0.92

    # 中文特殊标题
    cn_special = [
        "序",
        "序言",
        "前言",
        "引言",
        "楔子",
        "尾声",
        "后记",
        "附录",
        "目录",
        "结语",
        "终章",
    ]
    for title in cn_special:
        if line == title or line.startswith(title + " ") or line.startswith(title + "\u3000"):
            return 0, 0.85

    # 英文模式: Chapter X
    if re.match(r"^(Chapter|CHAPTER)\s+[\dIVXLCDM]+", line):
        return 0, 0.95
    if re.match(r"^(Part|PART)\s+[\dIVXLCDM]+", line):
        return 0, 0.92
    if re.match(r"^(Section|SECTION)\s+[\d.]+", line):
        return 1, 0.88

    # 英文特殊标题
    en_special = [
        "Introduction",
        "Preface",
        "Foreword",
        "Prologue",
        "Epilogue",
        "Appendix",
        "Conclusion",
        "Bibliography",
        "Index",
        "Contents",
        "Acknowledgments",
        "Abstract",
        "Summary",
        "References",
    ]
    for title in en_special:
        if line.lower().startswith(title.lower()) and len(line) < len(title) + 20:
            return 0, 0.85

    # 数字编号模式: 1.1, 1.1.1, 1.2.3 等
    m = re.match(r"^(\d+(?:\.\d+)*)\s+(.+)$", line)
    if m:
        num_part = m.group(1)
        text_part = m.group(2)
        depth = num_part.count(".")
        # 编号后跟短文本，很可能是标题
        if len(text_part) < 60 and not text_part.endswith("."):
            level = min(depth, 3)
            score = 0.85 - depth * 0.1
            return level, max(score, 0.5)

    # 数字 + 大写字母开头: "1 Introduction"
    if re.match(r"^\d+\s+[A-Z]", line) and len(line) < 60:
        return 0, 0.80

    # 全大写短行 (英文)
    if line.isupper() and len(line) < 60 and len(line) > 3:
        return 0, 0.75

    # 短行 + 首字母大写 + 不以句号结尾 (弱信号)
    if (
        len(line) < 50
        and len(line) > 2
        and line[0].isupper()
        and not line.endswith(".")
        and not line.endswith(",")
        and not line.endswith(";")
        and line_num < total_lines * 0.3  # 位于页面前部
    ):
        return 1, 0.55

    return None, 0.0


def write_pdf_toc(
    input_path: str,
    output_path: str,
    toc_nodes: list[TocNode],
) -> str:
    """将目录写入 PDF.

    Args:
        input_path: 输入 PDF 路径.
        output_path: 输出 PDF 路径.
        toc_nodes: 目录节点.

    Returns:
        输出文件路径.
    """
    reader = PdfReader(input_path)
    writer = PdfWriter()

    # Clone all pages
    for page in reader.pages:
        writer.add_page(page)

    # Add outline items
    def add_nodes(nodes: list[TocNode], parent: Any = None) -> None:
        for node in nodes:
            outline_item = None
            try:
                page_num = 0
                if node.href.startswith("page-"):
                    try:
                        page_num = int(node.href.split("-")[1])
                    except (ValueError, IndexError):
                        page_num = 0

                outline_item = writer.add_outline_item(
                    title=node.title,
                    page_number=page_num,
                    parent=parent,
                )
            except Exception as e:
                logger.warning("添加目录项失败 '%s': %s", node.title, e)

            if node.children and outline_item is not None:
                add_nodes(node.children, parent=outline_item)

    add_nodes(toc_nodes)

    # Write output
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    with Path(output_path).open("wb") as f:
        writer.write(f)

    return output_path
