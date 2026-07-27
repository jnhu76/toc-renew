# EPUB-TOC-FIXER v0.1 使用与迭代流程

## 1. 当前定位

EPUB-TOC-FIXER 当前版本定位为：

> **Alpha 阶段的个人使用工具。核心修复路径已有自动测试，但真实 EPUB 的兼容性仍需通过实际案例逐步验证。**

当前版本不承诺兼容所有出版社、转换工具和阅读器生成的 EPUB。

v0.1 的目标不是“一次解决所有 EPUB 目录问题”，而是：

1. 安全读取 EPUB；
2. 检查现有目录；
3. 根据正文标题生成修复方案；
4. 输出新的 EPUB，不覆盖原文件；
5. 验证输出文件的基本结构和目录链接；
6. 在真实使用中持续收集失败案例；
7. 将每个真实问题转化为自动回归测试。

---

# 2. v0.1 发布范围

## 2.1 必须支持

v0.1 至少应保证：

* 支持 EPUB 2 和 EPUB 3 的基本检查；
* 支持读取 OPF、spine、nav.xhtml 和 toc.ncx；
* 支持从正文标题提取目录候选；
* 支持机械生成目录；
* 支持修复已有目录；
* 支持在缺失 nav 或 NCX 时创建目录；
* 支持为缺少 ID 的标题添加稳定 anchor；
* 支持输出到新文件；
* 支持重新打开并验证输出 EPUB；
* 支持生成修复报告；
* 支持比较修复前后的目录和文件变化。

## 2.2 暂不承诺

v0.1 不保证：

* 所有出版社 EPUB 均能正确修复；
* 所有阅读器中的显示完全一致；
* 对极度损坏 EPUB 的自动恢复；
* 对固定版式 EPUB 的完整兼容；
* 对复杂 SVG、MathML、脚注导航的完整处理；
* AI 一定能比机械规则生成更好的目录；
* EPUBCheck 在所有用户环境中均可用；
* 整个输出 EPUB 与输入文件保持二进制一致。

## 2.3 非核心功能

以下功能不作为 v0.1 发布阻塞项：

* TUI；
* Web 界面；
* Tauri 桌面应用；
* PDF 修复；
* 多种 AI Provider；
* 批量任务管理；
* 云端部署。

CLI 是 v0.1 的权威入口。其他界面只能调用同一核心服务，不得拥有独立修复逻辑。

---

# 3. 发布前检查

## 3.1 代码检查

发布前运行：

```bash
uv sync --all-extras

uv run ruff check .
uv run ruff format --check .
uv run mypy src
uv run pytest -ra
uv run pytest \
  --cov=src/epub_toc_fixer \
  --cov-branch \
  --cov-report=term-missing
```

发布条件：

* 所有测试通过；
* 不存在未解释的测试失败；
* ruff 通过；
* mypy 通过，或者所有剩余错误均有明确记录；
* 核心 repair、extraction、validation 模块不能因覆盖率排除而逃避测试。

## 3.2 最小烟雾测试

至少准备两个合成样本：

* `sample-epub2.epub`
* `sample-epub3.epub`

依次运行：

```bash
uv run epub-toc inspect sample-epub3.epub
uv run epub-toc plan sample-epub3.epub
uv run epub-toc fix sample-epub3.epub -o sample-epub3.fixed.epub
uv run epub-toc validate sample-epub3.fixed.epub
uv run epub-toc diff sample-epub3.epub sample-epub3.fixed.epub
```

EPUB 2 重复同样流程。

必须人工确认：

* 原文件没有被改变；
* 输出文件存在；
* 输出文件可以重新读取；
* 目录条目数量合理；
* 目录顺序合理；
* 目录链接指向真实章节；
* 第二次运行不会重复添加目录项或 anchor。

## 3.3 发布版本

第一版建议标记为：

```text
v0.1.0-alpha.1
```

后续真实案例修复使用：

```text
v0.1.0-alpha.2
v0.1.0-alpha.3
```

当积累一定真实样本、核心流程稳定后，再发布：

```text
v0.1.0
```

---

# 4. 日常使用流程

每次处理一本 EPUB，都应保留原始文件。

推荐目录：

```text
work/
└── 2026-07-book-name/
    ├── original/
    │   └── book.epub
    ├── output/
    │   └── book.toc-fixed.epub
    └── reports/
```

## 第一步：检查

```bash
uv run epub-toc inspect \
  work/2026-07-book-name/original/book.epub \
  --json \
  > work/2026-07-book-name/reports/inspect.json
```

记录：

* EPUB 版本；
* OPF 路径；
* spine 数量；
* 是否存在 nav；
* 是否存在 NCX；
* 原目录数量；
* 标题候选数量；
* 安全预检结果。

## 第二步：生成计划

```bash
uv run epub-toc plan \
  work/2026-07-book-name/original/book.epub \
  --json \
  > work/2026-07-book-name/reports/plan.json
```

人工观察：

* 是否识别出章节；
* 章节顺序是否正确；
* 是否出现重复标题；
* 是否把正文普通段落识别成标题；
* 层级是否合理；
* 是否遗漏序言、附录、后记等内容。

## 第三步：执行修复

默认优先使用机械修复：

```bash
uv run epub-toc fix \
  work/2026-07-book-name/original/book.epub \
  -o work/2026-07-book-name/output/book.toc-fixed.epub \
  --ai off \
  --anchor-policy add-missing \
  --json \
  > work/2026-07-book-name/reports/fix.json
```

AI 仅用于机械结果存在明显歧义的情况。

AI 不得：

* 直接修改 EPUB；
* 获得 API key 之外的敏感配置；
* 获得整本电子书正文；
* 绕过最终确定性验证。

## 第四步：验证

```bash
uv run epub-toc validate \
  work/2026-07-book-name/output/book.toc-fixed.epub \
  --json \
  > work/2026-07-book-name/reports/validate.json
```

如果本机安装了 EPUBCheck：

```bash
uv run epub-toc validate \
  work/2026-07-book-name/output/book.toc-fixed.epub \
  --epubcheck
```

## 第五步：比较

```bash
uv run epub-toc diff \
  work/2026-07-book-name/original/book.epub \
  work/2026-07-book-name/output/book.toc-fixed.epub \
  --json \
  > work/2026-07-book-name/reports/diff.json
```

重点确认：

* 只修改了预期文件；
* 没有修改图片、CSS、字体等无关内容；
* 没有丢失正文文件；
* 没有重复 manifest item；
* 没有重复 anchor；
* 没有新增无效目录链接。

## 第六步：阅读器人工验证

至少使用一个实际阅读器打开修复后的 EPUB。

检查：

* 电子书能否正常打开；
* 封面和正文是否正常；
* 目录能否显示；
* 点击章节是否跳转正确；
* 子章节是否跳转到具体标题；
* 目录顺序是否正确；
* 中文标题是否完整；
* 修复后是否出现乱码、空白页或重复章节。

人工验证是 v0.1 阶段不可替代的一环。

---

# 5. 真实问题记录流程

遇到问题时，不要立即直接修改代码。

先创建一个案例目录：

```text
cases/private/case-001/
├── CASE.md
├── original.epub
├── inspect.json
├── plan.json
├── fix.json
├── validate.json
├── diff.json
└── screenshots/
```

`cases/private/` 必须加入 `.gitignore`。

## CASE.md 模板

```markdown
# Case 001

## 基本信息

- 日期：
- 工具版本：
- 操作系统：
- Python 版本：
- 使用命令：
- 阅读器名称与版本：

## 原始症状

描述原始 EPUB 的目录问题。

例如：

- 没有目录；
- 目录为空；
- 目录顺序错误；
- 点击目录跳到错误位置；
- 子章节全部跳到章节顶部；
- 中文标题缺字；
- 目录存在重复项目；
- 修复后无法打开。

## 期望结果

描述正确目录应该是什么样。

## 实际结果

描述工具产生了什么结果。

## 是否可稳定复现

- [ ] 每次出现
- [ ] 偶尔出现
- [ ] 仅在特定阅读器出现

## 初步分类

- [ ] EPUB 结构读取
- [ ] 标题提取
- [ ] 标题排序
- [ ] 目录层级
- [ ] Anchor
- [ ] href 路径
- [ ] nav.xhtml
- [ ] toc.ncx
- [ ] OPF manifest/spine
- [ ] ZIP 写回
- [ ] 输出验证
- [ ] 阅读器兼容
- [ ] AI 结果
- [ ] 尚不明确

## 附件

列出：

- inspect.json
- plan.json
- fix.json
- validate.json
- diff.json
- 截图
```

---

# 6. 诊断包

建议下一项小功能是：

```bash
epub-toc diagnose book.epub -o diagnosis.zip
```

这个命令的目标不是修复，而是方便记录真实问题。

诊断包建议包含：

```text
diagnosis/
├── environment.json
├── inspect.json
├── plan.json
├── validation.json
├── archive-layout.txt
├── package-summary.json
├── heading-candidates.json
├── existing-toc.json
├── hashes.json
├── logs.txt
└── README.txt
```

默认不得包含：

* 完整 EPUB；
* 完整正文；
* 图片；
* 字体；
* API key；
* 本机绝对路径；
* 用户配置中的秘密；
* 未脱敏的个人信息。

可以包含经过脱敏的：

* OPF 结构；
* manifest；
* spine；
* nav/NCX；
* 标题候选；
* 文件名；
* 文件大小；
* 内容 hash；
* 错误日志。

命令可以提供显式选项：

```bash
epub-toc diagnose book.epub \
  -o diagnosis.zip \
  --include-structure \
  --redact-content
```

诊断包是后续案例驱动开发的关键基础设施。

---

# 7. 从真实 EPUB 制作最小复现

不得直接把受版权保护的完整电子书提交到公开仓库。

发现真实问题后，应制作最小 EPUB：

1. 复制原始 EPUB；
2. 删除大部分正文；
3. 只保留复现问题所需的章节；
4. 删除图片和字体；
5. 将正文替换为无版权占位文本；
6. 保留导致问题的 OPF、nav、NCX 和 XHTML 结构；
7. 修改书名、作者和标识符；
8. 确认最小版本仍能稳定复现；
9. 将最小 EPUB 放入测试 fixture。

推荐目录：

```text
tests/fixtures/regressions/
└── case-001/
    ├── README.md
    ├── input.epub
    └── expected-toc.json
```

`README.md` 记录：

```markdown
# case-001

- Source: Real-world EPUB, minimized and anonymized
- Original symptom:
- Root cause:
- Expected result:
- Regression test:
- Fixed in version:
```

---

# 8. 修复开发流程

每个真实问题必须按照以下顺序处理。

## 阶段一：复现

先确认：

* 原始问题可以稳定复现；
* 问题来自工具，而不是单个阅读器；
* inspect、plan、fix、validate 中从哪一步开始出现错误。

## 阶段二：最小化

制作最小 EPUB fixture。

最小 fixture 应只包含：

* mimetype；
* container.xml；
* OPF；
* nav 或 NCX；
* 一到三个 XHTML；
* 复现问题所需的最少结构。

## 阶段三：失败测试

先写失败测试：

```python
def test_case_001_repeated_heading_anchor():
    ...
```

必须确认：

```text
测试在当前版本稳定失败
```

不得先改生产代码再补一个迎合实现的测试。

## 阶段四：根因修复

修复原则：

* 修改最小范围；
* 不为单本书写硬编码；
* 不根据文件名或出版社名称特殊处理；
* 优先修复通用结构问题；
* 不降低原有安全检查；
* 不为了通过测试忽略异常。

## 阶段五：回归验证

运行：

```bash
uv run pytest tests/regressions/test_case_001.py -ra
uv run pytest -ra
uv run ruff check .
uv run mypy src
```

再次使用原始 EPUB人工验证。

## 阶段六：记录

在 CHANGELOG 中记录：

```markdown
## v0.1.0-alpha.2

### Fixed

- Fixed missing anchors for repeated same-text headings.
- Fixed navigation hrefs when nav.xhtml is in a subdirectory.

### Regression cases

- case-001
- case-002
```

---

# 9. Issue 状态流转

每个真实问题使用以下状态：

```text
reported
  ↓
needs-diagnosis
  ↓
reproduced
  ↓
fixture-created
  ↓
failing-test-added
  ↓
fix-in-progress
  ↓
fixed
  ↓
real-book-verified
  ↓
released
```

推荐 GitHub labels：

```text
case:real-world
needs:diagnosis
needs:fixture
status:reproduced
status:test-written
status:fixed
status:verified
area:extraction
area:anchor
area:href
area:nav
area:ncx
area:opf
area:zip
area:validation
severity:blocker
severity:high
severity:medium
severity:low
```

---

# 10. 严重程度定义

## BLOCKER

* 覆盖或破坏原文件；
* 输出文件无法打开；
* 修复报告成功，但实际没有目录；
* 输出目录大面积指向错误位置；
* 存在路径穿越、XXE、ZIP bomb 等安全风险；
* 可能泄露 API key 或完整电子书内容。

处理方式：

> 停止发布，优先修复。

## HIGH

* 常见 EPUB 结构无法修复；
* 同名标题产生重复 anchor；
* 目录顺序明显错误；
* nav/NCX 与 OPF 不一致；
* 输出验证无法发现严重损坏。

处理方式：

> 下一补丁版本必须修复。

## MEDIUM

* 特定出版社或工具生成的 EPUB 不兼容；
* 特定嵌套结构或样式标题识别错误；
* 某些 ZIP metadata 未保留；
* 个别阅读器兼容问题。

处理方式：

> 有真实案例和 fixture 后修复。

## LOW

* 错误提示不清晰；
* 日志格式问题；
* CLI 展示问题；
* 文档缺失；
* 非核心类型或格式问题。

处理方式：

> 与其他维护任务一起处理。

---

# 11. 发布补丁版本的条件

每次发布补丁版本前必须满足：

* 新真实案例已转化为最小 fixture；
* 对应失败测试已添加；
* 修复前测试能够失败；
* 修复后测试通过；
* 全部测试通过；
* 原始 EPUB 人工验证通过；
* CHANGELOG 已更新；
* Known Limitations 已更新；
* 没有把受版权保护的完整 EPUB 提交到仓库。

---

# 12. Known Limitations

维护：

```text
docs/KNOWN-LIMITATIONS.md
```

内容应包括：

* 尚未支持的 EPUB 结构；
* 已知阅读器差异；
* AI 模式限制；
* 不能修复的损坏类型；
* 可能丢失或改变的 ZIP metadata；
* 尚无真实样本验证的功能；
* 当前仅由合成 fixture 覆盖的功能。

不要隐藏限制。

对工具而言：

> 明确失败比错误地报告修复成功更可靠。

---

# 13. 项目目录建议

```text
docs/
├── OPERATING-WORKFLOW.md
├── USER-GUIDE.md
├── KNOWN-LIMITATIONS.md
├── CASE-WORKFLOW.md
└── RELEASE-CHECKLIST.md

cases/
└── private/
    └── .gitkeep

tests/
├── fixtures/
│   ├── synthetic/
│   └── regressions/
└── regressions/

.review-results/
├── SUMMARY.md
├── FINDINGS.md
├── FIX-RESULTS.md
└── REMAINING-RISKS.md

CHANGELOG.md
```

`.gitignore` 添加：

```gitignore
cases/private/*
!cases/private/.gitkeep

diagnosis/
*.diagnosis.zip
*.original.epub
```

---

# 14. v0.1 发布 Checklist

## 代码

* [ ] 测试全部通过
* [ ] ruff 通过
* [ ] mypy 通过或剩余问题已记录
* [ ] CLI help 正常
* [ ] 版本号正确
* [ ] README 安装命令正确

## EPUB 核心

* [ ] EPUB 2 合成样本通过
* [ ] EPUB 3 合成样本通过
* [ ] 缺失 nav 测试通过
* [ ] 缺失 NCX 测试通过
* [ ] ADD_MISSING anchor 测试通过
* [ ] 富文本标题测试通过
* [ ] 相对 href 测试通过
* [ ] post-write validation 测试通过
* [ ] 第二次修复语义稳定

## 安全

* [ ] 不覆盖输入文件
* [ ] ZIP 路径安全检查启用
* [ ] XML 外部实体关闭
* [ ] API key 不进入报告
* [ ] Web 默认只监听 localhost
* [ ] 诊断信息不包含完整正文

## 文档

* [ ] README 标明 Alpha
* [ ] Known Limitations 已创建
* [ ] 使用流程已记录
* [ ] 真实案例流程已记录
* [ ] CHANGELOG 已创建

## 发布

* [ ] 确认默认分支指向稳定代码
* [ ] 创建 Git tag
* [ ] 创建 GitHub Release
* [ ] 附带安装方式
* [ ] 附带已知限制
* [ ] 标记为 pre-release

---

# 15. v0.1 之后的开发原则

v0.1 发布后，不以“想到一个功能”为理由继续扩张。

新开发优先级：

1. 真实使用中发现的问题；
2. 能稳定复现的问题；
3. 能制作最小 fixture 的问题；
4. 影响已有用户的问题；
5. 能通过测试证明修复的问题。

功能请求只有在真实使用流程中反复出现时，才进入开发计划。

项目的成长方式应是：

```text
一个真实失败
→ 一个最小 fixture
→ 一个失败测试
→ 一个通用修复
→ 一个补丁版本
```

这就是 EPUB-TOC-FIXER v0.1 之后的主要开发循环。

