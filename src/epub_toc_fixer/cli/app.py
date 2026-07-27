"""CLI 应用入口."""

from __future__ import annotations

import sys
from pathlib import Path

import typer
from rich.console import Console
from rich.table import Table

from .. import __version__
from ..adapters.epub.ebooklib_backend import EbooklibBackend
from ..models.reports import AiMode, AnchorPolicy, RepairOptions
from ..repair.service import (
    RepairService,
)
from .render import render_fix, render_inspect, render_plan, render_validate

# ── App ─────────────────────────────────────────────────────────────

app = typer.Typer(
    name="epub-toc",
    help="EPUB/PDF 目录检查、修复、AI 优化工具",
    no_args_is_help=True,
    add_completion=False,
)

console = Console()


def _get_service() -> RepairService:
    """创建标准的 RepairService 实例."""
    return RepairService(EbooklibBackend())


def _is_pdf(path: Path) -> bool:
    """检查是否是 PDF 文件."""
    return path.suffix.lower() == ".pdf" and path.exists()


def _handle_pdf(input_path: Path, operation: str, output: Path | None = None) -> int:
    """处理 PDF 文件."""
    from ..adapters.pdf.service import PdfRepairService

    service = PdfRepairService()

    if operation == "inspect":
        report = service.inspect(str(input_path))
        if report.success:
            console.print(f"[green]PDF: {input_path.name}[/green]")
            if report.original_toc:
                from rich.tree import Tree

                tree = Tree("原始目录")
                for node in report.original_toc.nodes:
                    tree.add(node.title)
                console.print(tree)
            console.print(f"候选数: {len(report.candidates)}")
        else:
            console.print(f"[red]{'; '.join(report.messages)}[/red]")
        return report.exit_code

    if operation == "plan":
        from ..models.reports import RepairOptions

        report = service.plan(str(input_path), RepairOptions())
        if report.mechanical_toc:
            from rich.tree import Tree

            tree = Tree("建议目录")
            for node in report.mechanical_toc.nodes:
                tree.add(node.title)
            console.print(tree)
        else:
            console.print(f"[red]{'; '.join(report.messages)}[/red]")
        return report.exit_code

    if operation == "fix":
        if output is None:
            output = input_path.with_suffix(".toc-fixed.pdf")
        if input_path.resolve() == output.resolve():
            console.print("[red]错误: 输出路径不能与输入路径相同[/red]")
            return 2
        from ..models.reports import RepairOptions

        report = service.fix(str(input_path), str(output), RepairOptions())
        if report.success:
            console.print(f"[green]已保存到: {output}[/green]")
        else:
            console.print(f"[red]{'; '.join(report.messages)}[/red]")
        return report.exit_code

    return 1


def version_callback(value: bool) -> None:
    if value:
        console.print(f"epub-toc-fixer v{__version__}")
        raise typer.Exit()


@app.callback()
def main(
    version: bool = typer.Option(
        False,
        "--version",
        "-V",
        help="显示版本",
        callback=version_callback,
        is_eager=True,
    ),
) -> None:
    """EPUB 目录检查、修复、AI 优化工具."""


# ── inspect ──────────────────────────────────────────────────────────


@app.command("inspect")
def inspect(
    input_path: Path = typer.Argument(..., exists=True, dir_okay=False),
    json_output: bool = typer.Option(False, "--json", help="JSON 输出"),
) -> None:
    """查看 EPUB/PDF 的版本、spine、现有目录和标题候选."""
    if _is_pdf(input_path):
        sys.exit(_handle_pdf(input_path, "inspect"))

    service = _get_service()
    report = service.inspect(str(input_path))

    if json_output:
        console.print_json(report.model_dump_json())
    else:
        render_inspect(report, console)

    sys.exit(report.exit_code)


# ── plan ────────────────────────────────────────────────────────────


@app.command("plan")
def plan(
    input_path: Path = typer.Argument(..., exists=True, dir_okay=False),
    ai_mode: AiMode = typer.Option(AiMode.OFF, "--ai", help="AI 模式"),
    anchor_policy: AnchorPolicy = typer.Option(
        AnchorPolicy.PRESERVE, "--anchor-policy", help="anchor 策略"
    ),
    json_output: bool = typer.Option(False, "--json", help="JSON 输出"),
) -> None:
    """机械分析目录问题, 但不修改文件."""
    if _is_pdf(input_path):
        sys.exit(_handle_pdf(input_path, "plan"))

    service = _get_service()
    options = RepairOptions(
        ai_mode=ai_mode,
        anchor_policy=anchor_policy,
    )
    report = service.plan(str(input_path), options)

    if json_output:
        console.print_json(report.model_dump_json())
    else:
        render_plan(report, console)

    sys.exit(report.exit_code)


# ── fix ─────────────────────────────────────────────────────────────


@app.command("fix")
def fix(
    input_path: Path = typer.Argument(..., exists=True, dir_okay=False),
    output: Path | None = typer.Option(None, "-o", "--output", help="输出路径"),
    ai_mode: AiMode = typer.Option(AiMode.OFF, "--ai", help="AI 模式"),
    anchor_policy: AnchorPolicy = typer.Option(
        AnchorPolicy.PRESERVE, "--anchor-policy", help="anchor 策略"
    ),
    no_epubcheck: bool = typer.Option(False, "--no-epubcheck", help="跳过 EPUBCheck"),
    keep_workdir: bool = typer.Option(False, "--keep-workdir", help="保留工作目录"),
    force: bool = typer.Option(False, "--force", help="强制覆盖输出文件"),
    quiet: bool = typer.Option(False, "--quiet", help="静默模式, 仅输出错误"),
    json_output: bool = typer.Option(False, "--json", help="JSON 输出"),
) -> None:
    """采用确定性规则修复目录."""
    if _is_pdf(input_path):
        if output is None:
            output = input_path.with_suffix(".toc-fixed.pdf")
        exit_code = _handle_pdf(input_path, "fix", output)
        if json_output:
            console.print_json(
                f'{{"success": {str(exit_code == 0).lower()}, "exit_code": {exit_code}}}'
            )
        sys.exit(exit_code)

    if output is None:
        output = input_path.with_suffix(".toc-fixed.epub")

    if input_path.resolve() == output.resolve():
        if json_output:
            console.print_json('{"success": false, "error": "output path equals input path"}')
        else:
            console.print("[red]错误: 输出路径不能与输入路径相同[/red]")
            console.print("请使用 -o 指定不同的输出路径")
        sys.exit(2)

    if output.exists() and not force:
        if json_output:
            console.print_json(f'{{"success": false, "error": "output file exists: {output}"}}')
        else:
            console.print(f"[red]输出文件已存在: {output}[/red]")
            console.print("使用 --force 覆盖")
        sys.exit(2)

    service = _get_service()
    options = RepairOptions(
        ai_mode=ai_mode,
        anchor_policy=anchor_policy,
        keep_workdir=keep_workdir,
        run_epubcheck=not no_epubcheck,
        output_path=str(output) if output else None,
    )
    report = service.fix(str(input_path), str(output), options)

    if json_output:
        import json

        result = {
            "success": report.success,
            "exit_code": report.exit_code,
            "output_path": str(output) if report.success else None,
            "version": report.epub_version,
            "toc_nodes": len(report.final_toc.all_hrefs()) if report.final_toc else 0,
        }
        console.print_json(json.dumps(result, ensure_ascii=False))
    elif not quiet:
        render_fix(report, console)
    elif not report.success:
        console.print(f"[red]修复失败: {'; '.join(report.messages)}[/red]")

    sys.exit(report.exit_code)


# ── validate ────────────────────────────────────────────────────────


@app.command("validate")
def validate_cmd(
    input_path: Path = typer.Argument(..., exists=True, dir_okay=False),
    json_output: bool = typer.Option(False, "--json", help="JSON 输出"),
    epubcheck: bool = typer.Option(False, "--epubcheck", help="运行 EPUBCheck (如果可用)"),
) -> None:
    """重新打开并验证修复后的 EPUB."""
    backend = EbooklibBackend()
    preflight = backend.preflight_check(str(input_path))

    if json_output:
        console.print_json(preflight.model_dump_json())
    else:
        render_validate(preflight, console)

    epubcheck_passed = True
    if epubcheck:
        from ..adapters.validation.epubcheck import EpubCheckAdapter

        checker = EpubCheckAdapter()
        if checker.is_available:
            console.print("[dim]运行 EPUBCheck...[/dim]")
            passed, stdout, stderr = checker.validate(str(input_path))
            epubcheck_passed = passed
            if passed:
                console.print("[green]✓ EPUBCheck 通过[/green]")
            else:
                console.print("[red]✗ EPUBCheck 报告错误:[/red]")
                if stdout:
                    console.print(stdout)
                if stderr:
                    console.print(stderr)
        else:
            console.print("[yellow]EPUBCheck 不可用, 跳过[/yellow]")
            console.print(
                "[dim]安装提示: pip install epubcheck 或"
                " 下载 epubcheck.jar 并设置 EPUB_TOC_EPUBCHECK_JAR[/dim]"
            )

    if not preflight.is_safe:
        sys.exit(7)  # validation failed
    if not epubcheck_passed:
        sys.exit(9)  # EPUBCheck error
    sys.exit(0)


# ── diff ────────────────────────────────────────────────────────────


@app.command("diff")
def diff_cmd(
    original: Path = typer.Argument(..., exists=True, dir_okay=False),
    repaired: Path = typer.Argument(..., exists=True, dir_okay=False),
    json_output: bool = typer.Option(False, "--json", help="JSON 输出"),
) -> None:
    """比较原始和修复后的 EPUB."""
    from epub_toc_fixer.diff import compute_diff  # type: ignore[import-untyped]

    backend = EbooklibBackend()
    result = compute_diff(backend, str(original), str(repaired))

    if json_output:
        import json

        output = {
            "toc_diff": [
                {
                    "change": d.change,
                    "old_title": d.old_title,
                    "new_title": d.new_title,
                    "old_href": d.old_href,
                    "new_href": d.new_href,
                    "old_level": d.old_level,
                    "new_level": d.new_level,
                }
                for d in result.toc_diff
            ],
            "archive_diff": {
                "modified": result.archive_diff.modified_entries,
                "added": result.archive_diff.added_entries,
                "removed": result.archive_diff.removed_entries,
                "unchanged": result.archive_diff.unchanged_count,
                "hash_mismatches": result.archive_diff.hash_mismatches,
            },
            "old_toc_count": result.old_toc_count,
            "new_toc_count": result.new_toc_count,
        }
        console.print_json(json.dumps(output, ensure_ascii=False, indent=2))
        return

    # TOC diff
    toc_table = Table(title="目录差异")
    toc_table.add_column("变更")
    toc_table.add_column("原标题")
    toc_table.add_column("新标题")
    toc_table.add_column("层级变化")

    for d in result.toc_diff:
        style = {"added": "green", "removed": "red", "changed": "yellow"}.get(d.change, "")
        level_change = ""
        if d.old_level is not None and d.new_level is not None:
            level_change = f"{d.old_level} → {d.new_level}"
        toc_table.add_row(
            f"[{style}]{d.change}[/{style}]",
            d.old_title or "",
            d.new_title or "",
            level_change,
        )

    if result.toc_diff:
        console.print(toc_table)
    else:
        console.print("[green]目录无变化[/green]")

    console.print(f"\n原目录节点: {result.old_toc_count}, 新目录节点: {result.new_toc_count}")

    # Archive diff
    arch = result.archive_diff
    arch_table = Table(title="归档差异")
    arch_table.add_column("类型")
    arch_table.add_column("条目")

    for entry in arch.modified_entries:
        arch_table.add_row("[yellow]修改[/yellow]", entry)
    for entry in arch.added_entries:
        arch_table.add_row("[green]新增[/green]", entry)
    for entry in arch.removed_entries:
        arch_table.add_row("[red]删除[/red]", entry)

    if arch.modified_entries or arch.added_entries or arch.removed_entries:
        console.print(arch_table)

    console.print(f"\n未变更条目: {arch.unchanged_count}")
    console.print(f"修改条目: {len(arch.modified_entries)}")
    console.print(f"新增条目: {len(arch.added_entries)}")
    console.print(f"删除条目: {len(arch.removed_entries)}")


# ── tui ─────────────────────────────────────────────────────────────


@app.command("tui")
def tui(
    input_path: Path | None = typer.Argument(None, exists=False, dir_okay=False),
) -> None:
    """打开交互式终端界面."""
    from ..tui import run_tui

    run_tui(str(input_path) if input_path else None)


# ── serve ───────────────────────────────────────────────────────────


@app.command("serve")
def serve(
    host: str = typer.Option("127.0.0.1", "--host", help="监听地址"),
    port: int = typer.Option(8000, "--port", help="监听端口"),
    reload: bool = typer.Option(False, "--reload", help="开发模式重载"),
    max_upload_mb: int = typer.Option(200, "--max-upload-mb", help="最大上传大小 (MB)"),
) -> None:
    """启动 Web 服务."""
    import uvicorn

    from ..web import create_app

    app = create_app()
    uvicorn.run(app, host=host, port=port, reload=reload)


if __name__ == "__main__":
    app()
