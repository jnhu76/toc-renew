# epub-toc-fixer

EPUB 目录检查、修复、AI 优化工具。

## 工具名

`epub-toc`

## 技术栈

- Python >=3.12, uv
- 标准 `src/` 布局
- **依赖分组**: core, cli, tui, web, ai, dev (用 uv dependency groups)

### 关键库

| 层 | 库 |
|---|---|
| EPUB | EbookLib + lxml（局部编辑） |
| 模糊匹配 | rapidfuzz |
| 模型/配置 | pydantic, pydantic-settings |
| CLI | typer + rich |
| TUI | textual |
| Web 后端 | fastapi + uvicorn + python-multipart |
| Web 前端 | React + Vite + TypeScript + Tailwind CSS |
| AI | pydantic-ai / pydantic-ai-slim |
| 测试 | pytest, pytest-cov, pytest-asyncio, hypothesis |
| 静态检查 | ruff, mypy |
| 目录 | platformdirs |

## 项目结构

- Python 后端: 标准 `src/` 布局，包名 `epub_toc_fixer`
- Web 前端: `frontend/` 目录，React + Vite SPA
- 生产构建: 前端构建输出到 `src/epub_toc_fixer/web/static/`，FastAPI serve 静态文件
- 前后端分离: FastAPI 纯 API 后端，React SPA 前端

## 开发命令

```bash
# Python 后端
uv sync --all-extras
uv run ruff check .
uv run ruff format --check .
uv run mypy src
uv run pytest
uv run pytest --cov=src
uv run epub-toc --help

# Web 前端 (开发模式)
cd frontend && npm install && npm run dev

# Web 前端 (生产构建)
cd frontend && npm run build
```

## 架构边界

- **领域模型** (`src/epub_toc_fixer/models/`) 不依赖任何 UI
- **核心 repair service** 不依赖具体 UI
- **AI** 和 **EPUB backend** 都是可替换 adapter (ports/adapters 模式)
- CLI、TUI、Web 复用同一个 repair service

## 不可违反的原则

1. **不得手搓基础设施**: 用成熟库 (lxml, EbookLib, typer, textual, fastapi, pydantic-ai 等)，不要自己写参数解析器、ZIP 解析器、XML parser、HTTP 服务器、ANSI 渲染、模板引擎等
2. **AI 永远不能直接修改 EPUB**: AI 只能处理结构化的候选和目录树；所有实际文件修改必须由确定性代码完成
3. **原始 EPUB 只读**: 不覆盖输入文件，输出写新文件，使用临时工作目录
4. **最小修改**: 只改 nav.xhtml、toc.ncx、必要的 OPF manifest/spine 属性；不改正文、CSS、图片、字体等
5. **未修改 ZIP 条目 SHA-256 一致**: 确认写回前后内容不变

## 安全

- ZIP 预检：路径穿越、符号链接、加密条目、压缩比、重复条目、大小写冲突等 — 绝不直接 `extractall()`
- XML parser 关闭外部实体、网络访问、DTD 加载、XInclude
- Web 默认只监听 `127.0.0.1`，上传大小限制、安全响应头、不泄露本地路径/traceback
- API key 不写入任何中间文件，不发送给浏览器

## CLI 子命令

`inspect` `plan` `fix` `validate` `diff` `tui` `serve`

稳定 exit code: 0=成功, 1=一般失败, 2=参数错误, 3=EPUB无效, 4=安全检查拒绝, 5=目录无法生成, 6=写入失败, 7=验证失败, 8=AI失败且禁止回退, 9=EPUBCheck错误

## 测试

- 24+ 种 fixture (EPUB2/3、损坏 nav、中文卷章节、ZIP bomb、XXE 等)，通过 EbookLib 生成再局部破坏
- 覆盖单元、集成、CLI、Web、TUI、property-based (hypothesis)
- 覆盖率目标：核心模块 >= 85%，整体 >= 75%
- 修改 EPUB backend 时**必须**跑 round-trip 测试
- 修改 AI 层时不得调用真实付费 API 进行普通测试 — 用 fake provider

## 推荐实现顺序

A(项目基础) → B(EPUB backend spike + ADR) → C(inspect) → D(机械 plan) → E(写回和验证) → F(AI) → G(TUI) → H(Web) → I(最终 QC)

关键里程碑：阶段 B 完成后冻结 backend 并在 `docs/adr/0001-epub-backend.md` 记录评估结论。
