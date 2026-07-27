"""Textual TUI 主应用."""

from __future__ import annotations

from pathlib import Path

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.screen import Screen
from textual.widgets import (
    DataTable,
    Footer,
    Header,
    Input,
    Label,
    Static,
    Tree,
)
from textual.widgets.tree import TreeNode

from ..adapters.epub.ebooklib_backend import EbooklibBackend
from ..models.reports import RepairOptions, RepairReport
from ..models.toc import TocNode
from ..repair.service import RepairService


class TocTreeView(Tree[dict]):
    """目录树视图组件."""

    def __init__(self, title: str, editable: bool = False, **kwargs) -> None:
        super().__init__(title, **kwargs)
        self.editable = editable
        self.toc_nodes: list[TocNode] = []

    def load_toc(self, nodes: list[TocNode]) -> None:
        """加载目录节点."""
        self.toc_nodes = nodes
        self.clear()
        self.root.expand()
        for node in nodes:
            self._add_node(self.root, node)

    def _add_node(self, parent: TreeNode[dict], node: TocNode) -> None:
        """递归添加节点."""
        data = {"node": node, "title": node.title}
        child = parent.add(node.title, data=data)
        for sub in node.children:
            self._add_node(child, sub)


class CandidateTable(DataTable):
    """候选标题表格."""

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self.cursor_type = "row"

    def load_candidates(self, candidates: list) -> None:
        """加载候选标题."""
        self.clear(columns=True)
        self.add_columns("标题", "文档", "分数", "来源", "层级")
        for c in candidates[:100]:  # Limit rows
            self.add_row(
                c.normalized_text[:40] if hasattr(c, "normalized_text") else str(c)[:40],
                getattr(c, "document_href", "")[:20],
                f"{getattr(c, 'mechanical_score', 0):.2f}",
                getattr(c, "source", ""),
                str(getattr(c, "heading_level", "-")),
            )


class StatusBar(Static):
    """底部状态栏."""

    def __init__(self, **kwargs) -> None:
        super().__init__("", **kwargs)
        self.update_status("就绪")

    def update_status(self, message: str, style: str = "default") -> None:
        """更新状态消息."""
        styles = {
            "default": "",
            "success": "[green]",
            "error": "[red]",
            "warning": "[yellow]",
        }
        prefix = styles.get(style, "")
        suffix = "[/]" if prefix else ""
        self.update(f"{prefix}{message}{suffix}")


class MainScreen(Screen):
    """主屏幕 - 三栏布局."""

    BINDINGS = [
        Binding("o", "open_file", "打开文件"),
        Binding("m", "mechanical", "机械分析"),
        Binding("e", "edit_node", "编辑节点"),
        Binding("d", "delete_node", "删除节点"),
        Binding("a", "add_node", "添加节点"),
        Binding("bracketleft", "promote", "提升层级"),
        Binding("bracketright", "demote", "降低层级"),
        Binding("s", "search", "搜索"),
        Binding("v", "validate", "验证"),
        Binding("w", "save", "保存"),
        Binding("question", "help", "帮助"),
        Binding("q", "quit", "退出"),
    ]

    def __init__(self, input_path: str | None = None) -> None:
        super().__init__()
        self.input_path = input_path
        self.report: RepairReport | None = None
        self.selected_node: TocNode | None = None
        self.backend = EbooklibBackend()
        self.service = RepairService(self.backend)

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        with Horizontal():
            with Vertical(id="left-panel"):
                yield Label("原始目录", classes="panel-title")
                yield TocTreeView("原始目录", id="original-tree")
            with Vertical(id="center-panel"):
                yield Label("建议目录 (可编辑)", classes="panel-title")
                yield TocTreeView("建议目录", editable=True, id="mechanical-tree")
            with Vertical(id="right-panel"):
                yield Label("候选标题", classes="panel-title")
                yield CandidateTable(id="candidate-table")
        yield StatusBar(id="status-bar")
        yield Footer()

    def on_mount(self) -> None:
        """挂载时初始化."""
        if self.input_path and Path(self.input_path).exists():
            self._load_file(self.input_path)

    def _load_file(self, path: str) -> None:
        """加载文件."""
        status = self.query_one("#status-bar", StatusBar)
        try:
            is_pdf = path.lower().endswith(".pdf")
            if is_pdf:
                from ..adapters.pdf.service import PdfRepairService

                pdf_service = PdfRepairService()
                self.report = pdf_service.inspect(path)
            else:
                self.report = self.service.inspect(path)

            # Update trees
            orig_tree = self.query_one("#original-tree", TocTreeView)
            mech_tree = self.query_one("#mechanical-tree", TocTreeView)
            cand_table = self.query_one("#candidate-table", CandidateTable)

            if self.report.original_toc:
                orig_tree.load_toc(self.report.original_toc.nodes)
            if self.report.mechanical_toc:
                mech_tree.load_toc(self.report.mechanical_toc.nodes)
            if self.report.candidates:
                cand_table.load_candidates(self.report.candidates)

            status.update_status(f"已加载: {Path(path).name}", "success")
        except Exception as e:
            status.update_status(f"加载失败: {e}", "error")

    def action_open_file(self) -> None:
        """打开文件对话框."""
        self.app.push_screen(FileInputScreen(), callback=self._on_file_selected)

    def _on_file_selected(self, path: str | None) -> None:
        if path:
            self._load_file(path)

    def action_mechanical(self) -> None:
        """生成机械目录."""
        if not self.input_path:
            self._notify("请先打开文件", severity="warning")
            return
        status = self.query_one("#status-bar", StatusBar)
        try:
            self.report = self.service.plan(self.input_path, RepairOptions())
            mech_tree = self.query_one("#mechanical-tree", TocTreeView)
            if self.report.mechanical_toc:
                mech_tree.load_toc(self.report.mechanical_toc.nodes)
                count = len(self.report.mechanical_toc.all_hrefs())
                status.update_status(f"生成 {count} 个节点", "success")
            else:
                status.update_status("生成失败", "error")
        except Exception as e:
            status.update_status(f"分析失败: {e}", "error")

    def action_edit_node(self) -> None:
        """编辑选中节点."""
        tree = self.query_one("#mechanical-tree", TocTreeView)
        if tree.cursor_node and tree.cursor_node.data:
            node = tree.cursor_node.data.get("node")
            if node:
                self.selected_node = node
                self.app.push_screen(
                    EditNodeScreen(node.title),
                    callback=lambda new_title: self._on_edit_complete(node, new_title),
                )

    def _on_edit_complete(self, node: TocNode, new_title: str | None) -> None:
        if new_title and new_title.strip():
            node.title = new_title.strip()
            tree = self.query_one("#mechanical-tree", TocTreeView)
            if self.report and self.report.mechanical_toc:
                tree.load_toc(self.report.mechanical_toc.nodes)
            self._notify(f"已修改: {new_title}", severity="information")

    def action_delete_node(self) -> None:
        """删除选中节点."""
        tree = self.query_one("#mechanical-tree", TocTreeView)
        if tree.cursor_node and tree.cursor_node.data:
            node = tree.cursor_node.data.get("node")
            if node and self.report and self.report.mechanical_toc:
                self._remove_node(self.report.mechanical_toc.nodes, node)
                tree.load_toc(self.report.mechanical_toc.nodes)
                self._notify(f"已删除: {node.title}", severity="information")

    def _remove_node(self, nodes: list[TocNode], target: TocNode) -> bool:
        for i, n in enumerate(nodes):
            if n is target:
                nodes.pop(i)
                return True
            if self._remove_node(n.children, target):
                return True
        return False

    def action_add_node(self) -> None:
        """添加新节点."""
        self.app.push_screen(
            EditNodeScreen("", title="添加节点"),
            callback=self._on_add_complete,
        )

    def _on_add_complete(self, title: str | None) -> None:
        if title and title.strip() and self.report and self.report.mechanical_toc:
            new_node = TocNode(title=title.strip(), href=title.strip()[:20])
            self.report.mechanical_toc.nodes.append(new_node)
            tree = self.query_one("#mechanical-tree", TocTreeView)
            tree.load_toc(self.report.mechanical_toc.nodes)
            self._notify(f"已添加: {title}", severity="information")

    def action_promote(self) -> None:
        """提升层级."""
        tree = self.query_one("#mechanical-tree", TocTreeView)
        if tree.cursor_node and tree.cursor_node.data:
            node = tree.cursor_node.data.get("node")
            if node and node.level > 0:
                node.level -= 1
                self._notify(f"已提升: {node.title}", severity="information")

    def action_demote(self) -> None:
        """降低层级."""
        tree = self.query_one("#mechanical-tree", TocTreeView)
        if tree.cursor_node and tree.cursor_node.data:
            node = tree.cursor_node.data.get("node")
            if node and node.level < 6:
                node.level += 1
                self._notify(f"已降低: {node.title}", severity="information")

    def action_search(self) -> None:
        """搜索候选."""
        self.app.push_screen(SearchScreen(), callback=self._on_search)

    def _on_search(self, query: str | None) -> None:
        if query and self.report and self.report.candidates:
            filtered = [
                c for c in self.report.candidates if query.lower() in c.normalized_text.lower()
            ]
            table = self.query_one("#candidate-table", CandidateTable)
            table.load_candidates(filtered)
            self._notify(f"找到 {len(filtered)} 个匹配", severity="information")

    def action_validate(self) -> None:
        """验证文件."""
        if not self.input_path:
            self._notify("请先打开文件", severity="warning")
            return
        status = self.query_one("#status-bar", StatusBar)
        try:
            preflight = self.backend.preflight_check(self.input_path)
            if preflight.is_safe:
                status.update_status("✓ 安全检查通过", "success")
            else:
                status.update_status(f"安全检查失败: {'; '.join(preflight.errors)}", "error")
        except Exception as e:
            status.update_status(f"验证失败: {e}", "error")

    def action_save(self) -> None:
        """保存修复结果."""
        if not self.input_path or not self.report:
            self._notify("没有可保存的内容", severity="warning")
            return
        self.app.push_screen(
            SaveScreen(self.input_path),
            callback=self._on_save,
        )

    def _on_save(self, output_path: str | None) -> None:
        if output_path:
            status = self.query_one("#status-bar", StatusBar)
            try:
                result = self.service.fix(self.input_path, output_path, RepairOptions())
                if result.success:
                    status.update_status(f"已保存: {output_path}", "success")
                else:
                    status.update_status(f"保存失败: {'; '.join(result.messages)}", "error")
            except Exception as e:
                status.update_status(f"保存失败: {e}", "error")

    def action_help(self) -> None:
        """显示帮助."""
        self.app.push_screen(HelpScreen())

    def _notify(self, message: str, severity: str = "information") -> None:
        """显示通知."""
        status = self.query_one("#status-bar", StatusBar)
        style_map = {"information": "default", "warning": "warning", "error": "error"}
        status.update_status(message, style_map.get(severity, "default"))


class FileInputScreen(Screen):
    """文件输入屏幕."""

    BINDINGS = [Binding("escape", "dismiss", "取消")]

    def compose(self) -> ComposeResult:
        with Vertical(id="dialog"):
            yield Label("输入文件路径:")
            yield Input(placeholder="/path/to/file.epub", id="path-input")
            yield Label("[Enter] 确认  [Esc] 取消", classes="hint")

    def on_input_submitted(self, event: Input.Submitted) -> None:
        path = event.value.strip()
        if path and Path(path).exists():
            self.dismiss(path)
        else:
            self.dismiss(None)


class EditNodeScreen(Screen):
    """编辑节点屏幕."""

    BINDINGS = [Binding("escape", "dismiss", "取消")]

    def __init__(self, current_title: str, title: str = "编辑节点") -> None:
        super().__init__()
        self.current_title = current_title
        self.screen_title = title

    def compose(self) -> ComposeResult:
        with Vertical(id="dialog"):
            yield Label(f"{self.screen_title}:")
            yield Input(value=self.current_title, id="title-input")
            yield Label("[Enter] 确认  [Esc] 取消", classes="hint")

    def on_input_submitted(self, event: Input.Submitted) -> None:
        self.dismiss(event.value)


class SearchScreen(Screen):
    """搜索屏幕."""

    BINDINGS = [Binding("escape", "dismiss", "取消")]

    def compose(self) -> ComposeResult:
        with Vertical(id="dialog"):
            yield Label("搜索关键词:")
            yield Input(placeholder="输入关键词...", id="search-input")
            yield Label("[Enter] 搜索  [Esc] 取消", classes="hint")

    def on_input_submitted(self, event: Input.Submitted) -> None:
        self.dismiss(event.value)


class SaveScreen(Screen):
    """保存屏幕."""

    BINDINGS = [Binding("escape", "dismiss", "取消")]

    def __init__(self, input_path: str) -> None:
        super().__init__()
        self.default_path = str(Path(input_path).with_suffix(".toc-fixed.epub"))

    def compose(self) -> ComposeResult:
        with Vertical(id="dialog"):
            yield Label("输出路径:")
            yield Input(value=self.default_path, id="save-input")
            yield Label("[Enter] 保存  [Esc] 取消", classes="hint")

    def on_input_submitted(self, event: Input.Submitted) -> None:
        self.dismiss(event.value.strip() or None)


class HelpScreen(Screen):
    """帮助屏幕."""

    BINDINGS = [Binding("escape", "dismiss", "关闭"), Binding("q", "dismiss", "关闭")]

    HELP_TEXT = """
[bold]EPUB/PDF 目录修复工具 - 快捷键[/bold]

  [bold cyan]o[/]       打开文件
  [bold cyan]m[/]       机械分析 (生成建议目录)
  [bold cyan]e[/]       编辑选中节点
  [bold cyan]d[/]       删除选中节点
  [bold cyan]a[/]       添加新节点
  [bold cyan][[/]       提升层级
  [bold cyan]][/]       降低层级
  [bold cyan]s[/]       搜索候选标题
  [bold cyan]v[/]       验证文件
  [bold cyan]w[/]       保存修复结果
  [bold cyan]?[/]       显示此帮助
  [bold cyan]q[/]       退出

[dim]按 Esc 或 q 关闭此帮助[/dim]
"""

    def compose(self) -> ComposeResult:
        with Vertical(id="dialog"):
            yield Static(self.HELP_TEXT)


class TocFixerApp(App):
    """EPUB/PDF 目录修复 TUI 应用."""

    TITLE = "EPUB/PDF 目录修复"
    CSS = """
    #left-panel, #center-panel, #right-panel {
        width: 1fr;
        border: solid $primary;
        margin: 0 1;
    }

    .panel-title {
        text-align: center;
        background: $primary;
        color: $text;
        padding: 0 1;
    }

    #status-bar {
        dock: bottom;
        height: 1;
        background: $surface;
        padding: 0 1;
    }

    #dialog {
        width: 60;
        height: auto;
        max-height: 80%;
        margin: auto;
        border: thick $primary;
        background: $surface;
        padding: 1 2;
    }

    .hint {
        text-align: center;
        color: $text-muted;
        margin-top: 1;
    }

    TocTreeView {
        height: 1fr;
    }

    CandidateTable {
        height: 1fr;
    }
    """

    def __init__(self, input_path: str | None = None) -> None:
        super().__init__()
        self.input_path = input_path

    def on_mount(self) -> None:
        """挂载主屏幕."""
        self.push_screen(MainScreen(input_path=self.input_path))
