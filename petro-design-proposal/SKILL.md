---
name: petro-design-proposal
description: 编制、修改和审计中国石油工程设计大赛及类似油气田开发方案竞赛的工程报告。适用于综合组和油气藏、钻完井、采油气、地面单项组，从赛题、实测资料和计算结果建立有依据的章节蓝图、图表与 Word 文档；支持分章续写、数据核对、排版和提交前质检。非实际油气工程施工设计或安全合规认证。
---

# 石油工程设计竞赛方案

## 先判断交付范围

用户可能只需一个章节、方案比选、数据核对、整本 Word 装配或修改现有稿，不必每次重跑全书。先读用户已有赛题、参赛组别、官方格式文件和现有成果；本届具体要求高于仓库的通用格式。没有官方材料则注明待核实，不能把旧版指南称为本届官方规定。

用户要求全书时，按下列链路执行。已存在的数据卡或蓝图应在其副本上续写，保留稳定的图表 key，不要覆盖人工工作。

## 1. 数据与范围

- 判断综合组或四类单项组；依据赛题可推断时直接使用，无法判定则仅生成待确认草稿。
- 把赛题资料、专业设计输入、外部软件输出、公式计算结果归入数据卡。区分已提供值、计算值、显式假设、未提供、不适用；保留单位、页码/表格/文件、计算方法及输入 key。
- 井数、井深、产量、压力、投资等跨专业参数不能各章另算或各自取整。缺值保留为空，不生成可以冒充实际成果的示例数字。
- 先读 [数据卡与项目流程](references/project-workflow.md)，再用脚本建立待编写的骨架；综合组读 [章节参考](references/structure-comprehensive.md)，单项组选 [相应专业](references/structure-single.md)。
- 用户提供真实安全或设备参数时，仅按竞赛资料记录和据其已核验计算结果编写，不把示例数值当作施工依据，不宣称未验证的安全/合规结论。

## 2. 章节、计算和证据

分章工作：设计问题 → 资料/假设 → 计算与结果 → 方案比选 → 取舍理由 → 下游接口。没有结果就列出缺项及下一步，而不是填充漂亮的数字。需要时读 [写作体例](references/writing-patterns.md) 与 [写作风格](references/writing-style.md)。

蓝图按 [结构](references/blueprint-schema.md) 组织，正文/表中用 `[[data:well_count]]` 引用权威数据，并用 `[[fig:key]]`、`[[tab:key]]`、`[[eq:key]]` 引用图表公式。完成一节的实质内容与人工审核后，把该节 `status` 改为 `ready`。不要因预检通过就声称工程结果正确。

图表必须回答具体问题，注明数据来源；给出真实敏感性结果再选用曲线。按需读 [图件目录](references/figure-catalog.md)。`figkit.py` 从真实参数绘制图；`simkit.py` 的模拟场只能作演示示意，正式成果用经核验的外部软件图件或计算结果。图表数量是设计和阅读需要决定的，不是自动填充指标。对于未知标准号、虚构引用和未执行的数模结果，不可编造。

## 3. 运行

在当前方案工作目录生成独立文件：

```bash
python <skill>/scripts/fullbook.py --write-card -o data_card.json
# 填入实际数据；未掌握的值保持 missing
python <skill>/scripts/fullbook.py --group comprehensive --title "实际参赛题目" --data-card data_card.json -o blueprint.json
python <skill>/scripts/build_docx.py blueprint.json --validate
python <skill>/scripts/build_docx.py blueprint.json -o 方案草稿.docx
```

生成后以 `blueprint.json` 的 `data` 为本轮唯一权威值，避免多份数据卡分叉。按章填充后再生成，不重新初始化已编辑的文件。旧 MX 案例仅可用 `fullbook.py --demo` 或 `assets/blueprint.example.json` 练习装配，不能作为正式成果。

文档格式见 [排版参数](references/formatting-spec.md)；如用户只需改格式，可直接建立已有文档的蓝图或选择必要的工具，不得擅自更改技术结论。

## 4. 质检及交付

```bash
python <skill>/scripts/build_docx.py blueprint.json --validate --submission
python <skill>/scripts/build_docx.py blueprint.json --submission -o 方案.docx
python <skill>/scripts/check_docx.py 方案.docx --submission
python <skill>/scripts/check_style.py 方案.docx
```

提交检查失败时返回明确问题位置，补充真实资料或保留草稿，不取消安全检查来伪造合格。检查只覆盖结构、可追溯数据、图表来源等可自动核验事项，不等于公式正确、工程可行或赛事合规；继续按 [质检清单](references/qa-checklist.md) 核查数字、目录、版式、引用和结论。

Word 目录更新及 PDF 导出需 Windows + Word 时用 `render_check.py`；环境不可用要如实说明，不把未更新目录当完成。

完整任务交付经检查的蓝图、Word、必要工程图件、质检结果及尚未核实的限制；PDF 按需。用户只需单节或评审时，优先交付其要求的内容，不强行生成全书。
