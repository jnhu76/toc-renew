"""CLI Rich 渲染."""

from __future__ import annotations

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.tree import Tree

from ..models.reports import PreflightCheck, RepairReport


def render_inspect(report: RepairReport, console: Console) -> None:
    """渲染 inspect 结果."""
    if report.structure is None:
        console.print("[red]无法读取 EPUB 结构[/red]")
        for msg in report.messages:
            console.print(f"[red]  {msg}[/red]")
        return

    structure = report.structure
    pkg = structure.package

    # 基本信息
    info = Table(title="EPUB 信息", show_header=False)
    info.add_column("Key", style="bold")
    info.add_column("Value")
    info.add_row("版本", structure.version.value)
    if pkg:
        info.add_row("标题", pkg.title or "(未知)")
        info.add_row("作者", pkg.creator or "(未知)")
        info.add_row("语言", pkg.language)
        info.add_row("OPF 路径", pkg.path)
    info.add_row("Manifest 数量", str(len(pkg.manifest_items)) if pkg else "0")
    info.add_row("Spine 数量", str(len(pkg.spine_items)) if pkg else "0")
    info.add_row("Nav 状态", "✓" if structure.has_nav else "✗")
    info.add_row("NCX 状态", "✓" if structure.has_toc_ncx else "✗")
    console.print(info)

    # 候选统计
    console.print()
    cand_table = Table(title="标题候选")
    cand_table.add_column("来源")
    cand_table.add_column("数量", justify="right")
    sources: dict[str, int] = {}
    for c in report.candidates:
        sources[c.source] = sources.get(c.source, 0) + 1
    for source, count in sorted(sources.items()):
        cand_table.add_row(source, str(count))
    console.print(cand_table)

    # 现有目录
    if report.original_toc is not None:
        console.print()
        tree = Tree("现有目录")
        _add_toc_nodes(tree, report.original_toc.nodes)
        console.print(tree)

    # 安全检查结果
    if report.preflight is not None:
        console.print()
        _render_preflight(report.preflight, console)


def render_plan(report: RepairReport, console: Console) -> None:
    """渲染 plan 结果."""
    if report.mechanical_toc is None:
        console.print("[red]无法生成机械目录[/red]")
        for msg in report.messages:
            console.print(f"[red]  {msg}[/red]")
        return

    # 机械目录
    tree = Tree("机械目录")
    _add_toc_nodes(tree, report.mechanical_toc.nodes)
    console.print(tree)

    # 歧义报告
    if report.ambiguity_report is not None:
        console.print()
        amb_table = Table(title="歧义报告")
        amb_table.add_column("级别")
        amb_table.add_column("代码")
        amb_table.add_column("消息")
        for amb in report.ambiguity_report.ambiguities:
            style = {
                "error": "red",
                "warning": "yellow",
                "info": "blue",
            }.get(amb.severity, "")
            amb_table.add_row(
                f"[{style}]{amb.severity}[/{style}]",
                amb.code,
                amb.message,
            )
        console.print(amb_table)

        confidence = report.ambiguity_report.overall_confidence
        color = "green" if confidence == "high" else "yellow" if confidence == "medium" else "red"
        console.print(f"\n总体置信度: [{color}]{confidence}[/{color}]")


def render_fix(report: RepairReport, console: Console) -> None:
    """渲染 fix 结果."""
    if report.success:
        console.print(
            Panel(
                f"[green]修复成功![/green]\n"
                f"输出: {report.output_path}\n"
                f"版本: {report.epub_version}",
                title="修复结果",
            )
        )
    else:
        console.print(
            Panel(
                f"[red]修复失败 (exit code: {report.exit_code})[/red]\n"
                + "\n".join(report.messages),
                title="修复结果",
            )
        )

    if report.final_toc is not None:
        tree = Tree("最终目录")
        _add_toc_nodes(tree, report.final_toc.nodes)
        console.print(tree)


def render_validate(preflight: PreflightCheck, console: Console) -> None:
    """渲染 validate 结果."""
    _render_preflight(preflight, console)


def _render_preflight(preflight: PreflightCheck, console: Console) -> None:
    """渲染安全检查结果."""
    if preflight.is_safe:
        console.print("[green]✓ 安全检查通过[/green]")
    else:
        console.print("[red]✗ 安全检查未通过[/red]")
        for error in preflight.errors:
            console.print(f"  [red]• {error}[/red]")
    for warning in preflight.warnings:
        console.print(f"  [yellow]• {warning}[/yellow]")
    console.print(f"条目数: {preflight.entry_count}")


def _add_toc_nodes(tree: Tree, nodes: list) -> None:  # type: ignore[type-arg]
    """向 Tree 添加目录节点."""
    for node in nodes:
        branch = tree.add(f"{node.title}")
        if node.children:
            _add_toc_nodes(branch, node.children)
