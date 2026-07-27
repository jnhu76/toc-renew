"""PDF repair service."""

from __future__ import annotations

import logging

from ...models.candidates import AvailableTarget
from ...models.reports import RepairOptions, RepairReport
from ...models.toc import TocNode, TocProposal
from .backend import (
    extract_text_candidates,
    read_pdf_structure,
    write_pdf_toc,
)

logger = logging.getLogger(__name__)


class PdfRepairService:
    """PDF 修复服务."""

    def inspect(self, input_path: str) -> RepairReport:
        """检查 PDF."""
        report = RepairReport(input_path=input_path)
        try:
            structure = read_pdf_structure(input_path)
            report.structure = None  # PDF doesn't use EpubStructure
            report.epub_version = f"PDF ({structure.page_count} pages)"

            if structure.existing_toc:
                report.original_toc = TocProposal(
                    nodes=structure.existing_toc,
                    source="pdf-outline",
                )

            report.success = True
            report.candidates = extract_text_candidates(structure)
        except ValueError as e:
            report.exit_code = 3  # INVALID_EPUB
            report.messages.append(str(e))
        except Exception as e:
            report.exit_code = 1
            report.messages.append(f"检查失败: {e}")
            logger.exception("PDF inspect 失败")

        return report

    def plan(self, input_path: str, options: RepairOptions) -> RepairReport:
        """生成修复计划."""
        report = self.inspect(input_path)
        if not report.success:
            return report

        try:
            structure = read_pdf_structure(input_path)
            candidates = extract_text_candidates(structure)

            # Build mechanical TOC from candidates
            nodes = self._build_toc_from_candidates(candidates)
            report.mechanical_toc = TocProposal(
                nodes=nodes,
                source="mechanical",
            )
        except Exception as e:
            report.exit_code = 5
            report.messages.append(f"计划失败: {e}")
            logger.exception("PDF plan 失败")

        return report

    def fix(self, input_path: str, output_path: str, options: RepairOptions) -> RepairReport:
        """执行修复."""
        report = self.plan(input_path, options)
        if not report.success or not report.mechanical_toc:
            return report

        try:
            write_pdf_toc(input_path, output_path, report.mechanical_toc.nodes)
            report.output_path = output_path
            report.success = True
        except Exception as e:
            report.exit_code = 6
            report.messages.append(f"写入失败: {e}")
            logger.exception("PDF fix 失败")

        return report

    def _build_toc_from_candidates(self, candidates: list[AvailableTarget]) -> list[TocNode]:
        """从候选构建目录 (使用栈算法构建层级树)."""
        # Filter candidates with reasonable score
        filtered = [c for c in candidates if c.mechanical_score > 0.2]
        if not filtered:
            return []

        # Sort by page order then document order
        filtered.sort(key=lambda c: (c.spine_index, c.document_order))

        # Build tree using stack algorithm based on heading_level
        root_nodes: list[TocNode] = []
        # Stack stores (node, level) pairs
        stack: list[tuple[TocNode, int]] = []

        for c in filtered:
            level = c.heading_level if c.heading_level is not None else 0
            node = TocNode(
                title=c.normalized_text,
                href=c.target_id,
                level=level,
                source="mechanical",
            )

            # Pop stack until we find a parent with lower level
            while stack and stack[-1][1] >= level:
                stack.pop()

            if stack:
                # Add as child of the top of stack
                stack[-1][0].children.append(node)
            else:
                # Add as root node
                root_nodes.append(node)

            stack.append((node, level))

        return root_nodes
