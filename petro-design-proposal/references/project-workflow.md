# 数据先行的项目工作流

## 1. 初始化

```bash
python petro-design-proposal/scripts/project.py init report --category drilling --title "实际赛题标题"
```

输入目录必须不存在或为空，避免覆盖原稿。选择 `comprehensive`、`reservoir`、`drilling`、`production`、`surface`。初始化生成两个 UTF-8 JSON 文件及空章节结构：

- `blueprint.json`：内容、图表、公式、章节与元数据。
- `data-card.json`：跨章复用的数据台账。用户可添加事实条目，删除与真实任务无关的条目，或将其标记为不适用并说明原因。默认生成的事实值均为 null。

## 2. 数据卡

示例（仅演示字段，不是实际工程值）：

```json
{
  "schema_version": 1,
  "facts": {
    "design_well_count": {
      "label": "设计井数",
      "value": 2,
      "unit": "口",
      "status": "provided",
      "source": "演示资料A，第1页表1",
      "basis": "",
      "required": true
    }
  }
}
```

| 状态 | 规则 |
|---|---|
| missing | value 必须为 null；required 项在严格模式阻止发布 |
| provided | 来自用户实际资料，value、unit、source 必填；纯文字单位为空 |
| calculated | 同上，并在 basis 写公式、输入、计算方法、单位及验证记录 |
| assumed | 同上，并在 basis 写假设理由、区间或限制；引用会保留假设标签 |
| not-applicable | value 为 null；basis 说明为何不适用 |

不要伪造来源或用 `provided` 充当真实性证明；自动检查只能确认字段齐备。复杂多工况参数分别建键（如 `production_peak_field` 与 `production_well_initial`）；不要合并不同时间、条件或单位下的同名数字。提示项不适用于该赛题时应标注原因，而不是随便补数字。

## 3. 蓝图引用

参照 `blueprint-schema.md` 的既有 block 格式。项目流程增加以下字段及表达式：

- `[[fact:design_well_count]]` → `2 口`；若为假设会加“（假设）”。
- `[[value:design_well_count]]` → `2`；用于图表 labels 或正文；绘图 params 中**完整** token 保留数值类型，不需要手工复制数据。
- `[[unit:design_well_count]]` → `口`。
- `fig`、`table` 增加 `source` 字段（具体可核验来源）；自动附到图表下注。
- `fig` 增加 `origin`，取 `observed`（实际数据图）、`calculated`（有实际输入和可复核计算），或 `schematic`（示意），最后一类自动在标题添加示意图标签。simkit 默认是合成示意，不接受标记为实测/真实数模。
- 图件 `path` 使用项目内的相对文件路径，不能越界或引用不存在的文件。文件或 params 仅选其一；支持的参数以 `figkit.py`、`simkit.py` 中函数签名为准。未知参数不再静默丢弃。
- 因为旧装配器不能解析目录和标题里的图表引用，在标题、元数据、作品说明和公式本身请勿使用图/表/公式引用；事实引用可以使用。
- `meta.figdir` 默认 figs。工作流禁用旧图缓存，避免旧参数的图被悄悄重用。生成图可能会覆盖同 key 的既有 PNG，应当使用专用 figs 目录；外部输入图请独立存放。
- 三级标题在每一节内自动编号；附录 letter 必须唯一大写英文字母。

例如工程图的数值参数可写：

```json
{
  "type": "fig",
  "key": "counts",
  "caption": "井数对比",
  "source": "数据卡及赛题资料（补充文件名、页码）",
  "origin": "observed",
  "params": {
    "type": "bar_compare",
    "categories": ["A"],
    "series": {"设计井数": ["[[value:design_well_count]]"]},
    "ylabel": "井数 / 口"
  }
}
```

“补充文件名、页码”只是说明，实际填真实来源。不得将上述例子中的数字作为真实设计输入。

## 4. 校验、构建与交付

```bash
# 标出数据缺项和空节，不产生文件
python petro-design-proposal/scripts/project.py validate report

# 生成明确标注未核验的草稿及 .qa.json，允许缺项
python petro-design-proposal/scripts/project.py build report --draft

# 未填数据、空节、TODO、失效引用、错误表格/图片参数等阻止构建
python petro-design-proposal/scripts/project.py validate report --strict
python petro-design-proposal/scripts/project.py build report
```

默认严格模式的 Word 仍称 **待人工核验稿**，并不等价于工程通过、原创性认证或符合任一届赛事规则。词法占位符与元数据检查有限，计算公式、跨章工程量、图表内容、数据真伪及适用标准必须另行复核。严格构建执行自动 Word 检查和文风检查，任一失败都不发布 Word；报告写入同名 `.qa.json`。草稿有明显标记，即使自动检查未通过也可供内部查看。生成错误时可能保留已绘制的图片，修复问题并重新运行；不会覆盖已有输出 Word。使用 `-o` 指定其他输出文件名。

退出码：0 = 当前命令完成；1 = 预检/自动质检失败；2 = 文件、参数、依赖或读取/运行异常。已有旧蓝图可直接使用旧 `build_docx.py`，但绕过项目数据审计。旧 `fullbook.py` 的 `--demo` 模式含合成数据，不适用于真实竞赛交付。

## 5. 人工交付审计

- 核对数据卡每个关键参数与原始来源、单位、标准工况及计算方法。
- 核对上下游参数、井数与投资口径；分别检查假设与已证实结论。
- 确认每张图及表来自真实数据或已标注示意，核对图表与正文。
- 核对当届规则和适用标准版本；禁止直接套用未经证实的旧规范、固定篇幅、模板声明。
- 确认原创性及团队信息，按实际规则签署声明。
- 使用 Word 更新域，导出 PDF 并检查目录页码、分页、图表清晰度；如无法使用 Word，不声称已完成 PDF 页面检查。
