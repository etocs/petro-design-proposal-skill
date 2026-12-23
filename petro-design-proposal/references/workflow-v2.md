# 数据驱动版本使用说明

## 为什么不直接把示例作为方案

历史 `fullbook.py` 提供 MX 区块示例工程数字、编造的图表与演示文献，不能代表任何实际赛题。现在默认只建立真实项目空白骨架；旧例仅通过 `--demo` 运行，Word 会标注演示。历史蓝图仍可普通构建为草稿，但不能直接通过新版正式候选稿预检。

## 最小可复核蓝图示例

下例只展示结构和软件令牌，不是实际工程数据。项目元信息填当届真实名称。值按真实资料登记。

```json
{
  "schema_version": 2,
  "meta": {
    "mode": "project",
    "title": "你的方案题目",
    "competition": "实际赛事名称",
    "category": "综合组",
    "numbering": "dot",
    "figdir": "figs"
  },
  "sources": {
    "data_table": {
      "title": "用户提供的原始数据表",
      "locator": "data.xlsx / 基础数据 / B6（版本与日期）"
    }
  },
  "parameters": {
    "well_count": {
      "value": 2, "unit": "口", "status": "confirmed",
      "source": "data_table", "basis": ""
    }
  },
  "summary": ["填写真实项目摘要。"],
  "summary_sources": ["data_table"],
  "chapters": [{
    "title": "资料与接口",
    "sections": [{
      "title": "输入数据",
      "sources": ["data_table"],
      "blocks": [
        {"type": "p", "text": "井数为 {{param:well_count}}，见 [[tab:data]]。"},
        {"type": "table", "key": "data", "caption": "井数及来源",
         "header": ["井数/口", "来源"], "rows": [["{{value:well_count}}", "data_table"]]}
      ]
    }]
  }],
  "references": []
}
```

来源标识只用 ASCII 字母、数字、下划线和连字符。每条来源需 title 和 locator，不仅写“赛题”或软件名。计算值必须通过 source 指向输入/计算记录并写 basis；假设也要有依据并明确标注。相关源可在章、节或 block 的 `sources` 登记，继承到子级。摘要用 `summary_sources`。来源登记随 Word 参考文献输出；不自动声称该来源可靠或内容已核实。

参数状态和含义：
- confirmed：已由来源支持。
- calculated：具备输入/算法、结果记录，basis 写明计算方法和复核信息。
- assumption：基于明确依据的假设。正文 `{{param:key}}` 展开时含“假设”，用数值令牌进入图表时还需在题注写明假设。
- pending：值未补；草稿正文令牌显示待补，不支持用未决值生成图。正式候选稿拒绝。
- not_applicable：该项目不适用，basis 必须有理由，不可在正文或图表引用。

`{{param:key}}` 用于文本，会展开为“值 单位”。`{{value:key}}` 作为完整 JSON 字段使用时保持原始值类型，可置于表格或绘图的参数数组；不能嵌入其它文本。单位是字符串，无自动换算。不同情景独立登记，不能将不同量纲或预测年份强行合并为同一项。

## 预检与构建

```bash
python petro-design-proposal/scripts/fullbook.py --group comprehensive -o blueprint.json
python petro-design-proposal/scripts/blueprint_workflow.py check blueprint.json
python petro-design-proposal/scripts/build_docx.py blueprint.json --check-refs
python petro-design-proposal/scripts/build_docx.py blueprint.json -o 草稿.docx
python petro-design-proposal/scripts/blueprint_workflow.py check blueprint.json --release > preflight.json
python petro-design-proposal/scripts/build_docx.py blueprint.json --release -o 候选稿.docx
```

`check` 仅使用标准库；退出码 0 表示无 ERROR（草稿仍可能有 WARN），1 表示结构、引用、图路径、参数或正式候选稿门禁不通过，2 表示读写或 JSON 解析失败。它不会生成图片或 Word；`--check-refs` 保持旧 JSON 报告格式并只检查现有图表公式引用。

`--release` 要求 `meta.mode=project`、有效元信息、非空摘要/各章各节、登记来源、可用参数、可用图片路径、有效 block 和引用；simkit 只能用 `role: "illustration"` 并明确题注“示意”，严禁当作模型结果。真实外部软件图请通过 `path` 引用并记录来源。建议按实际需要删除不适用空节，而不是往里填无用文字。

这些检查只覆盖可自动确定的条件。不会验证工程计算本身、原始资料真实性、数值取值合理性、法规/赛事合规、公式正确性和最终 Word/PDF 渲染观感。人工复核必须覆盖这些内容。

`--force` 允许覆盖已存在的输出，默认不覆盖；Word 在完整写出后才替换。绘图缓存默认不复用；启用 `reuse_figs` 时核对绘图参数、绘图脚本和图片摘要，正式候选稿始终按最新参数重绘。外部图片按实际文件引用。

封面使用 `meta.competition`，只有设置 `meta.cover_footer` 才额外输出封面落款；如有官方原创声明且作者确认，提供其真实文本给 `meta.originality_statement`，不要自动签字。比赛的匿名信息、格式及声明要求仍需对照正式模板。

绘图优先使用已安装宋体、Noto Serif CJK SC 等中文字体；也可将环境变量 `PETRO_CJK_FONT` 指向本机已授权使用的 .ttf/.otf 字体文件。未找到合适字体会提示，仍需目视核查中文标注。
