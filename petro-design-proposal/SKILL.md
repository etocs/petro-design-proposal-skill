---
name: petro-design-proposal
description: 编写中国石油工程设计大赛及同类油气田开发方案竞赛的综合组或油气藏、钻完井、采油气、地面工程单项组方案。根据赛题资料建立数据卡、章节蓝图、论证图表、实际计算证据，装配 Word 文档并质检。Use when the user requests 石油工程设计大赛、方案编制、油气田开发方案成稿、工程图表或排版质检。
---

# 石油工程设计大赛方案编写

## 先定位交付阶段

- 只有赛题或初步设想：提取赛题约束、创建资料缺项清单和章节架构；不承诺真实模型结果。
- 已有真实数据/计算：建立可追溯数据卡，写入蓝图，完成该专业论证并标出接口。
- 已有蓝图或稿件：保留原件，修复图表/公式编号、格式、引用或内容，不无故重写。
- 已准备成稿：运行提交前预检，装配 Word、质检、更新目录、复核版式和资料。

先读取实际赛题、组别及本届赛事规则；组别不明确时询问，或只输出明确标注的通用框架，不直接生成未经确认的数值方案。

## 工作流

### 1. 创建真实项目

```bash
python <skill>/scripts/proposal.py init <project> --profile comprehensive --title "<题目>"
```

可选 profile：`comprehensive` 综合组，`reservoir` 油气藏，`drilling` 钻完井，`production` 采油气，`surface` 地面。保存赛题材料和真实计算结果于 `sources/`。模板是建议结构，不是当届强制章节表，按要求调整。

### 2. 先证据，后结论

读 [项目工作流](references/project-workflow.md)，填写 `data_card.json`：
- 记录每个重要参数的值、单位、状态、来源页码/文件/表格或计算过程。
- 缺失写 `null` 和 `missing`，不要补造数字。假设明确理由、适用边界；团队认可前不得冒充已确认结论。
- 统一跨章井数、井深、产量及口径、压力及工况、投资及边界。正文、表格尽量用 `[[data:参数键]]` 或 `[[value:参数键]]` 引用。
- 仿真、实验、软件跑数与手算必须区分；没有执行真实计算时，不写已经完成或虚构引用。simkit 仅生成演示示意图，不替代软件模型。

### 3. 论证并填写蓝图

根据组别阅读 [综合组章节候选](references/structure-comprehensive.md) 或 [单项组章节候选](references/structure-single.md)，按 [蓝图格式](references/blueprint-schema.md) 编排 `blueprint.json`。根据工作范围选择 [工程写作模式](references/writing-patterns.md) 和 [文风建议](references/writing-style.md)。

每个核心决策应回答输入及依据、备选方案、比选方法、输出结果和下游接口。必要时提供风险、校核与敏感性分析。关键图、表、公式通过 `evidence` 数据键数组和/或 `source` 定位真实证据；图表不为数量指标而生成。读 [图型目录](references/figure-catalog.md) 选择真实数据图型。引用采用 `[[fig:key]]`、`[[tab:key]]`、`[[eq:key]]`，严禁手工维护图表编号。

### 4. 检查和装配

```bash
python <skill>/scripts/proposal.py validate <project> --mode draft
python <skill>/scripts/proposal.py build <project> --mode draft
```

优先修复结构、图片文件、重复键和引用错误；数据缺失、证据不足等必须在草稿显式保留。不要通过删除问题标记绕过实质核查。

```bash
python <skill>/scripts/proposal.py validate <project> --mode submission
python <skill>/scripts/proposal.py build <project> --mode submission --output <project>/review-v1
```

即使提交预检通过，Word 仍标为待复核。阅读 [排版基线](references/formatting-spec.md)，与当届赛事文件比对；使用 [质检清单](references/qa-checklist.md) 复核数字、内容、格式和提交条件。Windows + Word 环境下运行 `render_check.py`；若不能渲染或确认实际页码，明确说明。

### 5. 交付工件

返回用户请求的成品，并保留可修改的 `blueprint.json`、`data_card.json`、必要图片、预检报告、自动质检和构建清单。说明仍缺什么、哪项检查未完成、报告不能证明什么。旧版示例和 `fullbook.py --demo` 仅用于观察格式，不作为任何真实赛题事实。
