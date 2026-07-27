# 独立部署指南

本文档说明如何独立部署 epub-toc-fixer 的三个界面：**SPA（前端）**、**CLI（命令行）**、**TUI（终端界面）**。

## 架构概述

三个界面共享同一套核心业务逻辑（`RepairService`），但彼此解耦，可以独立部署和运行。

```
┌──────────────┐  ┌──────────────┐  ┌──────────────┐
│   SPA        │  │   CLI        │  │   TUI        │
│   (React)    │  │   (Typer)    │  │   (Textual)  │
└──────┬───────┘  └──────┬───────┘  └──────┬───────┘
       │                 │                  │
       │  HTTP API       │ 直接调用          │ 直接调用
       ▼                 ▼                  ▼
┌─────────────────────────────────────────────────────┐
│                 RepairService                        │
│  (核心业务逻辑，独立于 UI)                             │
└──────────────────────┬──────────────────────────────┘
                       │
       ┌───────────────┼───────────────┐
       │               │               │
  ┌────▼────┐    ┌─────▼─────┐   ┌────▼────┐
  │ EPUB    │    │ AI        │   │ 验证器   │
  │ Backend │    │ Reconciler│   │         │
  └─────────┘    └───────────┘   └─────────┘
```

## 依赖分组

| 分组 | 依赖 | 用途 |
|------|------|------|
| **core**（始终安装） | pydantic, ebooklib, lxml, typer, rich, pypdf | 核心 + CLI 框架 |
| `web` | fastapi, uvicorn, python-multipart | Web 后端 |
| `tui` | textual | 终端界面 |
| `ai` | httpx | AI 优化 |

> **注意**：`typer` 和 `rich` 在 core 依赖中，意味着 Web 最小部署也会带上 CLI 框架。这不影响功能，但增加了约 15MB 体积。如需极致精简，可将它们移到 `cli` 可选分组。

---

## 1. SPA（React 前端）独立部署

### 架构特性

- 前端通过 REST API 与后端通信，API 地址可配置
- `frontend/src/api/client.ts` 支持三种 API URL 策略：
  1. `localStorage`（用户在设置面板手动配置）
  2. `import.meta.env.VITE_API_BASE_URL`（构建时注入）
  3. 默认 `/api`（同源部署）

### 构建独立 SPA

```bash
cd frontend

# 方式 1: 构建后自行部署静态文件（指定后端 API 地址）
VITE_API_BASE_URL=https://api.example.com npm run build

# 构建产物在 src/epub_toc_fixer/web/static/（同源模式）
# 或复制 dist/ 目录到任意 CDN/Nginx

# 方式 2: 开发模式连接远程后端
npm run dev  # 在设置面板配置 API 地址
```

### 部署方式

| 方式 | 说明 |
|------|------|
| **同源** | 后端 `create_app()` 自动 serve `static/` 目录，访问 `/` 即可 |
| **独立 CDN** | 构建时设置 `VITE_API_BASE_URL`，部署 `dist/` 到任何静态托管 |
| **Docker** | 见下方 Docker 部署示例 |

### Docker 独立部署（前端 + 后端分离）

```dockerfile
# 前端镜像
FROM node:20-alpine AS frontend
WORKDIR /app/frontend
COPY frontend/ .
RUN npm ci && VITE_API_BASE_URL=/api npm run build

# 后端镜像
FROM python:3.12-slim AS backend
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN pip install uv && uv sync --group web --no-dev
COPY src/ ./src/
# 将前端构建产物复制到静态目录
COPY --from=frontend /app/frontend/dist ./src/epub_toc_fixer/web/static

EXPOSE 8000
CMD ["uv", "run", "uvicorn", "epub_toc_fixer.web:create_app", "--host", "0.0.0.0", "--port", "8000"]
```

---

## 2. CLI（命令行）独立部署

### 核心命令（仅 core 依赖）

```bash
# 仅安装核心依赖
uv sync

# 所有核心命令可用
epub-toc inspect book.epub
epub-toc plan book.epub
epub-toc fix book.epub -o fixed.epub
epub-toc validate fixed.epub
epub-toc diff book.epub fixed.epub
```

### 跨界面命令（懒加载）

CLI 的 `serve` 和 `tui` 命令使用懒加载，不安装对应依赖也能运行核心命令：

```bash
# 启动 Web 服务（需要 web 分组）
epub-toc serve                    # 缺少 fastapi 时报错：No module named 'fastapi'

# 启动 TUI（需要 tui 分组）
epub-toc tui book.epub            # 缺少 textual 时报错：No module named 'textual'
```

### 安装方式

```bash
# 仅 CLI（无 web/tui）
uv sync

# CLI + TUI
uv sync --group tui

# CLI + Web
uv sync --group web

# 全功能
uv sync --all-extras
```

### Docker 最小 CLI 镜像

```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN pip install uv && uv sync --no-dev
COPY src/ ./src/
ENTRYPOINT ["uv", "run", "epub-toc"]
```

使用：
```bash
docker run --rm -v $(pwd):/data epub-toc fix /data/book.epub -o /data/fixed.epub
```

---

## 3. TUI（终端界面）独立部署

### 特性

- TUI 完全不依赖 Web 或 CLI 代码
- 仅需要 `textual` 依赖
- 复用 `RepairService`，行为与 CLI/Web 一致

### 运行方式

```bash
# 安装 TUI 依赖
uv sync --group tui

# 运行
epub-toc tui book.epub

# 或直接调用模块
uv run python -m epub_toc_fixer.tui.app book.epub
```

### 独立打包

```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN pip install uv && uv sync --group tui --no-dev
COPY src/ ./src/
RUN pip install "uvicorn[standard]>=0.27"  # web 入口需要
ENTRYPOINT ["uv", "run", "epub-toc", "tui"]
```

---

## 4. Web 后端（FastAPI）独立部署

### 特性

- Web 模块不导入 CLI 或 TUI 代码
- SPA 静态文件是可选的 — 没有 `static/` 目录时，API 正常工作
- CORS 可通过 `EPUB_TOC_WEB_CORS_ORIGINS` 配置

### 最小 Web 部署

```bash
# 仅安装 web 依赖（不装 textual）
uv sync --group web

# 启动
epub-toc serve --host 0.0.0.0 --port 8000
```

### API 端点

| 端点 | 方法 | 说明 |
|------|------|------|
| `/api/health` | GET | 健康检查 |
| `/api/config` | GET | 运行期配置（无敏感信息） |
| `/api/upload` | POST | 上传文件并检查 |
| `/api/repair` | POST | 修复目录 |
| `/api/download/{token}` | GET | 下载修复后的文件 |
| `/api/validate/{token}` | GET | 验证修复结果 |
| `/api/toc/edit` | POST | 手动编辑目录 |

### 部署检查清单

- [ ] 设置 `EPUB_TOC_WEB_CORS_ORIGINS` 为前端域名
- [ ] 设置 `EPUB_TOC_MAX_UPLOAD_MB` 限制上传大小
- [ ] 配置反向代理（Nginx/CORS）
- [ ] 启用 HTTPS（生产环境）
- [ ] 设置 `EPUB_TOC_AI_API_KEY`（如需 AI）

---

## 5. 配置管理

### 配置优先级

配置按以下优先级加载（高优先级覆盖低优先级）：

1. **环境变量**（`EPUB_TOC_*`）— 最高优先级
2. **用户配置文件** — 平台特定目录
3. **项目 `.env` 文件** — 开发用
4. **默认值** — 最低优先级

### 用户配置文件位置

| 平台 | 路径 |
|------|------|
| Linux | `~/.config/epub-toc-fixer/config.toml` |
| macOS | `~/Library/Application Support/epub-toc-fixer/config.toml` |
| Windows | `%LOCALAPPDATA%\epub-toc-fixer\config.toml` |

配置文件格式为 TOML：

```toml
ai_provider = "openai-compatible"
ai_model = "qwen-plus"
ai_base_url = "https://dashscope.aliyuncs.com/compatible-mode/v1"
ai_api_key = "sk-..."
max_upload_mb = 200
```

> **桌面应用**：通过设置面板（Settings）配置，自动保存到用户配置文件。
> **CLI/TUI/Web**：通过环境变量或 `.env` 文件配置。

### AI 配置

#### Provider 选项

| Provider | 说明 | 典型 Base URL |
|----------|------|---------------|
| `off` | 不使用 AI（默认，纯规则修复） | — |
| `openai` | OpenAI 官方 API | `https://api.openai.com/v1` |
| `openai-compatible` | OpenAI 兼容 API（通义千问、DeepSeek、Kimi、智谱等） | 见下方列表 |
| `ollama` | 本地 Ollama 部署 | `http://localhost:11434/v1` |

#### OpenAI 兼容 API 示例

```toml
# 通义千问 (阿里云灵积)
ai_provider = "openai-compatible"
ai_base_url = "https://dashscope.aliyuncs.com/compatible-mode/v1"
ai_model = "qwen-plus"
ai_api_key = "sk-..."

# DeepSeek
ai_provider = "openai-compatible"
ai_base_url = "https://api.deepseek.com/v1"
ai_model = "deepseek-chat"
ai_api_key = "sk-..."

# Kimi (月之暗面)
ai_provider = "openai-compatible"
ai_base_url = "https://api.moonshot.cn/v1"
ai_model = "moonshot-v1-8k"
ai_api_key = "sk-..."

# 智谱 GLM
ai_provider = "openai-compatible"
ai_base_url = "https://open.bigmodel.cn/api/paas/v4"
ai_model = "glm-4-flash"
ai_api_key = "..."

# Ollama (本地)
ai_provider = "ollama"
ai_base_url = "http://localhost:11434/v1"
ai_model = "llama3"
ai_api_key = "ollama"  # Ollama 不验证 key，任意值即可
```

#### AI 配置项

| 字段 | 默认值 | 说明 |
|------|--------|------|
| `ai_provider` | `"off"` | AI 提供方 |
| `ai_model` | `""` | 模型名称 |
| `ai_base_url` | `""` | API 端点 URL |
| `ai_api_key` | `""` | API 密钥 |
| `ai_timeout_seconds` | `60` | 请求超时 |
| `ai_max_retries` | `2` | 最大重试次数 |
| `ai_temperature` | `0.0` | 采样温度（0 = 确定性输出） |
| `ai_max_context_chars` | `50000` | 最大上下文字符数 |

### EPUBCheck

EPUBCheck 是**可选的额外验证**。内置纯 Python 验证器已覆盖大部分 EPUB 结构检查。

如需启用 EPUBCheck：

1. 安装 Java 运行环境 (JRE 11+)
2. 安装 epubcheck：
   ```bash
   # macOS
   brew install epubcheck
   
   # Linux (Debian/Ubuntu)
   sudo apt install epubcheck
   
   # 或下载 jar 手动指定
   ```
3. 配置路径：
   ```bash
   # 自动检测（在 PATH 中）
   # 无需配置
   
   # 手动指定
   EPUB_TOC_EPUBCHECK_PATH=/path/to/epubcheck
   # 或
   EPUB_TOC_EPUBCHECK_JAR=/path/to/epubcheck.jar
   ```

---

## 6. 解耦验证

通过 import 分析确认三个界面之间的解耦程度：

| 导入方 \ 被导入方 | `web/` | `cli/` | `tui/` | `repair/` | `models/` |
|-------------------|--------|--------|--------|-----------|-----------|
| **`web/`** | — | ❌ 不导入 | ❌ 不导入 | ✅ | ✅ |
| **`cli/`** | 懒加载（serve 命令） | — | 懒加载（tui 命令） | ✅ | ✅ |
| **`tui/`** | ❌ 不导入 | ❌ 不导入 | — | ✅ | ✅ |

**结论**：三个界面仅在 CLI 入口层通过懒加载交叉，核心功能完全解耦。

---

## 7. 部署模式对比

| 部署模式 | 安装命令 | 可用界面 | 镜像体积（估） |
|----------|----------|----------|----------------|
| **仅 CLI** | `uv sync` | CLI | ~50 MB |
| **CLI + TUI** | `uv sync --group tui` | CLI, TUI | ~55 MB |
| **CLI + Web** | `uv sync --group web` | CLI, Web, SPA | ~70 MB |
| **全功能** | `uv sync --all-extras` | 全部 | ~75 MB |
| **仅 Web API** | `uv sync --group web` | Web, SPA | ~70 MB |

---

## 8. CI/CD 建议

### 独立发布流程

```yaml
# .github/workflows/deploy.yml 示例
jobs:
  build-cli:
    # 构建 CLI wheel，仅 core 依赖
    steps:
      - run: uv build
  
  build-web:
    # 构建前端 + 后端镜像
    steps:
      - cd frontend && npm run build
      - docker build -t epub-toc-web .

  test-security:
    # 运行安全回归测试
    steps:
      - run: uv run pytest tests/e2e/test_security_and_e2e.py -v
```

### 测试矩阵

| 测试文件 | 覆盖范围 | 部署模式 |
|----------|----------|----------|
| `tests/unit/` | 核心逻辑 | 全部 |
| `tests/integration/` | 修复流程 | 全部 |
| `tests/e2e/test_regression_and_e2e.py` | 关键修复回归 | 全部 |
| `tests/e2e/test_security_and_e2e.py` | 安全 + PDF/EPUB/Web | 全部 |
| `tests/security/test_zip_security.py` | ZIP 安全 | 全部 |
| `tests/web/test_routes.py` | Web API | Web 部署 |
