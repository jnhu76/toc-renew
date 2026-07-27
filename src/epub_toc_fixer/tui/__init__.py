"""TUI 应用 - 基于 Textual 的交互式目录编辑器.

功能:
- 打开 EPUB/PDF 文件
- 三栏布局: 原始目录 | 建议目录 (可编辑) | 候选标题
- 快捷键操作: 编辑/删除/提升/降低/搜索/验证/保存
- 支持 EPUB 和 PDF
"""

from __future__ import annotations

from .app import TocFixerApp


def run_tui(input_path: str | None = None) -> None:
    """运行 Textual TUI 应用."""
    app = TocFixerApp(input_path=input_path)
    app.run()
