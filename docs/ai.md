# AI 集成说明

## AI 何时调用

- `--ai off` (默认): 不调用 AI
- `--ai auto`: 只在歧义达到阈值时调用
- `--ai always`: 总是调用 AI

auto 模式触发条件:
- 总体置信度不是 high
- 存在 severity 为 warning 或 error 的语义歧义
- 存在多个合理目录方案

## AI 接收什么数据

- 书名，可选
- 语言，可选
- spine 摘要
- 原目录树
- 机械目录树
- AvailableTarget 子集
- 每个候选的有限上下文
- ambiguity report
- 明确的输出 schema
- 明确的安全约束

## AI 不接收什么数据

- 原始 EPUB 文件
- 图片、字体、CSS
- 整本书正文
- 无关 metadata
- 本地路径
- 用户 API key
- 工作目录

## 支持的 Provider

- `off`: 禁用 AI
- `openai`: OpenAI 官方 API
- `openai-compatible`: OpenAI 兼容 API
- `ollama`: 本地 Ollama

## 自定义 base URL

```bash
EPUB_TOC_AI_PROVIDER=openai-compatible
EPUB_TOC_AI_BASE_URL=https://your-api.com/v1
EPUB_TOC_AI_MODEL=your-model
EPUB_TOC_AI_API_KEY=your-key
```

## 结构化输出

AI 输出直接验证为 Pydantic 模型:

```python
class AiTocNode(BaseModel):
    title: str
    target_id: str
    children: list["AiTocNode"]
    reason: str | None
    confidence: float


class AiTocResult(BaseModel):
    nodes: list[AiTocNode]
    summary: str
    unresolved: list[str]
    confidence: float
```

不接受自由文本后用正则抠 JSON。

## AI 失败回退

- `auto` 模式: 回退到机械目录
- `always` 模式: 默认报告失败，提供参数允许回退

AI 永远不能成为基础机械修复的硬依赖。

## 如何添加新 Provider

1. 在 `adapters/ai/` 下创建新适配器
2. 实现 `AiReconciler` 接口
3. 在 provider factory 中注册
