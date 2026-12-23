---
name: petro-design-proposal
description: 编制中国石油工程设计大赛综合组及油气藏、钻完井、采油气、地面单项组的工程方案报告，整理赛题资料及数据来源，建立章节蓝图、编制可核验的设计论证、绘制图表、装配 Word 和执行质量检查。
---

# 石油工程设计方案编制

## 先确定任务，而不是制造成稿

分清用户想要的是资料梳理、章节提纲、某一节设计、工程图表、现有方案质检、完整报告，还是排版演示。小任务不要强制启动全书工程。先取得用户已提供的赛题、组别、本届格式要求及源数据；只询问会改变范围或设计结论的缺失信息。

- 用户明确提供的赛题/赛事规则优先于本技能的参考章节、篇幅及图表建议；未拿到当届文件，不声称某一格式、页数或声明为官方强制要求。
- 工程数据分为已提供、计算结果、假设、缺失、不适用。缺少资料就留下缺项与所需输入，不为篇幅虚构数值、文献、实测结果、软件输出或合格结论。
- 绘图工具不是专业数值模拟软件。合成图必须标明示意；只有实际输入及可复核计算能够支撑工程判断。以 Petrel、CMG 等软件的真实输出为依据时，应引用相应文件及条件。
- 设计建议仅为竞赛报告/方案论证，不是施工许可或安全签证；井控、强度、压力、工艺与投资等结论须由有资质人员按实际资料、条件及适用规范复核。

## 按任务建立可持续交付

完整项目用 `scripts/project.py`，支持五种组别：

```bash
python <skill>/scripts/project.py init my-project --category comprehensive --title "实际赛题标题"
python <skill>/scripts/project.py validate my-project
python <skill>/scripts/project.py build my-project --draft
python <skill>/scripts/project.py validate my-project --strict
python <skill>/scripts/project.py build my-project
```

组别参数：`comprehensive`（综合组）、`reservoir`、`drilling`、`production`、`surface`（相应四单项）。初始化只创建真实项目的空蓝图和数据卡，不填任何工程示例数值。

1. **建立数据卡**。按 `references/project-workflow.md` 填写数据、核验状态、单位、来源、计算依据。井数、井深、产量、压力和投资记为跨专业接口。正文、表格和绘图参数引用同一事实项，不在章节中分别猜测或取整。
2. **确认结构**。综合组查 `references/structure-comprehensive.md`；单项组查 `references/structure-single.md`。只保留赛题需要且有论证价值的节，不适用的章节说明取舍。
3. **编制论证**。先明示设计问题、输入、方案比选与淘汰理由，再给出方法、单位、适用范围、结果、敏感性、限制和下游接口。数据不足时写待验证，不写假结论。写作与表达参考 `references/writing-patterns.md`、`references/writing-style.md`。
4. **形成图表**。按 `references/figure-catalog.md` 选择图型；标注数据来源与图件性质。用 `path` 引用真实图件，或用 `params` 依据实际数据绘图。直接调用 simkit 得到的合成图只可作为明确标注的示意图，不得代表实际模拟。
5. **装配与验证**。先跑预检并逐条解决错误，再生成带草稿标记的预览或默认严格模式的待核验稿。报告的自动质检不过关时，严格构建不发布 Word。详见 `references/qa-checklist.md`。
6. **交付**。提供 `blueprint.json`、`data-card.json`、工程图件及 Word、`*.qa.json`，说明未完成核验。只有完成当届格式及实质内容复核才能称为参赛成稿。PDF 为可选产物：Word 环境可运行 `render_check.py` 更新域并导出；无法渲染时如实说明。

## 关键约束

- 用 `[[fact:key]]` 引用事实数值与单位，`[[value:key]]` 在绘图参数中保留数值类型。图表公式引用用 `[[fig:key]]`、`[[tab:key]]`、`[[eq:key]]`。键唯一且可追溯。
- 图表配额是参考不是目标，不能靠重复段落、无依据曲线或空表凑数。图后写解读，表后写结论。无法支持的结论可保留为待验证事项。
- 自动检查只证明结构、引用、部分数据来源与版式指标符合脚本规则，不证明地质模型、计算、规范版本、HSE 或经济可行性正确。
- 未经审核的原创性声明不得当作已完成的承诺或签署。

## 按需加载资源

| 任务 | 资源 |
|---|---|
| 项目初始化、事实引用、严格模式 | `references/project-workflow.md` |
| 蓝图字段与交叉引用 | `references/blueprint-schema.md` |
| 综合组与单项组结构 | `references/structure-comprehensive.md` / `references/structure-single.md` |
| 工程写作、比选、计算表 | `references/writing-style.md` / `references/writing-patterns.md` |
| 可用图件类型 | `references/figure-catalog.md` |
| 排版及复核 | `references/formatting-spec.md` / `references/qa-checklist.md` |

已有独立蓝图可直接用 `build_docx.py` 装配，但它不执行项目级数据核验。旧 `fullbook.py` 只保留合成演示，须显式传入 `--demo`。不要用演示文本替代真实赛题资料。
