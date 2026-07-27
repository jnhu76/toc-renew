"""Web API - FastAPI 纯 API 后端，配合 React SPA 前端."""

from __future__ import annotations

import contextlib
import secrets
import shutil
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

from fastapi import Body, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from starlette.background import BackgroundTask

from ..adapters.epub.ebooklib_backend import EbooklibBackend
from ..config import config
from ..errors import SecurityError, WriteError
from ..models.reports import AiMode, AnchorPolicy, RepairOptions
from ..repair.service import RepairService

# --- Pydantic schemas for API ---


class TocNodeSchema(BaseModel):
    title: str
    target_id: str
    children: list[TocNodeSchema] = []
    level: int = 0
    source: str = ""
    confidence: float = 1.0
    warnings: list[str] = []


class TocEditRequest(BaseModel):
    token: str
    nodes: list[TocNodeSchema]


class ValidationResultResponse(BaseModel):
    is_valid: bool
    errors: list[str] = []
    warnings: list[str] = []


class ConfigUpdateRequest(BaseModel):
    ai_provider: str = "off"
    ai_model: str = ""
    ai_base_url: str = ""
    ai_api_key: str = ""
    max_upload_mb: int = 200


# --- App factory ---


def create_app() -> FastAPI:
    """创建 FastAPI 应用 (纯 API 模式)."""
    app = FastAPI(
        title="EPUB/PDF 目录修复 API",
        version="0.2.0",
        description="EPUB 和 PDF 目录检查、修复、AI 优化 API",
    )

    # CORS: 来源通过配置控制 (EPUB_TOC_WEB_CORS_ORIGINS)，支持前端独立部署
    app.add_middleware(
        CORSMiddleware,
        allow_origins=config.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # [DEBUG] HTTP request logging middleware
    @app.middleware("http")
    async def log_requests(request, call_next):
        import sys
        response = await call_next(request)
        sys.stderr.write(f"[http] {request.method} {request.url.path} -> {response.status_code}\n")
        sys.stderr.flush()
        return response

    # 存储: token -> (文件路径, 时间戳, 是否PDF, 原始文件名, toc数据)
    download_store: dict[str, tuple[str, float, bool, str, Any]] = {}
    TOKEN_EXPIRY_SECONDS = 300

    def _cleanup_expired() -> None:
        now = time.time()
        expired = [
            t for t, (_, ts, _, _, _) in download_store.items() if now - ts > TOKEN_EXPIRY_SECONDS
        ]
        for token in expired:
            entry = download_store.pop(token, None)
            if entry:
                with contextlib.suppress(OSError):
                    Path(entry[0]).unlink(missing_ok=True)

    def _generate_token(path: str, is_pdf: bool, original_name: str, toc_data: Any = None) -> str:
        _cleanup_expired()
        while True:
            token = secrets.token_urlsafe(16)
            if token not in download_store:
                break
        download_store[token] = (path, time.time(), is_pdf, original_name, toc_data)
        return token

    def _cleanup_file(path: str) -> BackgroundTask:
        def cleanup() -> None:
            with contextlib.suppress(OSError):
                Path(path).unlink(missing_ok=True)

        return BackgroundTask(cleanup)

    # --- API Endpoints ---

    @app.get("/api/health")
    async def health() -> dict[str, str]:
        """健康检查."""
        return {"status": "ok", "version": "0.2.0"}

    @app.get("/api/config")
    async def get_config() -> dict[str, Any]:
        """返回前端运行期配置.

        包含 AI 设置、上传限制、EPUBCheck 可用性。
        API key 以掩码形式返回（如 **********last4）。
        """
        # EPUBCheck 可用性 (延迟导入避免硬依赖)
        epubcheck_available = False
        try:
            from ..adapters.validation.epubcheck import EpubCheckAdapter

            epubcheck_available = EpubCheckAdapter().is_available
        except Exception:
            epubcheck_available = False

        # Mask API key for display
        api_key_display = ""
        if config.ai_api_key:
            if len(config.ai_api_key) <= 8:
                api_key_display = "********"
            else:
                api_key_display = "********" + config.ai_api_key[-4:]

        return {
            "version": "0.2.0",
            "max_upload_mb": config.max_upload_mb,
            "ai_enabled": config.is_ai_enabled,
            "ai_provider": config.ai_provider,
            "ai_model": config.ai_model,
            "ai_base_url": config.ai_base_url,
            "ai_api_key_masked": api_key_display,
            "ai_timeout_seconds": config.ai_timeout_seconds,
            "epubcheck_available": epubcheck_available,
        }

    @app.post("/api/config")
    async def update_config(req: ConfigUpdateRequest = Body()) -> dict[str, Any]:
        """保存配置到用户配置文件.

        如果 ai_api_key 为空或全是掩码字符，则保留原有 key 不变。
        """
        from ..config import save_config_to_toml, get_config_file

        values = {
            "ai_provider": req.ai_provider,
            "ai_model": req.ai_model,
            "ai_base_url": req.ai_base_url,
            "max_upload_mb": req.max_upload_mb,
        }

        # Only update API key if user provided a new one (not empty, not masked)
        if req.ai_api_key and not req.ai_api_key.startswith("********"):
            values["ai_api_key"] = req.ai_api_key

        config_file = save_config_to_toml(values)

        return {"success": True, "config_file": str(config_file)}

    @app.post("/api/upload")
    async def upload_and_inspect(file: UploadFile = File(...)) -> dict[str, Any]:
        """上传文件并检查目录结构."""
        if not file.filename:
            raise HTTPException(status_code=400, detail="未提供文件名")

        is_pdf = file.filename.lower().endswith(".pdf")
        is_epub = file.filename.lower().endswith(".epub")
        if not is_pdf and not is_epub:
            raise HTTPException(status_code=400, detail="只接受 .epub 或 .pdf 文件")

        content = await file.read()
        max_size = config.max_upload_mb * 1024 * 1024
        if len(content) > max_size:
            raise HTTPException(status_code=413, detail=f"文件过大, 最大 {config.max_upload_mb}MB")

        tmp_dir = tempfile.mkdtemp(prefix="epub-toc-")
        suffix = ".pdf" if is_pdf else ".epub"
        input_path = Path(tmp_dir) / f"input{suffix}"
        input_path.write_bytes(content)

        # ZIP 安全预检 (防止路径穿越、zip bomb 等攻击)
        if not is_pdf:
            preflight_check = EbooklibBackend().preflight_check(str(input_path))
            if not preflight_check.is_safe:
                raise HTTPException(
                    status_code=400, detail=f"安全检查失败: {'; '.join(preflight_check.errors)}"
                )

        try:
            if is_pdf:
                from ..adapters.pdf.backend import read_pdf_structure
                from ..adapters.pdf.service import PdfRepairService

                structure = read_pdf_structure(str(input_path))
                svc = PdfRepairService()
                report = svc.inspect(str(input_path))

                return {
                    "success": True,
                    "epub_version": f"{structure.page_count}",
                    "original_toc": _proposal_to_dict(report.original_toc)
                    if report.original_toc
                    else None,
                    "candidates": [_candidate_to_dict(c) for c in report.candidates],
                    "messages": [f"PDF: {structure.page_count} 页"],
                    "is_pdf": True,
                    "page_count": structure.page_count,
                }
            backend = EbooklibBackend()
            service = RepairService(backend)
            report = service.inspect(str(input_path))

            return {
                "success": True,
                "epub_version": report.epub_version,
                "original_toc": _proposal_to_dict(report.original_toc)
                if report.original_toc
                else None,
                "candidates": [_candidate_to_dict(c) for c in report.candidates],
                "messages": report.messages,
                "is_pdf": False,
            }
        except SecurityError as e:
            raise HTTPException(status_code=400, detail=f"安全检查失败: {e.message}") from e
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"分析失败: {e!s}") from e
        finally:
            with contextlib.suppress(OSError):
                shutil.rmtree(tmp_dir, ignore_errors=True)

    @app.post("/api/repair")
    async def repair(
        file: UploadFile = File(...),
        ai_mode: str = Form("off"),
        anchor_policy: str = Form("preserve"),
        run_epubcheck: bool = Form(False),
    ) -> dict[str, Any]:
        """修复 EPUB/PDF 目录."""
        if not file.filename:
            raise HTTPException(status_code=400, detail="未提供文件名")

        is_pdf = file.filename.lower().endswith(".pdf")
        is_epub = file.filename.lower().endswith(".epub")
        if not is_pdf and not is_epub:
            raise HTTPException(status_code=400, detail="只接受 .epub 或 .pdf 文件")

        content = await file.read()
        max_size = config.max_upload_mb * 1024 * 1024
        if len(content) > max_size:
            raise HTTPException(status_code=413, detail=f"文件过大, 最大 {config.max_upload_mb}MB")

        tmp_dir = tempfile.mkdtemp(prefix="epub-toc-")
        suffix = ".pdf" if is_pdf else ".epub"
        input_path = Path(tmp_dir) / f"input{suffix}"
        output_path = Path(tmp_dir) / f"output{suffix}"
        input_path.write_bytes(content)

        # ZIP 安全预检 (防止路径穿越、zip bomb 等攻击)
        if not is_pdf:
            preflight_check = EbooklibBackend().preflight_check(str(input_path))
            if not preflight_check.is_safe:
                raise HTTPException(
                    status_code=400, detail=f"安全检查失败: {'; '.join(preflight_check.errors)}"
                )

        try:
            if is_pdf:
                from ..adapters.pdf.service import PdfRepairService

                pdf_service = PdfRepairService()
                report = pdf_service.fix(str(input_path), str(output_path), RepairOptions())

                if not report.success:
                    raise HTTPException(
                        status_code=500, detail=f"修复失败: {'; '.join(report.messages)}"
                    )

                token = _generate_token(
                    str(output_path), True, file.filename, report.mechanical_toc
                )
                return {
                    "success": True,
                    "token": token,
                    "epub_version": report.epub_version,
                    "toc_nodes": len(report.mechanical_toc.all_hrefs())
                    if report.mechanical_toc
                    else 0,
                    "confidence": "n/a",
                    "ai_used": False,
                    "ai_fallback": False,
                    "is_pdf": True,
                    "original_toc": None,
                    "mechanical_toc": _proposal_to_dict(report.mechanical_toc)
                    if report.mechanical_toc
                    else None,
                    "final_toc": _proposal_to_dict(report.mechanical_toc)
                    if report.mechanical_toc
                    else None,
                    "ambiguities": [],
                    "messages": report.messages,
                }

            # EPUB
            backend = EbooklibBackend()
            service = RepairService(backend)

            try:
                ai_enum = AiMode(ai_mode)
            except ValueError:
                ai_enum = AiMode.OFF

            try:
                anchor_enum = AnchorPolicy(anchor_policy)
            except ValueError:
                anchor_enum = AnchorPolicy.PRESERVE

            options = RepairOptions(
                ai_mode=ai_enum, anchor_policy=anchor_enum, run_epubcheck=run_epubcheck
            )
            report = service.fix(str(input_path), str(output_path), options)

            if not report.success:
                raise HTTPException(
                    status_code=500, detail=f"修复失败: {'; '.join(report.messages)}"
                )

            token = _generate_token(str(output_path), False, file.filename, report.final_toc)

            ambiguities = []
            if report.ambiguity_report:
                for item in report.ambiguity_report.ambiguities:
                    ambiguities.append(
                        {
                            "code": item.code,
                            "message": item.message,
                            "severity": item.severity,
                        }
                    )

            return {
                "success": True,
                "token": token,
                "epub_version": report.epub_version,
                "toc_nodes": len(report.final_toc.all_hrefs()) if report.final_toc else 0,
                "confidence": report.ambiguity_report.overall_confidence
                if report.ambiguity_report
                else "unknown",
                "ai_used": report.ai_used,
                "ai_fallback": report.ai_fallback,
                "is_pdf": False,
                "original_toc": _proposal_to_dict(report.original_toc)
                if report.original_toc
                else None,
                "mechanical_toc": _proposal_to_dict(report.mechanical_toc)
                if report.mechanical_toc
                else None,
                "final_toc": _proposal_to_dict(report.final_toc) if report.final_toc else None,
                "ambiguities": ambiguities,
                "messages": report.messages,
            }

        except HTTPException:
            raise
        except SecurityError as e:
            raise HTTPException(status_code=400, detail=f"安全检查失败: {e.message}") from e
        except WriteError as e:
            raise HTTPException(status_code=500, detail=f"写入失败: {e.message}") from e
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"处理失败: {e!s}") from e
        finally:
            with contextlib.suppress(OSError):
                input_path.unlink(missing_ok=True)

    @app.post("/api/toc/edit")
    async def edit_toc(req: TocEditRequest) -> dict[str, Any]:
        """保存手动编辑的目录 (重新写入文件)."""
        if req.token not in download_store:
            raise HTTPException(status_code=404, detail="会话已过期")

        path, _, is_pdf, _original_name, _ = download_store[req.token]
        if not Path(path).exists():
            raise HTTPException(status_code=404, detail="文件已删除")

        try:
            if is_pdf:
                from ..adapters.pdf.backend import write_pdf_toc

                nodes = [_schema_to_toc_node(n) for n in req.nodes]
                write_pdf_toc(path, path, nodes)
            else:
                # EPUB: 使用 RepairService 重新写回
                from ..models.toc import TocProposal
                from ..repair.nav_writer import write_nav_xhtml
                from ..repair.ncx_writer import write_ncx

                backend = EbooklibBackend()
                nodes = [_schema_to_toc_node(n) for n in req.nodes]
                TocProposal(nodes=nodes, source="manual_edit", confidence=1.0)

                # 读取结构并生成修改的条目
                structure = backend.read_structure(path)
                modified: dict[str, bytes] = {}

                if structure.is_epub3 and structure.navigation is not None:
                    nav_bytes = write_nav_xhtml(structure, nodes, [], structure.navigation.href)
                    modified[structure.resolve_href(structure.navigation.href)] = nav_bytes

                if structure.is_epub2 and structure.ncx is not None:
                    ncx_bytes = write_ncx(structure, nodes, [], structure.ncx.href)
                    modified[structure.resolve_href(structure.ncx.href)] = ncx_bytes

                if modified:
                    backend.write_epub(path, path, modified)

            return {"success": True, "token": req.token}
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"保存失败: {e!s}") from e

    @app.get("/api/validate/{token}")
    async def validate(token: str) -> ValidationResultResponse:
        """验证修复后的目录."""
        if token not in download_store:
            raise HTTPException(status_code=404, detail="会话已过期")

        path, _, is_pdf, _, _toc_data = download_store[token]
        if not Path(path).exists():
            raise HTTPException(status_code=404, detail="文件已删除")

        errors: list[str] = []
        warnings: list[str] = []

        try:
            if is_pdf:
                from ..adapters.pdf.backend import read_pdf_structure

                structure = read_pdf_structure(path)
                if not structure.existing_toc:
                    errors.append("PDF 没有书签/目录")
            else:
                from ..validation.epub_structure import validate_epub_full

                report = validate_epub_full(path)
                errors = report.errors
                warnings = report.warnings
        except Exception as e:
            errors.append(f"验证异常: {e!s}")

        return ValidationResultResponse(
            is_valid=len(errors) == 0,
            errors=errors,
            warnings=warnings,
        )

    @app.get("/api/download/{token}")
    async def download(token: str) -> FileResponse:
        """下载修复后的文件."""
        if token not in download_store:
            raise HTTPException(status_code=404, detail="下载链接已过期或不存在")

        path, _, is_pdf, original_name, _ = download_store.pop(token)
        if not Path(path).exists():
            raise HTTPException(status_code=404, detail="文件已删除")

        # Generate output filename
        stem = Path(original_name).stem if original_name else "repaired"
        if is_pdf:
            filename = f"{stem}_repaired.pdf"
            media_type = "application/pdf"
        else:
            filename = f"{stem}_repaired.epub"
            media_type = "application/epub+zip"

        return FileResponse(
            path=path,
            media_type=media_type,
            filename=filename,
            background=_cleanup_file(path),
        )

    # Serve static frontend (production build)
    # PyInstaller: use sys._MEIPASS (temp extraction dir); dev: use source tree
    if hasattr(sys, "_MEIPASS"):
        static_dir = Path(sys._MEIPASS) / "static"
    else:
        static_dir = Path(__file__).parent / "static"
    if static_dir.exists():
        app.mount("/", StaticFiles(directory=str(static_dir), html=True), name="static")

    return app


# --- Helper converters ---


def _toc_to_dict(toc: Any) -> dict[str, Any] | None:
    """Convert TocProposal to dict."""
    if toc is None:
        return None
    return _proposal_to_dict(toc)


def _proposal_to_dict(proposal: Any) -> dict[str, Any] | None:
    """Convert TocProposal to API dict."""
    if proposal is None:
        return None
    return {
        "nodes": [_node_to_dict(n) for n in proposal.nodes],
        "confidence": getattr(proposal, "confidence", 1.0),
        "warnings": getattr(proposal, "warnings", []),
        "source": getattr(proposal, "source", ""),
    }


def _node_to_dict(node: Any) -> dict[str, Any]:
    """Convert TocNode to API dict."""
    return {
        "title": node.title,
        "target_id": node.href,
        "children": [_node_to_dict(c) for c in node.children],
        "level": getattr(node, "level", 0),
        "source": getattr(node, "source", ""),
        "confidence": getattr(node, "confidence", 1.0),
        "warnings": getattr(node, "warnings", []),
    }


def _candidate_to_dict(c: Any) -> dict[str, Any]:
    """Convert Candidate to API dict."""
    return {
        "target_id": getattr(c, "target_id", ""),
        "document_href": getattr(c, "document_href", ""),
        "text": getattr(c, "text", ""),
        "normalized_text": getattr(c, "normalized_text", ""),
        "source": getattr(c, "source", ""),
        "mechanical_score": getattr(c, "mechanical_score", 0.0),
        "heading_level": getattr(c, "heading_level", None),
    }


def _schema_to_toc_node(schema: TocNodeSchema) -> Any:
    """Convert API schema to TocNode model."""
    from ..models.toc import TocNode

    return TocNode(
        title=schema.title,
        href=schema.target_id,
        children=[_schema_to_toc_node(c) for c in schema.children],
        level=schema.level,
        source=schema.source,
        confidence=schema.confidence,
        warnings=schema.warnings,
    )
