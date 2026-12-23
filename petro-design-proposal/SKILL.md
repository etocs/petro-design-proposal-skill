---
name: petro-design-proposal
description: 编制石油工程设计大赛及同类油气田开发竞赛的综合组或单项组方案，整理赛题数据卡、方案比选与计算证据、章节蓝图、图表及 Word 成稿，检查参数一致性、资料来源、排版与引用。适用油气藏、钻完井、采油气和地面工程竞赛方案；不用于代替真实油气工程设计审查。
---

# 石油工程设计方案编制

按用户要求交付所需阶段，不必每个任务都生成整本书。竞赛方案是基于数据和证据的设计，不是把示例数据改一个区块名。

## 1. 明确范围、资料与约束

- 从赛题确认组别、专业、设计边界、交付格式、截止时间和评分要求；若缺失且会影响方案才询问。篇幅、图表数量以当届赛事要求为准。
- 建立权威数据卡：关键值、单位、来源位置和状态。区分赛题给定、已计算、假设、缺失。没有资料时保留缺项；假设必须给出依据、适用性与风险。
- 先锁定跨专业接口（井数井深、产量压力、流体组分、投资规模）；使用 `[[data:key]]` 引用权威值，避免各章手写不同数字。
- 不虚构岩心、历史拟合、数值模拟、第三方软件、文献或校核结果。不以合成示意图冒充真实工程结果；不根据模板宣称满足规范。真实工程实施仍须专业人员审查。

## 2. 选择章纲，完成论证

综合组读 [structure-comprehensive.md](references/structure-comprehensive.md)；单项组选 [structure-single.md](references/structure-single.md) 中对应方向。也可以先只生成一章。章节骨架只是工作计划，不等于结果。

```bash
# 缺失数据的工作稿，可反复更新：五种组别
python <skill>/scripts/fullbook.py --category comprehensive --title "赛题名称" -o blueprint.json
# reservoir / drilling / production / surface
python <skill>/scripts/fullbook.py --category reservoir --data-card facts.json -o blueprint.json
```

数据卡和块格式见 [blueprint-schema.md](references/blueprint-schema.md)。

对每个关键决策说明目标、边界、候选方案、匹配证据、结果与下游接口。优选理由与实际计算结果对应；只有当数据充分、方法适用时才给数值结论。参考 [writing-patterns.md](references/writing-patterns.md)、[writing-style.md](references/writing-style.md)。计算过程、版本与关键假设保存在蓝图及附录。

## 3. 图表、装配和验证

图表选择依 [figure-catalog.md](references/figure-catalog.md)，图件要带实际数据或标为示意。真实数模结果优先使用用户提供的软件导出图（`path`）。`simkit` 的内置图是合成示意，只允许工作稿/演示稿，不允许以实际模拟成果通过提交模式。蓝图内的表、图、公式记录 `source`，编号用 `[[fig:key]]`、`[[tab:key]]`、`[[eq:key]]`。

```bash
# 不生成 Word 或图片；先汇总所有结构、引用和来源问题
python <skill>/scripts/build_docx.py blueprint.json --check
# 允许待核实项的工作稿，封面显著标明
python <skill>/scripts/build_docx.py blueprint.json -o 方案工作稿.docx
# 仅当人工核实资料、计算、评审要求并确认提交态后，填写 meta.document_status=final
python <skill>/scripts/build_docx.py blueprint.json --check --final
python <skill>/scripts/build_docx.py blueprint.json --final -o 方案.docx
python <skill>/scripts/check_docx.py 方案.docx --final
python <skill>/scripts/check_style.py 方案.docx
python <skill>/scripts/render_check.py 方案.docx --pages 1-6
```

若发现缺失数据，返回数据卡补齐或将结论标为假设；不要把工作稿状态改成 final 来跳过问题。自动预检不是工程正确性验证。核对 [formatting-spec.md](references/formatting-spec.md) 与当届赛事原文；按 [qa-checklist.md](references/qa-checklist.md) 完成人工数字、内容、版式和提交审查。

Word 后端以 Microsoft Word 为准。无 Word 平台用 LibreOffice 预览 PDF，再在赛事指定环境核对最终分页与目录。未完成页面复查不要声称版式通过。

## 交付

按范围交付：`blueprint.json`（含权威数据卡）、图件和原始来源、Word 成稿或工作稿、预检与质检结果；需要时附 PDF。说明已完成的检查、尚未验证的来源及待决问题。

仅用于演示版式：`fullbook.py --demo` 或 `assets/blueprint.example.json` 含虚构数据和合成图，绝非真实赛题研究。不得从示例继承结论、团队资料或参考文献。
