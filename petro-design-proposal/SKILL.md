---
name: petro-design-proposal
description: 编制或审查中国石油工程设计大赛及同类油气田开发方案文档（综合组、油气藏/钻完井/采油气/地面单项组）。从真实赛题资料整理数据卡、章节结构、计算与图表证据链，生成 DOCX，并做蓝图预检和成稿质检。适用于需要方案设计、编写、配图、跨专业参数核对或成稿排版的任务；不把绘图示意当作数模结果，不替代工程审批。
---

# 石油工程设计方案编制

按用户指定的工作范围推进：已有草稿只需审查时，不重做全书；只需一章或一幅图时，只处理对应内容。先核实本届赛题、格式、组别及用户提供的资料，必要时确认缺少的关键输入；不要因缺少非关键细节阻塞草稿编写。

## 1. 建立项目与数据卡

区分原始资料、计算结果、假设和未知。保留题目附件名称、工作表/页码或计算过程等可追溯定位，规范量纲和小数位。若未知参数会改变设计结论，请列为待核实事项，不用模型知识或随机数填充实测、试井、历史拟合、报价、标准条款。

生成无虚构数据的工作蓝图（按实际组别选择 `comprehensive`、`reservoir`、`drilling`、`production`、`surface`）：

```bash
python <skill>/scripts/fullbook.py --group comprehensive --title "实际方案题目" -o blueprint.json
```

将赛题参数填入 `facts` 数据卡（`given`、`calculated`、`assumed`、`missing`）。复用 `[[fact:parameter_id]]` 引用数值和单位，绘图原始值使用 `{"$fact":"parameter_id"}`。详见 [蓝图与数据卡](references/blueprint-schema.md)。

- 综合组读 [综合组章结构](references/structure-comprehensive.md)；单项组读 [单项专业章结构](references/structure-single.md)。以实际赛题要求调整章节边界、参数或篇幅，不能只靠凑图表数量。
- 跨专业明确地质储量/井数/井深/产量/压力/投资及经济评价的唯一输入和输出；录入计算结果时注明方法及输入文件。
- 旧版 `fullbook.py --demo` 和 `assets/blueprint.example.json` 都是虚构 MX 演示。不得直接改名提交或当作计算依据。

## 2. 编写论证、图表和接口

读取确实适用的资源：

- [写作方法](references/writing-patterns.md)：比选矩阵、参数敏感性、经济公式、风险表。
- [工程文风](references/writing-style.md)：具体、精炼、可核实的表达。
- [图件目录](references/figure-catalog.md)：支持的 `figkit` 图型、参数及工程图规范。

按决策写作：结论、数据依据、方法/边界、替代方案与理由、结果和下游接口；相邻章节沿用数据卡。无需机械套五段或每段固定字数。每个大决策根据证据安排图表，图后解释何以支持结论。无法证明时标为假设或待核实，不捏造收益或模拟结果。

使用 `[[fig:key]]`、`[[tab:key]]`、`[[eq:key]]` 自动交叉引用。普通工程图按真实参数绘制，真实专业软件结果用 `path` 引用导出图片。`simkit` 是示意数据生成器，不等于油藏模拟、裂缝模拟或井周应力专业计算；示意图必须明示，正式数模结论以可定位的原始输出/计算过程为依据。图、表、公式附 `evidence`（来源、方法、设计依据或示意分类）。

## 3. 预检与草稿装配

```bash
python <skill>/scripts/build_docx.py blueprint.json --preflight
python <skill>/scripts/build_docx.py blueprint.json -o 方案草稿.docx
```

预检为只读 JSON 路径报告，检查数据卡、图型参数/路径、表格列数、标题、引用、来源及占位项；修完错误才能装配。草稿可保留未确定的数据卡项，文档明确标注未通过最终预检。已有文件需要保留，使用新文件名；明确要覆盖时才使用 `--force`。排版规则参考 [格式规范](references/formatting-spec.md)，依据当届官方材料确认是否需要调整。

## 4. 最终成稿和质检

真实数据核对并填完正文、元数据、资料来源后，将 `meta.stage` 改为 `final`，关闭 `reuse_figs`，运行：

```bash
python <skill>/scripts/build_docx.py blueprint.json --preflight --final > preflight.json
python <skill>/scripts/build_docx.py blueprint.json --final -o 方案.docx
python <skill>/scripts/check_docx.py 方案.docx > qa_report.txt
python <skill>/scripts/check_style.py 方案.docx
python <skill>/scripts/render_check.py 方案.docx --pages 1-6
```

最终预检拒绝未知必需参数、缺证据、占位文本、未填章节、失效引用以及未标示的合成数模图；但通过并不代表工程设计、规范适用性或学术合规已认证。`check_style.py` 只是重复和模板语言启发式检查，不是 AI 作者判定。`render_check.py` 在 Windows 优先用 Word；其他系统可用 LibreOffice 辅助检查，必须根据比赛要求核对实际提交系统的版式和域更新。

按 [质检清单](references/qa-checklist.md) 核对人工工程数字、图表证据、规范及页面。无法核验的事项在交付中明确注明，不伪造通过或原创声明。交付任务要求的 `blueprint.json`、源/生成图、DOCX、预检/质检报告、必要时 PDF 与剩余待办；不承诺固定页数或评审得分。
