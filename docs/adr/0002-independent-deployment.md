# ADR 0002: 三界面独立部署架构

## 状态

已接受

## 日期

2026-07-26

## 背景

epub-toc-fixer 提供三种用户界面：CLI（Typer）、TUI（Textual）、SPA（React）。
需要确定它们是否可以独立部署，以及如何最小化部署依赖。

## 决策

采用 **懒加载导入 + 可选依赖分组** 策略：

1. **核心层（`repair/`、`models/`、`adapters/`）** 不依赖任何 UI 框架
2. **UI 层** 仅通过 `RepairService` 使用核心层
3. **CLI 入口** 使用懒加载导入 Web 和 TUI 模块
4. **依赖分组** 将 `fastapi`/`uvicorn`、`textual` 设为可选

## 理由

- **ports/adapters 模式** 已经保证核心逻辑独立于 UI
- CLI 的 `serve` 和 `tui` 命令是跨界面入口，使用懒加载避免强制依赖
- SPA 通过 REST API 通信，天然解耦

## 结果

- ✅ 三个界面可独立部署
- ✅ 最小 CLI 安装仅需 core 依赖（~50MB）
- ✅ SPA 可部署到任意静态托管
- ⚠️ `typer`/`rich` 在 core 中，Web 最小部署也会带上（约 15MB 额外体积）

## 部署矩阵

| 安装命令 | CLI | TUI | Web | SPA |
|----------|-----|-----|-----|-----|
| `uv sync` | ✅ | ❌ | ❌ | ❌ |
| `uv sync --group tui` | ✅ | ✅ | ❌ | ❌ |
| `uv sync --group web` | ✅ | ❌ | ✅ | ✅ |
| `uv sync --all-extras` | ✅ | ✅ | ✅ | ✅ |

## 解耦验证

```
web/  ←×→ cli/   （无直接导入）
web/  ←×→ tui/   （无直接导入）
cli/  ⇢→ tui/    （懒加载：tui 命令）
cli/  ⇢→ web/    （懒加载：serve 命令）
```
