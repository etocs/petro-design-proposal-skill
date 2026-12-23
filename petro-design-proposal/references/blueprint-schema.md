# 蓝图（blueprint.json）格式

新项目须使用 `meta.mode=project`，并填写 `group`、`data`、节的 `status`、图表的 `source`。参见 [项目模式与数据卡](project-workflow.md)。以下旧 MX 片段仅展示字段格式，不能复制其工程数值或宣称来自真实资料。

蓝图是"写什么 + 用什么图 + 什么数据"的唯一来源。先写蓝图，再成稿；不要边写正文边补图。

## 顶层结构

```json
{
  "meta": {
    "mode": "project",
    "group": "comprehensive",
    "competition": "第十七届中国石油工程设计大赛",
    "short_title": "第十七届中国石油工程设计大赛",
    "category": "综合组",
    "title": "MX区块碳酸盐岩气藏开发方案设计",
    "subtitle": "——地质工程一体化与全生命周期效益开发",
    "team_no": "20260001",
    "unit": "东北石油大学",
    "team_name": "MX气藏高效开发团队",
    "leader": "张三",
    "contact": "138-0000-0000",
    "advisor": "赵教授",
    "advisor_contact": "139-0000-0000",
    "team": [{"name": "", "major": "", "role": ""}],
    "date": "2026年4月",
    "numbering": "dot",
    "toc_depth": 3,
    "figdir": "figs",
    "reuse_figs": false
  },
  "data": {},
  "summary": ["作品简介第一段", "第二段", "第三段", "第四段"],
  "keywords": "关键词1；关键词2",
  "chapters": [ ... ],
  "appendix": [ ... ],
  "references": ["GB/T ...", "..."]
}
```

- `category`：`综合组` 或 `单项组`。
- `numbering`：`dot` → 图2.1；`hyphen` → 图2-1。全文统一。
- `figdir`：相对 blueprint.json 的图片目录。

## 章节

```json
{
  "title": "油气藏工程方案",
  "sections": [
    {
      "title": "地质特征与储量评价",
      "status": "pending",
      "blocks": [ ... ]
    }
  ]
}
```

- 一级标题文字**不要带编号**，构建时自动生成"第2章 油气藏工程方案"。
- 二级标题自动编号 `2.1`、`2.2`。
- 需要三级标题时，在该节的 blocks 中插入 `{"type":"h3","title":"..."}`，编号自动为 `2.1.1`。
- 章内如果还有不属于任何二级节的段落，可放在 `"blocks": [...]`（与 `sections` 同级）。

## block 类型

| type | 字段 | 说明 |
|---|---|---|
| `p` | `text` | 正文段落，自动首行缩进 2 字符 |
| `bullets` | `items`, `ordered`(可选) | 编号/项目列表 |
| `h3` | `title` | 三级标题 |
| `h4` | `title` | 四级标题（不自动编号） |
| `fig` | `key`, `caption`, `path` 或 `params`, `width`, `note` | 图 |
| `table` | `key`, `caption`, `header`, `rows`, `widths`, `note`, `align` | 三线表 |
| `eq` | `key`, `text`, `no`(可省) | 公式，自动编号 |
| `callout` | `title`, `text` | 浅蓝提示框，用于本章结论 |
| `pagebreak` | 无 | 强制分页（少用，章标题自动分页） |

### 图

```json
{
  "type": "fig",
  "key": "pattern",
  "caption": "推荐水平井交错井网部署",
  "width": 12.0,
  "params": {"type": "well_pattern", "wells": [{"name":"MX1","x":900,"y":800,"type":"horizontal"}], "boundary": [[0,0],[6000,0],[6200,3800],[200,4000]]}
}
```

- 有 `params` 时构建脚本自动生成 `figs/<key>.png`；也可用 `path` 引用现成图片。
- `key` 必须唯一，供 `[[fig:key]]` 引用。
- `width` 单位 cm，默认 14，上限 15。

### 表

```json
{
  "type": "table",
  "key": "kpi",
  "caption": "方案主要设计指标",
  "header": ["指标", "单位", "数值"],
  "widths": [6, 3, 4],
  "rows": [["地质储量", "10⁸ m³", "126.4"], ["设计井数", "口", "12"]],
  "note": "数据来源：第2章储量计算。"
}
```

- `widths` 为相对比例，构建时归一化到 15 cm。
- 表头自动加粗、跨页重复，表体 10.5 pt。

### 公式

```json
{"type": "eq", "key": "material", "text": "N = A·h·φ·S_g / B_gi"}
```

- 支持 `_x`、`_{xx}`、`^x`、`^{xx}` 上下标。
- 编号自动按章生成 `(2-1)`；正文用 `[[eq:material]]` 引用。

## 交叉引用

正文、表格、图注中均可写：

- `[[fig:pattern]]` → `图2.3`
- `[[tab:kpi]]` → `表1.1`
- `[[eq:material]]` → `(2.1)`

构建时统一替换。**如果正文里还出现 `[[`，说明 key 写错或图未登记，质检会报错。**

## 附录

```json
"appendix": [
  {
    "letter": "A",
    "title": "附录A  关键计算过程",
    "sections": [{"title": "套管抗挤强度校核", "blocks": [...]}]
  }
]
```

- 附录标题自带"附录A"，构建时不再加"第X章"。
- 附录内图表编号自动为 `图A.1`、`表A.1`，二级标题为 `A.1`。

## 写作顺序（建议）

1. 先填 `meta` 与 `summary`，锁定题目、组别、团队、四段简介。
2. 按 references/structure-*.md 建章节骨架（只有 title，没有 blocks）。
3. 每节先写 1 句结论 + 图表清单，再补 `p` 段落。
4. 为每个关键决策补一张 `table`（比选矩阵）和一张 `fig`（敏感性/对比）。
5. 最后统一跑 `build_docx.py` 与 `check_docx.py`。

## 规模参考

- 综合组：约 7 章、45–60 节、110–150 个图 block、120–160 个表 block，正文 8–12 万字。
- 单项组：约 8 章、30–40 节、30–50 个图 block、40–60 个表 block，正文 3–5 万字。

一次生成完整蓝图不现实：按章分批写 JSON 片段，再合并。每写完一章就跑一次构建，检查图与编号。
