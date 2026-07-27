"""修复服务 - 核心业务逻辑."""

from __future__ import annotations

import asyncio
import io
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

            # 验证 (strict mode for final output)
            validation = self._validate_toc(final_toc, prep.structure, prep.candidates, strict=True)
            report.validation = validation
            if not validation.is_valid:
                report.exit_code = EXIT_VALIDATION_FAILED
                report.messages.extend(validation.errors)
                return report

            # 写回
            modified = self._generate_modified_entries(
                prep.structure, final_toc, prep.candidates, options.anchor_policy,
                input_path,
            )
            self._backend.write_epub(input_path, output_path, modified)

            # 重新打开验证
            post_validation = self._backend.preflight_check(output_path)
            if not post_validation.is_safe:
                report.exit_code = EXIT_WRITE_FAILED
                report.messages.append("写入后验证失败")
                return report

            # Post-write structural validation: re-read output and verify
            post_structure = self._backend.read_structure(output_path)
            from ..validation.toc import validate_final_toc
            # Re-extract TOC from the actual output nav/NCX to detect corruption
            post_toc = extract_existing_toc(post_structure)
            if post_toc is not None:
                post_toc_validation = validate_final_toc(post_toc, post_structure)
                if not post_toc_validation.is_valid:
                    report.exit_code = EXIT_VALIDATION_FAILED
                    report.messages.append("写入后结构验证失败")
                    report.messages.extend(post_toc_validation.errors[:5])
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
        strict: bool = False,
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
            strict=strict,
        )

    def _generate_modified_entries(
        self,
        structure: EpubStructure,
        toc: TocProposal,
        candidates: list[AvailableTarget],
        anchor_policy: AnchorPolicy,
        source_path: str,
    ) -> dict[str, bytes]:
        """生成修改的条目.

        Args:
            structure: EPUB 结构.
            toc: 目录提议.
            candidates: 候选目标.
            anchor_policy: anchor 策略.
            source_path: 源 EPUB 文件路径 (用于读取 OPF 进行修改).

        Returns:
            修改的条目字典 {zip_path: bytes}.
        """
        modified: dict[str, bytes] = {}

        # Apply anchor policy: modify XHTML files to add missing anchors
        if anchor_policy == AnchorPolicy.ADD_MISSING:
            anchor_modified = self._apply_anchors(structure, candidates, source_path)
            modified.update(anchor_modified)

        if structure.is_epub3:
            nav_href, nav_bytes, nav_created = self._ensure_nav_epub3(structure, toc, candidates)
            nav_zip_path = structure.resolve_href(nav_href)
            modified[nav_zip_path] = nav_bytes
            if nav_created:
                opf_bytes = self._add_nav_to_opf_manifest(structure, nav_href, source_path)
                if opf_bytes is not None:
                    modified[structure.package.path] = opf_bytes

        if structure.is_epub2:
            ncx_href, ncx_bytes, _ncx_created = self._ensure_ncx_epub2(structure, toc, candidates)
            ncx_zip_path = structure.resolve_href(ncx_href)
            modified[ncx_zip_path] = ncx_bytes
            # Always update OPF for EPUB2: _add_ncx_to_opf is idempotent.
            # It creates the NCX manifest item if missing and sets spine toc.
            opf_bytes = self._add_ncx_to_opf(structure, ncx_href, source_path)
            if opf_bytes is not None:
                modified[structure.package.path] = opf_bytes

        return modified

    def _apply_anchors(
        self,
        structure: EpubStructure,
        candidates: list[AvailableTarget],
        source_path: str,
    ) -> dict[str, bytes]:
        """Apply ADD_MISSING anchor policy to XHTML files.

        Returns dict of {zip_path: modified_xhtml_bytes} for files that need changes.
        """
        from .anchors import collect_existing_ids, resolve_anchor

        modified: dict[str, bytes] = {}

        # Group candidates by document
        docs: dict[str, list[AvailableTarget]] = {}
        for c in candidates:
            if c.document_href not in docs:
                docs[c.document_href] = []
            docs[c.document_href].append(c)

        for doc_href, doc_candidates in docs.items():
            zip_path = structure.resolve_href(doc_href)
            try:
                xhtml_bytes = self._backend.read_entry_bytes(source_path, zip_path)
            except Exception:
                logger.debug("Failed to read %s for anchor application", doc_href)
                continue

            # Collect existing ids to avoid conflicts
            existing_ids = collect_existing_ids(xhtml_bytes)

            # Track ids we're adding in this pass (to avoid duplicates within same file)
            used_ids: set[str] = set()

            current_bytes = xhtml_bytes
            changed = False

            for candidate in doc_candidates:
                if candidate.has_existing_anchor and candidate.fragment:
                    continue

                fragment, new_bytes = resolve_anchor(
                    candidate, current_bytes, "add-missing", existing_ids | used_ids
                )
                if fragment and new_bytes:
                    # Update candidate's fragment so nav/NCX writer uses the new id
                    candidate.fragment = fragment
                    candidate.has_existing_anchor = True
                    used_ids.add(fragment)
                    current_bytes = new_bytes
                    changed = True

            if changed:
                modified[zip_path] = current_bytes

        return modified

    def _ensure_nav_epub3(
        self,
        structure: EpubStructure,
        toc: TocProposal,
        candidates: list[AvailableTarget],
    ) -> tuple[str, bytes, bool]:
        """Ensure EPUB3 has a navigation document.

        Returns: (nav_href, nav_bytes, was_created).
        """
        if structure.navigation is not None:
            nav_href = structure.navigation.href
            nav_bytes = write_nav_xhtml(structure, toc.nodes, candidates, nav_href)
            return nav_href, nav_bytes, False

        # No navigation document at all — create one
        nav_href = self._choose_nav_href(structure)
        nav_bytes = write_nav_xhtml(structure, toc.nodes, candidates, nav_href)
        return nav_href, nav_bytes, True

    def _ensure_ncx_epub2(
        self,
        structure: EpubStructure,
        toc: TocProposal,
        candidates: list[AvailableTarget],
    ) -> tuple[str, bytes, bool]:
        """Ensure EPUB2 has a toc.ncx.

        Returns: (ncx_href, ncx_bytes, was_created).
        """
        if structure.ncx is not None:
            ncx_href = structure.ncx.href
            ncx_bytes = write_ncx(structure, toc.nodes, candidates, ncx_href)
            return ncx_href, ncx_bytes, False

        # No NCX — create one
        ncx_href = self._choose_ncx_href(structure)
        ncx_bytes = write_ncx(structure, toc.nodes, candidates, ncx_href)
        return ncx_href, ncx_bytes, True

    def _choose_nav_href(self, structure: EpubStructure) -> str:
        """Choose a href for a new nav document (relative to OPF)."""
        # manifest hrefs are relative to OPF, not ZIP root
        return "nav.xhtml"

    def _choose_ncx_href(self, structure: EpubStructure) -> str:
        """Choose a href for a new NCX document (relative to OPF)."""
        return "toc.ncx"

    def _add_nav_to_opf_manifest(
        self,
        structure: EpubStructure,
        nav_href: str,
        source_path: str,
    ) -> bytes | None:
        """Add a nav item to the OPF manifest. Returns modified OPF bytes or None."""
        if structure.package is None:
            return None

        from lxml import etree

        from ..adapters.epub.xml_support import NAMESPACES, create_safe_parser

        opf_path = structure.package.path
        opf_bytes = self._backend.read_entry_bytes(source_path, opf_path)

        try:
            tree = etree.parse(io.BytesIO(opf_bytes), create_safe_parser())
        except Exception:
            return None

        root = tree.getroot()
        opf_ns = NAMESPACES["opf"]

        manifest = root.find(f"{{{opf_ns}}}manifest")
        if manifest is None:
            manifest = root.find("manifest")
        if manifest is None:
            return None

        # Check if nav item already exists
        for item in manifest:
            tag = item.tag.split("}")[-1] if "}" in item.tag else item.tag
            if tag == "item" and "nav" in (item.get("properties") or "").split():
                return None  # Already has nav item

        # Create new nav item
        nav_item = etree.SubElement(manifest, f"{{{opf_ns}}}item")
        nav_item.set("id", "nav")
        nav_item.set("href", nav_href)
        nav_item.set("media-type", "application/xhtml+xml")
        nav_item.set("properties", "nav")

        return etree.tostring(tree, xml_declaration=True, encoding="UTF-8", pretty_print=False)

    def _add_ncx_to_opf(
        self,
        structure: EpubStructure,
        ncx_href: str,
        source_path: str,
    ) -> bytes | None:
        """Add NCX item to OPF manifest and set spine toc. Returns modified OPF bytes or None."""
        if structure.package is None:
            return None

        from lxml import etree

        from ..adapters.epub.xml_support import NAMESPACES, create_safe_parser

        opf_path = structure.package.path
        opf_bytes = self._backend.read_entry_bytes(source_path, opf_path)

        try:
            tree = etree.parse(io.BytesIO(opf_bytes), create_safe_parser())
        except Exception:
            return None

        root = tree.getroot()
        opf_ns = NAMESPACES["opf"]

        manifest = root.find(f"{{{opf_ns}}}manifest")
        if manifest is None:
            manifest = root.find("manifest")
        if manifest is None:
            return None

        # Check for existing NCX item
        ncx_id = None
        for item in manifest:
            tag = item.tag.split("}")[-1] if "}" in item.tag else item.tag
            if tag == "item" and item.get("media-type") == "application/x-dtbncx+xml":
                ncx_id = item.get("id")
                break

        if ncx_id is None:
            # Create new NCX item
            ncx_item = etree.SubElement(manifest, f"{{{opf_ns}}}item")
            ncx_id = "ncx"
            ncx_item.set("id", ncx_id)
            ncx_item.set("href", ncx_href)
            ncx_item.set("media-type", "application/x-dtbncx+xml")

        # Set spine toc attribute
        spine = root.find(f"{{{opf_ns}}}spine")
        if spine is None:
            spine = root.find("spine")
        if spine is not None:
            spine.set("toc", ncx_id)

        return etree.tostring(tree, xml_declaration=True, encoding="UTF-8", pretty_print=False)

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
