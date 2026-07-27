# epub-toc-fixer

<div align="center">

📚 **EPUB/PDF 目录检查、修复、AI 优化工具**
**EPUB/PDF Table of Contents Inspection, Repair & AI Optimization Tool**

[![Tests](https://img.shields.io/badge/tests%20passing-336%2F336-brightgreen)]()
[![Coverage](https://img.shields.io/badge/coverage-76.7%25-brightgreen)]()
[![Ruff](https://img.shields.io/badge/ruff-clean-brightgreen)]()
[![Python](https://img.shields.io/badge/python-%3E%3D3.12-blue)]()
[![License](https://img.shields.io/badge/license-MIT-blue)]()

[English](#english) · [中文](#中文)

</div>

---

> **Status: Alpha** — Core repair loop tested with 336 passing tests. Real-world EPUB compatibility still being validated. See [CHANGELOG.md](./CHANGELOG.md) and [docs/OPERATING-WORKFLOW.md](./docs/OPERATING-WORKFLOW.md) for details.

---

<div id="english">

## Overview

epub-toc-fixer inspects, repairs, and optimizes the table of contents in EPUB and PDF e-books using deterministic rules and optional AI assistance. It provides four interfaces sharing the same core engine:

| Interface | Technology | Use Case |
|-----------|------------|----------|
| **CLI** | Python + Typer | Batch processing, scripting |
| **TUI** | Python + Textual | Interactive terminal usage |
| **Web** | FastAPI + React | Browser-based access |
| **Desktop** | Tauri v2 + Python sidecar | Cross-platform desktop app |

### Key Features

- **Inspect**: View EPUB version, spine, existing TOC, and heading candidates
- **Plan**: Analyze TOC issues deterministically without modifying files
- **Fix**: Repair TOC using deterministic rules
- **AI Optimization**: Optional LLM-powered TOC improvement (OpenAI, Ollama, or any OpenAI-compatible API)
- **Validate**: Verify repaired EPUB structure (strict mode rejects broken links)
- **Diff**: Compare original and repaired files
- **Secure**: ZIP preflight checks, XML external entity protection, read-only source files
- **Post-write validation**: Re-opens output, re-extracts TOC, rejects corrupted files
- **ZIP fidelity**: Unmodified entries preserve original compression method

### Current Status (v0.1.0-alpha)

**Verified capabilities:**
- EPUB 2/3 inspection, planning, and repair
- Missing nav/NCX creation with OPF manifest/spine updates
- Rich-text heading extraction (spans, em, nested elements)
- Stable anchor generation for headings lacking IDs
- href relativization relative to nav/NCX location
- Post-write structural validation
- Idempotent repair (second fix produces stable results)
- 336 passing tests, 76.67% coverage

**Known limitations:**
- ZIP `date_time`, `external_attr`, `extra` not preserved
- Non-flat EPUBs with `../` in manifest hrefs may not resolve correctly
- EPUBCheck requires Java (optional)
- See [CHANGELOG.md](./CHANGELOG.md) for full details

---

## Quick Start

### Prerequisites

- Python >= 3.12
- [uv](https://docs.astral.sh/uv/) package manager
- (For Tauri desktop) Rust toolchain + Tauri system dependencies

### Installation

```bash
git clone https://github.com/example/epub-toc-fixer
cd epub-toc-fixer

# Install with all features
uv sync --all-extras

# Minimal CLI only
uv sync
```

---

## Usage

### CLI (Command Line Interface)

The CLI is the primary interface, available with the core installation.

```bash
# Inspect an EPUB file
uv run epub-toc inspect book.epub

# Analyze TOC issues
uv run epub-toc plan book.epub

# Fix TOC deterministically
uv run epub-toc fix book.epub -o book.fixed.epub

# Fix with AI optimization
uv run epub-toc fix book.epub -o book.fixed.epub --ai auto

# Validate repaired file
uv run epub-toc validate book.fixed.epub

# Compare original vs repaired
uv run epub-toc diff book.epub book.fixed.epub

# Interactive TUI
uv run epub-toc tui book.epub

# Start web server
uv run epub-toc serve
```

**Exit Codes**: 0=success, 1=general error, 2=bad arguments, 3=invalid EPUB, 4=security rejection, 5=TOC generation failed, 6=write failure, 7=validation failed, 8=AI failure (no fallback), 9=EPUBCheck error

### TUI (Terminal User Interface)

Interactive terminal interface using Textual.

```bash
# Install TUI dependency
uv run epub-toc tui book.epub
```

Keyboard shortcuts:
- `↑/↓` — Navigate entries
- `Enter` — Select/expand
- `q` — Quit
- `s` — Save/export

### Web Interface

Browser-based interface with FastAPI backend and React frontend.

```bash
# Install web dependencies
uv sync --group web

# Start the server
uv run epub-toc serve --host 127.0.0.1 --port 8000
```

Then open http://127.0.0.1:8000

**API Endpoints**:

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/health` | GET | Health check |
| `/api/config` | GET | Runtime configuration |
| `/api/config` | POST | Save configuration |
| `/api/upload` | POST | Upload file and inspect |
| `/api/repair` | POST | Repair TOC |
| `/api/validate/{token}` | GET | Validate repaired file |
| `/api/download/{token}` | GET | Download repaired file |
| `/api/toc/edit` | POST | Edit TOC manually |

### Desktop App (Tauri)

Cross-platform desktop application using Tauri v2 with a Python sidecar.

**Prerequisites (Linux)**:
```bash
sudo apt install -y libgtk-3-dev libwebkit2gtk-4.1-dev \
    libayatana-appindicator3-dev librsvg2-dev pkg-config
```

**Build the sidecar**:
```bash
./scripts/build-sidecar.sh --install
```

**Development mode**:
```bash
cd src-tauri
cargo tauri dev
```

**Production build**:
```bash
cd src-tauri
cargo tauri build
```

Output formats:
| Platform | Output |
|----------|--------|
| Linux | `.AppImage`, `.deb` |
| macOS | `.dmg` |
| Windows | `.msi` |

---

## Configuration

Configuration uses the following priority (highest to lowest):
1. Environment variables (`EPUB_TOC_*`)
2. User config file (`~/.config/epub-toc-fixer/config.toml` on Linux)
3. Project `.env` file
4. Default values

### AI Configuration

Configure AI providers through the desktop app's Settings panel, or via environment variables:

```bash
# Disable AI (default)
EPUB_TOC_AI_PROVIDER=off

# OpenAI
EPUB_TOC_AI_PROVIDER=openai
EPUB_TOC_AI_MODEL=gpt-4o-mini
EPUB_TOC_AI_API_KEY=sk-...

# OpenAI-compatible (Tongyi/Qwen, DeepSeek, Kimi, etc.)
EPUB_TOC_AI_PROVIDER=openai-compatible
EPUB_TOC_AI_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
EPUB_TOC_AI_MODEL=qwen-plus
EPUB_TOC_AI_API_KEY=sk-...

# Ollama (local)
EPUB_TOC_AI_PROVIDER=ollama
EPUB_TOC_AI_BASE_URL=http://localhost:11434/v1
EPUB_TOC_AI_MODEL=llama3
```

### Common Settings

| Variable | Default | Description |
|----------|---------|-------------|
| `EPUB_TOC_MAX_UPLOAD_MB` | 200 | Maximum upload size (MB) |
| `EPUB_TOC_PROCESS_TIMEOUT_SECONDS` | 180 | Processing timeout |
| `EPUB_TOC_AI_TIMEOUT_SECONDS` | 60 | AI request timeout |
| `EPUB_TOC_AI_TEMPERATURE` | 0.0 | AI sampling temperature |
| `EPUB_TOC_WEB_HOST` | 127.0.0.1 | Web server host |
| `EPUB_TOC_WEB_PORT` | 8000 | Web server port |
| `EPUB_TOC_WEB_CORS_ORIGINS` | http://localhost:5173,... | Allowed CORS origins |

### EPUBCheck

EPUBCheck is **optional**. The built-in pure-Python validator covers most structural checks. For EPUBCheck support:

1. Install Java Runtime Environment (JRE 11+)
2. Install epubcheck CLI or download the jar
3. Set `EPUB_TOC_EPUBCHECK_PATH` or `EPUB_TOC_EPUBCHECK_JAR`

---

## Development

```bash
# Install all development dependencies
uv sync --all-extras

# Run tests
uv run pytest

# Test coverage
uv run pytest --cov=src

# Linting
uv run ruff check .
uv run ruff format --check .
uv run mypy src

# Frontend development
cd frontend && npm install && npm run dev
```

See [docs/OPERATING-WORKFLOW.md](./docs/OPERATING-WORKFLOW.md) for the full operating and iteration workflow.
See [CHANGELOG.md](./CHANGELOG.md) for version history.

### Project Structure

```
epub-toc-fixer/
├── src/epub_toc_fixer/       # Python package
│   ├── cli/                  # CLI interface (Typer)
│   ├── tui/                  # TUI interface (Textual)
│   ├── web/                  # Web backend (FastAPI)
│   │   └── static/           # Built frontend (production)
│   ├── repair/               # Core repair engine
│   ├── models/               # Domain models
│   ├── inference/            # AI inference logic
│   ├── adapters/             # External tool adapters
│   ├── validation/           # Validation logic
│   └── config.py             # Configuration
├── frontend/                 # React SPA
│   └── src/
├── src-tauri/                # Tauri desktop app (Rust)
│   ├── src/main.rs
│   ├── binaries/             # Python sidecar binary
│   └── tauri.conf.json
├── scripts/
│   └── build-sidecar.sh      # Sidecar build script
├── tests/                    # Test suite
├── docs/                     # Documentation
└── pyproject.toml
```

### Architecture

```
┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐
│   CLI        │  │   TUI        │  │   Web        │  │   Desktop    │
│   (Typer)    │  │   (Textual)  │  │   (FastAPI)  │  │   (Tauri)    │
└──────┬───────┘  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘
       │                 │                  │                  │
       │  Direct call    │  Direct call     │  HTTP API        │  Sidecar
       ▼                 ▼                  ▼                  ▼
┌─────────────────────────────────────────────────────────────────────┐
│                      RepairService (Core Engine)                     │
└──────────────────────────────┬──────────────────────────────────────┘
                               │
              ┌────────────────┼────────────────┐
              ▼                ▼                ▼
        ┌──────────┐   ┌────────────┐   ┌───────────┐
        │ EPUB     │   │ AI         │   │ Validator │
        │ Backend  │   │ Reconciler │   │           │
        └──────────┘   └────────────┘   └───────────┘
```

---

## Independent Deployment

Each interface can be deployed independently:

| Mode | Install Command | Available Interfaces |
|------|----------------|---------------------|
| CLI only | `uv sync` | CLI |
| CLI + TUI | `uv sync --group tui` | CLI, TUI |
| CLI + Web | `uv sync --group web` | CLI, Web, SPA |
| Full | `uv sync --all-extras` | All |

See [Deployment Guide](docs/deployment.md) for Docker and CI/CD examples.

---

## Security

- ZIP preflight: path traversal, symlinks, encrypted entries, compression ratio
- XML security: no external entities, no network access, no DTD loading
- Source EPUB is read-only; output writes to new file
- AI receives structured candidates only, never full EPUB content
- Web server binds to `127.0.0.1` by default

---

## License

MIT

</div>

---

<div id="中文">

## 概述

epub-toc-fixer 是一款 EPUB/PDF 电子书目录检查、修复与 AI 优化工具。采用确定性规则与可选的 LLM 辅助，提供四种界面共享同一核心引擎：

| 界面 | 技术栈 | 适用场景 |
|------|--------|----------|
| **CLI** | Python + Typer | 批量处理、脚本集成 |
| **TUI** | Python + Textual | 终端交互使用 |
| **Web** | FastAPI + React | 浏览器访问 |
| **桌面** | Tauri v2 + Python 后端 | 跨平台桌面应用 |

### 核心功能

- **inspect**: 查看 EPUB 版本、spine、现有目录和标题候选
- **plan**: 确定性分析目录问题，不修改文件
- **fix**: 采用确定性规则修复目录
- **AI 优化**: 可选 LLM 智能优化目录（支持 OpenAI、Ollama 及任意 OpenAI 兼容 API）
- **validate**: 验证修复后的 EPUB 结构（严格模式拒绝损坏链接）
- **diff**: 比较原始与修复后的文件
- **安全**: ZIP 预检、XML 外部实体防护、源文件只读
- **Post-write validation**: 重新打开输出、重新提取目录、拒绝损坏文件
- **ZIP 保真**: 未修改条目保留原始压缩方式

### 当前状态 (v0.1.0-alpha)

**已验证能力：**
- EPUB 2/3 检查、计划、修复
- 缺失 nav/NCX 时创建目录并更新 OPF manifest/spine
- 富文本标题提取（span、em、嵌套元素）
- 为缺少 ID 的标题生成稳定 anchor
- href 相对于 nav/NCX 位置计算
- 写入后结构验证
- 幂等修复（第二次修复结果稳定）
- 336 个测试通过，76.67% 覆盖率

**已知限制：**
- ZIP `date_time`、`external_attr`、`extra` 不保留
- 非平面 EPUB 中使用 `../` 的 manifest href 可能无法正确解析
- EPUBCheck 需要 Java（可选）
- 详见 [CHANGELOG.md](./CHANGELOG.md)

---

## 快速开始

### 环境要求

- Python >= 3.12
- [uv](https://docs.astral.sh/uv/) 包管理器
- (桌面版需要) Rust 工具链 + Tauri 系统依赖

### 安装

```bash
git clone https://github.com/example/epub-toc-fixer
cd epub-toc-fixer

# 安装全部功能
uv sync --all-extras

# 仅 CLI（最小安装）
uv sync
```

---

## 使用方法

### CLI（命令行界面）

CLI 是主要界面，核心安装即可使用。

```bash
# 查看 EPUB 信息
uv run epub-toc inspect book.epub

# 分析目录问题
uv run epub-toc plan book.epub

# 确定性修复目录
uv run epub-toc fix book.epub -o book.fixed.epub

# 使用 AI 优化
uv run epub-toc fix book.epub -o book.fixed.epub --ai auto

# 验证修复结果
uv run epub-toc validate book.fixed.epub

# 比较差异
uv run epub-toc diff book.epub book.fixed.epub

# 交互式 TUI
uv run epub-toc tui book.epub

# 启动 Web 服务
uv run epub-toc serve
```

**退出码**: 0=成功, 1=一般错误, 2=参数错误, 3=EPUB无效, 4=安全检查拒绝, 5=目录生成失败, 6=写入失败, 7=验证失败, 8=AI失败且无回退, 9=EPUBCheck错误

### TUI（终端界面）

基于 Textual 的交互式终端界面。

```bash
# 安装 TUI 依赖
uv sync --group tui

# 运行
uv run epub-toc tui book.epub
```

快捷键:
- `↑/↓` — 导航条目
- `Enter` — 选择/展开
- `q` — 退出
- `s` — 保存/导出

### Web 界面

基于 FastAPI + React 的浏览器界面。

```bash
# 安装 Web 依赖
uv sync --group web

# 启动服务
uv run epub-toc serve --host 127.0.0.1 --port 8000
```

然后访问 http://127.0.0.1:8000

**API 端点**:

| 端点 | 方法 | 说明 |
|------|------|------|
| `/api/health` | GET | 健康检查 |
| `/api/config` | GET | 获取运行期配置 |
| `/api/config` | POST | 保存配置 |
| `/api/upload` | POST | 上传文件并检查 |
| `/api/repair` | POST | 修复目录 |
| `/api/validate/{token}` | GET | 验证修复结果 |
| `/api/download/{token}` | GET | 下载修复后的文件 |
| `/api/toc/edit` | POST | 手动编辑目录 |

### 桌面应用 (Tauri)

基于 Tauri v2 + Python 后端的跨平台桌面应用。

**Linux 依赖**:
```bash
sudo apt install -y libgtk-3-dev libwebkit2gtk-4.1-dev \
    libayatana-appindicator3-dev librsvg2-dev pkg-config
```

**构建后端**:
```bash
./scripts/build-sidecar.sh --install
```

**开发模式**:
```bash
cd src-tauri
cargo tauri dev
```

**生产构建**:
```bash
cd src-tauri
cargo tauri build
```

输出格式:
| 平台 | 输出 |
|------|------|
| Linux | `.AppImage`, `.deb` |
| macOS | `.dmg` |
| Windows | `.msi` |

---

## 配置说明

配置优先级（由高到低）：
1. 环境变量（`EPUB_TOC_*`）
2. 用户配置文件（Linux: `~/.config/epub-toc-fixer/config.toml`）
3. 项目 `.env` 文件
4. 默认值

### AI 配置

通过桌面应用的设置面板配置，或使用环境变量：

```bash
# 关闭 AI（默认）
EPUB_TOC_AI_PROVIDER=off

# OpenAI
EPUB_TOC_AI_PROVIDER=openai
EPUB_TOC_AI_MODEL=gpt-4o-mini
EPUB_TOC_AI_API_KEY=sk-...

# OpenAI 兼容 API（通义千问、DeepSeek、Kimi 等）
EPUB_TOC_AI_PROVIDER=openai-compatible
EPUB_TOC_AI_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
EPUB_TOC_AI_MODEL=qwen-plus
EPUB_TOC_AI_API_KEY=sk-...

# Ollama（本地部署）
EPUB_TOC_AI_PROVIDER=ollama
EPUB_TOC_AI_BASE_URL=http://localhost:11434/v1
EPUB_TOC_AI_MODEL=llama3
```

### 常用配置项

| 变量 | 默认值 | 说明 |
|------|--------|------|
| `EPUB_TOC_MAX_UPLOAD_MB` | 200 | 最大上传大小 (MB) |
| `EPUB_TOC_PROCESS_TIMEOUT_SECONDS` | 180 | 处理超时时间 |
| `EPUB_TOC_AI_TIMEOUT_SECONDS` | 60 | AI 请求超时 |
| `EPUB_TOC_AI_TEMPERATURE` | 0.0 | AI 采样温度 |
| `EPUB_TOC_WEB_HOST` | 127.0.0.1 | Web 服务地址 |
| `EPUB_TOC_WEB_PORT` | 8000 | Web 服务端口 |
| `EPUB_TOC_WEB_CORS_ORIGINS` | http://localhost:5173,... | 允许的 CORS 来源 |

### EPUBCheck

EPUBCheck 是**可选的**。内置纯 Python 验证器已覆盖大部分结构检查。如需 EPUBCheck：

1. 安装 Java 运行环境 (JRE 11+)
2. 安装 epubcheck CLI 或下载 jar
3. 设置 `EPUB_TOC_EPUBCHECK_PATH` 或 `EPUB_TOC_EPUBCHECK_JAR`

---

## 开发指南

```bash
# 安装所有开发依赖
uv sync --all-extras

# 运行测试
uv run pytest

# 测试覆盖率
uv run pytest --cov=src

# 静态检查
uv run ruff check .
uv run ruff format --check .
uv run mypy src

# 前端开发
cd frontend && npm install && npm run dev
```

### 项目结构

```
epub-toc-fixer/
├── src/epub_toc_fixer/       # Python 包
│   ├── cli/                  # CLI 界面 (Typer)
│   ├── tui/                  # TUI 界面 (Textual)
│   ├── web/                  # Web 后端 (FastAPI)
│   │   └── static/           # 构建后的前端 (生产用)
│   ├── repair/               # 核心修复引擎
│   ├── models/               # 领域模型
│   ├── inference/            # AI 推理逻辑
│   ├── adapters/             # 外部工具适配器
│   ├── validation/           # 验证逻辑
│   └── config.py             # 配置管理
├── frontend/                 # React SPA
│   └── src/
├── src-tauri/                # Tauri 桌面应用 (Rust)
│   ├── src/main.rs
│   ├── binaries/             # Python 后端二进制
│   └── tauri.conf.json
├── scripts/
│   └── build-sidecar.sh      # 后端构建脚本
├── tests/                    # 测试套件
├── docs/                     # 文档
└── pyproject.toml
```

### 架构概览

```
┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐
│   CLI        │  │   TUI        │  │   Web        │  │   桌面       │
│   (Typer)    │  │   (Textual)  │  │   (FastAPI)  │  │   (Tauri)    │
└──────┬───────┘  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘
       │                 │                  │                  │
       │  直接调用       │  直接调用        │  HTTP API        │  子进程
       ▼                 ▼                  ▼                  ▼
┌─────────────────────────────────────────────────────────────────────┐
│                      RepairService (核心引擎)                        │
└──────────────────────────────┬──────────────────────────────────────┘
                               │
              ┌────────────────┼────────────────┐
              ▼                ▼                ▼
        ┌──────────┐   ┌────────────┐   ┌───────────┐
        │ EPUB     │   │ AI         │   │ 验证器    │
        │ 后端     │   │ 协调器     │   │           │
        └──────────┘   └────────────┘   └───────────┘
```

---

## 独立部署

每种界面可独立部署：

| 模式 | 安装命令 | 可用界面 |
|------|----------|----------|
| 仅 CLI | `uv sync` | CLI |
| CLI + TUI | `uv sync --group tui` | CLI, TUI |
| CLI + Web | `uv sync --group web` | CLI, Web, SPA |
| 全功能 | `uv sync --all-extras` | 全部 |

详见 [部署指南](docs/deployment.md) 获取 Docker 和 CI/CD 示例。

---

## 安全

- ZIP 预检：路径穿越、符号链接、加密条目、压缩比检查
- XML 安全：关闭外部实体、网络访问、DTD 加载
- 原始 EPUB 只读，输出写新文件
- AI 只接收结构化候选，不接收完整 EPUB 内容
- Web 默认只监听 127.0.0.1

---

## 许可证

MIT

</div>
