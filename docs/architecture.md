# 架构说明

## 核心服务

`RepairService` 是核心业务逻辑层，独立于任何 UI。它协调：

1. EPUB 读取 (通过 EpubBackend 端口)
2. 标题候选提取
3. 机械目录推断
4. AI 优化 (可选)
5. 目录验证
6. EPUB 写回

## 端口/适配器模式

### 端口 (接口)

- `EpubBackend`: EPUB 读写
- `AiReconciler`: AI 目录优化
- `TocValidator` / `EpubCheckValidator`: 目录验证

### 适配器 (实现)

- `EbooklibBackend`: 基于 EbookLib + lxml + zipfile
- `DisabledAiReconciler`: 禁用 AI
- `FakeAiReconciler`: 测试用 fake AI
- `EpubCheckAdapter`: EPUBCheck 外部工具

## 共享逻辑

CLI、TUI、Web 都复用同一个 `RepairService`，确保行为一致。

```
┌─────────┐  ┌─────────┐  ┌─────────┐
│   CLI   │  │   TUI   │  │   Web   │
└────┬────┘  └────┬────┘  └────┬────┘
     │            │            │
     └────────────┼────────────┘
                  │
          ┌───────▼───────┐
          │ RepairService │
          └───────┬───────┘
                  │
     ┌────────────┼────────────┐
     │            │            │
┌────▼────┐  ┌────▼────┐  ┌────▼────┐
│EpubBackend│  │AiReconciler│ │Validator│
└─────────┘  └─────────┘  └─────────┘
```

## 机械修复 vs AI 优化

- **机械修复**: 基于规则（评分、层级推断、噪声过滤），是产品主体
- **AI 优化**: 只在歧义达到阈值时调用（auto 模式），或用户显式指定（always 模式）

## 中间产物

每次运行可生成工作目录（通过 `--keep-workdir`）:

- `extracted/`: 提取的 JSON 数据
- `plans/`: 机械目录和歧义报告
- `ai/`: AI 请求和响应
- `final/`: 最终目录和修复计划
- `validation/`: 验证结果
- `output/`: 修复后的 EPUB

## 写回和验证流程

1. 生成修改的条目（nav.xhtml 或 toc.ncx）
2. 使用 zipfile 写回，只替换修改的条目
3. 重新打开输出文件验证结构
4. 对比未修改条目的 SHA-256
5. 可选运行 EPUBCheck
