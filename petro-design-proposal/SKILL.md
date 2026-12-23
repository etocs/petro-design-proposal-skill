---
name: petro-design-proposal
description: 编写、修订及质检中国石油工程设计大赛或同类油气田开发方案竞赛的 Word 方案。依据用户提供的赛题、各专业计算和能追溯来源的数据，生成项目蓝图、专业图表、分章编号成稿与质检报告。适用于综合组、油气藏、钻完井、采油气、地面工程单项组；不把教学示意图或通用假设当作真实成果。
---

# 石油工程设计方案

目标是把真实分析结果组织成可复核、可修改的竞赛设计文档。接手已有文件时保留有效结构及数字，先定位目标变更，不强制重建整书。

## 1. 确定任务类型

- **完整新项目**：从赛题及最新官方格式要求提取组别、题目、交付范围、匿名要求、截止时间。按适用章节建立真实空白蓝图。
- **修订现有项目**：先核对已有蓝图、数据卡、图和成稿；以其为基线，记录改动及受影响章节。缺少旧稿时不声称已经比较。
- **图表/排版/质检**：只执行所需阶段，不要求用户提供整套赛题。已有计算/模型结果可直接导入。
- **功能演示**：使用 `assets/blueprint.example.json` 或显式 `--demo`。演示数据不进入真实项目。

若组别影响交付物而资料不能确定，只问必要问题。综合组读 [综合结构](references/structure-comprehensive.md)；单项组读 [单项结构](references/structure-single.md)。这些是参考，不是必须达到的页数和图表数量，以当届赛题及格式为准。

## 2. 资料、参数与计算

有题面、原始数据及用户提供的分析时，先登记来源：具体文件和页码、表/单元格、URL 或计算记录与版本。采用 [蓝图工作流](references/workflow-v2.md) 的 `sources` 与 `parameters`，允许 confirmed（有据）、calculated（计算）、assumption（假设）、pending（待补）、not_applicable（不适用）。计算写方法、输入、单位与来源；假设写理由，留待复核。缺少资料时不编造软件运行、拟合误差、工程量、文献、官方规范或签名声明。仿真结果需来自实际模型输出；simkit 仅作明确标注的教学示意。竞赛材料不能直接当作现场设计或安全签核。

先做专业接口表：井数/井型/井深、产量口径、压力温度、工程量、成本。关键参数用 `{{param:key}}`（含单位）或 `{{value:key}}`（原始值）引用同一登记项；不同情景、时点、计量基准分开命名。

## 3. 蓝图、图表与正文

```bash
python <skill>/scripts/fullbook.py --group comprehensive --title "真实赛题" -o blueprint.json
python <skill>/scripts/blueprint_workflow.py check blueprint.json
```

组别值：`comprehensive`、`reservoir`、`drilling`、`production`、`surface`。不要用 --demo 初始化真实赛题。

按章写节：结论、依据、分析方法、结果、上下游接口，具体写法见 [写作风格](references/writing-style.md) 和 [论证模式](references/writing-patterns.md)。先保证真实论证和可追溯，不靠重复小节/图表堆篇幅。关键选择尽量比较候选方案及边界条件；自身不是独立计算工具，不凭空产生结论。图表按实际用处增减，采用 [图型目录](references/figure-catalog.md) 或真实软件导出图。编号用 `[[fig:key]]`、`[[tab:key]]`、`[[eq:key]]`，不要手填编号。

结构、block 支持及例子见 [蓝图格式](references/blueprint-schema.md)；来源、参数令牌、预检见 [新版工作流](references/workflow-v2.md)。

## 4. 构建和交付

```bash
python <skill>/scripts/build_docx.py blueprint.json --check
python <skill>/scripts/build_docx.py blueprint.json -o 草稿.docx
python <skill>/scripts/blueprint_workflow.py check blueprint.json --release > preflight.json
python <skill>/scripts/build_docx.py blueprint.json --release -o 候选稿.docx
python <skill>/scripts/check_docx.py 候选稿.docx > qa_report.txt
python <skill>/scripts/check_style.py 候选稿.docx
```

--release 是结构与来源登记门禁，不是工程、学术诚信、官方规则或视觉质量认证。空章/待补参数/缺失来源/演示项目不能通过。默认输出带草稿标记；未补齐的资料保留待补清单，不伪装成最终成稿。文件已存在时默认拒绝覆盖；只有用户允许覆盖才加 --force。

核对 [排版参考](references/formatting-spec.md) 与当届官方模板的差异；不自动声明组织委员会制、不自动代表作者签原创承诺。Word 与 PDF 页码需实际更新域和渲染；使用 [质检清单](references/qa-checklist.md) 做公式、数值、内容、视觉和提交复核。如果没有 Windows+Word，诚实说明目录/页码/最终版式仍未实测。只有人工或用户明确确认完成的检查才说明已通过。

交付实际生成的蓝图、图件、Word、预检和文档质检报告；PDF 仅在实际生成时交付。列出未解决的数据和待人工审项。保留已有稿件，除非用户要求覆盖或替换。
