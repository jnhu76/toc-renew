"""修复服务 - 核心业务逻辑."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from pathlib import Path

from ..errors import (
    AIError,
    InvalidEpubError,
    SecurityError,
    WriteError,
)
from ..extraction.existing_toc import extract_existing_toc
from ..extraction.headings import extract_heading_candidates
from ..extraction.package import get_content_document_hrefs, get_spine_manifest_items
from ..inference import generate_mechanical_toc
from ..models.candidates import AvailableTarget
from ..models.epub import EpubStructure
from ..models.reports import (
    AiMode,
    AnchorPolicy,
    PreflightCheck,
    RepairOptions,
    RepairReport,
    ValidationResult,
)
from ..models.toc import TocProposal
from ..ports.ai_reconciler import AiReconciler, SpineSummaryItem
from ..ports.epub_backend import EpubBackend
from .nav_writer import write_nav_xhtml
from .ncx_writer import write_ncx

logger = logging.getLogger(__name__)

# ── Exit codes ───────────────────────────────────────────────────────

EXIT_SUCCESS = 0
EXIT_GENERAL_ERROR = 1
EXIT_INVALID_ARGS = 2
EXIT_INVALID_EPUB = 3
EXIT_SECURITY_REJECTED = 4
EXIT_TOC_GENERATION_FAILED = 5
EXIT_WRITE_FAILED = 6
EXIT_VALIDATION_FAILED = 7
EXIT_AI_FAILED = 8
EXIT_EPUBCHECK_ERROR = 9


@dataclass
class PreparationResult:
    """准备阶段的结果.

    封装 inspect/plan/fix 共享的准备阶段输出。
    """

    preflight: PreflightCheck
    structure: EpubStructure
    original_toc: TocProposal | None
    candidates: list[AvailableTarget] = field(default_factory=list)


class RepairService:
    """修复服务.

    核心业务流程:
    1. ZIP 预检
    2. 读取结构
    3. 提取候选
    4. 生成机械目录
    5. 可选 AI 优化
    6. 验证
    7. 写回
    8. 最终验证
    """

    def __init__(
        self,
        backend: EpubBackend,
        ai_reconciler: AiReconciler | None = None,
    ) -> None:
        self._backend = backend
        self._ai = ai_reconciler

    def _prepare(self, input_path: str) -> PreparationResult:
        """统一的准备阶段.

        执行预检、读取结构、提取目录和候选。
        所有公开方法 (inspect/plan/fix) 共享此逻辑。

        Args:
            input_path: EPUB 文件路径.

        Returns:
            准备阶段结果.

        Raises:
            SecurityError: 安全检查失败.
            InvalidEpubError: EPUB 结构无效.
        """
        preflight = self._backend.preflight_check(input_path)
        if not preflight.is_safe:
            raise SecurityError(f"安全检查失败: {'; '.join(preflight.errors)}")

        structure = self._backend.read_structure(input_path)
        original_toc = extract_existing_toc(structure)
        candidates = self._extract_all_candidates(structure, input_path)

        return PreparationResult(
            preflight=preflight,
            structure=structure,
            original_toc=original_toc,
            candidates=candidates,
        )

    def inspect(self, input_path: str) -> RepairReport:
        """检查 EPUB."""
        report = RepairReport(input_path=input_path)
        try:
            prep = self._prepare(input_path)
            report.preflight = prep.preflight
            report.structure = prep.structure
            report.epub_version = prep.structure.version.value
            report.original_toc = prep.original_toc
            report.candidates = prep.candidates
            report.success = True
            report.exit_code = EXIT_SUCCESS

        except SecurityError as e:
            report.exit_code = EXIT_SECURITY_REJECTED
            report.messages.append(str(e))
        except InvalidEpubError as e:
            report.exit_code = EXIT_INVALID_EPUB
            report.messages.append(str(e))
        except Exception as e:
            report.exit_code = EXIT_GENERAL_ERROR
            report.messages.append(f"检查失败: {e}")
            logger.exception("inspect 失败")

        return report

    def plan(self, input_path: str, options: RepairOptions) -> RepairReport:
        """生成修复计划."""
        report = RepairReport(input_path=input_path)
        try:
            prep = self._prepare(input_path)
            report.preflight = prep.preflight
            report.structure = prep.structure
            report.epub_version = prep.structure.version.value
            report.original_toc = prep.original_toc
            report.candidates = prep.candidates

            # 生成机械目录
            mechanical_toc, ambiguity_report = generate_mechanical_toc(
                prep.structure, prep.candidates, prep.original_toc
            )
            report.mechanical_toc = mechanical_toc
            report.ambiguity_report = ambiguity_report

            report.success = True
            report.exit_code = EXIT_SUCCESS

        except SecurityError as e:
            report.exit_code = EXIT_SECURITY_REJECTED
            report.messages.append(str(e))
        except InvalidEpubError as e:
            report.exit_code = EXIT_INVALID_EPUB
            report.messages.append(str(e))
        except Exception as e:
            report.exit_code = EXIT_GENERAL_ERROR
            report.messages.append(f"计划失败: {e}")
            logger.exception("plan 失败")

        return report

    def fix(self, input_path: str, output_path: str, options: RepairOptions) -> RepairReport:
        """执行修复."""
        report = RepairReport(input_path=input_path)
        report.output_path = output_path

        # 不得覆盖输入文件
        if Path(input_path).resolve() == Path(output_path).resolve():
            raise WriteError("不能覆盖输入文件")

        try:
            prep = self._prepare(input_path)
            report.preflight = prep.preflight
            report.structure = prep.structure
            report.epub_version = prep.structure.version.value
            report.original_toc = prep.original_toc
            report.candidates = prep.candidates

            # 生成机械目录
            mechanical_toc, ambiguity_report = generate_mechanical_toc(
                prep.structure, prep.candidates, prep.original_toc
            )
            report.mechanical_toc = mechanical_toc
            report.ambiguity_report = ambiguity_report

            # 决定最终目录 (可选 AI 优化)
            final_toc = mechanical_toc
            if (
                (
                    options.ai_mode == AiMode.ALWAYS
                    or (options.ai_mode == AiMode.AUTO and ambiguity_report.should_call_ai)
                )
                and self._ai is not None
                and self._ai.is_available
            ):
                try:
                    final_toc = asyncio.run(
                        self._ai.reconcile(
                            book_title=prep.structure.package.title
                            if prep.structure.package
                            else "",
                            language=prep.structure.package.language
                            if prep.structure.package
                            else "und",
                            spine_summary=self._make_spine_summary(prep.structure),
                            original_toc=prep.original_toc,
                            mechanical_toc=mechanical_toc,
                            candidates=prep.candidates,
                            ambiguity_report=ambiguity_report,
                        )
                    )
                    report.ai_used = True
                except AIError as e:
                    if options.ai_mode == AiMode.ALWAYS:
                        report.exit_code = EXIT_AI_FAILED
                        report.messages.append(f"AI 失败: {e}")
                        return report
                    # auto 模式回退
                    report.ai_used = True
                    report.ai_fallback = True
                    logger.warning("AI 失败, 回退到机械结果: %s", e)

            report.final_toc = final_toc

            # 验证
            validation = self._validate_toc(final_toc, prep.structure, prep.candidates)
            report.validation = validation
            if not validation.is_valid:
                report.exit_code = EXIT_VALIDATION_FAILED
                report.messages.extend(validation.errors)
                return report

            # 写回
            modified = self._generate_modified_entries(
                prep.structure, final_toc, prep.candidates, options.anchor_policy
            )
            self._backend.write_epub(input_path, output_path, modified)

            # 重新打开验证
            post_validation = self._backend.preflight_check(output_path)
            if not post_validation.is_safe:
                report.exit_code = EXIT_WRITE_FAILED
                report.messages.append("写入后验证失败")
                return report

            # EPUBCheck (可选)
            if options.run_epubcheck:
                from ..adapters.validation.epubcheck import EpubCheckAdapter

                checker = EpubCheckAdapter()
                if checker.is_available:
                    passed, stdout, stderr = checker.validate(output_path)
                    if not passed:
                        report.exit_code = EXIT_EPUBCHECK_ERROR
                        report.messages.append("EPUBCheck 报告错误")
                        report.messages.append(stdout[:500] if stdout else stderr[:500])
                        return report
                else:
                    logger.info("EPUBCheck 不可用, 跳过")

            report.success = True
            report.exit_code = EXIT_SUCCESS

        except SecurityError as e:
            report.exit_code = EXIT_SECURITY_REJECTED
            report.messages.append(str(e))
        except InvalidEpubError as e:
            report.exit_code = EXIT_INVALID_EPUB
            report.messages.append(str(e))
        except WriteError as e:
            report.exit_code = EXIT_WRITE_FAILED
            report.messages.append(str(e))
        except Exception as e:
            report.exit_code = EXIT_GENERAL_ERROR
            report.messages.append(f"修复失败: {e}")
            logger.exception("fix 失败")

        return report

    def _extract_all_candidates(
        self, structure: EpubStructure, archive_path: str
    ) -> list[AvailableTarget]:
        """提取所有候选."""
        candidates: list[AvailableTarget] = []
        spine_items = get_spine_manifest_items(structure)
        content_hrefs = get_content_document_hrefs(structure)

        for spine_idx, item in enumerate(spine_items):
            if item.href not in content_hrefs:
                continue
            try:
                zip_path = structure.resolve_href(item.href)
                xhtml_bytes = self._backend.read_entry_bytes(archive_path, zip_path)
                doc_candidates = extract_heading_candidates(xhtml_bytes, item.href, spine_idx, item)
                candidates.extend(doc_candidates)
            except Exception as e:
                logger.warning("提取 %s 候选失败: %s", item.href, e)

        return candidates

    def _validate_toc(
        self,
        toc: TocProposal,
        structure: EpubStructure,
        candidates: list[AvailableTarget],
    ) -> ValidationResult:
        """验证目录."""
        from ..validation.toc import validate_toc

        manifest_hrefs = set()
        if structure.package is not None:
            manifest_hrefs = {item.href for item in structure.package.manifest_items}

        available_ids = {c.target_id for c in candidates}

        return validate_toc(
            toc,
            manifest_hrefs,
            structure.spine_hrefs,
            available_ids,
        )

    def _generate_modified_entries(
        self,
        structure: EpubStructure,
        toc: TocProposal,
        candidates: list[AvailableTarget],
        anchor_policy: AnchorPolicy,
    ) -> dict[str, bytes]:
        """生成修改的条目."""
        modified: dict[str, bytes] = {}

        if structure.is_epub3 and structure.navigation is not None:
            nav_bytes = write_nav_xhtml(structure, toc.nodes, candidates, structure.navigation.href)
            modified[structure.resolve_href(structure.navigation.href)] = nav_bytes

        if structure.is_epub2 and structure.ncx is not None:
            ncx_bytes = write_ncx(structure, toc.nodes, candidates, structure.ncx.href)
            modified[structure.resolve_href(structure.ncx.href)] = ncx_bytes

        return modified

    def _make_spine_summary(self, structure: EpubStructure) -> list[SpineSummaryItem]:
        """生成 spine 摘要."""
        summary: list[SpineSummaryItem] = []
        if structure.package is None:
            return summary

        manifest_by_id = structure.package.manifest_by_id
        for item in structure.package.spine_items:
            manifest_item = manifest_by_id.get(item.idref)
            summary.append(
                {
                    "idref": item.idref,
                    "href": manifest_item.href if manifest_item else "",
                    "media_type": manifest_item.media_type if manifest_item else "",
                    "linear": item.linear,
                }
            )
        return summary
