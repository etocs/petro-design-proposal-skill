# 石油工程设计大赛方案编写 Skill

面向中国石油工程设计大赛综合组、油气藏/钻完井/采油气/地面单项组，也可用于同类油气田开发方案写作与审查。本仓库负责数据卡、章结构、工程图表组织、DOCX 装配和可复核质检，不是替代实际专业软件的数值模拟器。

## 主要工作流

1. **项目蓝图**：初始化综合组或四种单项组的无数据骨架，保留资料缺口，不灌入虚构赛题。
2. **统一数据卡**：`facts` 记录实际值、单位、状态、出处/计算方法/假设理由。正文和表图可复用同一参数。
3. **预检**：JSON 路径定位图型参数、图片文件、表格列、未解析引用、重复编号 key、缺失证据和最终版阻断项。
4. **装配**：公式、图表交叉引用，Word 标题编号、三线表、封面、目录、章页眉；图表来源随文档保留。
5. **复核**：自动 DOCX 检查、模板语言提示、Word 或 LibreOffice 导出与指定页截图；最后进行人工工程与赛题审查。

### 安装

要求 Python 3.9+。在仓库根目录运行（Windows、macOS、Linux）：

```bash
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
```

`pywin32` 在 Windows 上按需安装；Word 需本机另行安装。PDF 目视检查另需 Poppler（`pdfinfo` / `pdftoppm`）及 Microsoft Word 或 LibreOffice。中文字体需可用，建议宋体/黑体或可兼容的 Noto CJK 字体。

将完整 `petro-design-proposal/` 放到所用代理的技能目录（例如 `~/.codex/skills/`、项目 `.agents/skills/` 或 Qoder 的 skills 目录），在支持技能的代理中调用 `petro-design-proposal`。也可在普通终端直接运行下面的脚本，不依赖特定 AI 代理。

## 快速开始

### 新真实项目：只初始化需要的组别

```bash
python petro-design-proposal/scripts/fullbook.py --group comprehensive --title "实际区块开发方案" -o blueprint.json
# 单项组可将 comprehensive 改为 reservoir / drilling / production / surface
```

蓝图默认是 `draft`，无虚构的产量、储量、压力、井号、投资或模拟结果。按真实题目填 `facts`、`meta`、`summary`、章节 `blocks` 与参考文献；删除不属于本赛题的章节，未知参数保持 `missing`。示例：

```json
{
  "facts": {
    "well_count": {"value": null, "unit": "口", "status": "missing", "source": ""}
  }
}
```

拿到真实资料后填写数值与来源，将正文写成 `设计井数为 [[fact:well_count]]。`，绘图中使用 `{"$fact":"well_count"}` 获取原始值。图、表、公式附 `evidence`，完整字段见 [蓝图与数据卡格式](petro-design-proposal/references/blueprint-schema.md)。

### 草稿预检与装配

```bash
python petro-design-proposal/scripts/build_docx.py blueprint.json --preflight
python petro-design-proposal/scripts/build_docx.py blueprint.json -o 方案草稿.docx
```

`--preflight` 不生成任何文件，不导入绘图库，返回 JSON 路径错误/警告及统计。旧版 `--check-refs` 仍可单独检查对象引用。草稿标记不会自动消失；存在结构错误时不会生成 Word。脚本不默认覆盖已有文档，确需重建请加 `--force`。

### 正式版本

完成真实资料与来源、论证、人工审计，把 `meta.stage` 设为 `final`，`reuse_figs` 设为 `false`，然后：

```bash
python petro-design-proposal/scripts/build_docx.py blueprint.json --preflight --final > preflight.json
python petro-design-proposal/scripts/build_docx.py blueprint.json --final -o 方案.docx
python petro-design-proposal/scripts/check_docx.py 方案.docx > qa_report.txt
python petro-design-proposal/scripts/check_style.py 方案.docx
python petro-design-proposal/scripts/render_check.py 方案.docx --pages 1-6
```

`--final` 是严格的结构与来源门槛，不是工程正确性的保证；仍需人工复核公式、单位、原始证据、专业模型、标准适用性及官方提交格式。`check_style` 只是模板语言启发式提示，不是 AI 检测器。PDF 渲染可加 `--engine word` 或 `--engine libreoffice`；LibreOffice 可作为 Linux/macOS 的辅助预览，不保证与 Word 的版式完全一致。渲染不会保存修改到源 DOCX。

### 演示（含虚构数据，不得提交）

在单独空目录复制 `petro-design-proposal/assets/blueprint.example.json`，运行装配脚本即可生成较短的演示文档和图件。也可使用 `fullbook.py --demo -o example_large.json` 生成历史大型 MX 演示蓝图。二者均标记为 `demo`，不能通过 `--final`。演示中的数值、名字、参考文献和 `simkit` 合成图不应进入真实工程成果。

## 项目结构

```text
petro-design-proposal/
├── SKILL.md                 # 任务路由、真实资料工作流和交付约束
├── assets/blueprint.example.json  # 显式演示蓝图
├── references/             # 组别结构、数据格式、图型目录、格式与质检
└── scripts/
    ├── proposal_workflow.py # 数据卡和只读预检
    ├── fullbook.py          # 安全骨架（五种组别）及显式演示
    ├── build_docx.py        # 预检、编译数据卡、装配 DOCX
    ├── figkit.py            # 数据驱动工程图
    ├── simkit.py            # 数模外观的示意图，不是实际模拟器
    ├── check_docx.py        # 文档结构与编号检查
    ├── check_style.py       # 模板语言及重复提示
    └── render_check.py      # Word/LibreOffice PDF 导出及页面渲染
```

## 验证和贡献

```bash
python -m unittest discover -s tests -v
```

回归测试覆盖五种组别的无数据骨架、引用与参数一致性、最终版拒绝演示和虚假图源、结构错误不产生输出、三级标题编号与页面选择。GitHub Actions 在不同 Python 版本运行。涉及真实项目的资料不应加入公开仓库；通过临时工作目录生成私有蓝图和成稿。

[MIT License](LICENSE) · Copyright (c) 2026 etocs
