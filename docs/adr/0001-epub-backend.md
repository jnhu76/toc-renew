# ADR 0001: EPUB Backend 选型

## 状态

已接受

## 背景

EPUB 目录修复工具需要可靠的 EPUB 读写能力。需要评估不同的 Python EPUB 库方案。

## 评估方案

### 方案 A: EbookLib (纯高层)

**优点:**
- 纯 Python，易于安装
- 高层 API，读写简单
- 支持 EPUB 2 和 EPUB 3

**缺点:**
- 写回时会重写所有文件，可能改变无关文件
- 对 ZIP 条目的控制不够精细
- 可能丢失原始 ZIP 元数据
- 无法保证未修改文件的 SHA-256 一致

### 方案 B: 纯 lxml + zipfile

**优点:**
- 完全控制，精确修改
- 可以保证未修改文件不变

**缺点:**
- 需要大量样板代码处理 OPF、NCX、nav 等
- 容易出错，需要处理各种 EPUB 边缘情况
- 维护成本高

### 方案 C: EbookLib + lxml + zipfile 混合 (选用)

**优点:**
- EbookLib 用于高层结构读取（解析 OPF、manifest、spine）
- lxml 用于精确 XML 修改（nav.xhtml、toc.ncx）
- zipfile 用于精确控制写回（只修改目标条目）
- 可以保证未修改文件的 SHA-256 一致

**缺点:**
- 需要维护两种读取路径
- 需要协调不同库之间的数据

## 决策

采用方案 C: 混合方案。

- **读取**: EbookLib 用于快速读取 EPUB 结构，lxml 用于精确 XML 解析
- **修改**: 只修改目标条目（nav.xhtml 或 toc.ncx）
- **写回**: 使用 zipfile 直接操作 ZIP，只替换修改的条目，其他原样保留

## 验证

通过 round-trip 测试验证:
1. 读取 EPUB
2. 修改目录
3. 写回
4. 重新读取验证结构正确
5. 对比未修改条目的 SHA-256

## 已知限制

- 写回时不保留 ZIP 条目的时间戳
- 需要手动处理 percent encoding
- EbookLib 的某些版本可能有 namespace 处理问题

## 后续替换方案

如果混合方案维护成本过高，可考虑:
- 使用 `epub` 库 (如果稳定)
- 完全切换到 lxml + zipfile，封装稳定的 EPUB 操作层
